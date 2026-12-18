"""The guided test, step by step, with saving after every answer.

How resuming works:
 * `progress.step` records the LAST step that was fully completed.
 * Inside a step, each device remembers what was already asked (an answer
   that is not None, or `reviewed=True`). On resume we skip those.
 * We save after every single answer. So Ctrl-C, a closed lid or a crash
   loses at most the question that was on screen.

The flow only talks to a Network and a Prompter (see network.py and
prompts.py). It never touches sockets or input() directly, which is why the
tests can drive it end to end.
"""

from __future__ import annotations

import ipaddress
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from unplug_test import guidance
from unplug_test.models import Answer, Device, DeviceType
from unplug_test.netinfo import RangeError, is_randomized_mac
from unplug_test.network import Network
from unplug_test.outputs import write_reports
from unplug_test.prompts import Prompter
from unplug_test.report_text import render_summary
from unplug_test.safety import BEFORE_YOU_START, is_safety_critical
from unplug_test.sanitize import clean_text
from unplug_test.state import Progress, Step, save


class StopTest(Exception):
    """The user chose to stop. Progress is already saved."""


_ANSWER_KEYS = {
    "w": Answer.WORKS,
    "r": Answer.REDUCED,
    "n": Answer.BROKEN,
    "u": Answer.UNSURE,
    "s": Answer.SKIPPED,
}
_ANSWER_MENU = (
    "  [w] works fully   [r] works, but fewer features   [n] does not work\n"
    "  [u] not sure      [s] skip this device"
)
_TYPES = [t for t in DeviceType]


