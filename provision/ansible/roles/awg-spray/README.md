# awg-spray: AWG over a Hurricane Electric prefix, sprayed over addresses and ports

An OpenWrt router (group `awg-spray-client`) talks AmneziaWG to a server (group `awg-spray-server`) over IPv6.
The server gets a routed prefix from a tunnelbroker.net 6in4 tunnel, and every packet in both directions goes to a random address of that prefix and a random UDP port.
AWG does not know about it: each side rewrites the packets statelessly in nftables (`table inet awg_spray`, raw priority, `notrack`).

```text
router AWG  ->  [server_addr]:server_port
  output:      daddr := random from a pool of 1024 addresses of the prefix,
               dport/sport := random from pools of 1024 ports
server
  prerouting:  any UDP to the prefix arriving on he-ipv6
               -> [server_addr]:server_port
  output:      from [server_addr]:server_port
               -> saddr/sport := random from the server pools
router
  prerouting:  any UDP from the prefix arriving on the wan device
               -> saddr [server_addr], sport server_port, dport listen_port
```

The pools come from `awg_spray_pool_seed` and are the same on every run. Both chains are `type filter`, so the route chosen for `server_addr` is kept after the rewrite.
Outgoing packets get flow label 0: the kernel keeps one label per socket, which would tie the sprayed packets together (nft cannot set a random one).

## Server

- `he-ipv6` sit tunnel, `/usr/local/sbin/awg-spray up|down`, `awg-spray.service`.
- `server_addr` (prefix `::1` by default) is put on `he-ipv6`. Traffic from the prefix and from the tunnel's client address uses table 4600 (default via HE); everything else keeps the native route.
- The role does not create the AWG interface. `awg_spray_server_port` is the listen port of an existing one (awg5 of x-ui on vps-a).
- HE values (`awg_spray_he_*`, `awg_spray_prefix`) are in `host_vars/<server>/<server>-awg-spray.sops.yaml`.
- The provider must pass IP protocol 41 from the HE tunnel server.

## Client (OpenWrt)

- `/etc/awg-spray.nft`, included by fw4 (`firewall.awg_spray`, `ruleset-post`), and rule `Allow-AWG-Spray` (UDP `awg_spray_client_listen_port` from wan, IPv6).
- `awg_spray_client_enabled: true` points `awg_spray_client_iface` at `[server_addr]:server_port` (fixed `listen_port`, `tunlink` wan6) and waits for a handshake.
- `false` moves it back to `awg_spray_client_fallback_endpoint_*` if it was switched; the rules stay installed and do nothing.

## Run

```sh
task ansible:playbook:awg-spray-install
```

Check on the server: `nft list table inet awg_spray` (counters), `tcpdump -ni he-ipv6 udp`.
Remove on the server: `systemctl disable --now awg-spray`.
