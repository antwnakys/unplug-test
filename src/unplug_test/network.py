"""What the test flow needs from "the network", as one small interface.

The flow (flow.py) never opens sockets itself. It asks a Network object.
 * SimulatedNetwork (below) pretends, for `demo --interactive` and for tests.
 * The real network (coming in milestones 3 and 4) will use real sockets.

This is called "dependency injection": we hand the flow the thing it depends
on, instead of letting it reach out to the real world itself. It is the main
reason the tests can run without ever touching a real network.
"""

from __future__ import annotations

from typing import Protocol

from unplug_test.demo import demo_run
from unplug_test.models import Device, TestRun
from unplug_test.netinfo import RangeError


class Network(Protocol):
    simulated: bool

    def propose_range(self) -> str:
        """The private address range we would like to scan, e.g. '192.168.1.0/24'."""

    def check_range(self, scan_range: str) -> str:
        """Return the normalized range if allowed, else raise netinfo.RangeError."""

    def gateway_ip(self) -> str | None:
        """The router's address, if known."""

    def discover(self, scan_range: str) -> list[Device]:
        """Find devices. Returns them with only ip, mac and hostname filled in."""

    def is_reachable(self, device: Device) -> bool | None:
        """A safe, read-only check. None means 'could not check'."""

    def internet_up(self) -> bool: ...

    def lan_up(self) -> bool: ...


class SimulatedNetwork:
    """A fake home network. Nothing here touches a real network."""

    simulated = True

    def __init__(self, home: TestRun | None = None) -> None:
        self.home = home or demo_run()
        self.internet = True  # flipped by the demo, or directly by tests
        self.lan = True
        self.gateway: str | None = None

    def propose_range(self) -> str:
        return "192.168.1.0/24"

    def check_range(self, scan_range: str) -> str:
        if scan_range.strip() != self.propose_range():
            raise RangeError("The simulated home only has 192.168.1.0/24.")
        return scan_range.strip()

    def gateway_ip(self) -> str | None:
        return self.gateway

    def discover(self, scan_range: str) -> list[Device]:
        # Return NEW Device objects with only what a scan could really see:
        # no names, no types, no answers.
        return [
            Device(id=d.id, ip=d.ip, mac=d.mac, hostname=d.hostname) for d in self.home.devices
        ]

    def _home_device(self, device: Device) -> Device | None:
        return next((d for d in self.home.devices if d.id == device.id), None)

    def is_reachable(self, device: Device) -> bool | None:
        if not self.lan:
            return False
        original = self._home_device(device)
        if original is None:
            return None
        phase = original.baseline if self.internet else original.offline
        return phase.reachable if phase.reachable is not None else True

    def internet_up(self) -> bool:
        return self.internet and self.lan

    def lan_up(self) -> bool:
        return self.lan

    def hint(self, device: Device, offline: bool) -> str:
        """What 'happens' to this demo device, so demo users know what to answer."""
        original = self._home_device(device)
        if original is None:
            return ""
        phase = original.offline if offline else original.baseline
        if phase.answer is None:
            return ""
        text = f"In this simulated home, the answer is '{phase.answer.value}'."
        if offline and phase.note:
            text += f" ({phase.note})"
        return text
