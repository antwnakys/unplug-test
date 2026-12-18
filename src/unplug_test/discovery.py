"""Learning device NAMES politely: mDNS, SSDP and reverse DNS.

All three are normal, read-only questions that devices on a home network are
designed to answer. No logins, no changes.

 * mDNS ("Bonjour"): we ask "who offers these services?" on the local network.
   Devices answer with names like "Living Room TV". Used by Apple, Google Cast,
   printers, many smart devices.
 * SSDP (part of UPnP): we ask "who's there?"; devices reply. We only note WHO
   replied, which tells us a device is alive.
 * Reverse DNS: we ask the router "what name do you have for 192.168.1.20?".
   Routers often know the name a device gave when it joined.

SECURITY NOTE: mDNS answers are raw bytes that ANY device can craft. The
parser below checks every length and offset, refuses to follow more than a
few "compression pointers" (a crafted packet could point in a loop forever),
and treats every name it returns as untrusted text.

Multicast packets are sent with TTL=1 ("time to live" of one hop), so routers
never forward them: they cannot leave your local network.
"""

from __future__ import annotations

import socket
import struct
import threading
import time

MDNS_ADDR = ("224.0.0.251", 5353)
SSDP_ADDR = ("239.255.255.250", 1900)

# Common service types on smart home devices. Asking for these returns
# instance names ("Kitchen speaker") and host addresses.
MDNS_SERVICES = (
    "_services._dns-sd._udp.local",
    "_http._tcp.local",
    "_hap._tcp.local",  # Apple HomeKit accessories
    "_googlecast._tcp.local",
    "_airplay._tcp.local",
    "_matter._tcp.local",
    "_hue._tcp.local",
    "_spotify-connect._tcp.local",
    "_printer._tcp.local",
)

TYPE_A, TYPE_PTR, TYPE_SRV = 1, 12, 33
MAX_POINTER_JUMPS = 16
MAX_NAME_LENGTH = 255


class DnsParseError(ValueError):
    pass


# ----------------------------------------------------------------- building


def encode_name(name: str) -> bytes:
    out = b""
    for label in name.strip(".").split("."):
        raw = label.encode("utf-8")
        if not 0 < len(raw) < 64:
            raise ValueError(f"bad DNS label: {label!r}")
        out += bytes([len(raw)]) + raw
    return out + b"\x00"


def build_mdns_query(services=MDNS_SERVICES) -> bytes:
    """One packet asking several PTR questions, with the "unicast response" bit
    (0x8000 in the class) so devices reply straight to our own port."""
    header = struct.pack("!HHHHHH", 0, 0, len(services), 0, 0, 0)
    questions = b"".join(encode_name(s) + struct.pack("!HH", TYPE_PTR, 0x8001) for s in services)
    return header + questions


# ------------------------------------------------------------------ parsing


def read_name(packet: bytes, offset: int) -> tuple[str, int]:
    """Read a (possibly compressed) DNS name. Returns (name, offset after it)."""
    labels: list[str] = []
    jumps = 0
    end_offset = None  # where the name ends in the ORIGINAL position
    length_so_far = 0
    while True:
        if offset >= len(packet):
            raise DnsParseError("name runs past the end of the packet")
        length = packet[offset]
        if length == 0:
            offset += 1
            break
        if length & 0xC0 == 0xC0:  # compression pointer: "the rest is at offset X"
            if offset + 1 >= len(packet):
                raise DnsParseError("truncated pointer")
            jumps += 1
            if jumps > MAX_POINTER_JUMPS:
                raise DnsParseError("too many pointers (possible loop)")
            if end_offset is None:
                end_offset = offset + 2
            offset = ((length & 0x3F) << 8) | packet[offset + 1]
            continue
        if length > 63:
            raise DnsParseError("bad label length")
        start, offset = offset + 1, offset + 1 + length
        if offset > len(packet):
            raise DnsParseError("label runs past the end of the packet")
        length_so_far += length + 1
        if length_so_far > MAX_NAME_LENGTH:
            raise DnsParseError("name too long")
        labels.append(packet[start:offset].decode("utf-8", errors="replace"))
    return ".".join(labels), (end_offset if end_offset is not None else offset)


