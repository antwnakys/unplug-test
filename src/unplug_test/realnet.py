"""The REAL network, implementing the same interface as SimulatedNetwork."""

from __future__ import annotations

from unplug_test import connectivity, netinfo
from unplug_test.models import Device
from unplug_test.scan import CHECK_PORTS, ScanTools, responds, scan


class RealNetwork:
    simulated = False

    def __init__(self, tools: ScanTools | None = None, say=lambda text: None,
                 own_ip: str | None = None, gateway: str | None = None) -> None:
        self.tools = tools or ScanTools()
        self.say = say
        self.own_ip = own_ip or netinfo.local_ip()  # raises RangeError if not connected
        self.gateway = gateway if gateway is not None else connectivity.default_gateway()

    def propose_range(self) -> str:
        return netinfo.propose_range(self.own_ip)

    def check_range(self, scan_range: str) -> str:
        return str(netinfo.validate_range(scan_range, self.own_ip))

    def gateway_ip(self) -> str | None:
        return self.gateway

    def discover(self, scan_range: str) -> list[Device]:
        network = netinfo.validate_range(scan_range, self.own_ip)  # checked again, always
        return scan(network, self.own_ip, self.tools, say=self.say)

    def is_reachable(self, device: Device) -> bool | None:
        if not device.ip:
            return None
        return responds(device.ip, ports=CHECK_PORTS, probe_fn=self.tools.probe)

    def internet_up(self) -> bool:
        return connectivity.internet_up(self.tools.probe)

    def lan_up(self) -> bool:
        return connectivity.lan_up(self.tools.probe, self.gateway,
                                   neighbor_ips=lambda: list(self.tools.read_neighbors()))