class Flow:
    def __init__(
        self,
        progress: Progress,
        state_path: Path,
        network: Network,
        prompter: Prompter,
        out_dir: Path,
        report_suffix: str = "",
        now: Callable[[], datetime] = datetime.now,
        on_unplugged: Callable[[], None] | None = None,
        on_reconnected: Callable[[], None] | None = None,
        hint: Callable[[Device, bool], str] | None = None,
    ) -> None:
        self.p = progress
        self.state_path = state_path
        self.net = network
        self.ui = prompter
        self.out_dir = out_dir
        self.report_suffix = report_suffix
        self.now = now
        # Hooks used only by the demo, so the simulated internet "goes down"
        # when the user says they unplugged it.
        self.on_unplugged = on_unplugged or (lambda: None)
        self.on_reconnected = on_reconnected or (lambda: None)
        self.hint = hint

    # ------------------------------------------------------------ helpers

    def save(self) -> None:
        save(self.p, self.state_path)

    def finish_step(self, step: Step) -> None:
        self.p.step = step
        self.save()

    def yes_no(self, question: str, default: bool) -> bool:
        suffix = "[Y/n]" if default else "[y/N]"
        while True:
            reply = self.ui.ask(f"{question} {suffix}").lower()
            if reply == "":
                return default
            if reply in ("y", "yes"):
                return True
            if reply in ("n", "no"):
                return False
            self.ui.say("Please answer y or n.")

    def wait_or_stop(self, question: str) -> None:
        reply = self.ui.ask(f"{question} (Enter = check again, q = stop and save)").lower()
        if reply in ("q", "quit"):
            raise StopTest

    @property
    def included(self) -> list[Device]:
        return [d for d in self.p.run.devices if not d.excluded]

    # ------------------------------------------------------------ the steps

    def run(self) -> None:
        steps = [
            (Step.SCANNED, self.step_scan),
            (Step.CONFIGURED, self.step_configure),
            (Step.BASELINE_DONE, self.step_baseline),
            (Step.UNPLUGGED, self.step_unplug),
            (Step.OFFLINE_DONE, self.step_offline),
            (Step.RECONNECTED, self.step_reconnect),
            (Step.DONE, self.step_report),
        ]
        for step, action in steps:
            if not self.p.step.at_least(step):
                action()
                self.finish_step(step)

    def step_scan(self) -> None:
        self.ui.say(BEFORE_YOU_START)
        if not self.yes_no("Have you read this, and do you want to continue?", default=True):
            raise StopTest
        scan_range = self.net.propose_range()
        self.ui.say("\nSTEP 1 - SCAN")
        while True:
            self.ui.say(f"I will look for devices in {scan_range}, your private home network.")
            reply = self.ui.ask("Scan this range? [Y/n, or type a different range]").strip()
            if reply.lower() in ("", "y", "yes"):
                break
            if reply.lower() in ("n", "no"):
                raise StopTest
            try:
                scan_range = self.net.check_range(reply)
            except RangeError as error:
                self.ui.say(f"Cannot use that range: {error}")
        self.p.scan_range = scan_range
        self.p.run.devices = self.net.discover(scan_range)
        self.ui.say(f"Found {len(self.p.run.devices)} devices.")
        self.add_missing_devices()

    def add_missing_devices(self) -> None:
        """Let the user add devices the scan missed, by IP address."""
        network = ipaddress.ip_network(self.p.scan_range, strict=False)
        devices = self.p.run.devices
        while True:
            reply = self.ui.ask(
                "Missing a device? Type its IP address (shown in its app or your router), "
                "or press Enter to continue:"
            ).strip()
            if not reply:
                return
            try:
                ip = ipaddress.ip_address(reply)
            except ValueError:
                self.ui.say(f"'{clean_text(reply)}' is not an IP address, e.g. 192.168.1.42.")
                continue
            if ip not in network:
                self.ui.say(f"{ip} is not in the scanned range {network}.")
                continue
            if any(d.ip == str(ip) for d in devices):
                self.ui.say(f"{ip} is already in the list.")
                continue
            used = {d.id for d in devices}
            number = len(devices) + 1
            while f"d{number:02d}" in used:
                number += 1
            devices.append(Device(id=f"d{number:02d}", ip=str(ip)))
            self.ui.say(f"Added {ip}.")

    def step_configure(self) -> None:
        devices = self.p.run.devices
        self.ui.say("\nSTEP 2 - NAME YOUR DEVICES")
        self.ui.say("Press Enter to accept the suggestion in [brackets].")
        for number, device in enumerate(devices, start=1):
            if device.reviewed:
                continue
            seen_as = clean_text(device.hostname) or "no name"
            self.ui.say(f"\nDevice {number} of {len(devices)}: {device.ip} (network name: {seen_as})")
            is_router = bool(device.ip) and device.ip == self.net.gateway_ip()
            if is_router:
                self.ui.say("  This is your ROUTER. It is usually left out: it is the box you unplug.")
            elif not self.net.simulated and is_randomized_mac(device.mac):
                self.ui.say("  It uses a private (randomized) MAC address: often a phone or laptop.")
            suggestion = clean_text(device.hostname) or f"Device {number}"
            device.name = clean_text(self.ui.ask(f"  Name [{suggestion}]:")) or suggestion
            device.device_type = self.ask_type()
            if is_safety_critical(device.device_type):
                device.excluded = True
                self.ui.say("  Safety-critical device: excluded from the test, for your safety.")
            else:
                default = device.device_type is not DeviceType.COMPUTER and not is_router
                device.excluded = not self.yes_no("  Include it in the test?", default=default)
            device.reviewed = True
            self.save()

    def ask_type(self) -> DeviceType:
        cells = [f"{i:>2}) {t.label:<22}" for i, t in enumerate(_TYPES, start=1)]
        self.ui.say("  Type:")
        for row in range(0, len(cells), 3):  # three columns
            self.ui.say("   " + "".join(cells[row:row + 3]).rstrip())
        while True:
            reply = self.ui.ask(f"  Type number [{len(_TYPES)}]:")
            if reply == "":
                return DeviceType.OTHER
            if reply.isdigit() and 1 <= int(reply) <= len(_TYPES):
                return _TYPES[int(reply) - 1]
            self.ui.say(f"  Please type a number from 1 to {len(_TYPES)}.")

    def check_devices(self, offline: bool) -> None:
        """Ask about every included device that has no answer yet in this phase."""
        todo = [d for d in self.included if (d.offline if offline else d.baseline).answer is None]
        if not todo:
            return
        for device in todo:
            phase = device.offline if offline else device.baseline
            reachable = self.net.is_reachable(device)
            phase.reachable = reachable
            status = {True: "answers on your network", False: "does NOT answer on your network",
                      None: "could not be checked"}[reachable]
            how = guidance.MAIN_FUNCTION.get(device.device_type, guidance.MAIN_FUNCTION[DeviceType.OTHER])
            self.ui.say(f"\n{clean_text(device.display_name)} ({device.device_type.label})")
            self.ui.say(f"  Network check: {status}. (That alone does not prove it works.)")
            self.ui.say(f"  Please {how}.")
            if self.hint:
                hint = self.hint(device, offline)
                if hint:
                    self.ui.say(f"  [SIMULATED] {hint}")
            self.ui.say(_ANSWER_MENU)
            while True:
                key = self.ui.ask("  Does its MAIN function work?").lower()[:1]
                if key in _ANSWER_KEYS:
                    break
                self.ui.say("  Please type w, r, n, u or s.")
            phase.answer = _ANSWER_KEYS[key]
            if phase.answer is not Answer.SKIPPED:
                phase.note = clean_text(self.ui.ask("  Anything to note? (Enter to skip)"), 200)
            self.save()

    def step_baseline(self) -> None:
        self.ui.say("\nSTEP 3 - BASELINE (internet ON)")
        while not self.net.internet_up():
            self.ui.say("The internet seems to be down already. The baseline needs it ON.")
            self.wait_or_stop("Fix the connection, then continue.")
        self.check_devices(offline=False)

    def confirm_offline(self) -> None:
        """Loop until the internet is down AND the local network is up."""
        while True:
            lan, internet = self.net.lan_up(), self.net.internet_up()
            if lan and not internet:
                return
            self.ui.say(guidance.LAN_DOWN if not lan else guidance.INTERNET_STILL_UP)
            self.wait_or_stop("When it is fixed,")

    def step_unplug(self) -> None:
        self.ui.say("\n" + guidance.UNPLUG_INSTRUCTIONS)
        reply = self.ui.ask("\nPress Enter when the internet is unplugged (q = stop and save).")
        if reply.lower() in ("q", "quit"):
            raise StopTest
        self.on_unplugged()
        self.confirm_offline()
        self.ui.say(guidance.WAIT_FOR_DEVICES)

    def step_offline(self) -> None:
        self.ui.say("\nSTEP 5 - CHECK AGAIN (internet OFF)")
        # Always re-check: after a resume, the internet may have come back.
        self.confirm_offline()
        self.check_devices(offline=True)

    def step_reconnect(self) -> None:
        self.ui.say("\n" + guidance.RECONNECT_INSTRUCTIONS)
        self.ui.ask("Press Enter when you have reconnected it.")
        self.on_reconnected()
        while not self.net.internet_up():
            self.ui.say(guidance.RECONNECT_HELP)
            reply = self.ui.ask("Enter = check again, s = skip this check and write the report").lower()
            if reply == "s":
                self.ui.say("OK. Please make sure your internet is back after this.")
                return
        self.ui.say("Confirmed: the internet is back.")

    def step_report(self) -> None:
        self.ui.say("\nSTEP 7 - RESULTS\n")
        self.ui.say(render_summary(self.p.run))
        report, card = write_reports(self.p.run, self.out_dir, self.report_suffix, self.now())
        self.ui.say(f"\nFull report (private): {report.resolve()}")
        self.ui.say(f"Shareable card:        {card.resolve()}")
