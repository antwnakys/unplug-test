"""Simple, generic advice per device.

Deliberately general: we do NOT know which model a device is, and we never
claim model-specific facts (support end dates, local APIs, firmware). When a
suggestion depends on the model, the text says "check" rather than promising.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from unplug_test.models import DeviceType, Verdict


class Action(str, Enum):
    KEEP = "Keep"
    ISOLATE = "Isolate"
    LOCAL_CONTROL = "Look for local control"
    REPLACE = "Consider replacing"
    RETEST = "Re-test"


@dataclass(frozen=True)
class Advice:
    action: Action
    text: str


# Devices with cameras or microphones that rely on a cloud are worth keeping
# on a separate network (a "guest" or "IoT" Wi-Fi), so a problem with them
# cannot easily reach your computers.
_HAS_CAMERA_OR_MIC = frozenset({DeviceType.CAMERA, DeviceType.SPEAKER, DeviceType.TV})


def advise(verdict: Verdict, device_type: DeviceType) -> Advice:
    if verdict is Verdict.SURVIVES:
        return Advice(
            Action.KEEP,
            "It survived this test. Re-test after big firmware or app updates, "
            "because a vendor can change how a device works.",
        )
    if verdict is Verdict.PARTIAL:
        return Advice(
            Action.LOCAL_CONTROL,
            "The main function survived. Check the manual or settings for a local "
            "control option (for example a local app mode or a standard like Matter) "
            "to recover the missing features. We cannot tell if your model has one.",
        )
    if verdict is Verdict.FAILS:
        if device_type in _HAS_CAMERA_OR_MIC:
            return Advice(
                Action.ISOLATE,
                "It depends on the internet. Consider moving it to a separate guest or "
                "IoT Wi-Fi network, and check whether it offers local storage or local "
                "control. If it has neither, plan for a replacement.",
            )
        return Advice(
            Action.REPLACE,
            "It depends on the internet. First check for a local control option; if "
            "there is none, consider replacing it with a device that is advertised to "
            "work locally, before you rely on it.",
        )
    return Advice(
        Action.RETEST,
        "We could not get a clear result. Try the test again, and check the main "
        "function carefully in both phases.",
    )
