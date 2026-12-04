#!/usr/bin/env python3
"""Keep credentials out of the repository and out of non-Secret Kubernetes objects.

Rules:
  1. Flux postBuild substitution pastes values into whatever references them, so
     `${SECRET_*}` is limited to the non-credential values in ALLOWED (domains,
     public IPs, e-mails), which `Secret/cluster-vars` reads from Bitwarden.
  2. A `kind: Secret` document may contain only `${...}` placeholders as values,
     never literal secrets: credentials come from ExternalSecrets.
  3. No SOPS files under cluster/; SOPS is for Ansible only.
"""
import os
import re
import sys

import yaml

ALLOWED = {
    "SECRET_DOMAIN",
    "SECRET_PUBLIC_DOMAIN",
    "SECRET_PRIVATE_DOMAIN",
    "SECRET_PARENTS_DOMAIN",
    "SECRET_UNIBOT_DOMAIN",
    "SECRET_PG_DOMAIN",
    "SECRET_EMAIL",
    "SECRET_CLOUDFLARE_EMAIL",
    "SECRET_VPS_IPS",
    "SECRET_ROUTER_OUTBOUND_IP",
    "SECRET_ROUTER_OUTBOUND_HOST",
    "SECRET_ROUTER_CLOUDFLARE_HOST",
    "SECRET_COTURN_PUBLIC_IP",
    "SECRET_CROWDSEC_WHITELISTED_IPS",
}

# Known leftovers, tracked for a follow-up. Do not add new entries casually.
BASELINE = {
    # Not deployed (not referenced from cluster/apps/networking/kustomization.yaml).
    "cluster/apps/networking/ingress-nginx/app/helm-release.yaml": {
        "SECRET_CROWDSEC_NGINX_BOUNCER_API_KEY",
        "SECRET_HCAPTCHA_SECRET",
    },
}

VAR_RE = re.compile(r"\$\{(SECRET_[A-Z0-9_]+)\}")
SOPS_RE = re.compile(r"\.sops\.[a-z]+$")
CHECKED_EXT = (".yaml", ".yml", ".json", ".toml", ".conf", ".config")


def secret_docs(path, text):
    """Lines of `kind: Secret` documents, and errors for literal values in them."""
    lines, errors = set(), []
    try:
        docs = list(yaml.compose_all(text, Loader=yaml.SafeLoader))
    except yaml.YAMLError:
        return lines, errors  # not plain YAML (templates, other formats): treat as non-Secret
    for doc in docs:
        if not isinstance(doc, yaml.MappingNode):
            continue
        fields = {k.value: v for k, v in doc.value if isinstance(k, yaml.ScalarNode)}
        kind = fields.get("kind")
        if not (isinstance(kind, yaml.ScalarNode) and kind.value == "Secret"):
            continue
        lines.update(range(doc.start_mark.line + 1, doc.end_mark.line + 2))
        for section in ("data", "stringData"):
            node = fields.get(section)
            if not isinstance(node, yaml.MappingNode):
                continue
            for _, value in node.value:
                if not (isinstance(value, yaml.ScalarNode) and "${" in value.value):
                    errors.append(
                        f"{path}:{value.start_mark.line + 1}: literal value in a Secret; "
                        "use an ExternalSecret"
                    )
    return lines, errors


def main(paths):
    errors = []
    for path in paths:
        norm = os.path.normpath(path)
        if SOPS_RE.search(norm):
            if norm.startswith("cluster/"):
                errors.append(f"{norm}: SOPS file under cluster/; use an ExternalSecret")
            continue
        if not norm.endswith(CHECKED_EXT):
            continue
        try:
            text = open(norm, encoding="utf-8").read()
        except (OSError, UnicodeDecodeError):
            continue
        allowed_here = ALLOWED | BASELINE.get(norm, set())
        in_secret, secret_errors = secret_docs(norm, text)
        errors += secret_errors
        for no, line in enumerate(text.splitlines(), 1):
            if no in in_secret or line.lstrip().startswith("#"):
                continue
            for var in VAR_RE.findall(line):
                if var not in allowed_here:
                    errors.append(
                        f"{norm}:{no}: ${{{var}}} is not a substitutable value; read the "
                        "credential with an ExternalSecret"
                    )
    for e in errors:
        print(e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