def parse_records(packet: bytes) -> list[tuple[str, int, object]]:
    """Return (name, type, value) for A, PTR and SRV records in all sections.
    value: an IP string for A, a name for PTR, the target host name for SRV."""
    if len(packet) < 12:
        raise DnsParseError("packet too short")
    _id, _flags, qd, an, ns, ar = struct.unpack("!HHHHHH", packet[:12])
    offset = 12
    for _ in range(qd):  # skip the questions
        _name, offset = read_name(packet, offset)
        offset += 4
    records = []
    for _ in range(an + ns + ar):
        name, offset = read_name(packet, offset)
        if offset + 10 > len(packet):
            raise DnsParseError("truncated record header")
        rtype, _cls, _ttl, rdlen = struct.unpack("!HHIH", packet[offset:offset + 10])
        offset += 10
        rdata_end = offset + rdlen
        if rdata_end > len(packet):
            raise DnsParseError("record data runs past the end of the packet")
        if rtype == TYPE_A and rdlen == 4:
            records.append((name, rtype, socket.inet_ntoa(packet[offset:rdata_end])))
        elif rtype == TYPE_PTR:
            records.append((name, rtype, read_name(packet, offset)[0]))
        elif rtype == TYPE_SRV and rdlen >= 7:
            records.append((name, rtype, read_name(packet, offset + 6)[0]))
        offset = rdata_end
    return records


def names_from_records(records, source_ip: str) -> dict[str, str]:
    """Turn records into {ip: friendly name}.

    Preference: a service instance name ("Living Room TV") over a host name
    ("LivingRoomTV-1234.local"), because it is what people see in their apps.
    """
    host_ip = {name.lower(): value for name, rtype, value in records if rtype == TYPE_A}
    names: dict[str, str] = {}
    for name, rtype, value in records:
        if rtype == TYPE_A:
            names.setdefault(value, name.removesuffix(".local"))
    for name, rtype, target in records:
        if rtype == TYPE_SRV:
            ip = host_ip.get(str(target).lower(), source_ip)
            instance = name.split("._")[0]  # "Living Room TV._googlecast._tcp.local"
            if instance:
                names[ip] = instance
    if not names and records:
        names[source_ip] = ""
    return names


# --------------------------------------------------------------- listening


def _multicast_socket() -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)  # stay on the LAN
    sock.settimeout(0.3)
    return sock


def _listen(sock: socket.socket, seconds: float, handle) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            data, (ip, _port) = sock.recvfrom(9000)
        except socket.timeout:
            continue
        except OSError:
            return
        try:
            handle(data, ip)
        except (DnsParseError, ValueError, struct.error):
            continue  # ignore malformed answers: never crash on hostile input


def discover_mdns(seconds: float = 2.5) -> dict[str, str]:
    """Ask for common services. Returns {ip: name} ('' when no name was given)."""
    found: dict[str, str] = {}

    def handle(data: bytes, ip: str) -> None:
        for addr, name in names_from_records(parse_records(data), ip).items():
            if name or addr not in found:
                found[addr] = name

    try:
        sock = _multicast_socket()
        sock.sendto(build_mdns_query(), MDNS_ADDR)
    except OSError:
        return found
    with sock:
        _listen(sock, seconds, handle)
    return found


SSDP_SEARCH = (
    "M-SEARCH * HTTP/1.1\r\n"
    "HOST: 239.255.255.250:1900\r\n"
    'MAN: "ssdp:discover"\r\n'
    "MX: 2\r\n"
    "ST: ssdp:all\r\n\r\n"
).encode("ascii")


def discover_ssdp(seconds: float = 2.5) -> set[str]:
    """Return the IPs of devices that answered an SSDP search."""
    found: set[str] = set()
    try:
        sock = _multicast_socket()
        sock.sendto(SSDP_SEARCH, SSDP_ADDR)
    except OSError:
        return found
    with sock:
        _listen(sock, seconds, lambda data, ip: found.add(ip))
    return found


def reverse_dns(ips: list[str], seconds: float = 3.0) -> dict[str, str]:
    """Ask the router's DNS for names. Each lookup runs in its own background
    thread, because gethostbyaddr() has no timeout of its own; we wait at most
    `seconds` in total and ignore lookups that are still running."""
    results: dict[str, str] = {}
    lock = threading.Lock()

    def lookup(ip: str) -> None:
        try:
            name = socket.gethostbyaddr(ip)[0]
        except OSError:
            return
        if name == ip:  # no real name, just the address echoed back
            return
        short = name.split(".")[0]
        if short:
            with lock:
                results[ip] = short

    threads = [threading.Thread(target=lookup, args=(ip,), daemon=True) for ip in ips]
    for t in threads:
        t.start()
    deadline = time.monotonic() + seconds
    for t in threads:
        t.join(max(0.0, deadline - time.monotonic()))
    with lock:
        return dict(results)
