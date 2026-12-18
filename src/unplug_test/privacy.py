"""Building the shareable score card, with privacy by construction.

Instead of taking the full device list and trying to REMOVE private fields
(easy to forget one), we build a brand-new, small object that only CONTAINS
safe fields. This is called an "allow-list": anything not explicitly copied
cannot leak. IP addresses, MAC addresses, hostnames and the names you gave
your devices are never copied.
"""

from __future__ import annotations

from dataclasses import dataclass

from unplug_test.models import TestRun, Verdict
from unplug_test.scoring import Score, assess, score


@dataclass(frozen=True)
class CardRow:
    type_label: str  # generic, e.g. "Smart plug" - from OUR list, never from the device
    verdict: Verdict


@dataclass(frozen=True)
class ShareCard:
    score: Score
    rows: tuple[CardRow, ...]
    simulated: bool
    date: str  # date only (YYYY-MM-DD): the time of day is not needed


_ORDER = {Verdict.SURVIVES: 0, Verdict.PARTIAL: 1, Verdict.FAILS: 2, Verdict.UNKNOWN: 3}


def build_share_card(run: TestRun, date: str) -> ShareCard:
    rows = [
        CardRow(type_label=device.device_type.label, verdict=assess(device).verdict)
        for device in run.devices
        if not device.excluded
    ]
    rows.sort(key=lambda row: (_ORDER[row.verdict], row.type_label))
    return ShareCard(
        score=score(run.devices),
        rows=tuple(rows),
        simulated=run.simulated,
        date=date[:10],
    )
