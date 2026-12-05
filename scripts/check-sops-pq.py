#!/usr/bin/env python3
"""Allow SOPS encryption only to post-quantum age recipients.

A file is as strong as its weakest recipient, so every master key must be a hybrid
ML-KEM-768 + X25519 age recipient (`age1pq1...`, stanza `mlkem768x25519`). Checks
`.sops.yaml` and the plaintext `sops:` metadata of `*.sops.*` files; nothing is decrypted.
"""
import base64
import os
import sys

import yaml

RECIPIENT = "age1pq1"
STANZA = "mlkem768x25519"
# Fields that identify a non-age master key (PGP, cloud KMS, Vault)
OTHER_KEYS = {"fp", "arn", "resource_id", "vault_address", "vaultUrl", "vault_url"}


def walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for item in node:
            yield from walk(item)


def stanzas(armored):
    """Types of the recipient stanzas in an age header."""
    body = "".join(line for line in armored.splitlines() if line and not line.startswith("-----"))
    header = base64.b64decode(body).split(b"\n---", 1)[0].decode(errors="replace")
    return [line.split()[1] for line in header.splitlines() if line.startswith("-> ") and len(line.split()) > 1]


def check_rules(path):
    errors = []
    for rule in (yaml.safe_load(open(path)) or {}).get("creation_rules", []):
        for node in walk(rule):
            for key, value in node.items():
                if key == "age":
                    # A list under key_groups, a comma-separated string directly in a rule
                    values = [str(v).strip() for v in (value if isinstance(value, list) else str(value).split(","))]
                    errors += [f"{path}: age recipient is not post-quantum: {v[:16]}..." for v in values if not v.startswith(RECIPIENT)]
                elif key in ("pgp", "kms", "gcp_kms", "azure_keyvault", "hc_vault_transit_uri") and value:
                    errors.append(f"{path}: {key} master keys are not allowed")
    return errors


def check_file(path):
    with open(path) as handle:
        documents = [d for d in yaml.safe_load_all(handle) if isinstance(d, dict)]
    metadata = [d["sops"] for d in documents if isinstance(d.get("sops"), dict)]
    if not metadata:
        return [f"{path}: no sops metadata (not encrypted?)"]
    errors = []
    for meta in metadata:
        recipients = 0
        for node in walk(meta):
            if OTHER_KEYS & node.keys():
                errors.append(f"{path}: non-age master key ({', '.join(sorted(OTHER_KEYS & node.keys()))})")
            if "recipient" in node:
                recipients += 1
                if not str(node["recipient"]).startswith(RECIPIENT):
                    errors.append(f"{path}: age recipient is not post-quantum: {str(node['recipient'])[:16]}...")
                types = stanzas(str(node.get("enc", "")))
                if types != [STANZA]:
                    errors.append(f"{path}: age stanza {types or 'missing'}, expected [{STANZA}]")
        if not recipients:
            errors.append(f"{path}: no age recipients")
    return errors


def main(paths):
    errors = []
    for path in paths:
        name = os.path.basename(path)
        if name == ".sops.yaml":
            errors += check_rules(path)
        elif ".sops." in name and name.endswith((".yaml", ".yml", ".json")):
            errors += check_file(path)
    for error in errors:
        print(error)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
