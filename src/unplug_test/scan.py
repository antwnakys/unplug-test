"""Finding the devices on your local network, without admin rights.

How it works (each step is read-only):
 1. TCP "knock": for every address in the range, try to open a connection
    to port 80 or 443 and close it immediately. We send nothing else.
    - "open" (connection accepted) or "closed" (refused) both mean: a device
      lives here. A refusal is a reply too!
    - "silent" (timeout) means: nobody, or a device that ignores us.
    Even silent devices usually get added to the neighbour table, because the
    OS must look up their MAC address before it can knock.
 2. Read the neighbour table (neighbors.py) to collect MAC addresses.
 3. Ask for names with mDNS, SSDP and reverse DNS (discovery.py).

Why not ping? Sending ICMP ping from code needs admin rights on most systems.
TCP connections are allowed for any normal program.

Every network function is passed in as a parameter ("ScanTools"), so the tests
can replace them with fakes and never touch a real network.
"""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from unplug_test import discovery, neighbors
from unplug_test.models import Device
from unplug_test.sanitize import clean_text

KNOCK_PORTS = (80, 443)
# For reachability checks during the test we try a few more common ports.
CHECK_PORTS = (80, 443, 8080, 8443, 554, 8008, 8009, 1883)


def probe(ip: str, port: int, timeout: float = 0.6) -> str:
    """Try one TCP connection. Returns 'open', 'closed' or 'silent'."""
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return "open"
    except ConnectionRefusedError:
        return "closed"  # the device said "no" - so it exists
    except OSError:
        return "silent"  # timeout, unreachable, or anything else


def responds(ip: str, ports=KNOCK_PORTS, probe_fn=probe) -> bool:
    """True as soon as any port gives an answer (open OR closed)."""
    return any(probe_fn(ip, port) != "silent" for port in ports)


@dataclass
class ScanTools:
    probe: Callable[[str, int], str] = probe
    read_neighbors: Callable[[], dict[str, str]] = neighbors.read_neighbor_table
    mdns: Callable[[], dict[str, str]] = discovery.discover_mdns
    ssdp: Callable[[], set[str]] = discovery.discover_ssdp
    reverse_dns: Callable[[list[str]], dict[str, str]] = discovery.reverse_dns
    workers: int = 64


def scan(
    network: ipaddress.IPv4Network,
    own_ip: str,
    tools: ScanTools | None = None,
    say: Callable[[str], None] = lambda text: None,
) -> list[Device]:
    """Return the devices found in `network` (which must already be validated)."""
    tools = tools or ScanTools()
    hosts = [str(h) for h in network.hosts() if str(h) != own_ip]

    say(f"Knocking on {len(hosts)} addresses (takes about 10-20 seconds)...")
    with ThreadPoolExecutor(max_workers=tools.workers) as pool:
        answered = pool.map(lambda ip: responds(ip, probe_fn=tools.probe), hosts)
        alive = {ip for ip, ok in zip(hosts, answered) if ok}

    say("Listening for device names (mDNS and SSDP)...")
    mdns_names = tools.mdns()
    ssdp_ips = tools.ssdp()
    table = tools.read_neighbors()

    def in_range(ip: str) -> bool:
        try:
            return ipaddress.ip_address(ip) in network and ip != own_ip
        except ValueError:
            return False

    # A device counts as found if ANY method saw it.
    found = {ip for ip in alive | set(table) | set(mdns_names) | ssdp_ips if in_range(ip)}
    ordered = sorted(found, key=ipaddress.ip_address)

    say("Asking your router for device names (reverse DNS)...")
    dns_names = tools.reverse_dns(ordered)

    devices = []
    for number, ip in enumerate(ordered, start=1):
        devices.append(
            Device(
                id=f"d{number:02d}",
                ip=ip,
                mac=table.get(ip, ""),
                # mDNS names are usually the friendliest, then the router's name.
                # Names come from the network: untrusted. Clean them right away.
                hostname=clean_text(mdns_names.get(ip) or dns_names.get(ip, "")),
            )
        )
    return devices
