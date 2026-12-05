#!/usr/bin/env python3
"""Replace every SOPS file in the git history that is not post-quantum with a random stub.

  scrub-sops-history.py scan      list the blobs and paths that would be replaced
  scrub-sops-history.py rewrite   rewrite all refs of a fresh mirror clone (git filter-repo)
  scrub-sops-history.py verify    fail if any reachable blob still holds a non-post-quantum SOPS file

Run it inside the repository to process (a fresh mirror clone for `rewrite`).
A blob is kept when every age recipient in it is `age1pq1...` and it has no PGP block, or
when it is already a stub. Otherwise every `ENC[...]` value and every armored age block is
overwritten with random characters of the same length, so the file keeps its shape (keys,
comments, metadata layout) but nothing in it can be decrypted, with any key. PGP, KMS and
Vault files become random bytes of the same length.
Files named `*.decrypted~*` or `*.sops.tmp.*` are dropped. Nothing is decrypted and no value
is printed. See docs/sops-history-scrub.md.
"""
import subprocess
import sys

# Shared with git filter-repo, which runs it as the body of its blob callback
STUB = r'''
import base64 as _b64, os as _os, re as _re

# Markers are written in two parts: this file must never contain one whole, or the rewrite would
# mistake its own source for an old SOPS file (the self-test samples quote them)
_ENC = b"ENC[" b"AES256_GCM,"
_MAC = b"sops_" b"mac="
_AGE_HEADER = b"YWdlLWVu" b"Y3J5cHRpb24ub3JnL3Yx"
_PGP = b"BEGIN " b"PGP"
_OTHER_KEYS = rb"(?:^|[\s{,])(?:fp|arn|resource_id|vault_address|vaultUrl|vault_url)[=:]"

def _random(length):
    return _b64.b64encode(_os.urandom(length)).decode()[:length].encode() if length else b""

def _is_sops(data):
    return _ENC in data or _MAC in data

def _is_post_quantum(data):
    recipients = _re.findall(rb"age1[0-9a-z]{20,}", data)
    return bool(recipients) and all(r.startswith(b"age1pq1") for r in recipients) and _PGP not in data

def _is_stub(data):
    # A real SOPS file encrypted to age keys carries the age header (base64 of
    # "age-encryption.org/v1") in every recipient stanza; a stub has random bytes there
    return _AGE_HEADER not in data and _PGP not in data and not _re.search(_OTHER_KEYS, data, _re.M)

def _needs_stub(data):
    return _is_sops(data) and not _is_post_quantum(data) and not _is_stub(data)

def _stub(data):
    if _PGP in data or _re.search(_OTHER_KEYS, data, _re.M):
        # PGP, KMS and Vault files have no single shape to keep: random bytes of the same length
        return _random(len(data))
    data = _re.sub(
        rb"ENC\[AES256_GCM,data:([^,\]]*),iv:([^,\]]*),tag:([^,\]]*),type:([a-z]+)\]",
        lambda m: _ENC + b"data:%s,iv:%s,tag:%s,type:%s]" % (
            _random(len(m[1])), _random(len(m[2])), _random(len(m[3])), m[4]),
        data)
    def armored(m):
        # Base64 runs after a newline, an escaped "\n" (JSON, dotenv) or indentation
        body = _re.sub(rb"(?:(?<=\n)|(?<=\\n)|(?<= ))[A-Za-z0-9+/=]{8,}", lambda r: _random(len(r[0])), m[2])
        return m[1] + body + m[3]
    return _re.sub(
        rb"(-----BEGIN (?:AGE ENCRYPTED FILE|PGP MESSAGE)-----)(.*?)(-----END (?:AGE ENCRYPTED FILE|PGP MESSAGE)-----)",
        armored, data, flags=_re.S)
'''

BLOB_CALLBACK = STUB + r'''
if _needs_stub(blob.data):
    blob.data = _stub(blob.data)
'''

FILENAME_CALLBACK = r'''
name = filename.rsplit(b"/", 1)[-1]
return None if b".decrypted~" in name or b".sops.tmp." in name else filename
'''

