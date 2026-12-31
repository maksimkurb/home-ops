# Secret Catalog

Every secret in the Bitwarden Secrets Manager project, with the note stored next to it. Values are never kept in this repository.

Names: `global/<NAME>` is used in more than one place; `k8s/<namespace>/<app>/<key>` belongs to one app; `github/<repository>/<NAME>` is the backup of a GitHub Actions secret; `archive/<key>` is referenced nowhere.

Rotation classes are explained in [secrets-rotation.md](secrets-rotation.md). The Formerly column names the SOPS source the entry was copied from.

To add a secret: create the entry in Bitwarden with a note, add it to this catalog, and list it in the application's `ExternalSecret`.

## Global

| Name | Rotation | Note | Formerly |
| --- | --- | --- | --- |
| `global/TIMEZONE` | config | Часовой пояс сервисов (имя из tz database) | cluster-settings `TIMEZONE` |
| `global/TIMEZONE_FAILSAFE` | config | Часовой пояс для приложений, не принимающих основной (то же смещение UTC) | cluster-settings `TIMEZONE_FAILSAFE` |
| `global/AUTHELIA_REDIS_PASSWORD` | auto | Пароль Redis для Authelia: задаётся Redis и используется Authelia | security/authelia-redis `REDIS_PASSWORD`, security/authelia `SECRET_REDIS_PASSWORD` |
| `global/COTURN_KEY` | coord | Общий секрет TURN: coturn и Matrix (ESS) | cluster-secrets `SECRET_COTURN_KEY` |
| `global/CROWDSEC_BOUNCER_API_KEY` | coord | API-ключ bouncer CrowdSec: Traefik и LAPI | cluster-secrets `SECRET_CROWDSEC_NGINX_BOUNCER_API_KEY` |
| `global/CROWDSEC_WEB_UI_OAUTH_CLIENT_SECRET` | coord | CrowdSec Web UI: OIDC client secret в Authelia. Общий для приложения и Authelia | security/crowdsec-web-ui-secret `SECRET_CROWDSEC_WEB_UI_OAUTH_CLIENT_SECRET`, затем `k8s/security/crowdsec-web-ui-secret/SECRET_CROWDSEC_WEB_UI_OAUTH_CLIENT_SECRET` |
| `global/CUBLYVERSE_OAUTH_CLIENT_SECRET` | coord | Cublyverse: OIDC client secret в Authelia. Общий для приложения и Authelia | default/cublyverse-secret `SECRET_CUBLYVERSE_OAUTH_CLIENT_SECRET`, затем `k8s/default/cublyverse-secret/SECRET_CUBLYVERSE_OAUTH_CLIENT_SECRET` |
| `global/EASYPLANE_OAUTH_CLIENT_SECRET` | coord | Easyplane: OIDC client secret в Authelia. Общий для приложения и Authelia | networking/easyplane-secret `SECRET_EASYPLANE_OAUTH_CLIENT_SECRET`, затем `k8s/networking/easyplane-secret/SECRET_EASYPLANE_OAUTH_CLIENT_SECRET` |
| `global/GRAFANA_OAUTH_CLIENT_SECRET` | coord | Grafana: OIDC client secret в Authelia. Общий для приложения и Authelia | monitoring/grafana-env-secret `SECRET_GRAFANA_OAUTH_CLIENT_SECRET`, затем `k8s/monitoring/grafana-env-secret/SECRET_GRAFANA_OAUTH_CLIENT_SECRET` |
| `global/GRIST_OAUTH_CLIENT_SECRET` | coord | Grist: OIDC client secret в Authelia. Общий для приложения и Authelia | default/grist-env `SECRET_GRIST_OAUTH_CLIENT_SECRET`, затем `k8s/default/grist-env/SECRET_GRIST_OAUTH_CLIENT_SECRET` |
| `global/HOMARR_OAUTH_CLIENT_SECRET` | coord | Homarr: OIDC client secret в Authelia. Общий для приложения и Authelia | home/homarr-secret `SECRET_HOMARR_OAUTH_CLIENT_SECRET`, затем `k8s/home/homarr-secret/SECRET_HOMARR_OAUTH_CLIENT_SECRET` |
| `global/INGRESS_DEFAULT` | config | Цель DNS по умолчанию для публичных сервисов (не пароль, подставляется в манифесты Flux) | cluster-secrets `INGRESS_DEFAULT` |
| `global/INGRESS_DIRECT` | config | Цель DNS для прямого входящего трафика (не пароль, подставляется в манифесты Flux) | cluster-secrets `INGRESS_DIRECT` |
| `global/JELLYFIN_API_KEY` | external | API-ключ Jellyfin: Homepage и Hermes | cluster-secrets `SECRET_HOMEPAGE_JELLYFIN_API_KEY` |
| `global/LIVEKIT_API_KEY` | coord | LiveKit: API-ключ SFU и голосового worker. Выпускается `livekit-server generate-keys` | — |
| `global/LIVEKIT_API_SECRET` | coord | LiveKit: API-secret SFU и голосового worker. Выпускается `livekit-server generate-keys` | — |
| `global/MCPHUB_OAUTH_CLIENT_SECRET` | coord | MCPHub: OIDC client secret в Authelia. Общий для приложения и Authelia | ml/mcphub `SECRET_MCPHUB_OAUTH_CLIENT_SECRET`, затем `k8s/ml/mcphub/SECRET_MCPHUB_OAUTH_CLIENT_SECRET` |
| `global/PAPERLESS_OAUTH_CLIENT_SECRET` | coord | Paperless: OIDC client secret в Authelia. Общий для приложения и Authelia | default/paperless `SECRET_PAPERLESS_OAUTH_CLIENT_SECRET`, затем `k8s/default/paperless/SECRET_PAPERLESS_OAUTH_CLIENT_SECRET` |
| `global/PLIK_OAUTH_CLIENT_SECRET` | coord | Plik: OIDC client secret в Authelia. Общий для приложения и Authelia | default/plik `SECRET_PLIK_OAUTH_CLIENT_SECRET`, затем `k8s/default/plik/SECRET_PLIK_OAUTH_CLIENT_SECRET` |
| `global/PROWLARR_API_KEY` | coord | API-ключ Prowlarr. Задаётся самому Prowlarr и используется Homepage и Hermes | downloads/prowlarr `PROWLARR__AUTH__APIKEY`, cluster-secrets `SECRET_HOMEPAGE_PROWLARR_API_KEY` |
| `global/QBITTORRENT_PASSWORD` | coord | Пароль qBittorrent: Homepage и Hermes | cluster-secrets `SECRET_HOMEPAGE_QBITTORRENT_PASSWORD` |
| `global/QBITTORRENT_USERNAME` | config | Логин qBittorrent: Homepage и Hermes | cluster-secrets `SECRET_HOMEPAGE_QBITTORRENT_USERNAME` |
| `global/RADARR_API_KEY` | coord | API-ключ Radarr. Задаётся самому Radarr и используется Recyclarr, Homepage и Hermes | downloads/radarr `RADARR__AUTH__APIKEY`, downloads/recyclarr `RADARR_APIKEY`, cluster-secrets `SECRET_HOMEPAGE_RADARR_API_KEY` |
| `global/SECRET_CLOUDFLARE_EMAIL` | config | E-mail аккаунта Cloudflare / Let's Encrypt (не пароль, подставляется в манифесты Flux) | cluster-secrets `SECRET_CLOUDFLARE_EMAIL` |
| `global/SECRET_COTURN_PUBLIC_IP` | config | Публичный IP TURN-сервера (не пароль, подставляется в манифесты Flux) | cluster-secrets `SECRET_COTURN_PUBLIC_IP` |
| `global/SECRET_CROWDSEC_WHITELISTED_IPS` | config | IP, которые CrowdSec не блокирует (не пароль, подставляется в манифесты Flux) | cluster-secrets `SECRET_CROWDSEC_WHITELISTED_IPS` |
| `global/SECRET_DOMAIN` | config | Базовый домен (не пароль, подставляется в манифесты Flux) | cluster-secrets `SECRET_DOMAIN` |
| `global/SECRET_EMAIL` | config | Контактный e-mail (не пароль, подставляется в манифесты Flux) | cluster-secrets `SECRET_EMAIL` |
| `global/SECRET_PARENTS_DOMAIN` | config | Домен родителей (не пароль, подставляется в манифесты Flux) | cluster-secrets `SECRET_PARENTS_DOMAIN` |
| `global/SECRET_PG_DOMAIN` | config | Домен PostgreSQL (не пароль, подставляется в манифесты Flux) | cluster-secrets `SECRET_PG_DOMAIN` |
| `global/SECRET_PRIVATE_DOMAIN` | config | Приватный домен сервисов (не пароль, подставляется в манифесты Flux) | cluster-secrets `SECRET_PRIVATE_DOMAIN` |
| `global/SECRET_PUBLIC_DOMAIN` | config | Публичный домен сервисов (не пароль, подставляется в манифесты Flux) | cluster-secrets `SECRET_PUBLIC_DOMAIN` |
| `global/SECRET_ROUTER_CLOUDFLARE_HOST` | config | Имя роутера за Cloudflare (не пароль, подставляется в манифесты Flux) | cluster-secrets `SECRET_ROUTER_CLOUDFLARE_HOST` |
| `global/SECRET_ROUTER_OUTBOUND_HOST` | config | Внешнее имя роутера (не пароль, подставляется в манифесты Flux) | cluster-secrets `SECRET_ROUTER_OUTBOUND_HOST` |
| `global/SECRET_ROUTER_OUTBOUND_IP` | config | Внешний IP роутера (не пароль, подставляется в манифесты Flux) | cluster-secrets `SECRET_ROUTER_OUTBOUND_IP` |
| `global/SECRET_UNIBOT_DOMAIN` | config | Домен Unibot (OIDC-клиент вне кластера) (не пароль, подставляется в манифесты Flux) | cluster-secrets `SECRET_UNIBOT_DOMAIN` |
| `global/SECRET_VPS_IPS` | config | Публичные IP VPS (не пароль, подставляется в манифесты Flux) | cluster-secrets `SECRET_VPS_IPS` |
| `global/SEERR_API_KEY` | external | API-ключ Seerr: Homepage и Hermes (все профили) | cluster-secrets `SECRET_HOMEPAGE_JELLYSEERR_API_KEY` |
| `global/SFTPGO_OAUTH_CLIENT_SECRET` | coord | SFTPGo: OIDC client secret в Authelia. Общий для приложения и Authelia | default/sftpgo `SECRET_SFTPGO_OAUTH_CLIENT_SECRET`, затем `k8s/default/sftpgo/SECRET_SFTPGO_OAUTH_CLIENT_SECRET` |
| `global/SMTP_EMAIL` | config | Адрес отправителя SMTP (не пароль, подставляется в манифесты Flux) | cluster-secrets `SMTP_EMAIL` |
| `global/SMTP_PASSWORD` | external | Пароль SMTP: Authelia, Firefly III, SFTPGo, Vaultwarden | cluster-secrets `SECRET_SMTP_PASSWORD` |
| `global/SONARR_API_KEY` | coord | API-ключ Sonarr. Задаётся самому Sonarr и используется Recyclarr, Homepage и Hermes | downloads/sonarr `SONARR__AUTH__APIKEY`, downloads/recyclarr `SONARR_APIKEY`, cluster-secrets `SECRET_HOMEPAGE_SONARR_API_KEY` |
| `global/STIRLING_PDF_OAUTH_CLIENT_SECRET` | coord | Stirling PDF: OIDC client secret в Authelia. Общий для приложения и Authelia | default/stirling-pdf `SECRET_STIRLING_PDF_OAUTH_CLIENT_SECRET`, затем `k8s/default/stirling-pdf/SECRET_STIRLING_PDF_OAUTH_CLIENT_SECRET` |
| `global/WALLOS_OAUTH_CLIENT_SECRET` | coord | Wallos: OIDC client secret в Authelia. Общий для приложения и Authelia | finances/wallos-secret `SECRET_WALLOS_OAUTH_CLIENT_SECRET`, затем `k8s/finances/wallos-secret/SECRET_WALLOS_OAUTH_CLIENT_SECRET` |

