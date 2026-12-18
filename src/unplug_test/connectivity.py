"""Answering two questions: "is the internet down?" and "is the local network up?"

INTERNET CHECK
We try to open a TCP connection (and immediately close it, sending no data) to
three large public DNS services, by IP ADDRESS:
    1.1.1.1 (Cloudflare), 8.8.8.8 (Google), 9.9.9.9 (Quad9), port 443
If ANY of them accepts, the internet is up.
 * Why IP addresses, not names? Your router may answer name lookups from its
   cache even with the internet unplugged, which would fool a name-based check.
 * Why three? One service could be down or blocked; three rarely are.
 * Limitation: some networks (offices, some hotels, some security products)
   run a proxy that accepts every connection itself. There, this check can
   say "up" when the real internet is down. Home routers do not do this.
 * Privacy: those three services see that your IP address connected. Nothing
   else is sent. This is the only traffic this tool sends to the internet.

LOCAL NETWORK CHECK
We find your router (the "default gateway": the address your computer sends
all internet traffic to) and check it still answers on a common port. A router
that refuses the connection is still answering, so that counts as "up".
If we cannot find or reach the router, we try a few devices from your
computer's neighbour table instead.
"""

from __future__ import annotations

import ipaddress
import re
import sys
from collections.abc import Callable

from unplug_test import neighbors
from unplug_test.neighbors import run_command
from unplug_test.netinfo import PRIVATE_RANGES

INTERNET_TARGETS = (("1.1.1.1", 443), ("8.8.8.8", 443), ("9.9.9.9", 443))
GATEWAY_PORTS = (80, 443, 53)

Probe = Callable[[str, int], str]


def internet_up(probe: Probe) -> bool:
    return any(probe(ip, port) == "open" for ip, port in INTERNET_TARGETS)


# ------------------------------------------------------------ default gateway


def _private(ip: str) -> bool:
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(address in network for network in PRIVATE_RANGES)


def parse_proc_net_route(text: str) -> str | None:
    """Linux /proc/net/route. Gateway is hex, in reverse byte order:
    Iface  Destination  Gateway   Flags ...
    wlan0  00000000     0101A8C0  0003  ...   -> 192.168.1.1
    """
    for line in text.splitlines()[1:]:
        fields = line.split()
        if len(fields) >= 3 and fields[1] == "00000000" and fields[2] != "00000000":
            try:
                raw = bytes.fromhex(fields[2])
            except ValueError:
                continue
            if len(raw) == 4:
                return ".".join(str(b) for b in reversed(raw))
    return None


def parse_route_get(text: str) -> str | None:
    """macOS `route -n get default`:   gateway: 192.168.1.1"""
    match = re.search(r"^\s*gateway:\s*(\d{1,3}(?:\.\d{1,3}){3})\s*$", text, re.MULTILINE)
    return match.group(1) if match else None


def parse_windows_route(text: str) -> str | None:
    """Windows `route print -4 0.0.0.0`:
        Network Destination    Netmask          Gateway       Interface  Metric
                  0.0.0.0          0.0.0.0      192.168.1.1   192.168.1.37     25
    """
    pattern = r"^\s*0\.0\.0\.0\s+0\.0\.0\.0\s+(\d{1,3}(?:\.\d{1,3}){3})\s+"
    match = re.search(pattern, text, re.MULTILINE)
    return match.group(1) if match else None


def default_gateway(platform: str = sys.platform) -> str | None:
    """The router's private address, or None if it cannot be found."""
    gateway = None
    if platform.startswith("linux"):
        try:
            with open("/proc/net/route", encoding="utf-8") as f:
                gateway = parse_proc_net_route(f.read())
        except OSError:
            gateway = None
    elif platform == "win32":
        gateway = parse_windows_route(run_command(["route", "print", "-4", "0.0.0.0"]))
    else:
        gateway = parse_route_get(run_command(["route", "-n", "get", "default"]))
    return gateway if gateway and _private(gateway) else None


# ---------------------------------------------------------------- LAN check


def lan_up(
    probe: Probe,
    gateway: str | None,
    neighbor_ips: Callable[[], list[str]] = lambda: list(neighbors.read_neighbor_table()),
    max_neighbors: int = 8,
) -> bool:
    if gateway and any(probe(gateway, port) != "silent" for port in GATEWAY_PORTS):
        return True
    candidates = [ip for ip in neighbor_ips() if _private(ip) and ip != gateway]
    for ip in candidates[:max_neighbors]:
        if any(probe(ip, port) != "silent" for port in (80, 443)):
            return True
    return False
