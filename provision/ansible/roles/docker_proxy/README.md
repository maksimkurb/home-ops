# docker_proxy: pass-through container registry proxy

Caddy behind the node's Traefik. Nothing is cached or stored (read-only container, tmpfs for Caddy's state); blobs stream through the node.

```text
docker pull <domain>/docker/<registry>/<namespace>/<image>[:tag]
docker pull proxy.example.org/docker/docker.io/library/nginx:latest
docker pull proxy.example.org/docker/ghcr.io/mhsanaei/3x-ui:v3.12.0
```

- `<registry>` must be listed in `docker_proxy_registries` (docker.io, ghcr.io, quay.io, registry.k8s.io, gcr.io, mcr.microsoft.com); anything else is a 404, so the node is not an open proxy. Docker Hub official images need the `library/` namespace.
- Registry token requests go through `/docker-token`, blob redirects through `/_blob/<host>/...`; both are limited to known registries and `docker_proxy_blob_hosts`.
- Hostnames default to `traefik_base_domain` (paths are `/v2/`, `/v2/docker/`, `/docker-token`, `/_blob/`). Traefik issues the certificate.
- `docker_proxy_caddyfile` replaces the generated Caddyfile with a raw one, `docker_proxy_caddyfile_extra` adds directives to the site block.

Install: `ansible-playbook playbooks/docker-proxy-install.yaml` (group `3xui`, needs the `reverse-proxy` role to have run first).
