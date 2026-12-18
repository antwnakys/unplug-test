"""The data the whole tool passes around.

These are plain "dataclasses": simple containers with named fields and no
network code. Keeping data separate from behaviour means scanning, testing,
scoring and reporting can each be tested on their own.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Verdict(str, Enum):
    """The final result for one device."""

    SURVIVES = "SURVIVES"  # main function works offline
    PARTIAL = "PARTIAL"  # main function works, with fewer features
    FAILS = "FAILS"  # worked with internet, not without
    UNKNOWN = "UNKNOWN"  # not tested, unclear, or already broken in the baseline


class Answer(str, Enum):
    """What the user said when asked "does its main function work?"."""

    WORKS = "works"  # yes, fully
    REDUCED = "reduced"  # yes, but some features are missing
    BROKEN = "broken"  # no
    UNSURE = "unsure"  # the user could not tell
    SKIPPED = "skipped"  # the user chose not to check


class DeviceType(str, Enum):
    """Broad categories. Kept generic on purpose: no brands or models."""

    LIGHT = "light"
    PLUG = "plug"
    SPEAKER = "speaker"
    CAMERA = "camera"
    TV = "tv"
    HUB = "hub"
    VACUUM = "vacuum"
    SENSOR = "sensor"
    APPLIANCE = "appliance"
    MEDIA_SERVER = "media_server"
    COMPUTER = "computer"
    # Safety-critical types (see safety.py): never tested, always warned about.
    ALARM = "alarm"
    LOCK = "lock"
    SMOKE_CO = "smoke_co"
    HEATING = "heating"
    MEDICAL = "medical"
    OTHER = "other"

    @property
    def label(self) -> str:
        return _TYPE_LABELS[self]


_TYPE_LABELS = {
    DeviceType.LIGHT: "Smart light",
    DeviceType.PLUG: "Smart plug",
    DeviceType.SPEAKER: "Speaker / assistant",
    DeviceType.CAMERA: "Camera / doorbell",
    DeviceType.TV: "TV / streaming box",
    DeviceType.HUB: "Hub / bridge",
    DeviceType.VACUUM: "Robot vacuum",
    DeviceType.SENSOR: "Sensor",
    DeviceType.APPLIANCE: "Appliance",
    DeviceType.MEDIA_SERVER: "Media server / NAS",
    DeviceType.COMPUTER: "Computer / phone",
    DeviceType.ALARM: "Alarm system",
    DeviceType.LOCK: "Smart lock",
    DeviceType.SMOKE_CO: "Smoke / CO detector",
    DeviceType.HEATING: "Heating / thermostat",
    DeviceType.MEDICAL: "Medical device",
    DeviceType.OTHER: "Other device",
}


@dataclass
class PhaseResult:
    """What we learned about one device in one phase (baseline or offline)."""

    # Did a safe reachability check (e.g. a TCP connection) succeed?
    # None means "not checked". This is evidence only, never the verdict.
    reachable: bool | None = None
    # The user's answer about the device's main function.
    answer: Answer | None = None
    # Optional free text from the user, e.g. "app works, voice doesn't".
    note: str = ""


@dataclass
class Device:
    """One device found on (or added to) the local network."""

    id: str  # stable id inside one test run, e.g. "d01"
    ip: str = ""  # private: never on the shareable card
    mac: str = ""  # private: never on the shareable card
    hostname: str = ""  # sent by the device itself: UNTRUSTED text
    name: str = ""  # chosen by the user: personal, never on the card
    device_type: DeviceType = DeviceType.OTHER
    excluded: bool = False  # the user chose not to test it
    reviewed: bool = False  # the user has named/typed it (used to resume step 2)
    baseline: PhaseResult = field(default_factory=PhaseResult)
    offline: PhaseResult = field(default_factory=PhaseResult)

    @property
    def display_name(self) -> str:
        """The best name we have, for the private report and the terminal."""
        return self.name or self.hostname or self.ip or self.id


@dataclass
class TestRun:
    """A complete (or partly complete) test of one home."""

    __test__ = False  # tells pytest this is not a test class, despite its name

    devices: list[Device]
    simulated: bool = False  # True for `unplug-test demo`
    started_at: str = ""  # ISO date-time text, e.g. "2026-12-18T10:30"