## Applications

| Name | Rotation | Note | Formerly |
| --- | --- | --- | --- |
| `k8s/backups/keenetic-router-backup/routers.toml` | coord | Конфиг бэкапа роутеров Keenetic: адреса и пароли роутеров | backups/keenetic-router-backup `routers.toml` |
| `k8s/database/grafana-datasource-postgres/postgres-datasource.yaml` | coord | Datasource Grafana для PostgreSQL, содержит пароль пользователя БД (копия секрета Postgres-оператора) | database/grafana-datasource-postgres `postgres-datasource.yaml` |
| `k8s/database/zalando-s3/AWS_ACCESS_KEY_ID` | coord | MinIO: access key для WAL-архивов PostgreSQL | database/zalando-s3 `AWS_ACCESS_KEY_ID` |
| `k8s/database/zalando-s3/AWS_SECRET_ACCESS_KEY` | coord | MinIO: secret key для WAL-архивов PostgreSQL | database/zalando-s3 `AWS_SECRET_ACCESS_KEY` |
| `k8s/database/zalando/BACKUP_ENCRYPTION_KEY` | data | **Критичный.** PostgreSQL: ключ шифрования бэкапов (WAL-G и ночной дамп). Без него бэкапы не восстановить, держать копию вне сервера и вне Bitwarden. После смены старые бэкапы открываются только старым ключом. `openssl rand -hex 32` | - |
| `k8s/database/zalando/MINIO_ACCESS_KEY` | coord | MinIO: access key для логических бэкапов PostgreSQL | cluster-secrets `SECRET_MINIO_ACCESS_KEY` |
| `k8s/database/zalando/MINIO_SECRET_KEY` | coord | MinIO: secret key для логических бэкапов PostgreSQL | cluster-secrets `SECRET_MINIO_SECRET_KEY` |
| `k8s/default/cublyverse-secret/MATRIX_PASSWORD` | coord | Cublyverse: пароль Matrix-бота `@cublyverse` в MAS (ESS). Смена: `mas-cli manage set-password`, затем запись | default/cublyverse-secret `MATRIX_PASSWORD` |
| `k8s/default/cublyverse-secret/MATRIX_PICKLE_KEY` | data | Cublyverse: ключ шифрования криптосостояния Matrix (`/data/matrix-crypto.db`). Смена делает бота новым устройством | default/cublyverse-secret `MATRIX_PICKLE_KEY` |
| `k8s/default/cublyverse-secret/TELEGRAM_BOT_TOKEN` | external | Cublyverse: токен Telegram-бота (BotFather) | default/cublyverse-secret `TELEGRAM_BOT_TOKEN` |
| `k8s/default/firefly-iii-cron/STATIC_CRON_TOKEN` | auto | Firefly III: токен для запуска cron по HTTP | default/firefly-iii-cron `STATIC_CRON_TOKEN` |
| `k8s/default/firefly-iii-env/APP_KEY` | data | Firefly III: APP_KEY, ключ шифрования данных. Смена ломает зашифрованные данные | default/firefly-iii-env `APP_KEY` |
| `k8s/default/frappe-backup/access-key` | coord | MinIO: access key для бэкапов Frappe | default/frappe-backup `access-key` |
| `k8s/default/frappe-backup/secret-key` | coord | MinIO: secret key для бэкапов Frappe | default/frappe-backup `secret-key` |
| `k8s/default/frappe-ghcr/.dockerconfigjson` | external | Доступ к приватному образу Frappe в ghcr.io (GitHub token, формат dockerconfigjson) | default/frappe-ghcr `.dockerconfigjson` |
| `k8s/default/frappe/OAUTH_CLIENT_SECRET` | coord | Frappe: OIDC client secret в Authelia (прописан в UI Frappe) | cluster-secrets `SECRET_FRAPPE_OAUTH_CLIENT_SECRET` |
| `k8s/default/frappe/admin-password` | coord | Frappe: пароль Administrator | default/frappe `admin-password` |
| `k8s/default/frappe/encryption-key` | data | Frappe: ключ шифрования полей в БД. Не менять без перешифрования | default/frappe `encryption-key` |
| `k8s/default/grist-env/GRIST_DEFAULT_EMAIL` | config | Grist: e-mail администратора по умолчанию | default/grist-env `GRIST_DEFAULT_EMAIL` |
| `k8s/default/grist-env/GRIST_DOCS_MINIO_ACCESS_KEY` | coord | Grist: access key MinIO для документов | default/grist-env `GRIST_DOCS_MINIO_ACCESS_KEY` |
| `k8s/default/grist-env/GRIST_DOCS_MINIO_SECRET_KEY` | coord | Grist: secret key MinIO для документов | default/grist-env `GRIST_DOCS_MINIO_SECRET_KEY` |
| `k8s/default/grist-env/GRIST_SESSION_SECRET` | auto | Grist: секрет подписи сессий | default/grist-env `GRIST_SESSION_SECRET` |
| `k8s/default/homepage/OPENWEATHERMAP_API_KEY` | external | Homepage: ключ OpenWeatherMap | cluster-secrets `SECRET_HOMEPAGE_OPENWEATHERMAP_API_KEY` |
| `k8s/default/homepage/PAPERLESSNGX_API_KEY` | external | Homepage: API-токен Paperless | cluster-secrets `SECRET_HOMEPAGE_PAPERLESSNGX_API_KEY` |
| `k8s/default/kopia-repository/repository.config` | coord | Kopia: конфиг подключения к репозиторию бэкапов | default/kopia-repository `repository.config` |
| `k8s/default/kopia/REPO_PASSWORD` | data | Kopia: пароль репозитория бэкапов. Без него бэкапы не восстановить | cluster-secrets `SECRET_KOPIA_REPO_PASSWORD` |
| `k8s/default/minecraft-server/CURSEFORGE_API_KEY` | dead | Приложение не развёрнуто (default/minecraft-server) | `cluster/apps/default/minecraft-server/secret.sops.yaml` |
| `k8s/default/minecraft-server/MINIO_ROOT_USER` | dead | Приложение не развёрнуто (default/minecraft-server) | `cluster/apps/default/minecraft-server/secret.sops.yaml` |
| `k8s/default/minecraft-server/RCON_PASSWORD` | dead | Приложение не развёрнуто (default/minecraft-server) | `cluster/apps/default/minecraft-server/secret.sops.yaml` |
| `k8s/default/paperless/PAPERLESS_ADMIN_PASSWORD` | coord | Paperless: начальный пароль администратора | default/paperless `PAPERLESS_ADMIN_PASSWORD` |
| `k8s/default/paperless/PAPERLESS_ADMIN_USER` | config | Paperless: логин администратора | default/paperless `PAPERLESS_ADMIN_USER` |
| `k8s/default/paperless/PAPERLESS_SECRET_KEY` | auto | Paperless: Django secret key, смена разлогинит всех | default/paperless `PAPERLESS_SECRET_KEY` |
| `k8s/default/plik/PLIKD_DATA_BACKEND_CONFIG` | coord | Plik: конфиг хранилища файлов (S3), содержит ключи | default/plik `PLIKD_DATA_BACKEND_CONFIG` |
| `k8s/default/plik/PLIKD_METADATA_BACKEND_CONFIG` | coord | Plik: конфиг БД метаданных, содержит пароль PostgreSQL | default/plik `PLIKD_METADATA_BACKEND_CONFIG` |
| `k8s/default/plik/PLIK_S3_ACCESS_KEY_ID` | coord | Plik: access key S3 | default/plik `PLIK_S3_ACCESS_KEY_ID` |
| `k8s/default/plik/PLIK_S3_SECRET_ACCESS_KEY` | coord | Plik: secret key S3 | default/plik `PLIK_S3_SECRET_ACCESS_KEY` |
| `k8s/default/rustdesk-key/id_ed25519.pub` | config | RustDesk: публичный ключ сервера, прописан в клиентах | default/rustdesk-key `id_ed25519.pub` |
| `k8s/default/rustdesk-key/id_ed25519` | coord | RustDesk: приватный ключ сервера. Смена требует перенастроить все клиенты | default/rustdesk-key `id_ed25519` |
| `k8s/default/scanservjs-env/PLTOKEN` | external | scanservjs: токен загрузки в Plik | default/scanservjs-env `PLTOKEN` |
| `k8s/default/scanservjs-env/PLURL` | config | scanservjs: адрес Plik для выгрузки сканов | default/scanservjs-env `PLURL` |
| `k8s/default/sftpgo/SFTPGO_DEFAULT_ADMIN_PASSWORD` | coord | SFTPGo: начальный пароль администратора | default/sftpgo `SFTPGO_DEFAULT_ADMIN_PASSWORD` |
| `k8s/default/sftpgo/SFTPGO_DEFAULT_ADMIN_USERNAME` | config | SFTPGo: логин администратора по умолчанию | default/sftpgo `SFTPGO_DEFAULT_ADMIN_USERNAME` |
| `k8s/default/sftpgo/SFTPGO_HTTPD__SETUP__INSTALLATION_CODE` | auto | SFTPGo: код первоначальной настройки | default/sftpgo `SFTPGO_HTTPD__SETUP__INSTALLATION_CODE` |
| `k8s/default/sftpgo/SFTPGO_HTTPD__SIGNING_PASSPHRASE` | auto | SFTPGo: ключ подписи веб-сессий | default/sftpgo `SFTPGO_HTTPD__SIGNING_PASSPHRASE` |
| `k8s/default/stirling-pdf/SECRET_STIRLING_PDF_ADMIN_PASSWORD` | coord | Stirling PDF: пароль администратора | default/stirling-pdf `SECRET_STIRLING_PDF_ADMIN_PASSWORD` |
| `k8s/envrouter/envrouter/SECRET_ENVROUTER_OAUTH_CLIENT_SECRET` | dead | Приложение не развёрнуто (envrouter/envrouter) | `cluster/apps/envrouter/envrouter/app/secret.sops.yaml` |
| `k8s/envrouter/envrouter/api-token` | dead | Приложение не развёрнуто (envrouter/envrouter) | `cluster/apps/envrouter/envrouter/app/secret.sops.yaml` |
| `k8s/envrouter/envrouter/oidc-client-id` | dead | Приложение не развёрнуто (envrouter/envrouter) | `cluster/apps/envrouter/envrouter/app/secret.sops.yaml` |
| `k8s/files/minio-prometheus/bucketToken` | external | MinIO: JWT для метрик бакетов | files/minio-prometheus `bucketToken` |
| `k8s/files/minio-prometheus/token` | external | MinIO: JWT для сбора метрик кластера, выпускается через mc admin prometheus | files/minio-prometheus `token` |
| `k8s/files/minio/MINIO_ROOT_PASSWORD` | coord | MinIO: пароль root | files/minio `MINIO_ROOT_PASSWORD` |
| `k8s/files/minio/MINIO_ROOT_USER` | coord | MinIO: логин root | files/minio `MINIO_ROOT_USER` |
| `k8s/files/minio/SILO_OAUTH_CLIENT_SECRET` | coord | MinIO/Silo: OIDC client secret в Authelia | cluster-secrets `SECRET_SILO_OAUTH_CLIENT_SECRET` |
| `k8s/flux-system/discord-webhook-url/address` | external | Flux: Discord webhook для уведомлений | flux-system/discord-webhook-url `address` |
| `k8s/flux-system/github-token/token` | external | Flux: GitHub token для статусов коммитов | flux-system/github-token `token` |
| `k8s/flux-system/github-webhook-token/token` | coord | Flux: секрет проверки GitHub webhook, прописан и в настройках репозитория | flux-system/github-webhook-token `token` |
| `k8s/games/icarus-secret/SERVER_ADMIN_PASSWORD` | coord | Icarus: пароль администратора сервера | games/icarus-secret `SERVER_ADMIN_PASSWORD` |
| `k8s/games/icarus-secret/SERVER_PASSWORD` | coord | Icarus: пароль входа на игровой сервер | games/icarus-secret `SERVER_PASSWORD` |
| `k8s/home/code-server/id_rsa` | dead | Приложение не развёрнуто (home/code-server) | `cluster/apps/home/home-assistant/code-server/code-server-ssh-key.sops.yaml` |
| `k8s/home/frigate-config/config_yaml` | coord | Frigate: конфиг целиком, может содержать пароли камер | home/frigate-config `config_yaml` |
| `k8s/home/frigate-notifier-config/config_yaml` | coord | Frigate Notifier: конфиг целиком с токенами уведомлений | home/frigate-notifier-config `config_yaml` |
| `k8s/home/frigate-secret/FRIGATE_CAMERA_ENTRANCE_HQ_RTSP_URL` | coord | Камера у входа: RTSP URL HQ с паролем | home/frigate-secret `FRIGATE_CAMERA_ENTRANCE_HQ_RTSP_URL` |
| `k8s/home/frigate-secret/FRIGATE_CAMERA_ENTRANCE_LQ_RTSP_URL` | coord | Камера у входа: RTSP URL LQ с паролем | home/frigate-secret `FRIGATE_CAMERA_ENTRANCE_LQ_RTSP_URL` |
| `k8s/home/frigate-secret/FRIGATE_CAMERA_HALLWAY_HQ_RTSP_URL` | coord | Камера в коридоре: RTSP URL HQ с паролем | home/frigate-secret `FRIGATE_CAMERA_HALLWAY_HQ_RTSP_URL` |
| `k8s/home/frigate-secret/FRIGATE_CAMERA_HALLWAY_LQ_RTSP_URL` | coord | Камера в коридоре: RTSP URL LQ с паролем | home/frigate-secret `FRIGATE_CAMERA_HALLWAY_LQ_RTSP_URL` |
| `k8s/home/frigate-secret/FRIGATE_CAMERA_HALLWAY_ONVIF_IP` | config | Камера в коридоре: IP для ONVIF | home/frigate-secret `FRIGATE_CAMERA_HALLWAY_ONVIF_IP` |
| `k8s/home/frigate-secret/FRIGATE_CAMERA_HALLWAY_ONVIF_PASSWORD` | coord | Камера в коридоре: пароль ONVIF | home/frigate-secret `FRIGATE_CAMERA_HALLWAY_ONVIF_PASSWORD` |
| `k8s/home/frigate-secret/FRIGATE_CAMERA_HALLWAY_ONVIF_USERNAME` | config | Камера в коридоре: пользователь ONVIF | home/frigate-secret `FRIGATE_CAMERA_HALLWAY_ONVIF_USERNAME` |
| `k8s/home/frigate-secret/FRIGATE_CAMERA_TKH2_HOUSE_CCTV1_RTSP_URL` | coord | Камера дома tkh2: RTSP URL с паролем | home/frigate-secret `FRIGATE_CAMERA_TKH2_HOUSE_CCTV1_RTSP_URL` |
| `k8s/home/frigate-secret/FRIGATE_MQTT_PASSWORD` | coord | Frigate: пароль MQTT (должен совпадать с mosquitto) | home/frigate-secret `FRIGATE_MQTT_PASSWORD` |
| `k8s/home/frigate-secret/FRIGATE_MQTT_USERNAME` | config | Frigate: пользователь MQTT | home/frigate-secret `FRIGATE_MQTT_USERNAME` |
| `k8s/home/homarr-secret/SECRET_ENCRYPTION_KEY` | data | Homarr: ключ шифрования сохранённых интеграций | home/homarr-secret `SECRET_ENCRYPTION_KEY` |
| `k8s/home/home-assistant-secrets-yaml/auth_oicd_ini` | coord | Home Assistant: настройки OIDC-входа | home/home-assistant-secrets-yaml `auth_oicd_ini` |
| `k8s/home/home-assistant-secrets-yaml/secrets_yaml` | coord | Home Assistant: файл secrets.yaml целиком | home/home-assistant-secrets-yaml `secrets_yaml` |
| `k8s/home/home-assistant/HASS_ELEVATION` | config | Home Assistant: высота дома над уровнем моря | home/home-assistant `HASS_ELEVATION` |
| `k8s/home/home-assistant/HASS_GOOGLE_CLIENT_ID` | config | Home Assistant: Google OAuth client ID | home/home-assistant `HASS_GOOGLE_CLIENT_ID` |
| `k8s/home/home-assistant/HASS_GOOGLE_CLIENT_SECRET` | external | Home Assistant: Google OAuth client secret | home/home-assistant `HASS_GOOGLE_CLIENT_SECRET` |
| `k8s/home/home-assistant/HASS_LATITUDE` | config | Home Assistant: широта дома | home/home-assistant `HASS_LATITUDE` |
| `k8s/home/home-assistant/HASS_LONGITUDE` | config | Home Assistant: долгота дома | home/home-assistant `HASS_LONGITUDE` |
| `k8s/home/home-assistant/HASS_MQTT_PASSWORD` | coord | Home Assistant: пароль MQTT (должен совпадать с mosquitto) | home/home-assistant `HASS_MQTT_PASSWORD` |
| `k8s/home/home-assistant/HASS_MQTT_USERNAME` | config | Home Assistant: пользователь MQTT | home/home-assistant `HASS_MQTT_USERNAME` |
| `k8s/home/home-assistant/HASS_POSTGRESQL_CONNECTION_STRING` | coord | Home Assistant: строка подключения recorder к PostgreSQL, содержит пароль из секрета Postgres-оператора | home/home-assistant `HASS_POSTGRESQL_CONNECTION_STRING` |
| `k8s/home/home-assistant/OAUTH_CLIENT_SECRET` | coord | Home Assistant: OIDC client secret в Authelia | cluster-secrets `SECRET_HASS_OAUTH_CLIENT_SECRET` |
| `k8s/home/home-assistant/longLivingToken` | external | Home Assistant: long-lived access token, выпускается в профиле HA | home/home-assistant `longLivingToken` |
| `k8s/home/mosquitto/mosquitto_pwd` | coord | Mosquitto: файл хэшей паролей пользователей MQTT | home/mosquitto `mosquitto_pwd` |
| `k8s/home/n8n-secret/MINIO_ACCESS_KEY` | coord | n8n: access key MinIO | home/n8n-secret `MINIO_ACCESS_KEY` |
| `k8s/home/n8n-secret/MINIO_SECRET_KEY` | coord | n8n: secret key MinIO | home/n8n-secret `MINIO_SECRET_KEY` |
| `k8s/home/n8n-secret/N8N_ENCRYPTION_KEY` | data | n8n: ключ шифрования credentials. Смена делает их нечитаемыми | home/n8n-secret `N8N_ENCRYPTION_KEY` |
| `k8s/home/n8n-secret/N8N_RUNNERS_AUTH_TOKEN` | auto | n8n: токен подключения task runners | home/n8n-secret `N8N_RUNNERS_AUTH_TOKEN` |
| `k8s/home/node-red/OAUTH_CLIENT_SECRET` | coord | Node-RED: OIDC client secret в Authelia | cluster-secrets `SECRET_NODERED_OAUTH_CLIENT_SECRET` |
| `k8s/home/nodered-config/settingsjs` | data | Node-RED: settings.js целиком, содержит credentialSecret и настройки входа | home/nodered-config `settingsjs` |
| `k8s/home/zigbee2mqtt/ZIGBEE2MQTT_CONFIG_ADVANCED_EXT_PAN_ID` | data | Zigbee: расширенный PAN ID сети, не менять | home/zigbee2mqtt `ZIGBEE2MQTT_CONFIG_ADVANCED_EXT_PAN_ID` |
| `k8s/home/zigbee2mqtt/ZIGBEE2MQTT_CONFIG_ADVANCED_NETWORK_KEY` | data | Zigbee: сетевой ключ. Смена требует переподключить все устройства | home/zigbee2mqtt `ZIGBEE2MQTT_CONFIG_ADVANCED_NETWORK_KEY` |
| `k8s/home/zigbee2mqtt/ZIGBEE2MQTT_CONFIG_ADVANCED_PAN_ID` | data | Zigbee: PAN ID сети, не менять | home/zigbee2mqtt `ZIGBEE2MQTT_CONFIG_ADVANCED_PAN_ID` |
| `k8s/home/zigbee2mqtt/ZIGBEE2MQTT_CONFIG_MQTT_PASSWORD` | coord | Zigbee2MQTT: пароль MQTT (должен совпадать с mosquitto) | home/zigbee2mqtt `ZIGBEE2MQTT_CONFIG_MQTT_PASSWORD` |
| `k8s/home/zigbee2mqtt/ZIGBEE2MQTT_CONFIG_MQTT_USER` | config | Zigbee2MQTT: пользователь MQTT | home/zigbee2mqtt `ZIGBEE2MQTT_CONFIG_MQTT_USER` |
| `k8s/kube-system/cloudflare-token-secret/cloudflare-token` | external | cert-manager: Cloudflare API token для DNS-01 | kube-system/cloudflare-token-secret `cloudflare-token` |
| `k8s/media/immich/MAPBOX_KEY` | external | Immich: ключ Mapbox для карт | media/immich `MAPBOX_KEY` |
| `k8s/media/immich/OAUTH_CLIENT_SECRET` | coord | Immich: OIDC client secret в Authelia (прописан и в UI Immich) | cluster-secrets `SECRET_IMMICH_OAUTH_CLIENT_SECRET` |
| `k8s/messaging/ess-community-generated/ELEMENT_CALL_LIVEKIT_SECRET.b64` | data | Matrix (ESS): общий секрет Element Call и LiveKit. Резервная копия в base64; секрет создаётся чартом ESS. Копия на 2026-12-05, после перевыпуска обновить вручную | messaging/ess-community-generated `ELEMENT_CALL_LIVEKIT_SECRET` |
| `k8s/messaging/ess-community-generated/MAS_ECDSA_PRIME256V1_PRIVATE_KEY.b64` | data | Matrix (ESS): приватный ключ ECDSA Matrix Authentication Service для подписи токенов. Резервная копия в base64; секрет создаётся чартом ESS. Копия на 2026-12-05, после перевыпуска обновить вручную | messaging/ess-community-generated `MAS_ECDSA_PRIME256V1_PRIVATE_KEY` |
| `k8s/messaging/ess-community-generated/MAS_ENCRYPTION_SECRET.b64` | data | Matrix (ESS): ключ шифрования данных Matrix Authentication Service, без него данные в базе MAS не прочитать. Резервная копия в base64; секрет создаётся чартом ESS. Копия на 2026-12-05, после перевыпуска обновить вручную | messaging/ess-community-generated `MAS_ENCRYPTION_SECRET` |
| `k8s/messaging/ess-community-generated/MAS_RSA_PRIVATE_KEY.b64` | data | Matrix (ESS): приватный RSA-ключ Matrix Authentication Service для подписи токенов. Резервная копия в base64; секрет создаётся чартом ESS. Копия на 2026-12-05, после перевыпуска обновить вручную | messaging/ess-community-generated `MAS_RSA_PRIVATE_KEY` |
| `k8s/messaging/ess-community-generated/MAS_SYNAPSE_SHARED_SECRET.b64` | data | Matrix (ESS): общий секрет между MAS и Synapse. Резервная копия в base64; секрет создаётся чартом ESS. Копия на 2026-12-05, после перевыпуска обновить вручную | messaging/ess-community-generated `MAS_SYNAPSE_SHARED_SECRET` |
| `k8s/messaging/ess-community-generated/MATRIX_RTC_REGISTRATION.b64` | data | Matrix (ESS): регистрация appservice MatrixRTC в Synapse. Резервная копия в base64; секрет создаётся чартом ESS. Копия на 2026-12-05, после перевыпуска обновить вручную | messaging/ess-community-generated `MATRIX_RTC_REGISTRATION` |
| `k8s/messaging/ess-community-generated/SYNAPSE_EXTRA.b64` | data | Matrix (ESS): дополнительные настройки Synapse, созданные чартом. Резервная копия в base64; секрет создаётся чартом ESS. Копия на 2026-12-05, после перевыпуска обновить вручную | messaging/ess-community-generated `SYNAPSE_EXTRA` |
| `k8s/messaging/ess-community-generated/SYNAPSE_MACAROON.b64` | data | Matrix (ESS): ключ macaroon Synapse. Резервная копия в base64; секрет создаётся чартом ESS. Копия на 2026-12-05, после перевыпуска обновить вручную | messaging/ess-community-generated `SYNAPSE_MACAROON` |
| `k8s/messaging/ess-community-generated/SYNAPSE_REGISTRATION_SHARED_SECRET.b64` | data | Matrix (ESS): секрет регистрации пользователей Synapse. Резервная копия в base64; секрет создаётся чартом ESS. Копия на 2026-12-05, после перевыпуска обновить вручную | messaging/ess-community-generated `SYNAPSE_REGISTRATION_SHARED_SECRET` |
| `k8s/messaging/ess-community-generated/SYNAPSE_SIGNING_KEY.b64` | data | Matrix (ESS): ключ подписи сервера Matrix, его потеря ломает федерацию. Резервная копия в base64; секрет создаётся чартом ESS. Копия на 2026-12-05, после перевыпуска обновить вручную | messaging/ess-community-generated `SYNAPSE_SIGNING_KEY` |
| `k8s/messaging/ess-community-mas-config/email.yaml` | coord | Matrix Authentication Service: настройки отправки почты с паролем SMTP | messaging/ess-community-mas-config `email.yaml` |
| `k8s/messaging/jami-stack-coturn/config` | dead | Приложение не развёрнуто (messaging/jami-stack-coturn) | `cluster/apps/messaging/jami-stack/app/coturn.sops.yaml` |
| `k8s/messaging/mautrix-max/AS_TOKEN` | auto | Мост MAX: токен моста для Synapse. `openssl rand -hex 32`, после смены перезапустить Synapse | - |
| `k8s/messaging/mautrix-max/HS_TOKEN` | auto | Мост MAX: токен Synapse для моста. `openssl rand -hex 32`, после смены перезапустить Synapse | - |
| `k8s/messaging/mautrix-max/PICKLE_KEY` | data | Мост MAX: ключ шифрования ключей Matrix в базе моста. После смены мост не прочитает старые ключи. `openssl rand -hex 32` | - |
| `k8s/messaging/mautrix-telegram/API_HASH` | external | Мост Telegram: `api_hash` с my.telegram.org/apps | - |
| `k8s/messaging/mautrix-telegram/API_ID` | external | Мост Telegram: `api_id` с my.telegram.org/apps (число) | - |
| `k8s/messaging/mautrix-telegram/AS_TOKEN` | auto | Мост Telegram: токен моста для Synapse. `openssl rand -hex 32`, после смены перезапустить Synapse | - |
| `k8s/messaging/mautrix-telegram/HS_TOKEN` | auto | Мост Telegram: токен Synapse для моста. `openssl rand -hex 32`, после смены перезапустить Synapse | - |
| `k8s/messaging/mautrix-telegram/PICKLE_KEY` | data | Мост Telegram: ключ шифрования ключей Matrix в базе моста. После смены мост не прочитает старые ключи. `openssl rand -hex 32` | - |
| `k8s/messaging/mautrix-whatsapp/AS_TOKEN` | auto | Мост WhatsApp: токен моста для Synapse. `openssl rand -hex 32`, после смены перезапустить Synapse | - |
| `k8s/messaging/mautrix-whatsapp/HS_TOKEN` | auto | Мост WhatsApp: токен Synapse для моста. `openssl rand -hex 32`, после смены перезапустить Synapse | - |
| `k8s/messaging/mautrix-whatsapp/PICKLE_KEY` | data | Мост WhatsApp: ключ шифрования ключей Matrix в базе моста. После смены мост не прочитает старые ключи. `openssl rand -hex 32` | - |
| `k8s/messaging/mumble-secret/MUMBLE_CONFIG_SERVER_PASSWORD` | coord | Mumble: пароль входа на сервер | messaging/mumble-secret `MUMBLE_CONFIG_SERVER_PASSWORD` |
| `k8s/messaging/mumble-secret/MUMBLE_SUPERUSER_PASSWORD` | coord | Mumble: пароль SuperUser | messaging/mumble-secret `MUMBLE_SUPERUSER_PASSWORD` |
| `k8s/messaging/ntfy/WEB_PUSH_PRIVATE_KEY` | coord | ntfy: приватный VAPID-ключ web push, смена отменит подписки | cluster-secrets `SECRET_NTFY_WEB_PUSH_PRIVATE_KEY` |
| `k8s/messaging/simplex-server/PASS` | dead | Приложение не развёрнуто (messaging/simplex-server) | `cluster/apps/messaging/simplex-server/app/secret.sops.yaml` |
| `k8s/messaging/teamspeak-secret/TSSERVER_QUERY_ADMIN_PASSWORD` | coord | TeamSpeak: пароль ServerQuery admin | messaging/teamspeak-secret `TSSERVER_QUERY_ADMIN_PASSWORD` |
| `k8s/ml/bifrost/BIFROST_ADMIN_PASSWORD` | coord | Bifrost: пароль администратора | ml/bifrost `BIFROST_ADMIN_PASSWORD` |
| `k8s/ml/bifrost/BIFROST_API_KEY` | coord | Bifrost: API-ключ для клиентов шлюза | ml/bifrost `BIFROST_API_KEY` |
| `k8s/ml/bifrost/LLAMA_PC_API_KEY` | coord | Bifrost: API-ключ llama-сервера на ПК | ml/bifrost `LLAMA_PC_API_KEY` |
| `k8s/ml/hermes/API_SERVER_KEY` | coord | Hermes: ключ его API-сервера | ml/hermes `API_SERVER_KEY` |
| `k8s/ml/hermes/API_SERVER_KEY_FOOD` | coord | Hermes: ключ API-сервера профиля food (Cublyverse и голосовой worker) | ml/hermes `API_SERVER_KEY_FOOD` |
| `k8s/ml/hermes/GITHUB_TOKEN` | external | Hermes: fine-grained PAT GitHub для home-ops и cublyverse | ml/hermes `GITHUB_TOKEN` |
| `k8s/ml/hermes/HERMES_DASHBOARD_BASIC_AUTH_PASSWORD` | coord | Hermes: пароль панели | ml/hermes `HERMES_DASHBOARD_BASIC_AUTH_PASSWORD` |
| `k8s/ml/hermes/HERMES_DASHBOARD_BASIC_AUTH_SECRET` | auto | Hermes: секрет подписи сессий панели | ml/hermes `HERMES_DASHBOARD_BASIC_AUTH_SECRET` |
| `k8s/ml/hermes/HERMES_DASHBOARD_BASIC_AUTH_USERNAME` | config | Hermes: логин панели | ml/hermes `HERMES_DASHBOARD_BASIC_AUTH_USERNAME` |
| `k8s/ml/hermes/MATRIX_ACCESS_TOKEN` | external | Hermes: access token учётки Matrix | ml/hermes `MATRIX_ACCESS_TOKEN` |
| `k8s/ml/hermes/MATRIX_ALLOWED_USERS` | config | Hermes: разрешённые пользователи Matrix | ml/hermes `MATRIX_ALLOWED_USERS` |
| `k8s/ml/hermes/MATRIX_DEVICE_ID` | config | Hermes: ID устройства Matrix | ml/hermes `MATRIX_DEVICE_ID` |
| `k8s/ml/hermes/MATRIX_E2EE_MODE` | config | Hermes: режим шифрования Matrix | ml/hermes `MATRIX_E2EE_MODE` |
| `k8s/ml/hermes/MATRIX_HOMESERVER` | config | Hermes: адрес homeserver Matrix | ml/hermes `MATRIX_HOMESERVER` |
| `k8s/ml/hermes/MATRIX_RECOVERY_KEY` | data | Hermes: ключ восстановления E2EE Matrix | ml/hermes `MATRIX_RECOVERY_KEY` |
| `k8s/ml/hermes/MATRIX_USER_ID` | config | Hermes: ID учётки Matrix | ml/hermes `MATRIX_USER_ID` |
| `k8s/ml/hermes/HOLYARRS_MCP_KEY` | external | Hermes: AI-ключ HolyArrs для MCP (Settings → AI Apps → Make a key by hand) | ml/hermes `hermes-holyarrs` |
| `k8s/ml/hermes/GOOGLE_API_KEY` | external | Hermes: ключ Gemini API, общий для всех профилей | ml/hermes `hermes-managed-env` |
| `k8s/ml/hermes/OPENCODE_GO_API_KEY` | external | Hermes: ключ OpenCode Go, общий для всех профилей | ml/hermes `OPENCODE_GO_API_KEY`, `hermes-managed-env` |
| `k8s/ml/hermes/OPENWRT_RPC_PASSWORD` | coord | Hermes: пароль read-only RPC роутеров. Тот же, что `rpc_ro_password` в Ansible | ml/hermes `OPENWRT_RPC_PASSWORD` |
| `k8s/ml/hermes/PLIK_TOKEN` | external | Hermes: токен загрузки в Plik | ml/hermes `PLIK_TOKEN` |
| `k8s/ml/hermes/SSH_KEY_PASSWORD` | coord | Hermes: пароль его SSH-ключа (charlie, delta) | ml/hermes `SSH_KEY_PASSWORD` |
| `k8s/ml/hermes/TELEGRAM_ALLOWED_USERS` | config | Hermes: разрешённые пользователи Telegram | ml/hermes `TELEGRAM_ALLOWED_USERS` |
| `k8s/ml/hermes/TELEGRAM_BOT_TOKEN` | external | Hermes: токен Telegram-бота (BotFather) | ml/hermes `TELEGRAM_BOT_TOKEN` |
| `k8s/ml/llama-cpp/LLAMA_API_KEY` | coord | llama.cpp: API-ключ сервера | ml/llama-cpp `LLAMA_API_KEY` |
| `k8s/ml/mcphub/ADMIN_PASSWORD` | coord | MCPHub: пароль администратора | ml/mcphub `ADMIN_PASSWORD` |
| `k8s/ml/mcphub/BETTER_AUTH_SECRET` | auto | MCPHub: секрет сессий Better Auth | ml/mcphub `BETTER_AUTH_SECRET` |
| `k8s/ml/mcphub/JWT_SECRET` | auto | MCPHub: подпись JWT | ml/mcphub `JWT_SECRET` |
| `k8s/ml/mcphub/MCPHUB_CREDENTIAL_ENCRYPTION_KEY` | data | MCPHub: ключ шифрования сохранённых credentials | ml/mcphub `MCPHUB_CREDENTIAL_ENCRYPTION_KEY` |
| `k8s/monitoring/alertmanager-secret/ALERTMANAGER_HEARTBEAT_URL` | external | Alertmanager: URL внешнего heartbeat-мониторинга | monitoring/alertmanager-secret `ALERTMANAGER_HEARTBEAT_URL` |
| `k8s/monitoring/alertmanager-secret/DISCORD_WEBHOOK_URL` | external | Alertmanager: Discord webhook для алертов | monitoring/alertmanager-secret `DISCORD_WEBHOOK_URL` |
| `k8s/monitoring/gatus/ADGUARD_ROUTER_H1_AUTH` | external | Gatus: авторизация в AdGuard на router-h1 | — |
| `k8s/monitoring/gatus/FLUX_WEBHOOK_INGRESS_URL` | config | Gatus: URL проверки webhook Flux через ingress | — |
| `k8s/monitoring/gatus/FLUX_WEBHOOK_SVC_URL` | config | Gatus: URL проверки webhook Flux внутри кластера | — |
| `k8s/monitoring/gatus/FRIGATE_TKH2_CAMERA_NAME` | config | Gatus: имя камеры Frigate в проверке дома tkh2 | — |
| `k8s/monitoring/gatus/N8N_WEBHOOK_INGRESS_URL` | config | Gatus: URL проверки webhook n8n через ingress | — |
| `k8s/monitoring/gatus/NTFY_TOPIC_HOMELAB` | coord | Gatus: топик ntfy для алертов сервисов (ntfy без авторизации, имя топика и есть секрет; подписчики меняют его вместе с Bitwarden) | — |
| `k8s/monitoring/gatus/NTFY_TOPIC_VPN` | coord | Gatus: топик ntfy для алертов VPN, маршрутизации и DNS (высокий приоритет) | — |
| `k8s/monitoring/gatus/SITE_H1` | config | Gatus: отображаемое имя площадки h1 | — |
| `k8s/monitoring/gatus/SITE_H2` | config | Gatus: отображаемое имя площадки h-2 | — |
| `k8s/monitoring/gatus/SITE_H_VAL` | config | Gatus: отображаемое имя площадки h-val | — |
| `k8s/monitoring/gatus/SITE_TKH2` | config | Gatus: отображаемое имя площадки tkh2 | — |
| `k8s/monitoring/gatus/TELEGRAM_CHAT_ID` | config | Gatus: ID чата Telegram для алертов | — |
| `k8s/monitoring/gatus/TELEGRAM_OVERRIDE_CHAT_ID` | config | Gatus: ID чата Telegram для переопределения алертов | — |
| `k8s/monitoring/gatus/TELEGRAM_TOKEN` | external | Gatus: токен Telegram-бота для алертов | — |
| `k8s/monitoring/grafana-admin-secret/admin-password` | coord | Grafana: пароль администратора | monitoring/grafana-admin-secret `admin-password` |
| `k8s/monitoring/grafana-admin-secret/admin-user` | config | Grafana: логин администратора | monitoring/grafana-admin-secret `admin-user` |
| `k8s/monitoring/keen-pbr-metrics-auth/password_55_1` | coord | Метрики keen-pbr роутера 192.168.55.1: пароль | monitoring/keen-pbr-metrics-auth `password_55_1` |
| `k8s/monitoring/keen-pbr-metrics-auth/username_55_1` | config | Метрики keen-pbr роутера 192.168.55.1: логин | monitoring/keen-pbr-metrics-auth `username_55_1` |
| `k8s/monitoring/kube-prometheus-stack/ALERTMANAGER_HEARTBEAT_URL` | dead | Приложение не развёрнуто (monitoring/kube-prometheus-stack) | `cluster/apps/monitoring/kube-prometheus-stack/app/secret.sops.yaml` |
| `k8s/monitoring/kube-prometheus-stack/DISCORD_WEBHOOK_URL` | dead | Приложение не развёрнуто (monitoring/kube-prometheus-stack) | `cluster/apps/monitoring/kube-prometheus-stack/app/secret.sops.yaml` |
| `k8s/monitoring/loki/AWS_ACCESS_KEY_ID` | dead | Приложение не развёрнуто (monitoring/loki) | `cluster/apps/monitoring/loki/secret.sops.yaml` |
| `k8s/monitoring/loki/AWS_SECRET_ACCESS_KEY` | dead | Приложение не развёрнуто (monitoring/loki) | `cluster/apps/monitoring/loki/secret.sops.yaml` |
| `k8s/monitoring/loki/BUCKET_HOST` | dead | Приложение не развёрнуто (monitoring/loki) | `cluster/apps/monitoring/loki/secret.sops.yaml` |
| `k8s/monitoring/loki/BUCKET_NAME` | dead | Приложение не развёрнуто (monitoring/loki) | `cluster/apps/monitoring/loki/secret.sops.yaml` |
| `k8s/monitoring/scrutiny-api-auth/auth` | coord | Scrutiny: учётные данные basic auth для API сборщиков | monitoring/scrutiny-api-auth `auth` |
| `k8s/monitoring/scrutiny-secrets/DOCKER_INFLUXDB_INIT_PASSWORD` | coord | Scrutiny InfluxDB: пароль | monitoring/scrutiny-secrets `DOCKER_INFLUXDB_INIT_PASSWORD` |
| `k8s/monitoring/scrutiny-secrets/DOCKER_INFLUXDB_INIT_USERNAME` | config | Scrutiny InfluxDB: логин | monitoring/scrutiny-secrets `DOCKER_INFLUXDB_INIT_USERNAME` |
| `k8s/monitoring/scrutiny-secrets/SCRUTINY_NOTIFY_URLS` | external | Scrutiny: URL уведомлений (shoutrrr) с токенами | monitoring/scrutiny-secrets `SCRUTINY_NOTIFY_URLS` |
| `k8s/monitoring/scrutiny-secrets/SCRUTINY_WEB_INFLUXDB_TOKEN` | coord | Scrutiny: токен InfluxDB | monitoring/scrutiny-secrets `SCRUTINY_WEB_INFLUXDB_TOKEN` |
| `k8s/monitoring/victoria-metrics-grafana-secrets/GF_AUTH_GENERIC_OAUTH_CLIENT_ID` | config | Grafana: OIDC client ID | monitoring/victoria-metrics-grafana-secrets `GF_AUTH_GENERIC_OAUTH_CLIENT_ID` |
| `k8s/monitoring/victoria-metrics-grafana-secrets/GF_AUTH_GENERIC_OAUTH_CLIENT_SECRET` | coord | Grafana: OIDC client secret | monitoring/victoria-metrics-grafana-secrets `GF_AUTH_GENERIC_OAUTH_CLIENT_SECRET` |
| `k8s/monitoring/victoria-metrics-grafana-secrets/adminPassword` | coord | Grafana (VictoriaMetrics stack): пароль администратора | monitoring/victoria-metrics-grafana-secrets `adminPassword` |
| `k8s/monitoring/victoria-metrics-grafana-secrets/adminUser` | config | Grafana (VictoriaMetrics stack): логин администратора | monitoring/victoria-metrics-grafana-secrets `adminUser` |
| `k8s/networking/cloudflare-creds/token` | external | external-dns: Cloudflare API token | networking/cloudflare-creds `token` |
| `k8s/networking/cloudflared/credentials.json` | dead | Приложение не развёрнуто (networking/cloudflared) | `cluster/apps/networking/cloudflared/app/secret.sops.yaml` |
| `k8s/networking/easyplane-secret/EASYPLANE_BOOTSTRAP_ADMIN_TOKEN` | auto | Easyplane: токен первичной настройки администратора | networking/easyplane-secret `EASYPLANE_BOOTSTRAP_ADMIN_TOKEN` |
| `k8s/networking/easyplane-secret/EASYPLANE_ENCRYPTION_KEY` | data | Easyplane: ключ шифрования данных | networking/easyplane-secret `EASYPLANE_ENCRYPTION_KEY` |
| `k8s/networking/tailscale/client_id` | dead | Приложение не развёрнуто (networking/tailscale) | `cluster/apps/networking/tailscale/app/secret.sops.yaml` |
| `k8s/networking/tailscale/client_secret` | dead | Приложение не развёрнуто (networking/tailscale) | `cluster/apps/networking/tailscale/app/secret.sops.yaml` |
| `k8s/networking/traefik/OIDC_ENCRYPTION_SECRET` | auto | Traefik: шифрование cookie OIDC-плагина, смена разлогинит всех | cluster-secrets `SECRET_TRAEFIK_OIDC_ENCRYPTION_SECRET` |
| `k8s/networking/traefik/TURNSTILE_SECRET` | external | Traefik/CrowdSec: secret key Cloudflare Turnstile | cluster-secrets `SECRET_TURNSTILE_SECRET` |
| `k8s/security/authelia-keys/cert` | coord | Authelia: сертификат подписи OIDC-токенов | security/authelia-keys `cert` |
| `k8s/security/authelia-keys/pem` | coord | Authelia: приватный ключ подписи OIDC-токенов | security/authelia-keys `pem` |
| `k8s/security/authelia/SECRET_GRIST_KEY` | auto | Authelia: ключ, связанный с интеграцией Grist | security/authelia `SECRET_GRIST_KEY` |
| `k8s/security/authelia/SECRET_HMAC_SECRET` | auto | Authelia: HMAC-секрет OIDC-провайдера | security/authelia `SECRET_HMAC_SECRET` |
| `k8s/security/authelia/SECRET_JWT_SECRET` | auto | Authelia: подпись JWT сброса пароля | security/authelia `SECRET_JWT_SECRET` |
| `k8s/security/authelia/SECRET_LDAP_PASSWORD` | coord | Authelia: пароль bind-пользователя LDAP (glauth) | security/authelia `SECRET_LDAP_PASSWORD` |
| `k8s/security/authelia/SECRET_SESSION_SECRET` | auto | Authelia: секрет сессий, смена разлогинит всех | security/authelia `SECRET_SESSION_SECRET` |
| `k8s/security/authelia/SECRET_STORAGE_ENCRYPTION_KEY` | data | Authelia: ключ шифрования БД, менять только командой authelia storage encryption change-key | security/authelia `SECRET_STORAGE_ENCRYPTION_KEY` |
| `k8s/security/authelia/UNIBOT_OAUTH_CLIENT_SECRET` | coord | Unibot (вне кластера): OIDC client secret в Authelia | cluster-secrets `SECRET_UNIBOT_OAUTH_CLIENT_SECRET` |
| `k8s/security/crowdsec-lapi-keys/csLapiSecret` | auto | CrowdSec: секрет подписи LAPI | security/crowdsec-lapi-keys `csLapiSecret` |
| `k8s/security/crowdsec-lapi-keys/enrollKey` | external | CrowdSec: ключ подключения к Console | security/crowdsec-lapi-keys `enrollKey` |
| `k8s/security/crowdsec-lapi-keys/registrationToken` | coord | CrowdSec: токен авторегистрации агентов | security/crowdsec-lapi-keys `registrationToken` |
| `k8s/security/crowdsec/WEBHOOK_URL` | external | CrowdSec: webhook уведомлений о блокировках | cluster-secrets `SECRET_CROWDSEC_WEBHOOK_URL` |
| `k8s/security/glauth/server.toml` | coord | glauth (LDAP): конфиг целиком с пользователями и хэшами паролей | security/glauth `server.toml` |
| `k8s/security/headplane-config/config.yaml` | coord | Headplane: конфиг целиком с cookie secret и ключами | security/headplane-config `config.yaml` |
| `k8s/security/vaultwarden-env/ADMIN_TOKEN` | coord | Vaultwarden: токен админки | security/vaultwarden-env `ADMIN_TOKEN` |
| `k8s/security/vaultwarden-env/DATABASE_URL` | coord | Vaultwarden: строка подключения к PostgreSQL, содержит пароль из секрета Postgres-оператора | security/vaultwarden-env `DATABASE_URL` |
| `k8s/security/vaultwarden-env/PUSH_INSTALLATION_ID` | config | Vaultwarden: installation id push-сервиса Bitwarden | security/vaultwarden-env `PUSH_INSTALLATION_ID` |
| `k8s/security/vaultwarden-env/PUSH_INSTALLATION_KEY` | external | Vaultwarden: ключ push-сервиса Bitwarden | security/vaultwarden-env `PUSH_INSTALLATION_KEY` |

