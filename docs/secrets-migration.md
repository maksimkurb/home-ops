# Secrets Migration

Temporary: copies the current values into Bitwarden Secrets Manager with `PushSecret`. Delete this file with `cluster/secrets/migration/` once applications read from Bitwarden.

## Names

- `<namespace>/<secret>/<key>`: a key of an app's own Secret;
- `<namespace>/<app>/<key>`: a `cluster-secrets` key used by one app;
- `shared/<key>`: used by several apps;
- `config/<key>`: not a credential (domains, public IPs, e-mails);
- `unused/<key>`: referenced nowhere in `cluster/`, kept until reviewed.

## Database Passwords

The Postgres operator generates them, so they do not go to Bitwarden. When applications are switched over, they read the operator's Secret:
directly for namespaced users, and through an `ExternalSecret` with the Kubernetes provider for users whose Secret lives in `database`.
The copies listed under "Not pushed" must be checked against the operator's Secret before the SOPS originals are removed.

## Pushed

| Source Secret | Key | Bitwarden name |
|---|---|---|
| `backups/keenetic-router-backup` | `routers.toml` | `backups/keenetic-router-backup/routers.toml` |
| `database/zalando-s3` | `AWS_ACCESS_KEY_ID` | `database/zalando-s3/AWS_ACCESS_KEY_ID` |
| `database/zalando-s3` | `AWS_SECRET_ACCESS_KEY` | `database/zalando-s3/AWS_SECRET_ACCESS_KEY` |
| `default/cublyverse-secret` | `SECRET_CUBLYVERSE_OAUTH_CLIENT_SECRET` | `default/cublyverse-secret/SECRET_CUBLYVERSE_OAUTH_CLIENT_SECRET` |
| `default/cublyverse-secret` | `TELEGRAM_BOT_TOKEN` | `default/cublyverse-secret/TELEGRAM_BOT_TOKEN` |
| `default/firefly-iii-cron` | `STATIC_CRON_TOKEN` | `default/firefly-iii-cron/STATIC_CRON_TOKEN` |
| `default/firefly-iii-env` | `APP_KEY` | `default/firefly-iii-env/APP_KEY` |
| `default/frappe` | `admin-password` | `default/frappe/admin-password` |
| `default/frappe` | `encryption-key` | `default/frappe/encryption-key` |
| `default/frappe-backup` | `access-key` | `default/frappe-backup/access-key` |
| `default/frappe-backup` | `secret-key` | `default/frappe-backup/secret-key` |
| `default/frappe-ghcr` | `.dockerconfigjson` | `default/frappe-ghcr/.dockerconfigjson` |
| `default/grist-env` | `GRIST_DEFAULT_EMAIL` | `default/grist-env/GRIST_DEFAULT_EMAIL` |
| `default/grist-env` | `GRIST_DOCS_MINIO_ACCESS_KEY` | `default/grist-env/GRIST_DOCS_MINIO_ACCESS_KEY` |
| `default/grist-env` | `GRIST_DOCS_MINIO_SECRET_KEY` | `default/grist-env/GRIST_DOCS_MINIO_SECRET_KEY` |
| `default/grist-env` | `GRIST_SESSION_SECRET` | `default/grist-env/GRIST_SESSION_SECRET` |
| `default/grist-env` | `SECRET_GRIST_OAUTH_CLIENT_SECRET` | `default/grist-env/SECRET_GRIST_OAUTH_CLIENT_SECRET` |
| `default/kopia-repository` | `repository.config` | `default/kopia-repository/repository.config` |
| `default/orthanc-env` | `ORTHANC__REGISTERED_USERS__admin` | `default/orthanc-env/ORTHANC__REGISTERED_USERS__admin` |
| `default/paperless` | `PAPERLESS_ADMIN_PASSWORD` | `default/paperless/PAPERLESS_ADMIN_PASSWORD` |
| `default/paperless` | `PAPERLESS_ADMIN_USER` | `default/paperless/PAPERLESS_ADMIN_USER` |
| `default/paperless` | `PAPERLESS_SECRET_KEY` | `default/paperless/PAPERLESS_SECRET_KEY` |
| `default/paperless` | `SECRET_PAPERLESS_OAUTH_CLIENT_SECRET` | `default/paperless/SECRET_PAPERLESS_OAUTH_CLIENT_SECRET` |
| `default/plik` | `PLIKD_DATA_BACKEND_CONFIG` | `default/plik/PLIKD_DATA_BACKEND_CONFIG` |
| `default/plik` | `PLIKD_METADATA_BACKEND_CONFIG` | `default/plik/PLIKD_METADATA_BACKEND_CONFIG` |
| `default/plik` | `PLIK_S3_ACCESS_KEY_ID` | `default/plik/PLIK_S3_ACCESS_KEY_ID` |
| `default/plik` | `PLIK_S3_SECRET_ACCESS_KEY` | `default/plik/PLIK_S3_SECRET_ACCESS_KEY` |
| `default/plik` | `SECRET_PLIK_OAUTH_CLIENT_SECRET` | `default/plik/SECRET_PLIK_OAUTH_CLIENT_SECRET` |
| `default/rustdesk-key` | `id_ed25519` | `default/rustdesk-key/id_ed25519` |
| `default/rustdesk-key` | `id_ed25519.pub` | `default/rustdesk-key/id_ed25519.pub` |
| `default/scanservjs-env` | `PLTOKEN` | `default/scanservjs-env/PLTOKEN` |
| `default/scanservjs-env` | `PLURL` | `default/scanservjs-env/PLURL` |
| `default/sftpgo` | `SECRET_SFTPGO_OAUTH_CLIENT_SECRET` | `default/sftpgo/SECRET_SFTPGO_OAUTH_CLIENT_SECRET` |
| `default/sftpgo` | `SFTPGO_DEFAULT_ADMIN_PASSWORD` | `default/sftpgo/SFTPGO_DEFAULT_ADMIN_PASSWORD` |
| `default/sftpgo` | `SFTPGO_DEFAULT_ADMIN_USERNAME` | `default/sftpgo/SFTPGO_DEFAULT_ADMIN_USERNAME` |
| `default/sftpgo` | `SFTPGO_HTTPD__SETUP__INSTALLATION_CODE` | `default/sftpgo/SFTPGO_HTTPD__SETUP__INSTALLATION_CODE` |
| `default/sftpgo` | `SFTPGO_HTTPD__SIGNING_PASSPHRASE` | `default/sftpgo/SFTPGO_HTTPD__SIGNING_PASSPHRASE` |
| `default/snapotter-secret` | `SECRET_SNAPOTTER_OAUTH_CLIENT_SECRET` | `default/snapotter-secret/SECRET_SNAPOTTER_OAUTH_CLIENT_SECRET` |
| `default/stirling-pdf` | `SECRET_STIRLING_PDF_ADMIN_PASSWORD` | `default/stirling-pdf/SECRET_STIRLING_PDF_ADMIN_PASSWORD` |
| `default/stirling-pdf` | `SECRET_STIRLING_PDF_OAUTH_CLIENT_SECRET` | `default/stirling-pdf/SECRET_STIRLING_PDF_OAUTH_CLIENT_SECRET` |
| `downloads/prowlarr` | `PROWLARR__AUTH__APIKEY` | `downloads/prowlarr/PROWLARR__AUTH__APIKEY` |
| `downloads/radarr` | `RADARR__AUTH__APIKEY` | `downloads/radarr/RADARR__AUTH__APIKEY` |
| `downloads/recyclarr` | `RADARR_APIKEY` | `downloads/recyclarr/RADARR_APIKEY` |
| `downloads/recyclarr` | `SONARR_APIKEY` | `downloads/recyclarr/SONARR_APIKEY` |
| `downloads/sonarr` | `SONARR__AUTH__APIKEY` | `downloads/sonarr/SONARR__AUTH__APIKEY` |
| `files/minio` | `MINIO_ROOT_PASSWORD` | `files/minio/MINIO_ROOT_PASSWORD` |
| `files/minio` | `MINIO_ROOT_USER` | `files/minio/MINIO_ROOT_USER` |
| `files/minio-prometheus` | `bucketToken` | `files/minio-prometheus/bucketToken` |
| `files/minio-prometheus` | `token` | `files/minio-prometheus/token` |
| `finances/wallos-secret` | `SECRET_WALLOS_OAUTH_CLIENT_SECRET` | `finances/wallos-secret/SECRET_WALLOS_OAUTH_CLIENT_SECRET` |
| `flux-system/cluster-secrets` | `INGRESS_DEFAULT` | `config/INGRESS_DEFAULT` |
| `flux-system/cluster-secrets` | `INGRESS_DIRECT` | `config/INGRESS_DIRECT` |
| `flux-system/cluster-secrets` | `INGRESS_TUNNEL` | `config/INGRESS_TUNNEL` |
| `flux-system/cluster-secrets` | `SECRET_BOORU_SECRET` | `unused/SECRET_BOORU_SECRET` |
| `flux-system/cluster-secrets` | `SECRET_BOTKUBE_DISCORD_BOT_ID` | `unused/SECRET_BOTKUBE_DISCORD_BOT_ID` |
| `flux-system/cluster-secrets` | `SECRET_BOTKUBE_DISCORD_CHANNEL_ID` | `unused/SECRET_BOTKUBE_DISCORD_CHANNEL_ID` |
| `flux-system/cluster-secrets` | `SECRET_BOTKUBE_DISCORD_TOKEN` | `unused/SECRET_BOTKUBE_DISCORD_TOKEN` |
| `flux-system/cluster-secrets` | `SECRET_CLOUDFLARE_EMAIL` | `config/SECRET_CLOUDFLARE_EMAIL` |
| `flux-system/cluster-secrets` | `SECRET_COTURN_KEY` | `shared/SECRET_COTURN_KEY` |
| `flux-system/cluster-secrets` | `SECRET_COTURN_PUBLIC_IP` | `config/SECRET_COTURN_PUBLIC_IP` |
| `flux-system/cluster-secrets` | `SECRET_CROWDSEC_NGINX_BOUNCER_API_KEY` | `shared/SECRET_CROWDSEC_NGINX_BOUNCER_API_KEY` |
| `flux-system/cluster-secrets` | `SECRET_CROWDSEC_WEBHOOK_URL` | `security/crowdsec/SECRET_CROWDSEC_WEBHOOK_URL` |
| `flux-system/cluster-secrets` | `SECRET_CROWDSEC_WHITELISTED_IPS` | `config/SECRET_CROWDSEC_WHITELISTED_IPS` |
| `flux-system/cluster-secrets` | `SECRET_DOMAIN` | `config/SECRET_DOMAIN` |
| `flux-system/cluster-secrets` | `SECRET_DUFS_ADMIN` | `unused/SECRET_DUFS_ADMIN` |
| `flux-system/cluster-secrets` | `SECRET_DUFS_MEDIA` | `unused/SECRET_DUFS_MEDIA` |
| `flux-system/cluster-secrets` | `SECRET_DUFS_SHARE` | `unused/SECRET_DUFS_SHARE` |
| `flux-system/cluster-secrets` | `SECRET_EMAIL` | `config/SECRET_EMAIL` |
| `flux-system/cluster-secrets` | `SECRET_EXT_GATEWAY_IP` | `unused/SECRET_EXT_GATEWAY_IP` |
| `flux-system/cluster-secrets` | `SECRET_EXT_GATEWAY_PORT` | `unused/SECRET_EXT_GATEWAY_PORT` |
| `flux-system/cluster-secrets` | `SECRET_FRAPPE_OAUTH_CLIENT_SECRET` | `security/authelia/SECRET_FRAPPE_OAUTH_CLIENT_SECRET` |
| `flux-system/cluster-secrets` | `SECRET_GRAFANA_PASSWORD` | `unused/SECRET_GRAFANA_PASSWORD` |
| `flux-system/cluster-secrets` | `SECRET_HASS_OAUTH_CLIENT_SECRET` | `security/authelia/SECRET_HASS_OAUTH_CLIENT_SECRET` |
| `flux-system/cluster-secrets` | `SECRET_HCAPTCHA_SECRET` | `networking/ingress-nginx/SECRET_HCAPTCHA_SECRET` |
| `flux-system/cluster-secrets` | `SECRET_HOMEPAGE_JELLYFIN_API_KEY` | `shared/SECRET_HOMEPAGE_JELLYFIN_API_KEY` |
| `flux-system/cluster-secrets` | `SECRET_HOMEPAGE_JELLYSEERR_API_KEY` | `shared/SECRET_HOMEPAGE_JELLYSEERR_API_KEY` |
| `flux-system/cluster-secrets` | `SECRET_HOMEPAGE_OPENWEATHERMAP_API_KEY` | `default/homepage/SECRET_HOMEPAGE_OPENWEATHERMAP_API_KEY` |
| `flux-system/cluster-secrets` | `SECRET_HOMEPAGE_PAPERLESSNGX_API_KEY` | `default/homepage/SECRET_HOMEPAGE_PAPERLESSNGX_API_KEY` |
| `flux-system/cluster-secrets` | `SECRET_HOMEPAGE_PROWLARR_API_KEY` | `shared/SECRET_HOMEPAGE_PROWLARR_API_KEY` |
| `flux-system/cluster-secrets` | `SECRET_HOMEPAGE_QBITTORRENT_PASSWORD` | `shared/SECRET_HOMEPAGE_QBITTORRENT_PASSWORD` |
| `flux-system/cluster-secrets` | `SECRET_HOMEPAGE_QBITTORRENT_USERNAME` | `shared/SECRET_HOMEPAGE_QBITTORRENT_USERNAME` |
| `flux-system/cluster-secrets` | `SECRET_HOMEPAGE_RADARR_API_KEY` | `shared/SECRET_HOMEPAGE_RADARR_API_KEY` |
| `flux-system/cluster-secrets` | `SECRET_HOMEPAGE_SONARR_API_KEY` | `shared/SECRET_HOMEPAGE_SONARR_API_KEY` |
| `flux-system/cluster-secrets` | `SECRET_IMMICH_OAUTH_CLIENT_SECRET` | `media/immich/SECRET_IMMICH_OAUTH_CLIENT_SECRET` |
| `flux-system/cluster-secrets` | `SECRET_K8S_DOMAIN` | `config/SECRET_K8S_DOMAIN` |
| `flux-system/cluster-secrets` | `SECRET_KEYCLOAK_ADMIN_PASSWORD` | `unused/SECRET_KEYCLOAK_ADMIN_PASSWORD` |
| `flux-system/cluster-secrets` | `SECRET_KEYCLOAK_ADMIN_USER` | `unused/SECRET_KEYCLOAK_ADMIN_USER` |
| `flux-system/cluster-secrets` | `SECRET_KOPIA_REPO_PASSWORD` | `default/kopia/SECRET_KOPIA_REPO_PASSWORD` |
| `flux-system/cluster-secrets` | `SECRET_MAX_PC_IP` | `unused/SECRET_MAX_PC_IP` |
| `flux-system/cluster-secrets` | `SECRET_MINIO_ACCESS_KEY` | `database/zalando/SECRET_MINIO_ACCESS_KEY` |
| `flux-system/cluster-secrets` | `SECRET_MINIO_BACKUP_ENDPOINT` | `unused/SECRET_MINIO_BACKUP_ENDPOINT` |
| `flux-system/cluster-secrets` | `SECRET_MINIO_SECRET_KEY` | `database/zalando/SECRET_MINIO_SECRET_KEY` |
| `flux-system/cluster-secrets` | `SECRET_NODERED_OAUTH_CLIENT_SECRET` | `security/authelia/SECRET_NODERED_OAUTH_CLIENT_SECRET` |
| `flux-system/cluster-secrets` | `SECRET_NTFY_WEB_PUSH_PRIVATE_KEY` | `messaging/ntfy/SECRET_NTFY_WEB_PUSH_PRIVATE_KEY` |
| `flux-system/cluster-secrets` | `SECRET_PARENTS_DOMAIN` | `config/SECRET_PARENTS_DOMAIN` |
| `flux-system/cluster-secrets` | `SECRET_PG_DOMAIN` | `config/SECRET_PG_DOMAIN` |
| `flux-system/cluster-secrets` | `SECRET_PLEX_CLAIM_TOKEN` | `unused/SECRET_PLEX_CLAIM_TOKEN` |
| `flux-system/cluster-secrets` | `SECRET_PRIVATE_DOMAIN` | `config/SECRET_PRIVATE_DOMAIN` |
| `flux-system/cluster-secrets` | `SECRET_PUBLIC_DOMAIN` | `config/SECRET_PUBLIC_DOMAIN` |
| `flux-system/cluster-secrets` | `SECRET_ROUTER_CLOUDFLARE_HOST` | `config/SECRET_ROUTER_CLOUDFLARE_HOST` |
| `flux-system/cluster-secrets` | `SECRET_ROUTER_OUTBOUND_HOST` | `config/SECRET_ROUTER_OUTBOUND_HOST` |
| `flux-system/cluster-secrets` | `SECRET_ROUTER_OUTBOUND_IP` | `config/SECRET_ROUTER_OUTBOUND_IP` |
| `flux-system/cluster-secrets` | `SECRET_SILO_OAUTH_CLIENT_SECRET` | `files/minio/SECRET_SILO_OAUTH_CLIENT_SECRET` |
| `flux-system/cluster-secrets` | `SECRET_SMTP_PASSWORD` | `shared/SECRET_SMTP_PASSWORD` |
| `flux-system/cluster-secrets` | `SECRET_SNAPOTTER_COOKIE_SECRET` | `default/snapotter/SECRET_SNAPOTTER_COOKIE_SECRET` |
| `flux-system/cluster-secrets` | `SECRET_SNAPOTTER_DEFAULT_PASSWORD` | `default/snapotter/SECRET_SNAPOTTER_DEFAULT_PASSWORD` |
| `flux-system/cluster-secrets` | `SECRET_TRAEFIK_OIDC_ENCRYPTION_SECRET` | `networking/traefik/SECRET_TRAEFIK_OIDC_ENCRYPTION_SECRET` |
| `flux-system/cluster-secrets` | `SECRET_TURNSTILE_SECRET` | `networking/traefik/SECRET_TURNSTILE_SECRET` |
| `flux-system/cluster-secrets` | `SECRET_UNIBOT_DOMAIN` | `config/SECRET_UNIBOT_DOMAIN` |
| `flux-system/cluster-secrets` | `SECRET_UNIBOT_OAUTH_CLIENT_SECRET` | `security/authelia/SECRET_UNIBOT_OAUTH_CLIENT_SECRET` |
| `flux-system/cluster-secrets` | `SECRET_VPN_COUNTRY` | `unused/SECRET_VPN_COUNTRY` |
| `flux-system/cluster-secrets` | `SECRET_VPN_FORWARDED_PORT_1` | `unused/SECRET_VPN_FORWARDED_PORT_1` |
| `flux-system/cluster-secrets` | `SECRET_VPN_GATEWAY_PORT` | `unused/SECRET_VPN_GATEWAY_PORT` |
| `flux-system/cluster-secrets` | `SECRET_VPN_IP` | `unused/SECRET_VPN_IP` |
| `flux-system/cluster-secrets` | `SECRET_VPS_IPS` | `config/SECRET_VPS_IPS` |
| `flux-system/cluster-secrets` | `SECRET_VPS_IPS_ESCAPED` | `unused/SECRET_VPS_IPS_ESCAPED` |
| `flux-system/cluster-secrets` | `SMTP_EMAIL` | `config/SMTP_EMAIL` |
| `flux-system/discord-webhook-url` | `address` | `flux-system/discord-webhook-url/address` |
| `flux-system/github-token` | `token` | `flux-system/github-token/token` |
| `flux-system/github-webhook-token` | `token` | `flux-system/github-webhook-token/token` |
| `games/icarus-secret` | `SERVER_ADMIN_PASSWORD` | `games/icarus-secret/SERVER_ADMIN_PASSWORD` |
| `games/icarus-secret` | `SERVER_PASSWORD` | `games/icarus-secret/SERVER_PASSWORD` |
| `home/frigate-config` | `config_yaml` | `home/frigate-config/config_yaml` |
| `home/frigate-notifier-config` | `config_yaml` | `home/frigate-notifier-config/config_yaml` |
| `home/frigate-secret` | `FRIGATE_CAMERA_ENTRANCE_HQ_RTSP_URL` | `home/frigate-secret/FRIGATE_CAMERA_ENTRANCE_HQ_RTSP_URL` |
| `home/frigate-secret` | `FRIGATE_CAMERA_ENTRANCE_LQ_RTSP_URL` | `home/frigate-secret/FRIGATE_CAMERA_ENTRANCE_LQ_RTSP_URL` |
| `home/frigate-secret` | `FRIGATE_CAMERA_HALLWAY_HQ_RTSP_URL` | `home/frigate-secret/FRIGATE_CAMERA_HALLWAY_HQ_RTSP_URL` |
| `home/frigate-secret` | `FRIGATE_CAMERA_HALLWAY_LQ_RTSP_URL` | `home/frigate-secret/FRIGATE_CAMERA_HALLWAY_LQ_RTSP_URL` |
| `home/frigate-secret` | `FRIGATE_CAMERA_HALLWAY_ONVIF_IP` | `home/frigate-secret/FRIGATE_CAMERA_HALLWAY_ONVIF_IP` |
| `home/frigate-secret` | `FRIGATE_CAMERA_HALLWAY_ONVIF_PASSWORD` | `home/frigate-secret/FRIGATE_CAMERA_HALLWAY_ONVIF_PASSWORD` |
| `home/frigate-secret` | `FRIGATE_CAMERA_HALLWAY_ONVIF_USERNAME` | `home/frigate-secret/FRIGATE_CAMERA_HALLWAY_ONVIF_USERNAME` |
| `home/frigate-secret` | `FRIGATE_CAMERA_KHOROSHKINA_HOUSE_CCTV1_RTSP_URL` | `home/frigate-secret/FRIGATE_CAMERA_KHOROSHKINA_HOUSE_CCTV1_RTSP_URL` |
| `home/frigate-secret` | `FRIGATE_MQTT_PASSWORD` | `home/frigate-secret/FRIGATE_MQTT_PASSWORD` |
| `home/frigate-secret` | `FRIGATE_MQTT_USERNAME` | `home/frigate-secret/FRIGATE_MQTT_USERNAME` |
| `home/homarr-secret` | `SECRET_ENCRYPTION_KEY` | `home/homarr-secret/SECRET_ENCRYPTION_KEY` |
| `home/homarr-secret` | `SECRET_HOMARR_OAUTH_CLIENT_SECRET` | `home/homarr-secret/SECRET_HOMARR_OAUTH_CLIENT_SECRET` |
| `home/home-assistant` | `HASS_ELEVATION` | `home/home-assistant/HASS_ELEVATION` |
| `home/home-assistant` | `HASS_GOOGLE_CLIENT_ID` | `home/home-assistant/HASS_GOOGLE_CLIENT_ID` |
| `home/home-assistant` | `HASS_GOOGLE_CLIENT_SECRET` | `home/home-assistant/HASS_GOOGLE_CLIENT_SECRET` |
| `home/home-assistant` | `HASS_LATITUDE` | `home/home-assistant/HASS_LATITUDE` |
| `home/home-assistant` | `HASS_LONGITUDE` | `home/home-assistant/HASS_LONGITUDE` |
| `home/home-assistant` | `HASS_MQTT_PASSWORD` | `home/home-assistant/HASS_MQTT_PASSWORD` |
| `home/home-assistant` | `HASS_MQTT_USERNAME` | `home/home-assistant/HASS_MQTT_USERNAME` |
| `home/home-assistant` | `longLivingToken` | `home/home-assistant/longLivingToken` |
| `home/home-assistant-secrets-yaml` | `auth_oicd_ini` | `home/home-assistant-secrets-yaml/auth_oicd_ini` |
| `home/home-assistant-secrets-yaml` | `secrets_yaml` | `home/home-assistant-secrets-yaml/secrets_yaml` |
| `home/mosquitto` | `acl` | `home/mosquitto/acl` |
| `home/mosquitto` | `mosquitto.conf` | `home/mosquitto/mosquitto.conf` |
| `home/mosquitto` | `mosquitto_pwd` | `home/mosquitto/mosquitto_pwd` |
| `home/n8n-secret` | `MINIO_ACCESS_KEY` | `home/n8n-secret/MINIO_ACCESS_KEY` |
| `home/n8n-secret` | `MINIO_SECRET_KEY` | `home/n8n-secret/MINIO_SECRET_KEY` |
| `home/n8n-secret` | `N8N_ENCRYPTION_KEY` | `home/n8n-secret/N8N_ENCRYPTION_KEY` |
| `home/n8n-secret` | `N8N_RUNNERS_AUTH_TOKEN` | `home/n8n-secret/N8N_RUNNERS_AUTH_TOKEN` |
| `home/nodered-config` | `settingsjs` | `home/nodered-config/settingsjs` |
| `home/zigbee2mqtt` | `ZIGBEE2MQTT_CONFIG_ADVANCED_EXT_PAN_ID` | `home/zigbee2mqtt/ZIGBEE2MQTT_CONFIG_ADVANCED_EXT_PAN_ID` |
| `home/zigbee2mqtt` | `ZIGBEE2MQTT_CONFIG_ADVANCED_NETWORK_KEY` | `home/zigbee2mqtt/ZIGBEE2MQTT_CONFIG_ADVANCED_NETWORK_KEY` |
| `home/zigbee2mqtt` | `ZIGBEE2MQTT_CONFIG_ADVANCED_PAN_ID` | `home/zigbee2mqtt/ZIGBEE2MQTT_CONFIG_ADVANCED_PAN_ID` |
| `home/zigbee2mqtt` | `ZIGBEE2MQTT_CONFIG_MQTT_PASSWORD` | `home/zigbee2mqtt/ZIGBEE2MQTT_CONFIG_MQTT_PASSWORD` |
| `home/zigbee2mqtt` | `ZIGBEE2MQTT_CONFIG_MQTT_USER` | `home/zigbee2mqtt/ZIGBEE2MQTT_CONFIG_MQTT_USER` |
| `kube-system/cloudflare-token-secret` | `cloudflare-token` | `kube-system/cloudflare-token-secret/cloudflare-token` |
| `media/immich` | `MAPBOX_KEY` | `media/immich/MAPBOX_KEY` |
| `messaging/ess-community-mas-config` | `email.yaml` | `messaging/ess-community-mas-config/email.yaml` |
| `messaging/mumble-secret` | `MUMBLE_CONFIG_SERVER_PASSWORD` | `messaging/mumble-secret/MUMBLE_CONFIG_SERVER_PASSWORD` |
| `messaging/mumble-secret` | `MUMBLE_SUPERUSER_PASSWORD` | `messaging/mumble-secret/MUMBLE_SUPERUSER_PASSWORD` |
| `messaging/teamspeak-secret` | `TSSERVER_QUERY_ADMIN_PASSWORD` | `messaging/teamspeak-secret/TSSERVER_QUERY_ADMIN_PASSWORD` |
| `ml/bifrost` | `BIFROST_ADMIN_PASSWORD` | `ml/bifrost/BIFROST_ADMIN_PASSWORD` |
| `ml/bifrost` | `BIFROST_API_KEY` | `ml/bifrost/BIFROST_API_KEY` |
| `ml/bifrost` | `LLAMA_PC_API_KEY` | `ml/bifrost/LLAMA_PC_API_KEY` |
| `ml/hermes` | `API_SERVER_KEY` | `ml/hermes/API_SERVER_KEY` |
| `ml/hermes` | `HERMES_DASHBOARD_BASIC_AUTH_PASSWORD` | `ml/hermes/HERMES_DASHBOARD_BASIC_AUTH_PASSWORD` |
| `ml/hermes` | `HERMES_DASHBOARD_BASIC_AUTH_SECRET` | `ml/hermes/HERMES_DASHBOARD_BASIC_AUTH_SECRET` |
| `ml/hermes` | `HERMES_DASHBOARD_BASIC_AUTH_USERNAME` | `ml/hermes/HERMES_DASHBOARD_BASIC_AUTH_USERNAME` |
| `ml/hermes` | `MATRIX_ACCESS_TOKEN` | `ml/hermes/MATRIX_ACCESS_TOKEN` |
| `ml/hermes` | `MATRIX_ALLOWED_USERS` | `ml/hermes/MATRIX_ALLOWED_USERS` |
| `ml/hermes` | `MATRIX_DEVICE_ID` | `ml/hermes/MATRIX_DEVICE_ID` |
| `ml/hermes` | `MATRIX_E2EE_MODE` | `ml/hermes/MATRIX_E2EE_MODE` |
| `ml/hermes` | `MATRIX_HOMESERVER` | `ml/hermes/MATRIX_HOMESERVER` |
| `ml/hermes` | `MATRIX_RECOVERY_KEY` | `ml/hermes/MATRIX_RECOVERY_KEY` |
| `ml/hermes` | `MATRIX_USER_ID` | `ml/hermes/MATRIX_USER_ID` |
| `ml/hermes` | `OPENAI_API_KEY` | `ml/hermes/OPENAI_API_KEY` |
| `ml/hermes` | `OPENCODE_GO_API_KEY` | `ml/hermes/OPENCODE_GO_API_KEY` |
| `ml/hermes` | `PLIK_TOKEN` | `ml/hermes/PLIK_TOKEN` |
| `ml/hermes` | `TELEGRAM_ALLOWED_USERS` | `ml/hermes/TELEGRAM_ALLOWED_USERS` |
| `ml/hermes` | `TELEGRAM_BOT_TOKEN` | `ml/hermes/TELEGRAM_BOT_TOKEN` |
| `ml/llama-cpp` | `LLAMA_API_KEY` | `ml/llama-cpp/LLAMA_API_KEY` |
| `ml/mcphub` | `ADMIN_PASSWORD` | `ml/mcphub/ADMIN_PASSWORD` |
| `ml/mcphub` | `BETTER_AUTH_SECRET` | `ml/mcphub/BETTER_AUTH_SECRET` |
| `ml/mcphub` | `JWT_SECRET` | `ml/mcphub/JWT_SECRET` |
| `ml/mcphub` | `MCPHUB_CREDENTIAL_ENCRYPTION_KEY` | `ml/mcphub/MCPHUB_CREDENTIAL_ENCRYPTION_KEY` |
| `ml/mcphub` | `SECRET_MCPHUB_OAUTH_CLIENT_SECRET` | `ml/mcphub/SECRET_MCPHUB_OAUTH_CLIENT_SECRET` |
| `monitoring/alertmanager-secret` | `ALERTMANAGER_HEARTBEAT_URL` | `monitoring/alertmanager-secret/ALERTMANAGER_HEARTBEAT_URL` |
| `monitoring/alertmanager-secret` | `DISCORD_WEBHOOK_URL` | `monitoring/alertmanager-secret/DISCORD_WEBHOOK_URL` |
| `monitoring/grafana-admin-secret` | `admin-password` | `monitoring/grafana-admin-secret/admin-password` |
| `monitoring/grafana-admin-secret` | `admin-user` | `monitoring/grafana-admin-secret/admin-user` |
| `monitoring/grafana-env-secret` | `SECRET_GRAFANA_OAUTH_CLIENT_SECRET` | `monitoring/grafana-env-secret/SECRET_GRAFANA_OAUTH_CLIENT_SECRET` |
| `monitoring/keen-pbr-metrics-auth` | `password_55_1` | `monitoring/keen-pbr-metrics-auth/password_55_1` |
| `monitoring/keen-pbr-metrics-auth` | `username_55_1` | `monitoring/keen-pbr-metrics-auth/username_55_1` |
| `monitoring/scrutiny-api-auth` | `auth` | `monitoring/scrutiny-api-auth/auth` |
| `monitoring/scrutiny-secrets` | `DOCKER_INFLUXDB_INIT_PASSWORD` | `monitoring/scrutiny-secrets/DOCKER_INFLUXDB_INIT_PASSWORD` |
| `monitoring/scrutiny-secrets` | `DOCKER_INFLUXDB_INIT_USERNAME` | `monitoring/scrutiny-secrets/DOCKER_INFLUXDB_INIT_USERNAME` |
| `monitoring/scrutiny-secrets` | `SCRUTINY_NOTIFY_URLS` | `monitoring/scrutiny-secrets/SCRUTINY_NOTIFY_URLS` |
| `monitoring/scrutiny-secrets` | `SCRUTINY_WEB_INFLUXDB_TOKEN` | `monitoring/scrutiny-secrets/SCRUTINY_WEB_INFLUXDB_TOKEN` |
| `monitoring/victoria-metrics-grafana-secrets` | `GF_AUTH_GENERIC_OAUTH_CLIENT_ID` | `monitoring/victoria-metrics-grafana-secrets/GF_AUTH_GENERIC_OAUTH_CLIENT_ID` |
| `monitoring/victoria-metrics-grafana-secrets` | `GF_AUTH_GENERIC_OAUTH_CLIENT_SECRET` | `monitoring/victoria-metrics-grafana-secrets/GF_AUTH_GENERIC_OAUTH_CLIENT_SECRET` |
| `monitoring/victoria-metrics-grafana-secrets` | `adminPassword` | `monitoring/victoria-metrics-grafana-secrets/adminPassword` |
| `monitoring/victoria-metrics-grafana-secrets` | `adminUser` | `monitoring/victoria-metrics-grafana-secrets/adminUser` |
| `networking/cloudflare-creds` | `token` | `networking/cloudflare-creds/token` |
| `networking/easyplane-secret` | `EASYPLANE_BOOTSTRAP_ADMIN_TOKEN` | `networking/easyplane-secret/EASYPLANE_BOOTSTRAP_ADMIN_TOKEN` |
| `networking/easyplane-secret` | `EASYPLANE_ENCRYPTION_KEY` | `networking/easyplane-secret/EASYPLANE_ENCRYPTION_KEY` |
| `networking/easyplane-secret` | `SECRET_EASYPLANE_OAUTH_CLIENT_SECRET` | `networking/easyplane-secret/SECRET_EASYPLANE_OAUTH_CLIENT_SECRET` |
| `security/authelia` | `SECRET_GRIST_KEY` | `security/authelia/SECRET_GRIST_KEY` |
| `security/authelia` | `SECRET_HMAC_SECRET` | `security/authelia/SECRET_HMAC_SECRET` |
| `security/authelia` | `SECRET_JWT_SECRET` | `security/authelia/SECRET_JWT_SECRET` |
| `security/authelia` | `SECRET_LDAP_PASSWORD` | `security/authelia/SECRET_LDAP_PASSWORD` |
| `security/authelia` | `SECRET_REDIS_PASSWORD` | `security/authelia/SECRET_REDIS_PASSWORD` |
| `security/authelia` | `SECRET_SESSION_SECRET` | `security/authelia/SECRET_SESSION_SECRET` |
| `security/authelia` | `SECRET_STORAGE_ENCRYPTION_KEY` | `security/authelia/SECRET_STORAGE_ENCRYPTION_KEY` |
| `security/authelia-keys` | `cert` | `security/authelia-keys/cert` |
| `security/authelia-keys` | `pem` | `security/authelia-keys/pem` |
| `security/authelia-redis` | `REDIS_PASSWORD` | `security/authelia-redis/REDIS_PASSWORD` |
| `security/crowdsec-lapi-keys` | `csLapiSecret` | `security/crowdsec-lapi-keys/csLapiSecret` |
| `security/crowdsec-lapi-keys` | `enrollKey` | `security/crowdsec-lapi-keys/enrollKey` |
| `security/crowdsec-lapi-keys` | `registrationToken` | `security/crowdsec-lapi-keys/registrationToken` |
| `security/crowdsec-web-ui-secret` | `SECRET_CROWDSEC_WEB_UI_OAUTH_CLIENT_SECRET` | `security/crowdsec-web-ui-secret/SECRET_CROWDSEC_WEB_UI_OAUTH_CLIENT_SECRET` |
| `security/headplane-config` | `config.yaml` | `security/headplane-config/config.yaml` |
| `security/vaultwarden-env` | `ADMIN_TOKEN` | `security/vaultwarden-env/ADMIN_TOKEN` |
| `security/vaultwarden-env` | `PUSH_INSTALLATION_ID` | `security/vaultwarden-env/PUSH_INSTALLATION_ID` |
| `security/vaultwarden-env` | `PUSH_INSTALLATION_KEY` | `security/vaultwarden-env/PUSH_INSTALLATION_KEY` |

