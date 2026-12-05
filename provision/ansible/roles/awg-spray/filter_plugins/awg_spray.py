"""Deterministic address and port pools for the awg-spray role."""

import ipaddress
import random

from ansible.errors import AnsibleFilterError


def awg_spray_ipver(value):
    """4 or 6 for a plain address, 0 for anything else (no netaddr needed)."""
    try:
        return ipaddress.ip_address(str(value)).version
    except ValueError:
        return 0


def awg_spray_prefixlen(value):
    """Prefix length of a strict IPv6 network, 0 for anything else."""
    try:
        net = ipaddress.ip_network(str(value), strict=True)
    except ValueError:
        return 0
    return net.prefixlen if net.version == 6 else 0


def awg_spray_addr(prefix, index):
    """Address number `index` of `prefix`, e.g. ('2001:db8::/48', 1) -> '2001:db8::1'."""
    net = ipaddress.ip_network(str(prefix), strict=True)
    return str(net[int(index)])


def awg_spray_addr_pool(prefix, count, seed, exclude=()):
    """`count` distinct random addresses of `prefix`; the same seed gives the same list."""
    net = ipaddress.ip_network(str(prefix), strict=True)
    count = int(count)
    if count < 1 or count >= net.num_addresses - 1:
        raise AnsibleFilterError(f"awg_spray_addr_pool: {count} addresses do not fit {net}")
    skip = {ipaddress.ip_address(str(a)) for a in exclude}
    rnd = random.Random(f"{seed}|{net}")
    out = set()
    while len(out) < count:
        a = net[rnd.randrange(1, net.num_addresses)]
        if a not in skip:
            out.add(a)
    return [str(a) for a in sorted(out)]


def awg_spray_port_pool(port_range, count, seed, exclude=()):
    """`count` distinct random ports of `port_range` ([first, last], inclusive)."""
    first, last = (int(p) for p in port_range)
    count = int(count)
    candidates = [p for p in range(first, last + 1) if p not in {int(e) for e in exclude}]
    if not 1 <= count <= len(candidates) or first < 1 or last > 65535:
        raise AnsibleFilterError(f"awg_spray_port_pool: {count} ports do not fit {first}-{last}")
    return sorted(random.Random(f"{seed}|{first}-{last}").sample(candidates, count))


class FilterModule:
    def filters(self):
        return {
            "awg_spray_ipver": awg_spray_ipver,
            "awg_spray_prefixlen": awg_spray_prefixlen,
            "awg_spray_addr": awg_spray_addr,
            "awg_spray_addr_pool": awg_spray_addr_pool,
            "awg_spray_port_pool": awg_spray_port_pool,
        }
