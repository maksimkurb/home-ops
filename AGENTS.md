# AGENTS.md

## Project Shape

This repository is the source of truth for a home infrastructure GitOps setup.

- `cluster/` is the Flux-managed Kubernetes source of truth.
- Flux load order is `cluster/charts`, `cluster/config`, `cluster/crds`, `cluster/core`, then `cluster/apps`.
- `provision/ansible/` is host provisioning. Do not touch it for ordinary Kubernetes app or service changes.
- `Taskfile.yml` and `.taskfiles/` hold common commands.

## Kubernetes Apps

- Services live under `cluster/apps/<namespace>/<app>/`.
- Namespace parent files, for example `cluster/apps/default/kustomization.yaml`, include each app `ks.yaml`.
- Each `ks.yaml` is a Flux `Kustomization` that points at the app folder, usually `./cluster/apps/<namespace>/<app>/app`.
- `ks.yaml` normally enables SOPS decryption and injects `cluster-settings` plus `cluster-secrets` with `postBuild.substituteFrom`.
- App folders usually contain `app/kustomization.yaml`, `app/helm-release.yaml`, and optional PVC, ConfigMap, certificate, dashboard, or non-secret config files.
- Prefer the existing bjw-s `app-template` HelmRelease pattern before adding new chart structure.
- When a namespace uses an `oidc-*` Traefik middleware, add `<namespace>/oidc.yaml` containing its `authelia-chain-<namespace>` Flux Kustomization,
  include it from that namespace's `kustomization.yaml`, and register every protected domain's `https://<domain>/_gateway-oidc/callback` URI in Authelia's `traefik` client.

## Service Configuration

- Non-secret shared values live in `cluster/config/cluster-settings.yaml`.
- Static LoadBalancer IPs come from `SVC_*_ADDR` keys in `cluster/config/cluster-settings.yaml`.
- MetalLB pools live in `cluster/apps/networking/metallb/pools/pools.yaml`.
- Public HTTP ingress uses `className: nginx`; private HTTP ingress uses `className: nginx-intra`.
- Always put public and private HTTP ingress on separate `HTTPRoute` resources, each with its own parent and domain.
- Use `${SECRET_PUBLIC_DOMAIN}` and `${SECRET_PRIVATE_DOMAIN}` for service domains.
- Every public service must use these external-dns annotations:

  ```yaml
  external-dns.kubernetes.io/enabled: 'true'
  external-dns.kubernetes.io/target: ${INGRESS_DEFAULT}
  external-dns.kubernetes.io/cloudflare-proxied: ${quote}${INGRESS_DEFAULT_CF_PROXY}${quote}
  ```

## Storage

- Default app config PVCs usually use `storageClassName: local-path`.
- `local-path` maps to `/tank/pod-data/` via `cluster/core/local-path-provisioner/helm-release.yaml`.
- Shared NFS roots are defined in `cluster/config/cluster-settings.yaml`: `NFS_PROXMOX_POD_DATA`, `NFS_PROXMOX_MEDIA`, `NFS_PROXMOX_MINIO_DATA`, `NFS_PROXMOX_CCTV`, `NFS_PROXMOX_POSTGRES`, and backup paths.
- For NFS-backed data, copy the closest existing PV/PVC pattern.

## Database

- PostgreSQL is managed by Zalando operator under `cluster/apps/database/zalando/`.
- The main cluster is `homelab-pgsql` in namespace `database`.
- In-cluster host is `homelab-pgsql.database.svc.cluster.local` or `homelab-pgsql.database`.
- Add new database users and databases in `cluster/apps/database/zalando/postgres-cluster.yaml`.
- Cross-namespace credential secrets follow `{username}.homelab-pgsql.credentials.postgresql.acid.zalan.do`.

## Credentials From cluster-secrets

Flux substitution pastes `${SECRET_*}` values into the resource that references them, so a credential inlined into a HelmRelease, ConfigMap or Middleware is readable by anyone who can read that object.

- Only non-credential values (domains, public IPs, e-mails; see `ALLOWED` in `scripts/check-secret-substitution.py`) may be substituted directly.
- Render credentials into a plain `kind: Secret` in the app directory whose `stringData` values are only `${SECRET_*}` placeholders, listed in the app
  `kustomization.yaml`. Any file name works; `cluster-secrets.yaml` / `<app>-cluster-secrets` is the usual convention.
- Reference it with `secretKeyRef`/`envFrom`, or with the app's own env expansion (Authelia `{{ env "..." }}`, CrowdSec `$${VAR}`, Homepage `{{HOMEPAGE_VAR_*}}`, sftpgo `SFTPGO_*` overrides, ESS `configSecret`).
- The `check-secret-substitution` pre-commit hook enforces this.

### Authelia OIDC client secrets

- The client app owns its secret: it lives in the app's own SOPS Secret under `SECRET_<APP>_OAUTH_CLIENT_SECRET`,
  and the app maps it onto whatever env var it reads with `secretKeyRef` (or kubelet `$(VAR)` expansion inside a larger value, with `dependsOn`).
- Clients with no consumer in this repo (configured in the app's UI or running elsewhere) keep the key in `cluster-secrets`.
- Authelia reads client secrets from files: `client_secret: '{{ secret "/secrets/oidc/<KEY>" }}'`, where `<KEY>` is the full key name.
- `/secrets/oidc` is the `authelia-oidc-clients` Secret (`cluster/apps/security/authelia/oidc-clients.sops.yaml`), a generated mirror.
  `scripts/sync-authelia-oidc-secrets.py` collects every `SECRET_*_OAUTH_CLIENT_SECRET` key from `cluster/**/*.sops.yaml` and fails on conflicting values.
- To add or rotate a client: change the key in the app's SOPS Secret, reference `/secrets/oidc/<KEY>` in `configuration.yml`,
  and ask the user to run the script (it decrypts SOPS, so agents must not run it).

### Credentials shared between apps

- When two apps share a credential (an API token between a service in `default` and one in `ml`), keep a copy in each app's own SOPS Secret.
- Add a comment next to each copy naming the other file, so a rotation updates both.

## SOPS Rules

AI agents may create a new plaintext `*.sops.*` file when the path does not exist, so the user can encrypt it. Existing encrypted SOPS files are off limits.

- Never run `sops -d`, `sops edit`, or equivalent decrypt/edit commands.
- Do not read secret values from anywhere else either: `.decrypted~*` files, `kubectl get secret -o yaml|json`, or recursive searches that reach them (use `git grep`).
- The one exception: when the user explicitly allows it for the task, use `scripts/secret-env` so a command gets the values in its environment and they are never printed.
  `--keys` lists key names without decrypting. Do not echo, transform or write the values anywhere.
- Never read or modify an existing encrypted file matching `*.sops.yaml`, `*.sops.yml`, `*.sops.json`, `*.sops.toml`, or `*.sops.conf`.
- Before creating a plaintext SOPS-named file, confirm the path does not exist. Write it only once; leave encryption to the user.
- If a change to an existing encrypted secret is needed, leave it untouched and print the exact cleartext YAML, TOML, JSON, or key-value snippet for the user to apply manually.
- Never commit decrypted temporary files such as `.decrypted~*` or `*.sops.tmp.*`
- While such a file exists, Claude Code (`.claude/settings.json`) and OpenCode (`.opencode/plugins/`) refuse prompts and tool calls in this repo.
  Ask the user to delete it; do not delete it or work around the block yourself.

## Validation

- Run `task cluster:reconcile` only when intentionally applying changes.
- Run `task precommit:run` before handing off broader YAML changes.
- Use `kubectl kustomize cluster/apps/<namespace>` for focused render checks.
