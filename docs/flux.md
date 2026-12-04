# Flux

Flux is installed from this repository, not with `flux bootstrap github`.

The bootstrap path is intentionally split in two:

1. `cluster/bootstrap/` installs the Flux controllers and CRDs once.
2. `cluster/flux/flux-system/` creates the Git source for this repo and points Flux at `cluster/flux/`.

After that, Flux reconciles the rest of `cluster/` from Git.

## Prerequisites

Install the Flux CLI and make sure `kubectl` already points at the target cluster:

```sh
flux check --pre
kubectl get nodes
```

The install task also requires:

- The local SOPS Age key.

```sh
test -f ~/.config/sops/age/keys.txt
```

## Install From This Repo

Use the task wrapper:

```sh
task cluster:install
```

That task expands to:

```sh
kubectl apply --kustomize ./cluster/bootstrap/

cat ~/.config/sops/age/keys.txt \
  | kubectl -n flux-system create secret generic sops-age \
      --from-file=age.agekey=/dev/stdin \
      --save-config \
      --dry-run=client \
      -o yaml \
  | kubectl apply -f -

kubectl apply --kustomize ./cluster/flux/flux-system/

flux reconcile -n flux-system source git flux-cluster
flux reconcile -n flux-system kustomization flux-cluster
```

## What Gets Installed

`cluster/bootstrap/kustomization.yaml` installs the controllers, CRDs and NetworkPolicies from `cluster/base/flux-system/gotk-components.yaml`.

`cluster/flux/flux-system/flux-cluster.yaml` creates:

- `GitRepository/flux-cluster`, pointing at the public `https://github.com/maksimkurb/home-ops` repo, branch `main`.
- `Kustomization/flux-cluster`, pointing at `./cluster/flux`.

`cluster/flux/flux-system/flux-installation.yaml` creates `Kustomization/flux-installation`, which applies `cluster/base/flux-system`,
so Flux manages its own controllers. It has `prune: false`: remove obsolete Flux objects from the cluster by hand.

## Upgrade Flux

Merging a new `cluster/base/flux-system/gotk-components.yaml` upgrades the running controllers.

Before merging a new minor version:

1. Read the release notes of every minor version being crossed, including the controller changelogs.
2. Run `flux migrate`. It writes to the cluster: `--dry-run` only applies together with `--path`.
3. Check that the sources are reachable: restarted controllers fetch the repository and charts again.

After merging, run `flux check`.

If the controllers cannot reconcile themselves, revert the commit in Git and apply the working manifests by hand:

```sh
kubectl apply --server-side --force-conflicts -k cluster/base/flux-system
```

## GitHub Tokens

There are two GitHub-related credentials, and they are used for notifications/webhooks, not for cloning this public repo.

`GitRepository/flux-cluster` has no `secretRef` because the IaC repository is public. Add a repository fetch Secret only if the repo becomes private.

### GitHub Notification Token

`cluster/apps/flux-system/notifications/github/secret.sops.yaml` creates `Secret/github-token` in `flux-system`.

`cluster/apps/flux-system/notifications/github/notification.yaml` uses it for the Flux GitHub notification provider. This is for reporting events/statuses to GitHub, not for cloning the repo.

### GitHub Webhook Token

`cluster/apps/flux-system/webhook/github/secret.sops.yaml` creates `Secret/github-webhook-token` in `flux-system`.

`cluster/apps/flux-system/webhook/github/receiver.yaml` uses it to validate GitHub webhook events for `GitRepository/flux-cluster` and the top-level Kustomizations.

The webhook ingress is `flux-webhook.${SECRET_PUBLIC_DOMAIN}/hook/`, defined in `cluster/apps/flux-system/webhook/github/ingress.yaml`.

## Reconcile Order

The top-level Flux Kustomizations under `cluster/flux/` apply the cluster in this order:

```text
charts -> config -> crds -> core -> apps
charts -> crds -> secrets-cert-manager -> external-secrets -> bitwarden-store
```

- `charts` applies HelmRepository resources from `cluster/charts`.
- `config` applies `cluster/config` and decrypts SOPS data with `sops-age`.
- `crds` applies CRDs from `cluster/crds`.
- `core` waits for `charts`, `config`, and `crds`, then applies `cluster/core`.
- `apps` waits for `core`, then applies `cluster/apps`.
- `secrets-cert-manager` waits for `charts`, `crds`, and `crds-kube-prometheus-stack`, then installs cert-manager from `cluster/secrets/cert-manager`.
- `external-secrets` waits for `charts` and `secrets-cert-manager`, then installs External Secrets Operator and the Bitwarden bridge from `cluster/secrets/external-secrets`.
- `bitwarden-store` waits for `external-secrets`, then applies the `ClusterSecretStore/bitwarden` from `cluster/secrets/bitwarden-store`. It is not ready until the access token exists.

`core` and `apps` both use `postBuild.substituteFrom` with:

- `ConfigMap/cluster-settings`
- `Secret/cluster-secrets`

## Secrets Bootstrap

External Secrets Operator has to come up on a cluster that has no secrets yet. Keep everything under `cluster/secrets/` free of:

- SOPS files and `decryption`;
- `postBuild` substitution from `cluster-settings` or `cluster-secrets`;
- dependencies on `config`, `core`, or `apps`;
- resources that need more than the CRDs from `crds` and what these two layers install. Network policies for `external-secrets` live in `cluster/apps/security/network-policies/`.

The only secret created by hand is the Bitwarden Secrets Manager access token, once the `external-secrets` namespace exists:

```sh
bash -c 'read -rsp "Token: " T && printf %s "$T" | kubectl -n external-secrets create secret generic bitwarden-access-token --from-file=token=/dev/stdin'
```

A CNI is still a prerequisite: Flux pods cannot start without one, and Cilium is currently managed by `core`, which needs `cluster-secrets`.

## Bitwarden Secret Names

External Secrets Operator imposes no naming scheme: `remoteRef.key` is the secret name in the Bitwarden project. This repository uses:

- `<namespace>/<app>/<name>` for a secret of one app, for example `default/snapotter/cookie-secret`;
- `shared/<name>` for a credential used by several apps, for example `shared/smtp-password`.

Names are lowercase with `-` between words, and must be unique within the project.

## Verify

Check Flux controllers:

```sh
kubectl -n flux-system get pods
```

Check sources and top-level reconciliations:

```sh
flux get sources git -A
flux get kustomizations -A
```

Force Flux to pull and apply the current Git state:

```sh
task cluster:reconcile
```

## Useful Commands

Reconcile one top-level Kustomization:

```sh
flux reconcile -n flux-system kustomization apps
```

Reconcile one HelmRelease:

```sh
flux reconcile helmrelease <name> -n <namespace>
```

Reconcile one HelmRepository:

```sh
flux reconcile source helm ingress-nginx-charts -n flux-system
```

Show failed HelmReleases:

```sh
kubectl get hr --all-namespaces | grep False
```

Restart failed HelmReleases with the existing task:

```sh
task cluster:hr-restart
```

## Notes

Do not replace this flow with `flux bootstrap github`; this repo already stores the Flux install and Git source manifests.

Do not decrypt or edit SOPS files while debugging Flux. If `sops-age` is missing, recreate it from `~/.config/sops/age/keys.txt` with the command above.
