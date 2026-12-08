# Secret Rotation Plan

Every ciphertext that ever was in the public Git history must be treated as readable in the future: SOPS used an age X25519 key,
which a sufficiently large quantum computer would break. The old ciphertext can be removed from the Git history
([sops-history-scrub.md](sops-history-scrub.md)), but the copies that already exist cannot be recalled, and moving the values to
Bitwarden does not change that either. They have to be replaced.

## Rotation Classes

The class of each secret is listed in [secrets.md](secrets.md).

| Class | Meaning | How to rotate |
| --- | --- | --- |
| `external` | Issued by a third party: API tokens, webhooks, bot tokens | Issue a new one at the provider, put it in Bitwarden, revoke the old one |
| `auto` | A random value only one deployment relies on: session and signing secrets | Generate with `openssl rand -base64 48`, put it in Bitwarden; sessions are reset |
| `coord` | Both sides must agree: passwords, OIDC client secrets, API keys | Change it where it is issued and in Bitwarden in the same sitting |
| `data` | Encrypts stored data or identifies a network | Only with the application's own re-encryption or migration procedure, after a backup |
| `config` | Not a credential: domains, IPs, user names | No rotation |
| `dead` | Referenced nowhere, or the app is not deployed | Revoke at the issuer, then delete the entry |

## Order of the First Rotation

Do the waves in order; within a wave one secret at a time, checking the application after each.

| Wave | Deadline | What |
| --- | --- | --- |
| 0 | immediately | `dead` entries: revoke tokens that still work (Tailscale OAuth, Cloudflare tunnel, CurseForge, old bot tokens), then delete them |
| 1 | 1 week | Keys that open the infrastructure: Cloudflare tokens, GitHub tokens and webhook secret, `frappe-ghcr`, MinIO root, SMTP password, `global/CROWDSEC_BOUNCER_API_KEY`, Authelia signing keys and `HMAC_SECRET`, headplane and glauth |
| 2 | 1 month | Everything reachable from the internet: OIDC client secrets, Vaultwarden `ADMIN_TOKEN`, bot and webhook tokens, TURN secret, application admin passwords |
| 3 | 3 months | Internal service passwords: MQTT, cameras, router backup, `global/*_API_KEY`, remaining `auto` secrets |
| 4 | planned, with a backup | `data` class. Kopia repository password, Authelia storage key, n8n, Frappe, Firefly III, Homarr, MCPHub and Easyplane encryption keys, Zigbee network key |

Database passwords belong to the Postgres operator. To rotate one, delete the operator's Secret for the role (or enable the operator's password
rotation); the operator issues a new password and applications pick it up through External Secrets.

## Recurring Schedule

| What | How often |
| --- | --- |
| Bitwarden machine account token used by External Secrets | yearly: issue a new token, replace `external-secrets/bitwarden-access-token`, revoke the old one |
| `external` and `coord` secrets of internet-facing services | yearly |
| Internal `coord` and `auto` secrets | every two years, and after any suspected leak |
| Review of this catalog: unused entries, access of machine accounts | yearly |

## How a Change Reaches an Application

External Secrets refreshes within `refreshInterval` (6h; 1h for `cluster-vars` and Traefik). To apply at once:

```sh
kubectl -n <namespace> annotate externalsecret <name> force-sync="$(date +%s)" --overwrite
```

Pods with the Reloader annotation restart by themselves; others need `kubectl rollout restart`.
OIDC client secrets shared with an application are `global/` entries that Authelia reads too, so one change covers both.

## Safety Net

- Before wave 1, export the Secrets Manager project (Settings → Export) and keep the file encrypted, offline. Repeat after each wave.
- Keep the age key until the export is stored: it can still decrypt the old values from Git history.
- The machine account used by External Secrets must have **Can read** only. Grant write for a migration, then take it back.
