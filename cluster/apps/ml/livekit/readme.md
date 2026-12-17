# LiveKit

Self-hosted LiveKit SFU for the voice agent and standard LiveKit clients.

## Exposure

- `https://livekit.${SECRET_PUBLIC_DOMAIN}`: public WebSocket/HTTP signaling
  through the Traefik `public` gateway (`SVC_TRAEFIK_ADDR`).
- `${SVC_LIVEKIT_ADDR}:7880/TCP`: signaling service inside the cluster.
- `${SVC_LIVEKIT_ADDR}:7881/TCP`: WebRTC ICE/TCP fallback, forwarded publicly on
  router `router-3sad` (`owrt-h1`, `192.168.40.1`) as `7881/TCP`.
- `${SVC_LIVEKIT_ADDR}:7882/UDP`: WebRTC ICE/UDP mux, forwarded publicly on
  router `router-3sad` as `7882/UDP`.
- TURN is provided by the existing shared `messaging/coturn` service
  (`turn.${SECRET_PUBLIC_DOMAIN}`: `3478/UDP+TCP`, `5349/TLS`, relay
  `49160-49259/UDP`) whose ports are already forwarded on the router. LiveKit
  advertises time-limited TURN credentials generated from `global/COTURN_KEY`.

The SFU advertises `${SECRET_COTURN_PUBLIC_IP}` as its public node IP and also
advertises its internal address so pods in the cluster can connect directly.

## Credentials

`livekit-secrets` is an `ExternalSecret` reading:

- `global/LIVEKIT_API_KEY` and `global/LIVEKIT_API_SECRET`: LiveKit API key pair
  (generate with `livekit-server generate-keys`).
- `global/COTURN_KEY`: shared secret with `messaging/coturn`.
