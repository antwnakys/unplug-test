"""Saving and loading test progress, so an interrupted test can resume.

Two ideas worth learning here:

1. ATOMIC WRITES. If the laptop dies halfway through writing a file, you can
   end up with half a file. So we write to a temporary file next to it first,
   then use os.replace() to swap it in. On every major OS that swap happens
   all at once: you either get the old file or the new one, never a mix.

2. VALIDATE WHAT YOU LOAD. A saved file can be old, edited by hand or damaged.
   We check every field and raise one clear StateError instead of crashing
   somewhere later with a confusing message.

The state file contains your IP and MAC addresses and device names. It stays
on your computer; nothing is ever uploaded.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from unplug_test.models import Answer, Device, DeviceType, PhaseResult, TestRun

FORMAT = "unplug-test-state"
VERSION = 1
DEFAULT_DIR = Path(".unplug-test")
DEFAULT_STATE = DEFAULT_DIR / "state.json"
DEMO_STATE = DEFAULT_DIR / "demo-state.json"


class Step(str, Enum):
    """The LAST completed step. The flow continues with the next one."""

    NEW = "new"
    SCANNED = "scanned"  # 1. devices found
    CONFIGURED = "configured"  # 2. named, typed, excluded
    BASELINE_DONE = "baseline_done"  # 3. checked with internet on
    UNPLUGGED = "unplugged"  # 4. internet confirmed down, LAN up
    OFFLINE_DONE = "offline_done"  # 5. checked with internet off
    RECONNECTED = "reconnected"  # 6. internet back
    DONE = "done"  # 7. report written

    def at_least(self, other: "Step") -> bool:
        order = list(Step)
        return order.index(self) >= order.index(other)


@dataclass
class Progress:
    run: TestRun
    step: Step = Step.NEW
    scan_range: str = ""


class StateError(Exception):
    """The saved state file could not be read."""


# ------------------------------------------------------------------ writing


def _phase_to_dict(phase: PhaseResult) -> dict:
    return {
        "reachable": phase.reachable,
        "answer": phase.answer.value if phase.answer else None,
        "note": phase.note,
    }


def _device_to_dict(d: Device) -> dict:
    return {
        "id": d.id,
        "ip": d.ip,
        "mac": d.mac,
        "hostname": d.hostname,
        "name": d.name,
        "device_type": d.device_type.value,
        "excluded": d.excluded,
        "reviewed": d.reviewed,
        "baseline": _phase_to_dict(d.baseline),
        "offline": _phase_to_dict(d.offline),
    }


def to_dict(progress: Progress) -> dict:
    return {
        "format": FORMAT,
        "version": VERSION,
        "step": progress.step.value,
        "simulated": progress.run.simulated,
        "started_at": progress.run.started_at,
        "scan_range": progress.scan_range,
        "devices": [_device_to_dict(d) for d in progress.run.devices],
    }


def save(progress: Progress, path: Path) -> None:
    """Write the state atomically (see the module docstring)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(to_dict(progress), indent=2, ensure_ascii=False)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=".state-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())  # make sure the bytes really reached the disk
        os.replace(tmp_name, path)
    except BaseException:
        # Clean up the temporary file if anything went wrong, even Ctrl-C.
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


# ------------------------------------------------------------------ reading


def _need(data: dict, key: str, kind: type | tuple[type, ...]):
    if key not in data:
        raise StateError(f"missing field '{key}'")
    value = data[key]
    if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):
        raise StateError(f"field '{key}' has the wrong type")
    return value


def _enum(enum_cls, value, field_name: str):
    try:
        return enum_cls(value)
    except ValueError:
        raise StateError(f"field '{field_name}' has an unknown value: {value!r}") from None


def _phase_from_dict(data: object) -> PhaseResult:
    if not isinstance(data, dict):
        raise StateError("a phase result is not an object")
    reachable = data.get("reachable")
    if reachable is not None and not isinstance(reachable, bool):
        raise StateError("field 'reachable' has the wrong type")
    answer = data.get("answer")
    return PhaseResult(
        reachable=reachable,
        answer=None if answer is None else _enum(Answer, answer, "answer"),
        note=_need(data, "note", str),
    )


def _device_from_dict(data: object) -> Device:
    if not isinstance(data, dict):
        raise StateError("a device is not an object")
    return Device(
        id=_need(data, "id", str),
        ip=_need(data, "ip", str),
        mac=_need(data, "mac", str),
        hostname=_need(data, "hostname", str),
        name=_need(data, "name", str),
        device_type=_enum(DeviceType, _need(data, "device_type", str), "device_type"),
        excluded=_need(data, "excluded", bool),
        reviewed=_need(data, "reviewed", bool),
        baseline=_phase_from_dict(data.get("baseline")),
        offline=_phase_from_dict(data.get("offline")),
    )


def from_dict(data: object) -> Progress:
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise StateError("this is not an unplug-test state file")
    if data.get("version") != VERSION:
        raise StateError(f"unsupported state version: {data.get('version')!r}")
    devices = [_device_from_dict(d) for d in _need(data, "devices", list)]
    ids = [d.id for d in devices]
    if len(ids) != len(set(ids)):
        raise StateError("two devices have the same id")
    run = TestRun(
        devices=devices,
        simulated=_need(data, "simulated", bool),
        started_at=_need(data, "started_at", str),
    )
    return Progress(
        run=run,
        step=_enum(Step, _need(data, "step", str), "step"),
        scan_range=_need(data, "scan_range", str),
    )


def load(path: Path) -> Progress:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise StateError(f"no saved test found at {path}") from None
    except OSError as error:
        raise StateError(f"could not read {path}: {error}") from None
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise StateError(f"{path} is damaged (not valid JSON: {error})") from None
    return from_dict(data)
