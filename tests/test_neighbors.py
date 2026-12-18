"""Parsers for the neighbour (ARP) table, using saved real-world output formats."""

from pathlib import Path

import pytest

from unplug_test import neighbors
from unplug_test.neighbors import normalize_mac

FIXTURES = Path(__file__).parent / "fixtures"
EXPECTED = {"192.168.1.1": "a4:83:e7:12:34:56", "192.168.1.20": "b8:27:eb:0a:0b:0c"}


@pytest.mark.parametrize("parser, fixture", [
    (neighbors.parse_proc_net_arp, "proc_net_arp.txt"),
    (neighbors.parse_ip_neigh, "ip_neigh.txt"),
    (neighbors.parse_bsd_arp, "macos_arp.txt"),
    (neighbors.parse_windows_arp, "windows_arp.txt"),
])
def test_each_platform_format(parser, fixture):
    text = (FIXTURES / fixture).read_text(encoding="utf-8")
    assert parser(text) == EXPECTED  # incomplete, broadcast and multicast are dropped


@pytest.mark.parametrize("raw, expected", [
    ("0:1A:2b:3:4:5", "00:1a:2b:03:04:05"),
    ("00-1A-2B-03-04-05", "00:1a:2b:03:04:05"),
    ("00:00:00:00:00:00", None),
    ("ff:ff:ff:ff:ff:ff", None),
    ("01:00:5e:00:00:fb", None),
    ("00:11:22:33:44", None),
    ("gg:11:22:33:44:55", None),
])
def test_normalize_mac(raw, expected):
    assert normalize_mac(raw) == expected


def test_garbage_input_gives_empty_table():
    for parser in (neighbors.parse_proc_net_arp, neighbors.parse_ip_neigh,
                   neighbors.parse_bsd_arp, neighbors.parse_windows_arp):
        assert parser("") == {}
        assert parser("\x00\xff random junk (999.1.1.1) at zz") == {}


def test_platform_dispatch(monkeypatch):
    calls = []
    monkeypatch.setattr(neighbors, "run_command", lambda cmd: calls.append(cmd) or "")
    neighbors.read_neighbor_table("win32")
    neighbors.read_neighbor_table("darwin")
    assert calls == [["arp", "-a"], ["arp", "-an"]]
