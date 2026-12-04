# Flux

Flux is installed from this repository, not with `flux bootstrap github`.

The bootstrap path is intentionally split in two:

1. `cluster/bootstrap/` installs the Flux controllers and CRDs once.
2. `cluster/flux/flux-system/` creates the Git source for this repo and points Flux at `cluster/flux/`.

After that, Flux reconciles the rest of `cluster/` from Git.

## Prerequisites

Install the Flux CLI and make sure `kubectl` already points at the target cluster, which needs a working CNI:

```sh
flux check --pre
kubectl get nodes
```

You also need the access token of a Bitwarden Secrets Manager machine account with read access to the project
(see [Secrets Bootstrap](#secrets-bootstrap)).

## Install From This Repo

Use the task wrapper:

```sh
task cluster:install
```

That task expands to:

```sh
kubectl apply --kustomize ./cluster/bootstrap/

kubectl create namespace external-secrets --dry-run=client -o yaml | kubectl apply -f -
task cluster:bitwarden-token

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

`cluster/apps/flux-system/notifications/github/external-secret.yaml` creates `Secret/github-token` in `flux-system`.

`cluster/apps/flux-system/notifications/github/notification.yaml` uses it for the Flux GitHub notification provider. This is for reporting events/statuses to GitHub, not for cloning the repo.

### GitHub Webhook Token

`cluster/apps/flux-system/webhook/github/external-secret.yaml` creates `Secret/github-webhook-token` in `flux-system`.

`cluster/apps/flux-system/webhook/github/receiver.yaml` uses it to validate GitHub webhook events for `GitRepository/flux-cluster` and the top-level Kustomizations.

The webhook ingress is `flux-webhook.${SECRET_PUBLIC_DOMAIN}/hook/`, defined in `cluster/apps/flux-system/webhook/github/ingress.yaml`.

## Reconcile Order

The top-level Flux Kustomizations under `cluster/flux/` apply the cluster in this order:

```text
charts -> crds -> secrets-cert-manager -> external-secrets -> config -> core -> apps
                                          external-secrets -> bitwarden-store
```

- `charts` applies HelmRepository resources from `cluster/charts`.
- `crds` applies CRDs from `cluster/crds`.
- `secrets-cert-manager` waits for `charts`, `crds`, and `crds-kube-prometheus-stack`, then installs cert-manager from `cluster/secrets/cert-manager`.
- `external-secrets` waits for `charts` and `secrets-cert-manager`, then installs External Secrets Operator and the Bitwarden bridge from `cluster/secrets/external-secrets`.
- `bitwarden-store` waits for `external-secrets`, then applies the `ClusterSecretStore/bitwarden` from `cluster/secrets/bitwarden-store`. It is not ready until the access token exists.
- `config` waits for `external-secrets`, then applies `cluster/config`: `cluster-settings` and the `ExternalSecret/cluster-vars`.
- `core` waits for `charts`, `config`, and `crds`, then applies `cluster/core`.
- `apps` waits for `core`, then applies `cluster/apps`.

`core` and `apps` both use `postBuild.substituteFrom` with:

- `ConfigMap/cluster-settings`
- `Secret/cluster-vars`

## Secrets Bootstrap

Secrets live in Bitwarden Secrets Manager (see [secrets.md](secrets.md)). External Secrets Operator has to come up on a cluster
that has no secrets yet. Keep everything under `cluster/secrets/` free of:

- `postBuild` substitution from `cluster-settings` or `cluster-vars`;
- dependencies on `config`, `core`, or `apps`;
- resources that need more than the CRDs from `crds` and what these two layers install. Network policies for `external-secrets` live in `cluster/apps/security/network-policies/`.

The only secret created by hand is the machine account access token:

```sh
task cluster:bitwarden-token
```

The CNI is a prerequisite: Flux pods cannot start without one. Cilium is later adopted by `core`.

If Bitwarden is unreachable, the Kubernetes Secrets already in the cluster stay as they are and applications keep running;
only changes and a new cluster need the service.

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

When a Secret is missing or stale, look at its `ExternalSecret`:

```sh
kubectl get externalsecrets -A
kubectl -n <namespace> describe externalsecret <name>
```
