"""The REAL network, implementing the same interface as SimulatedNetwork."""

from __future__ import annotations

from unplug_test import netinfo
from unplug_test.models import Device
from unplug_test.scan import CHECK_PORTS, ScanTools, responds, scan


class RealNetwork:
    simulated = False

    def __init__(self, tools: ScanTools | None = None, say=lambda text: None) -> None:
        self.tools = tools or ScanTools()
        self.say = say
        self.own_ip = netinfo.local_ip()

    def propose_range(self) -> str:
        return netinfo.propose_range(self.own_ip)

    def discover(self, scan_range: str) -> list[Device]:
        network = netinfo.validate_range(scan_range, self.own_ip)  # checked again, always
        return scan(network, self.own_ip, self.tools, say=self.say)

    def is_reachable(self, device: Device) -> bool | None:
        if not device.ip:
            return None
        return responds(device.ip, ports=CHECK_PORTS, probe_fn=self.tools.probe)

    def internet_up(self) -> bool:  # milestone 4
        raise NotImplementedError

    def lan_up(self) -> bool:  # milestone 4
        raise NotImplementedError
