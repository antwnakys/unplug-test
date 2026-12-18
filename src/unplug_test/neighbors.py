"""Reading the computer's "neighbour table" (also called the ARP table).

NETWORKING BACKGROUND
On a local network, data is delivered by MAC address (a hardware ID like
a4:83:e7:12:34:56), not by IP address. To talk to 192.168.1.20, your computer
first shouts "who has 192.168.1.20?" (an ARP request), and remembers the answer
in its neighbour table. Reading that table needs NO admin rights. So:
 1. scan.py tries to connect to every address in the range;
 2. that makes the OS send ARP requests and fill the table;
 3. we read the table to learn which addresses answered, and their MACs.

We READ the table only. Changing it (ARP spoofing) is an attack and is never done.

Each OS prints the table differently, so there is one small parser per format.
Every parser returns {ip: mac} with MACs in one standard form: aa:bb:cc:dd:ee:ff.
"""

from __future__ import annotations

import ipaddress
import re
import shutil
import subprocess
import sys

_IP = r"(\d{1,3}(?:\.\d{1,3}){3})"
_MAC_ANY = r"([0-9a-fA-F]{1,2}(?:[:-][0-9a-fA-F]{1,2}){5})"


def normalize_mac(mac: str) -> str | None:
    """'0:1A:2b:3:4:5' or '00-1a-2b-03-04-05' -> '00:1a:2b:03:04:05'. None if unusable."""
    parts = re.split(r"[:-]", mac.strip())
    if len(parts) != 6 or not all(re.fullmatch(r"[0-9a-fA-F]{1,2}", p) for p in parts):
        return None
    normalized = ":".join(p.zfill(2).lower() for p in parts)
    if normalized in ("00:00:00:00:00:00", "ff:ff:ff:ff:ff:ff"):
        return None  # "incomplete" entry or broadcast
    if int(parts[0], 16) & 1:
        return None  # multicast address: a group, not a device
    return normalized


def _valid_ip(ip: str) -> bool:
    try:
        ipaddress.IPv4Address(ip)
        return True
    except ValueError:
        return False


def _collect(pairs) -> dict[str, str]:
    table = {}
    for ip, mac in pairs:
        mac = normalize_mac(mac)
        if mac and _valid_ip(ip):
            table[ip] = mac
    return table


def parse_proc_net_arp(text: str) -> dict[str, str]:
    """Linux /proc/net/arp:
    IP address       HW type     Flags       HW address            Mask     Device
    192.168.1.1      0x1         0x2         a4:83:e7:12:34:56     *        wlan0
    """
    pairs = []
    for line in text.splitlines()[1:]:
        fields = line.split()
        if len(fields) >= 4 and fields[2] != "0x0":  # flags 0x0 = incomplete
            pairs.append((fields[0], fields[3]))
    return _collect(pairs)


def parse_ip_neigh(text: str) -> dict[str, str]:
    """Linux `ip neigh`:  192.168.1.1 dev wlan0 lladdr a4:83:e7:12:34:56 REACHABLE"""
    pattern = re.compile(rf"^{_IP}\s.*\blladdr\s+{_MAC_ANY}\b(?!.*\bFAILED\b)")
    return _collect(m.groups() for m in map(pattern.match, text.splitlines()) if m)


def parse_bsd_arp(text: str) -> dict[str, str]:
    """macOS `arp -an` (note: macOS drops leading zeros, e.g. 0:11:22:3:44:55):
    ? (192.168.1.1) at a4:83:e7:12:34:56 on en0 ifscope [ethernet]
    ? (192.168.1.9) at (incomplete) on en0 ifscope [ethernet]
    """
    pattern = re.compile(rf"\({_IP}\)\s+at\s+{_MAC_ANY}\b")
    return _collect(m.groups() for m in map(pattern.search, text.splitlines()) if m)


def parse_windows_arp(text: str) -> dict[str, str]:
    """Windows `arp -a`:
      Internet Address      Physical Address      Type
      192.168.1.1           a4-83-e7-12-34-56     dynamic
    """
    pattern = re.compile(rf"^\s*{_IP}\s+{_MAC_ANY}\s+\w+")
    return _collect(m.groups() for m in map(pattern.match, text.splitlines()) if m)


def run_command(command: list[str]) -> str:
    """Run a read-only system command safely: no shell, short timeout, any output encoding."""
    executable = shutil.which(command[0]) or next(
        (p for p in (f"/usr/sbin/{command[0]}", f"/sbin/{command[0]}") if shutil.which(p)), None
    )
    if not executable:
        return ""
    try:
        result = subprocess.run(
            [executable, *command[1:]], capture_output=True, timeout=10, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    # Windows may print in a local code page: decode leniently rather than crash.
    return result.stdout.decode("utf-8", errors="replace")


def read_neighbor_table(platform: str = sys.platform) -> dict[str, str]:
    """Read the table using the right method for this operating system."""
    if platform.startswith("linux"):
        try:
            with open("/proc/net/arp", encoding="utf-8") as f:
                table = parse_proc_net_arp(f.read())
            if table:
                return table
        except OSError:
            pass
        return parse_ip_neigh(run_command(["ip", "neigh"]))
    if platform == "win32":
        return parse_windows_arp(run_command(["arp", "-a"]))
    # macOS and other BSD-style systems. -n: show numbers, no name lookups.
    return parse_bsd_arp(run_command(["arp", "-an"]))
