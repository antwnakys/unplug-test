"""Finding your own address and deciding what we are allowed to scan.

NETWORKING BACKGROUND
 * Your home router gives each device a "private" IP address. Three ranges are
   reserved for private networks (RFC 1918) and never appear on the internet:
     10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16
 * "/24" means the first 24 bits (the first three numbers) are the network,
   so 192.168.1.0/24 covers 192.168.1.0 to 192.168.1.255: 256 addresses.

SAFETY RULES enforced here (scanning other people's networks is not OK):
 1. The range must be inside one of the three private ranges above.
    (We also refuse 100.64.0.0/10: it is used INSIDE some internet
    providers, so it can contain other customers.)
 2. It must contain this computer's own address: you can only scan the
    network you are actually on.
 3. It must be small: at most 1024 addresses (a /22).
"""

from __future__ import annotations

import ipaddress
import socket

PRIVATE_RANGES = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
)
MAX_ADDRESSES = 1024


class RangeError(ValueError):
    """The requested range is not allowed. The message says why, in plain words."""


def local_ip() -> str:
    """Find the IP address this computer uses on its local network.

    Trick: "connecting" a UDP socket sends NO packet. It only asks the operating
    system which of its addresses it WOULD use to reach that destination. We
    use 192.0.2.1, an address reserved for documentation that nobody owns.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 9))
        return sock.getsockname()[0]
    except OSError as error:
        raise RangeError(
            "Could not find this computer's network address. Are you connected "
            "to your home Wi-Fi or network cable?"
        ) from error
    finally:
        sock.close()


def propose_range(ip: str) -> str:
    """Suggest the /24 network around our own address, e.g. 192.168.1.37 -> 192.168.1.0/24."""
    network = ipaddress.ip_network(f"{ip}/24", strict=False)
    validate_range(str(network), ip)
    return str(network)


def validate_range(scan_range: str, own_ip: str) -> ipaddress.IPv4Network:
    """Return the network if it is allowed, else raise RangeError explaining why."""
    try:
        network = ipaddress.ip_network(scan_range.strip(), strict=False)
    except ValueError:
        raise RangeError(f"'{scan_range}' is not a valid range, e.g. 192.168.1.0/24.") from None
    if network.version != 4:
        raise RangeError("Only IPv4 ranges are supported in this version.")
    if not any(network.subnet_of(private) for private in PRIVATE_RANGES):
        raise RangeError(
            f"{network} is not a private home network range. For safety, only "
            "10.x.x.x, 172.16-31.x.x and 192.168.x.x can be scanned."
        )
    if network.num_addresses > MAX_ADDRESSES:
        raise RangeError(
            f"{network} has {network.num_addresses} addresses; the limit is "
            f"{MAX_ADDRESSES}. Use a smaller range, such as a /24."
        )
    try:
        own = ipaddress.ip_address(own_ip)
    except ValueError:
        raise RangeError(f"'{own_ip}' is not a valid address.") from None
    if own not in network:
        raise RangeError(
            f"{network} does not contain this computer's address ({own_ip}). "
            "You can only scan the network you are connected to."
        )
    return network


def hosts_to_scan(network: ipaddress.IPv4Network, own_ip: str) -> list[str]:
    """Every usable address in the range, except our own."""
    return [str(host) for host in network.hosts() if str(host) != own_ip]


def is_randomized_mac(mac: str) -> bool:
    """True for "locally administered" MACs, which phones and laptops use for privacy.

    The second-lowest bit of the first byte marks such addresses, e.g. a first
    byte of x2, x6, xA or xE. Smart home devices rarely use them.
    """
    try:
        first_byte = int(mac.split(":")[0], 16)
    except (ValueError, IndexError):
        return False
    return bool(first_byte & 0b10)
