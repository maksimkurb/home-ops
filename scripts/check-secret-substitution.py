#!/usr/bin/env python3
"""Keep credentials out of non-Secret Kubernetes objects.

Flux postBuild substitution pastes `${SECRET_*}` values from cluster-secrets
into whatever resource references them. When that resource is a HelmRelease,
ConfigMap or Middleware, anyone who can read it sees the credential.

Rules:
  1. A credential `${SECRET_*}` may only appear inside a `kind: Secret`
     document (rendered by Flux; readable only with Secret RBAC). Apps then
     read it via secretKeyRef/envFrom/configSecret.
  2. A Secret in a non-SOPS file may contain only `${...}` placeholders as
     values, never literal secrets (this replaces sops-pre-commit's
     forbid-secrets, which cannot tell placeholders from credentials).
  3. Non-credential values (domains, public IPs, e-mails) in ALLOWED may still
     be substituted anywhere.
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
    # Traefik v3.7 cannot resolve urn:k8s:secret in plugin config (v3.8+);
    # Gatus bypass tokens are embedded inside rule strings.
    "cluster/apps/networking/traefik/config/middlewares.yaml": {
        "SECRET_CROWDSEC_NGINX_BOUNCER_API_KEY",
        "SECRET_TURNSTILE_SECRET",
        "SECRET_TRAEFIK_OIDC_ENCRYPTION_SECRET",
        "SECRET_GATUS_OIDC_AUTHENTICATED_BEARER_TOKEN",
        "SECRET_GATUS_OIDC_ADMINS_BEARER_TOKEN",
        "SECRET_GATUS_OIDC_PEOPLE_BEARER_TOKEN",
        "SECRET_GATUS_OIDC_DOCUMENTS_BEARER_TOKEN",
        "SECRET_GATUS_OIDC_HOME_BEARER_TOKEN",
        "SECRET_GATUS_OIDC_MEDIA_BEARER_TOKEN",
        "SECRET_GATUS_OIDC_FRIGATE_BEARER_TOKEN",
    },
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
                        f"{path}:{value.start_mark.line + 1}: literal value in rendered Secret; "
                        "use a ${...} placeholder"
                    )
    return lines, errors


def main(paths):
    errors = []
    for path in paths:
        norm = os.path.normpath(path)
        if SOPS_RE.search(norm) or not norm.endswith(CHECKED_EXT):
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
                        f"{norm}:{no}: ${{{var}}} inlines a credential; move it to a "
                        "Secret and reference it (secretKeyRef/envFrom)"
                    )
    for e in errors:
        print(e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
