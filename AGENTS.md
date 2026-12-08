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
- `ks.yaml` normally injects `cluster-settings` plus `cluster-vars` with `postBuild.substituteFrom`.
- App folders usually contain `app/kustomization.yaml`, `app/helm-release.yaml`, and optional PVC, ConfigMap, certificate, dashboard, `ExternalSecret`, or non-secret config files.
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

## Secrets

Kubernetes secrets live in Bitwarden Secrets Manager and reach the cluster through External Secrets Operator (`cluster/secrets/`).
There are no SOPS files under `cluster/`, and secret values never go into this repository.

- Entry names: `global/<NAME>` for a value used in more than one place, `k8s/<namespace>/<app>/<key>` for a value of one app,
  `archive/<key>` for a value nothing references. Names are unique within the project.
- An app declares an `ExternalSecret` in its directory (`external-secret.yaml` or `<name>.external-secret.yaml`) that lists each key
  and reads it from the `ClusterSecretStore/bitwarden`. Never pull a whole group.
- Ask the user to create new entries in Bitwarden: give the exact name, a description for the note, and how to generate the value.
  Add the entry to `docs/secrets.md` with its rotation class (`docs/secrets-rotation.md`).
- A value shared between apps is one `global/` entry referenced by each app's `ExternalSecret`, never a copy.

### Credentials stay out of non-Secret objects

- `postBuild` substitution is for non-credential values only. `ConfigMap/cluster-settings` is in this repository;
  `Secret/cluster-vars` (`cluster/config/cluster-vars.yaml`) holds domains, public IPs and e-mails from Bitwarden. Never add a credential to it.
- Pass credentials with `secretKeyRef`/`envFrom`, or through the app's own env expansion (Authelia `{{ env "..." }}`, CrowdSec `$${VAR}`,
  Homepage `{{HOMEPAGE_VAR_*}}`, sftpgo `SFTPGO_*` overrides, ESS `configSecret`). Not as command line arguments, not inside ConfigMaps.
- Prefer environment variables to files with embedded secrets. Where only a file works, keep the whole file in a Secret.
- Traefik middlewares reference `urn:k8s:secret:<secret>:<key>` of a Secret in the middleware's namespace.
- The `check-secret-substitution` pre-commit hook enforces the substitution rules.

### Database passwords

- The Postgres operator generates them; they are not copied to Bitwarden.
- An app outside namespace `database` reads them with an `ExternalSecret` item that uses `sourceRef.storeRef` of the namespace's `SecretStore/postgres`.
  `cluster/apps/<namespace>/postgres-reader.yaml` grants `get` on the named operator Secrets only: add the new role to `resourceNames` there.

### Authelia OIDC client secrets

- A client secret read by an app here and by Authelia is `global/<APP>_OAUTH_CLIENT_SECRET`; for a client with no consumer in this repository
  (configured in the app's UI or running elsewhere) it stays `k8s/<namespace>/<app>/<key>`.
- Authelia reads client secrets from files: `client_secret: '{{ secret "/secrets/oidc/<KEY>" }}'`.
- `/secrets/oidc` is the `authelia-oidc-clients` Secret. To add a client, add an item to `cluster/apps/security/authelia/oidc-clients.external-secret.yaml`
  that points at the same Bitwarden entry as the app, and reference the key in `configuration.yml`.

## Secret Access Rules

- Do not read secret values: no `kubectl get secret -o yaml|json`, no reading them through the External Secrets bridge or the Bitwarden CLI,
  no `.decrypted~*` files, no recursive searches that reach them (use `git grep`).
- The one exception: when the user explicitly allows it for the task, use `scripts/secret-env` so a command gets the values in its environment and they are never printed.
  `--keys` lists key names without values. Do not echo, transform or write the values anywhere.
- SOPS remains only for Ansible (`provision/`). Never run `sops -d`, `sops edit`, or equivalent, and never read or modify an existing encrypted `*.sops.*` file.
  A new plaintext `*.sops.*` file may be created when the path does not exist, written once, for the user to encrypt;
  for changes to existing ones print the exact snippet for the user to apply.
- Never commit decrypted temporary files such as `.decrypted~*` or `*.sops.tmp.*`
- While such a file exists, Claude Code (`.claude/settings.json`) and OpenCode (`.opencode/plugins/`) refuse prompts and tool calls in this repo.
  Ask the user to delete it; do not delete it or work around the block yourself.

## Validation

- Run `task cluster:reconcile` only when intentionally applying changes.
- Run `task precommit:run` before handing off broader YAML changes.
- The pre-commit hook (`task precommit:init` installs it) runs the same linters as the MegaLinter CI job: yamllint, prettier, markdownlint, actionlint and ansible-lint.
  Never skip it (`--no-verify`, `SKIP=`, another `core.hooksPath`); fix what it reports. Claude Code blocks such commits with `scripts/check-git-commit-hook`.
- Use `kubectl kustomize cluster/apps/<namespace>` for focused render checks.