## GitHub Actions

| Name | Rotation | Note | Formerly |
| --- | --- | --- | --- |
| `github/openwrt-easytier-feed/OPENWRT_APK_SIGNING_KEY` | coord | Приватный ключ подписи apk-фида EasyTier. Парный публичный ключ стоит на роутерах (роль Ansible easytier) и в конфиге ASU, менять вместе | — |

## Archive

| Name | Rotation | Note | Formerly |
| --- | --- | --- | --- |
| `archive/INGRESS_TUNNEL` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `INGRESS_TUNNEL` |
| `archive/SECRET_BOORU_POSTGRES_PASSWORD` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_BOORU_POSTGRES_PASSWORD` |
| `archive/SECRET_BOORU_SECRET` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_BOORU_SECRET` |
| `archive/SECRET_BOTKUBE_DISCORD_BOT_ID` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_BOTKUBE_DISCORD_BOT_ID` |
| `archive/SECRET_BOTKUBE_DISCORD_CHANNEL_ID` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_BOTKUBE_DISCORD_CHANNEL_ID` |
| `archive/SECRET_BOTKUBE_DISCORD_TOKEN` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_BOTKUBE_DISCORD_TOKEN` |
| `archive/SECRET_DUFS_ADMIN` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_DUFS_ADMIN` |
| `archive/SECRET_DUFS_MEDIA` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_DUFS_MEDIA` |
| `archive/SECRET_DUFS_SHARE` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_DUFS_SHARE` |
| `archive/SECRET_EXT_GATEWAY_IP` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_EXT_GATEWAY_IP` |
| `archive/SECRET_EXT_GATEWAY_PORT` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_EXT_GATEWAY_PORT` |
| `archive/SECRET_GRAFANA_PASSWORD` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_GRAFANA_PASSWORD` |
| `archive/SECRET_HCAPTCHA_SECRET` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_HCAPTCHA_SECRET` |
| `archive/SECRET_K8S_DOMAIN` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_K8S_DOMAIN` |
| `archive/SECRET_KEYCLOAK_ADMIN_PASSWORD` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_KEYCLOAK_ADMIN_PASSWORD` |
| `archive/SECRET_KEYCLOAK_ADMIN_USER` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_KEYCLOAK_ADMIN_USER` |
| `archive/SECRET_KEYCLOAK_POSTGRES_PASSWORD` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_KEYCLOAK_POSTGRES_PASSWORD` |
| `archive/SECRET_MAX_PC_IP` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_MAX_PC_IP` |
| `archive/SECRET_MINIO_BACKUP_ENDPOINT` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_MINIO_BACKUP_ENDPOINT` |
| `archive/SECRET_PLEX_CLAIM_TOKEN` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_PLEX_CLAIM_TOKEN` |
| `archive/SECRET_VAULTWARDEN_DB_PASSWORD` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_VAULTWARDEN_DB_PASSWORD` |
| `archive/SECRET_VPN_COUNTRY` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_VPN_COUNTRY` |
| `archive/SECRET_VPN_FORWARDED_PORT_1` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_VPN_FORWARDED_PORT_1` |
| `archive/SECRET_VPN_GATEWAY_PORT` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_VPN_GATEWAY_PORT` |
| `archive/SECRET_VPN_IP` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_VPN_IP` |
| `archive/SECRET_VPS_IPS_ESCAPED` | dead | Не используется в cluster/. Оставлено на случай отката, можно удалить после проверки. | cluster-secrets `SECRET_VPS_IPS_ESCAPED` |

