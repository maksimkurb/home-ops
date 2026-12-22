# Network policies

Rule: metrics and ports that ask for credentials stay open inside the cluster.
Ports without authentication that expose private data or accept writes are
limited to the clients that need them. Kubelet probes are always allowed.

Sources: one hour of Hubble flows, the Cilium connection table and service
references in configuration. Rare jobs may be missing.

## Where policies live

Shared targets keep their policy in their own app folder
(`network-policy.yaml`) and admit any pod labelled `access.home/<app>: 'true'`.
A client sets that label in its own HelmRelease. Traefik and Gatus are listed
by name. So far: Sonarr, Radarr, Prowlarr, HolyArrs, VictoriaLogs, VMSingle. The rest are
still in this folder, with explicit client lists. ntfy has no policy and is open
to every pod.

Services that only process what they are sent and keep no data, such as speech
to text and text to speech (faster-whisper, silero-tts), carry no policy. Neither does the
Gatus status page.

## Egress

Every pod may reach any address outside the cluster. PrintGuard and the Keenetic
router backup are additionally limited inside the cluster to DNS (the backup
also reaches MinIO). All other pods have no egress restriction.

## Finding blocked traffic

```sh
kubectl -n kube-system exec ds/cilium -c cilium-agent -- \
  hubble observe --verdict DROPPED --follow
```

## Not covered

Public routes, ports on the node itself (etcd metrics, rpcbind) and
LAN access to LoadBalancer ports that are kept open on purpose.
