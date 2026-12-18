"""Turning answers into verdicts and a score.

This module is pure logic: no network, no files, no printing. That makes it
easy to test every rule, and the rules are the heart of the tool.

The key rule: a device is only SURVIVES if the USER confirmed its main
function works offline. A successful ping or open port only proves the device
is reachable on the network, not that it does its job.
"""

from __future__ import annotations

from dataclasses import dataclass

from unplug_test.models import Answer, Device, Verdict


@dataclass(frozen=True)
class Assessment:
    verdict: Verdict
    reason: str  # one plain sentence explaining the verdict


def assess(device: Device) -> Assessment:
    """Decide the verdict for one (non-excluded) device."""
    base = device.baseline.answer
    off = device.offline.answer

    # 1. The baseline must show the device working. Otherwise an offline
    #    failure tells us nothing: it may have been broken all along.
    if base is None or base is Answer.SKIPPED:
        return Assessment(Verdict.UNKNOWN, "Not checked with the internet on.")
    if base in (Answer.BROKEN, Answer.UNSURE):
        return Assessment(
            Verdict.UNKNOWN,
            "Its main function did not clearly work even with the internet on.",
        )
    # A device with reduced features in the baseline still "worked".

    # 2. The offline phase decides.
    if off is None or off is Answer.SKIPPED:
        return Assessment(Verdict.UNKNOWN, "Not checked with the internet off.")
    if off is Answer.UNSURE:
        return Assessment(Verdict.UNKNOWN, "You were not sure whether it worked offline.")
    if off is Answer.BROKEN:
        if device.offline.reachable:
            return Assessment(
                Verdict.FAILS,
                "Still reachable on your network, but its main function stopped "
                "without the internet.",
            )
        return Assessment(Verdict.FAILS, "Its main function stopped without the internet.")
    if off is Answer.REDUCED:
        return Assessment(
            Verdict.PARTIAL, "Its main function worked offline, with fewer features."
        )

    # off is Answer.WORKS
    if base is Answer.REDUCED:
        # It never had all features, so "works" offline means "as before".
        return Assessment(Verdict.SURVIVES, "Worked offline as well as it did online.")
    if device.offline.reachable is False:
        # The user says it works, but our check could not reach it. We trust
        # the user's eyes (some devices ignore our checks), but say so.
        return Assessment(
            Verdict.SURVIVES,
            "You confirmed it worked offline (our network check could not reach it, "
            "which some devices are designed to ignore).",
        )
    return Assessment(Verdict.SURVIVES, "You confirmed its main function worked offline.")


@dataclass(frozen=True)
class Score:
    survives: int
    partial: int
    fails: int
    unknown: int
    excluded: int

    @property
    def tested(self) -> int:
        """Y in "X of Y": devices with a clear result. UNKNOWN is left out."""
        return self.survives + self.partial + self.fails

    @property
    def headline(self) -> str:
        if self.tested == 0:
            return "No devices were clearly tested yet"
        noun = "device" if self.tested == 1 else "devices"
        return f"{self.survives} of {self.tested} tested {noun} survived this test"


def score(devices: list[Device]) -> Score:
    """Count verdicts across all devices.

    Decision: X counts only SURVIVES. PARTIAL devices are shown next to it,
    because "works with fewer features" is not the same as "survives", and we
    prefer an honest, slightly lower number.
    Excluded devices are counted separately: the user decided they are not
    part of the test (e.g. their own laptop), so they are not "unknown".
    """
    counts = {verdict: 0 for verdict in Verdict}
    excluded = 0
    for device in devices:
        if device.excluded:
            excluded += 1
        else:
            counts[assess(device).verdict] += 1
    return Score(
        survives=counts[Verdict.SURVIVES],
        partial=counts[Verdict.PARTIAL],
        fails=counts[Verdict.FAILS],
        unknown=counts[Verdict.UNKNOWN],
        excluded=excluded,
    )
