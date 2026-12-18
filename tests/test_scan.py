"""The scan, with every network function replaced by a fake."""

import argparse
import ipaddress

from unplug_test.cli import run_scan_command
from unplug_test.prompts import ScriptedPrompter
from unplug_test.scan import ScanTools, responds, scan

NET = ipaddress.ip_network("192.168.1.0/28")  # 14 usable addresses
OWN = "192.168.1.2"


def fake_tools(**overrides):
    answers = {("192.168.1.5", 80): "open", ("192.168.1.6", 443): "closed"}
    probed = []

    def probe(ip, port):
        probed.append((ip, port))
        return answers.get((ip, port), "silent")

    defaults = dict(
        probe=probe,
        read_neighbors=lambda: {"192.168.1.5": "b8:27:eb:00:00:05",
                                "192.168.1.7": "00:11:22:33:44:07",
                                "10.9.9.9": "00:11:22:33:44:99"},  # other network: ignored
        mdns=lambda: {"192.168.1.8": "Living Room TV", "192.168.1.200": "outside range"},
        ssdp=lambda: {"192.168.1.9", OWN},
        reverse_dns=lambda ips: {"192.168.1.5": "nas", "192.168.1.8": "router-name"},
        workers=4,
    )
    defaults.update(overrides)
    tools = ScanTools(**defaults)
    tools.probed = probed
    return tools


def test_scan_combines_all_methods():
    tools = fake_tools()
    devices = scan(NET, OWN, tools)
    by_ip = {d.ip: d for d in devices}
    assert sorted(by_ip) == ["192.168.1.5", "192.168.1.6", "192.168.1.7",
                             "192.168.1.8", "192.168.1.9"]
    assert by_ip["192.168.1.5"].mac == "b8:27:eb:00:00:05"
    assert by_ip["192.168.1.5"].hostname == "nas"  # from reverse DNS
    assert by_ip["192.168.1.8"].hostname == "Living Room TV"  # mDNS beats reverse DNS
    assert by_ip["192.168.1.6"].mac == ""  # no MAC known: still listed
    assert [d.id for d in devices] == ["d01", "d02", "d03", "d04", "d05"]


def test_scan_never_probes_own_address_or_outside_range():
    tools = fake_tools()
    scan(NET, OWN, tools)
    probed_ips = {ip for ip, _ in tools.probed}
    assert OWN not in probed_ips
    assert all(ipaddress.ip_address(ip) in NET for ip in probed_ips)
    assert "192.168.1.0" not in probed_ips and "192.168.1.15" not in probed_ips


def test_untrusted_names_are_cleaned_when_stored():
    tools = fake_tools(mdns=lambda: {"192.168.1.8": "TV\x1b[31m\nred"})
    device = next(d for d in scan(NET, OWN, tools) if d.ip == "192.168.1.8")
    assert "\x1b" not in device.hostname and "\n" not in device.hostname


def test_refused_connection_counts_as_alive():
    assert responds("x", probe_fn=lambda ip, port: "closed")
    assert not responds("x", probe_fn=lambda ip, port: "silent")


def args(range_=""):
    return argparse.Namespace(range=range_)


def test_scan_command_asks_first_and_defaults_to_no():
    tools = fake_tools()
    ui = ScriptedPrompter([""])
    assert run_scan_command(args(), ui, own_ip_fn=lambda: OWN, tools=tools) == 0
    assert "192.168.1.0/24" in ui.text
    assert "Nothing scanned" in ui.text
    assert tools.probed == []  # nothing happened without a "y"


def test_scan_command_lists_devices_after_yes():
    tools = fake_tools()
    ui = ScriptedPrompter(["y"])
    assert run_scan_command(args("192.168.1.0/28"), ui, own_ip_fn=lambda: OWN, tools=tools) == 0
    assert "Found 5 devices" in ui.text
    assert "Living Room TV" in ui.text


def test_scan_command_refuses_unsafe_range():
    tools = fake_tools()
    ui = ScriptedPrompter([])
    assert run_scan_command(args("8.8.8.0/24"), ui, own_ip_fn=lambda: OWN, tools=tools) == 1
    assert "Cannot scan" in ui.text
    assert tools.probed == []