## Not pushed

`security/authelia-oidc-clients` is a generated mirror of keys pushed from their owners. Keys found only there, because their owner is not deployed: `SECRET_ENVROUTER_OAUTH_CLIENT_SECRET`.

| Source | Reason |
|---|---|
| database/grafana-datasource-postgres `postgres-datasource.yaml` | copy of a Postgres operator password |
| default/firefly-iii-env `DB_PASSWORD` | copy of a Postgres operator password |
| `apps/default/minecraft-server/secret.sops.yaml` | no live Secret in the cluster |
| default/paperless `PAPERLESS_DBPASS` | copy of a Postgres operator password |
| default/sftpgo `SFTPGO_DATA_PROVIDER__PASSWORD` | copy of a Postgres operator password |
| downloads/prowlarr `PROWLARR__POSTGRES__PASSWORD` | copy of a Postgres operator password |
| `apps/downloads/radarr/app/postgres-secret.sops.yaml` | no live Secret in the cluster |
| downloads/radarr `RADARR__POSTGRES__PASSWORD` | copy of a Postgres operator password |
| downloads/seerr `DB_PASS` | copy of a Postgres operator password |
| downloads/sonarr `SONARR__POSTGRES__PASSWORD` | copy of a Postgres operator password |
| `apps/envrouter/envrouter/app/secret.sops.yaml` | no live Secret in the cluster |
| home/home-assistant `HASS_POSTGRESQL_CONNECTION_STRING` | copy of a Postgres operator password |
| `apps/home/home-assistant/code-server/code-server-ssh-key.sops.yaml` | no live Secret in the cluster |
| home/n8n-secret `DB_POSTGRESDB_PASSWORD` | copy of a Postgres operator password |
| media/immich `DB_PASSWORD` | copy of a Postgres operator password |
| `apps/messaging/jami-stack/app/coturn.sops.yaml` | no live Secret in the cluster |
| `apps/messaging/simplex-server/app/secret.sops.yaml` | no live Secret in the cluster |
| monitoring/gatus-config `config.yaml` | 51 KB file, too large for one Bitwarden secret: split it first |
| `apps/monitoring/kube-prometheus-stack/app/secret.sops.yaml` | app is not deployed |
| `apps/monitoring/loki/secret.sops.yaml` | no live Secret in the cluster |
| `apps/networking/cloudflared/app/secret.sops.yaml` | no live Secret in the cluster |
| `apps/networking/tailscale/app/secret.sops.yaml` | no live Secret in the cluster |
| security/authelia `SECRET_POSTGRES_PASSWORD` | copy of a Postgres operator password |
| security/vaultwarden-env `DATABASE_URL` | copy of a Postgres operator password |
| flux-system/cluster-secrets `SECRET_BOORU_POSTGRES_PASSWORD` | copy of a Postgres operator password |
| flux-system/cluster-secrets `SECRET_CROWDSEC_POSTGRES_PASSWORD` | copy of a Postgres operator password |
| flux-system/cluster-secrets `SECRET_KEYCLOAK_POSTGRES_PASSWORD` | copy of a Postgres operator password |
| flux-system/cluster-secrets `SECRET_VAULTWARDEN_DB_PASSWORD` | copy of a Postgres operator password |
