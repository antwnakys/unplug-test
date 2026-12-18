"""Writing report files to disk (used by both `demo`, `run` and `report`)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from unplug_test.models import TestRun
from unplug_test.privacy import build_share_card
from unplug_test.report_html import render_card_svg, render_report


def write_reports(
    run: TestRun, out_dir: Path, suffix: str, now: datetime, complete: bool = True
) -> tuple[Path, Path]:
    """Write the private HTML report and the shareable SVG card. Return both paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    card = build_share_card(run, date=now.strftime("%Y-%m-%d"))
    report_path = out_dir / f"unplug-report{suffix}.html"
    card_path = out_dir / f"unplug-card{suffix}.svg"
    html_text = render_report(
        run, card, generated_at=now.strftime("%Y-%m-%d %H:%M"), complete=complete
    )
    # Always say encoding="utf-8": otherwise Windows may pick a different one.
    report_path.write_text(html_text, encoding="utf-8")
    card_path.write_text(render_card_svg(card), encoding="utf-8")
    return report_path, card_path