helpers = {}
exec(STUB, helpers)


def git(*args, **kwargs):
    return subprocess.run(["git", *args], check=True, capture_output=True, **kwargs).stdout


def offending():
    """(blob, paths) for every reachable blob that still needs a stub."""
    paths = {}
    for line in git("rev-list", "--all", "--objects").decode(errors="replace").splitlines():
        sha, _, path = line.partition(" ")
        paths.setdefault(sha, set()).add(path)
    found, bad_names = [], []
    # Every object is requested in one go; stdin stays closed, so the pipe cannot jam
    proc = subprocess.Popen(["git", "cat-file", "--batch", "--buffer", "--batch-all-objects"], stdout=subprocess.PIPE)
    for line in proc.stdout:
        sha, kind, size = line.split()
        data = proc.stdout.read(int(size) + 1)[:-1]
        if kind != b"blob" or sha.decode() not in paths:
            continue
        if helpers["_needs_stub"](data):
            found.append((sha.decode(), sorted(paths[sha.decode()])))
        for p in paths[sha.decode()]:
            name = p.rsplit("/", 1)[-1]
            if ".decrypted~" in name or ".sops.tmp." in name:
                bad_names.append(p)
    proc.wait()
    return found, sorted(set(bad_names))


def scan():
    found, bad_names = offending()
    for sha, paths in found:
        print(sha[:12], ", ".join(paths))
    for path in bad_names:
        print("decrypted leftover:", path)
    print(f"{len(found)} SOPS blobs to stub, {len(bad_names)} decrypted leftovers to drop")
    return found or bad_names


def self_test():
    h = helpers
    enc, header = h["_ENC"], h["_AGE_HEADER"]
    sample = (b"a: " + enc + b"data:QUJD,iv:aXZpdml2aXY=,tag:dGFndGFn,type:str]\n"
              b"sops:\n  age:\n    - recipient: age1vxxfmwathgflpvu4wgqpugtjj6tg9f3f3jyp42vfqv0her6hm3js9ny8f4\n"
              b"      enc: |\n        -----BEGIN AGE ENCRYPTED FILE-----\n        " + header + b"\n"
              b"        -----END AGE ENCRYPTED FILE-----\n  mac: " + enc + b"data:bWFjbWFj,iv:aXY=,tag:dA==,type:str]\n")
    stubbed = h["_stub"](sample)
    assert h["_needs_stub"](sample) and len(stubbed) == len(sample)
    for token in (b"QUJD", b"aXZpdml2aXY=", header, b"bWFjbWFj"):
        assert token not in stubbed, token
    escaped = b'sops_age__list_0__map_enc=-----BEGIN AGE ENCRYPTED FILE-----\\n' + header[:22] + b'\\n-----END AGE ENCRYPTED FILE-----\\n'
    out = h["_stub"](escaped)
    assert header[:22] not in out and out.count(b"\\n") == 3
    assert not h["_needs_stub"](sample.replace(b"age1vxx", b"age1pq1vxx"))
    # A stub must not be picked up again: the rewrite and the verification stay repeatable
    assert not h["_needs_stub"](stubbed) and not h["_needs_stub"](out)
    assert not h["_needs_stub"](h["_stub"](b"a: " + enc + b"data:QUJD,iv:aXY=,tag:dA==,type:str]\nsops:\n  kms:\n    - arn: arn:aws:kms:eu:1\n"))
    # The rewrite would otherwise replace this script in the history with a stub
    with open(__file__, "rb") as source:
        assert not h["_is_sops"](source.read()), "the script source contains a SOPS marker"


def main(command):
    self_test()
    if command == "scan":
        scan()
    elif command == "verify":
        sys.exit(1 if scan() else 0)
    elif command == "rewrite":
        subprocess.run(["git", "filter-repo", "--blob-callback", BLOB_CALLBACK,
                        "--filename-callback", FILENAME_CALLBACK], check=True)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) == 2 else "")
