# Ingress network policies

Rule: metrics and ports that ask for credentials stay open inside the cluster.
Ports without authentication that expose private data or accept writes are
limited to the clients that need them. Kubelet probes are always allowed.

Sources: one hour of Hubble flows, the Cilium connection table and service
references in configuration. Rare jobs may be missing.

## Finding blocked traffic

```sh
kubectl -n kube-system exec ds/cilium -c cilium-agent -- hubble observe --verdict DROPPED --follow
```

## Not covered

Public routes (ntfy), ports on the node itself (etcd metrics, rpcbind) and
LAN access to LoadBalancer ports that are kept open on purpose.
