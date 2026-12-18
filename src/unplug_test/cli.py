"""The command line: `unplug-test demo | scan | run | report`.

argparse is Python's built-in tool for reading command-line options, so we
need no extra library. Each command is a small function that returns an exit
code: 0 means success, anything else means a problem.
"""

from __future__ import annotations

import argparse
import webbrowser
from datetime import datetime
from pathlib import Path

from unplug_test import __version__
from unplug_test.demo import demo_run
from unplug_test.models import TestRun
from unplug_test.privacy import build_share_card
from unplug_test.report_html import render_card_svg, render_report
from unplug_test.report_text import render_summary


def write_reports(run: TestRun, out_dir: Path, suffix: str, now: datetime) -> tuple[Path, Path]:
    """Write the private HTML report and the shareable SVG card. Return both paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = now.strftime("%Y-%m-%d %H:%M")
    card = build_share_card(run, date=now.strftime("%Y-%m-%d"))

    report_path = out_dir / f"unplug-report{suffix}.html"
    card_path = out_dir / f"unplug-card{suffix}.svg"
    # Always say encoding="utf-8": otherwise Windows may pick a different one.
    report_path.write_text(render_report(run, card, generated_at=stamp), encoding="utf-8")
    card_path.write_text(render_card_svg(card), encoding="utf-8")
    return report_path, card_path


def cmd_demo(args: argparse.Namespace) -> int:
    now = datetime.now()
    run = demo_run(started_at=now.isoformat(timespec="minutes"))
    print(render_summary(run))
    report_path, card_path = write_reports(run, Path(args.out), "-demo", now)
    print()
    print(f"Full report (private): {report_path.resolve()}")
    print(f"Shareable card:        {card_path.resolve()}")
    if args.open:
        webbrowser.open(report_path.resolve().as_uri())
    return 0


def cmd_not_ready(args: argparse.Namespace) -> int:
    print(f"`unplug-test {args.command}` is not built yet. Try `unplug-test demo`.")
    return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="unplug-test",
        description="Find out which smart home devices keep working when the internet is down.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="try the tool on a simulated home (no network needed)")
    demo.add_argument("--out", default=".", help="folder for the report files (default: here)")
    demo.add_argument("--open", action="store_true", help="open the report in your browser")
    demo.set_defaults(func=cmd_demo)

    for name, help_text in (
        ("scan", "find devices on your local network (coming soon)"),
        ("run", "run the full internet-outage test (coming soon)"),
        ("report", "rebuild the report from a saved test (coming soon)"),
    ):
        sub.add_parser(name, help=help_text).set_defaults(func=cmd_not_ready)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)
