"""The summary printed in the terminal.

Uses plain ASCII characters only, because some Windows terminals cannot show
symbols like checkmarks and would crash or print garbage.
"""

from __future__ import annotations

from unplug_test.advice import advise
from unplug_test.models import TestRun, Verdict
from unplug_test.sanitize import clean_text
from unplug_test.scoring import assess, score

SHORT_OUTAGE_NOTE = (
    "Note: this was a short outage. A vendor shutting down its cloud for good can\n"
    "behave differently (for example after a device restarts or its login expires).\n"
    "A device that 'survived this test' is not guaranteed to work forever."
)


def render_summary(run: TestRun) -> str:
    lines: list[str] = []
    if run.simulated:
        lines += ["*** SIMULATED RESULTS - demo home, no real devices were tested ***", ""]

    s = score(run.devices)
    lines.append(s.headline.upper())
    lines.append(
        f"  survives {s.survives} | partial {s.partial} | fails {s.fails}"
        f" | unknown {s.unknown} (not counted) | excluded {s.excluded}"
    )
    lines.append("")

    name_width = 24
    lines.append(f"  {'RESULT':<9} {'DEVICE':<{name_width}} {'TYPE':<20} ADVICE")
    lines.append("  " + "-" * 74)
    order = [Verdict.SURVIVES, Verdict.PARTIAL, Verdict.FAILS, Verdict.UNKNOWN]
    tested = [d for d in run.devices if not d.excluded]
    tested.sort(key=lambda d: order.index(assess(d).verdict))
    for device in tested:
        verdict = assess(device).verdict
        # Device names may come from the network: clean them before printing.
        name = clean_text(device.display_name, max_length=name_width)
        type_label = device.device_type.label[:20]
        action = advise(verdict, device.device_type).action.value
        lines.append(f"  {verdict.value:<9} {name:<{name_width}} {type_label:<20} {action}")

    excluded = [d for d in run.devices if d.excluded]
    if excluded:
        names = ", ".join(clean_text(d.display_name, max_length=24) for d in excluded)
        lines += ["", f"  Excluded (not tested): {names}"]

    lines += ["", SHORT_OUTAGE_NOTE]
    return "\n".join(lines)
