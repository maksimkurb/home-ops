# Secrets Migration

Temporary. `cluster/secrets/migration` copies the values of deployed apps into Bitwarden with `PushSecret`s;
`cluster/secrets/migration-undeployed` lets Flux decrypt the SOPS files of apps that are not deployed into the
namespace `secrets-quarantine` and pushes those too. Names and notes are listed in [secrets.md](secrets.md).

Entries from the first attempt (`shared/`, `config/`, `unused/` and `<namespace>/<secret>/<key>`) have no notes
and are not read by anything: delete them in the Bitwarden web UI. Keep `global/`, `k8s/` and `archive/`.