## Database Passwords

Not stored in Bitwarden: the Postgres operator generates them, and applications read its Secret in namespace `database`.
Connection strings that embed a password (Vaultwarden `DATABASE_URL`, Home Assistant `HASS_POSTGRESQL_CONNECTION_STRING`,
the Grafana PostgreSQL datasource, Plik's configuration) are Bitwarden entries and must be updated by hand when that password changes.

| Consumer | Role |
| --- | --- |
| default/firefly-iii-env `DB_PASSWORD` | `firefly` |
| default/paperless `PAPERLESS_DBPASS` | `paperless` |
| default/sftpgo `SFTPGO_DATA_PROVIDER__PASSWORD` | `sftpgo` |
| downloads/prowlarr `PROWLARR__POSTGRES__PASSWORD` | `prowlarr` |
| downloads/radarr `RADARR__POSTGRES__PASSWORD` | `radarr` |
| downloads/seerr `DB_PASS` | `seerr` |
| downloads/sonarr `SONARR__POSTGRES__PASSWORD` | `sonarr` |
| flux-system/cluster-secrets `SECRET_CROWDSEC_POSTGRES_PASSWORD` | `crowdsec` |
| home/n8n-secret `DB_POSTGRESDB_PASSWORD` | `n8n` |
| media/immich `DB_PASSWORD` | `immich` |
| security/authelia `SECRET_POSTGRES_PASSWORD` | `authelia` |
