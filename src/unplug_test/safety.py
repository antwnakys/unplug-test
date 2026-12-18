"""Safety rules and warnings.

Unplugging the internet affects EVERY device in the home at once, not only the
ones we test. So the warnings below are about the outage itself, not only
about which devices we ask questions about.
"""

from __future__ import annotations

from unplug_test.models import DeviceType

# Device types we never test and always exclude, because a failure could hurt
# someone. The user is told why.
SAFETY_CRITICAL = frozenset(
    {
        DeviceType.ALARM,
        DeviceType.LOCK,
        DeviceType.SMOKE_CO,
        DeviceType.HEATING,
        DeviceType.MEDICAL,
    }
)

BEFORE_YOU_START = """\
BEFORE YOU START - please read
 * Do not use this tool to test alarms, locks, medical devices, smoke or CO
   detectors, heating, or anything safety-critical. They are excluded
   automatically if you choose one of those types.
 * The internet will be off for the WHOLE home during the test, typically
   5 to 15 minutes. Anything that depends on it may stop, including alarm
   monitoring, and internet phone lines (VoIP), which can mean no emergency
   calls. Pick a time when that is acceptable, and keep a mobile phone at hand.
 * This tool only reads. It never logs in to, changes or attacks any device.
 * To check whether the internet is up, it briefly connects to 1.1.1.1,
   8.8.8.8 and 9.9.9.9 (public DNS services) and sends no data. Nothing else
   ever leaves your network: no telemetry, no uploads.
"""


def is_safety_critical(device_type: DeviceType) -> bool:
    return device_type in SAFETY_CRITICAL
