import ipaddress

import pytest

from unplug_test.netinfo import (RangeError, hosts_to_scan, is_randomized_mac, propose_range,
                                 validate_range)


@pytest.mark.parametrize("ip, expected", [
    ("192.168.1.37", "192.168.1.0/24"),
    ("10.0.0.5", "10.0.0.0/24"),
    ("172.20.3.4", "172.20.3.0/24"),
])
def test_proposes_own_slash_24(ip, expected):
    assert propose_range(ip) == expected


@pytest.mark.parametrize("scan_range, own_ip, reason", [
    ("8.8.8.0/24", "8.8.8.8", "not a private"),  # public internet
    ("100.64.0.0/24", "100.64.0.9", "not a private"),  # provider-internal (CGNAT)
    ("169.254.1.0/24", "169.254.1.5", "not a private"),  # link-local
    ("172.32.0.0/24", "172.32.0.5", "not a private"),  # just outside 172.16/12
    ("192.168.0.0/16", "192.168.1.5", "limit is 1024"),  # too big
    ("10.0.0.0/8", "10.0.0.5", "limit is 1024"),
    ("192.168.2.0/24", "192.168.1.5", "does not contain"),  # not our network
    ("hello", "192.168.1.5", "not a valid range"),
    ("fd00::/120", "192.168.1.5", "IPv4"),
])
def test_refuses_unsafe_ranges(scan_range, own_ip, reason):
    with pytest.raises(RangeError, match=reason):
        validate_range(scan_range, own_ip)


def test_public_own_ip_cannot_be_proposed():
    with pytest.raises(RangeError):
        propose_range("203.0.113.5")


def test_accepts_slash_22_and_host_bits():
    assert str(validate_range("192.168.4.77/22", "192.168.5.1")) == "192.168.4.0/22"


def test_hosts_exclude_own_address_network_and_broadcast():
    hosts = hosts_to_scan(ipaddress.ip_network("192.168.1.0/30"), "192.168.1.1")
    assert hosts == ["192.168.1.2"]


@pytest.mark.parametrize("mac, expected", [
    ("02:00:00:00:00:01", True), ("da:a1:19:00:00:01", True), ("a6:00:00:00:00:00", True),
    ("00:1a:2b:3c:4d:5e", False), ("b8:27:eb:00:00:01", False), ("", False), ("zz", False),
])
def test_randomized_mac(mac, expected):
    assert is_randomized_mac(mac) is expected
