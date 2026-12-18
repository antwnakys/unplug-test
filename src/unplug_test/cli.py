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
from unplug_test.flow import Flow, StopTest
from unplug_test.models import TestRun
from unplug_test.network import SimulatedNetwork
from unplug_test.outputs import write_reports
from unplug_test.prompts import ConsolePrompter, Prompter
from unplug_test.report_text import render_summary
from unplug_test.state import DEFAULT_STATE, DEMO_STATE, Progress, StateError, Step, load


def cmd_demo(args: argparse.Namespace) -> int:
    if args.interactive:
        return run_demo_interactive(args, ConsolePrompter())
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


def start_or_resume(
    state_path: Path, simulated: bool, ui: Prompter, fresh: bool
) -> Progress | None:
    """Load saved progress, or start a new test. None means "do nothing"."""
    new = Progress(
        run=TestRun(devices=[], simulated=simulated,
                    started_at=datetime.now().isoformat(timespec="minutes"))
    )
    if fresh or not state_path.exists():
        return new
    progress = load(state_path)  # may raise StateError: handled by the caller
    if progress.step is Step.DONE:
        ui.say(f"The test saved in {state_path} is finished.")
        return new if _yes(ui, "Start a new test? [y/N]") else None
    ui.say(f"Found an unfinished test from {progress.run.started_at} "
           f"(last finished step: {progress.step.value}).")
    if not _no(ui, "Continue it? [Y/n]"):
        return progress
    if _yes(ui, "Start over instead? This deletes the saved progress. [y/N]"):
        return new
    return None


def _yes(ui: Prompter, question: str) -> bool:
    return ui.ask(question).strip().lower() in ("y", "yes")


def _no(ui: Prompter, question: str) -> bool:
    return ui.ask(question).strip().lower() in ("n", "no")


def run_demo_interactive(args: argparse.Namespace, ui: Prompter) -> int:
    state_path = Path(args.state) if args.state else DEMO_STATE
    ui.say("*** SIMULATED DEMO - no real network is scanned, nothing needs unplugging ***\n")
    try:
        progress = start_or_resume(state_path, simulated=True, ui=ui, fresh=args.fresh)
        if progress is None:
            return 0
        net = SimulatedNetwork()
        # On resume between "unplugged" and "reconnected", the fake internet is down.
        net.internet = not (progress.step.at_least(Step.UNPLUGGED)
                            and not progress.step.at_least(Step.RECONNECTED))

        def unplug() -> None:
            net.internet = False

        def reconnect() -> None:
            net.internet = True

        flow = Flow(progress, state_path, net, ui, out_dir=Path(args.out),
                    report_suffix="-demo", on_unplugged=unplug,
                    on_reconnected=reconnect, hint=net.hint)
        flow.run()
        return 0
    except StateError as error:
        ui.say(f"Could not read the saved test: {error}")
        ui.say("Use --fresh to start a new one (the old file will be overwritten).")
        return 1
    except (StopTest, KeyboardInterrupt, EOFError):
        ui.say(f"\nStopped. Your progress is saved in {state_path}.")
        ui.say("Run the same command again to continue where you left off.")
        return 130


def cmd_report(args: argparse.Namespace) -> int:
    state_path = Path(args.state)
    try:
        progress = load(state_path)
    except StateError as error:
        print(f"Could not read the saved test: {error}")
        return 1
    complete = progress.step.at_least(Step.OFFLINE_DONE)
    suffix = "-demo" if progress.run.simulated else ""
    print(render_summary(progress.run))
    report, card = write_reports(progress.run, Path(args.out), suffix, datetime.now(),
                                 complete=complete)
    if not complete:
        print("\nNote: this test is not finished, so some devices are UNKNOWN.")
    print(f"\nFull report (private): {report.resolve()}")
    print(f"Shareable card:        {card.resolve()}")
    if args.open:
        webbrowser.open(report.resolve().as_uri())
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
    demo.add_argument("--interactive", action="store_true",
                      help="walk through every step of a real test, on the simulated home")
    demo.add_argument("--out", default=".", help="folder for the report files (default: here)")
    demo.add_argument("--open", action="store_true", help="open the report in your browser")
    demo.add_argument("--state", default="", help=f"progress file (default: {DEMO_STATE})")
    demo.add_argument("--fresh", action="store_true", help="ignore saved progress, start over")
    demo.set_defaults(func=cmd_demo)

    report = sub.add_parser("report", help="rebuild the report from a saved test")
    report.add_argument("--state", default=str(DEFAULT_STATE),
                        help=f"progress file (default: {DEFAULT_STATE}; demo: {DEMO_STATE})")
    report.add_argument("--out", default=".", help="folder for the report files (default: here)")
    report.add_argument("--open", action="store_true", help="open the report in your browser")
    report.set_defaults(func=cmd_report)

    for name, help_text in (
        ("scan", "find devices on your local network (coming soon)"),
        ("run", "run the full internet-outage test (coming soon)"),
    ):
        sub.add_parser(name, help=help_text).set_defaults(func=cmd_not_ready)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except BrokenPipeError:
        # Happens when output is piped into a command that stops reading early,
        # like `unplug-test demo | head`. Not an error worth a traceback.
        return 0
