from pathlib import Path

import pytest

from unplug_test import connectivity as c

FIXTURES = Path(__file__).parent / "fixtures"


def probe_from(answers):
    calls = []

    def probe(ip, port):
        calls.append((ip, port))
        return answers.get((ip, port), answers.get(ip, "silent"))

    probe.calls = calls
    return probe


def test_internet_up_if_any_target_accepts():
    assert c.internet_up(probe_from({("8.8.8.8", 443): "open"}))


def test_internet_down_when_nothing_accepts():
    assert not c.internet_up(probe_from({}))


def test_refusal_from_internet_target_does_not_count():
    # A router with no internet may reject connections itself; that is NOT "up".
    assert not c.internet_up(probe_from({"1.1.1.1": "closed", "8.8.8.8": "closed",
                                         "9.9.9.9": "closed"}))


def test_internet_targets_are_ip_addresses_not_names():
    import ipaddress

    for ip, _port in c.INTERNET_TARGETS:
        ipaddress.ip_address(ip)  # raises if it were a name


@pytest.mark.parametrize("parser, fixture", [
    (c.parse_proc_net_route, "proc_net_route.txt"),
    (c.parse_route_get, "macos_route_get.txt"),
    (c.parse_windows_route, "windows_route.txt"),
])
def test_gateway_parsers(parser, fixture):
    assert parser((FIXTURES / fixture).read_text(encoding="utf-8")) == "192.168.1.1"


def test_gateway_parsers_handle_junk():
    for parser in (c.parse_proc_net_route, c.parse_route_get, c.parse_windows_route):
        assert parser("") is None
        assert parser("garbage\n0.0.0.0 0.0.0.0 not-an-ip") is None


def test_public_gateway_is_ignored(monkeypatch):
    monkeypatch.setattr(c, "run_command", lambda cmd: "    gateway: 203.0.113.1\n")
    assert c.default_gateway("darwin") is None


def test_lan_up_via_router_refusal():
    assert c.lan_up(probe_from({("192.168.1.1", 80): "closed"}), "192.168.1.1",
                    neighbor_ips=lambda: [])


def test_lan_up_via_neighbor_when_router_silent():
    probe = probe_from({("192.168.1.20", 443): "open"})
    assert c.lan_up(probe, "192.168.1.1", neighbor_ips=lambda: ["192.168.1.20"])


def test_lan_down_when_nobody_answers():
    probe = probe_from({})
    assert not c.lan_up(probe, "192.168.1.1",
                        neighbor_ips=lambda: [f"192.168.1.{i}" for i in range(2, 40)])
    neighbor_probes = {ip for ip, _ in probe.calls if ip != "192.168.1.1"}
    assert len(neighbor_probes) == 8  # bounded: does not knock on everyone


def test_lan_check_ignores_public_neighbors():
    probe = probe_from({"8.8.8.8": "open"})
    assert not c.lan_up(probe, None, neighbor_ips=lambda: ["8.8.8.8"])
