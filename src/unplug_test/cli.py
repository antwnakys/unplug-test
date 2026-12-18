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
from unplug_test import netinfo
from unplug_test.flow import Flow, StopTest
from unplug_test.models import TestRun
from unplug_test.netinfo import RangeError
from unplug_test.network import SimulatedNetwork
from unplug_test.outputs import write_reports
from unplug_test.prompts import ConsolePrompter, Prompter
from unplug_test.realnet import RealNetwork
from unplug_test.report_text import render_summary
from unplug_test.sanitize import clean_text
from unplug_test.scan import ScanTools, scan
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


def drive(ui: Prompter, state_path: Path, simulated: bool, fresh: bool, build_flow) -> int:
    """Shared by `run` and `demo --interactive`: load or start, run, handle stops."""
    progress = None
    try:
        progress = start_or_resume(state_path, simulated=simulated, ui=ui, fresh=fresh)
        if progress is None:
            return 0
        build_flow(progress).run()
        return 0
    except StateError as error:
        ui.say(f"Could not read the saved test: {error}")
        ui.say("Use --fresh to start a new one (the old file will be overwritten).")
        return 1
    except RangeError as error:
        ui.say(f"Cannot start: {error}")
        return 1
    except (StopTest, KeyboardInterrupt, EOFError):
        ui.say(f"\nStopped. Your progress is saved in {state_path}.")
        ui.say("Run the same command again to continue where you left off.")
        maybe_unplugged = progress is not None and progress.step.at_least(
            Step.BASELINE_DONE) and not progress.step.at_least(Step.RECONNECTED)
        if maybe_unplugged and not simulated:
            ui.say("IMPORTANT: if your internet is still unplugged, plug it back in now.")
        return 130


def run_demo_interactive(args: argparse.Namespace, ui: Prompter) -> int:
    state_path = Path(args.state) if args.state else DEMO_STATE
    ui.say("*** SIMULATED DEMO - no real network is scanned, nothing needs unplugging ***\n")

    def build_flow(progress: Progress) -> Flow:
        net = SimulatedNetwork()
        # On resume between "unplugged" and "reconnected", the fake internet is down.
        net.internet = not (progress.step.at_least(Step.UNPLUGGED)
                            and not progress.step.at_least(Step.RECONNECTED))

        def unplug() -> None:
            net.internet = False

        def reconnect() -> None:
            net.internet = True

        return Flow(progress, state_path, net, ui, out_dir=Path(args.out),
                    report_suffix="-demo", on_unplugged=unplug,
                    on_reconnected=reconnect, hint=net.hint)

    return drive(ui, state_path, simulated=True, fresh=args.fresh, build_flow=build_flow)


def cmd_run(args: argparse.Namespace) -> int:
    return run_real(args, ConsolePrompter())


def run_real(args: argparse.Namespace, ui: Prompter, network_factory=RealNetwork) -> int:
    state_path = Path(args.state)

    def build_flow(progress: Progress) -> Flow:
        net = network_factory(say=ui.say)  # raises RangeError if not on a network
        return Flow(progress, state_path, net, ui, out_dir=Path(args.out))

    return drive(ui, state_path, simulated=False, fresh=args.fresh, build_flow=build_flow)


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


def cmd_scan(args: argparse.Namespace) -> int:
    return run_scan_command(args, ConsolePrompter())


def run_scan_command(
    args: argparse.Namespace,
    ui: Prompter,
    own_ip_fn=netinfo.local_ip,
    tools: ScanTools | None = None,
) -> int:
    """Show the range, ask for confirmation, scan, list devices. Saves nothing."""
    try:
        own_ip = own_ip_fn()
        scan_range = args.range or netinfo.propose_range(own_ip)
        network = netinfo.validate_range(scan_range, own_ip)
    except netinfo.RangeError as error:
        ui.say(f"Cannot scan: {error}")
        return 1
    ui.say(f"This computer: {own_ip}")
    ui.say(f"Range to scan: {network} ({network.num_addresses} addresses, your private home network)")
    ui.say("What happens: a short, read-only connection attempt to each address, plus")
    ui.say("standard name questions (mDNS, SSDP, reverse DNS). No logins, no changes.")
    try:
        reply = ui.ask("Scan this range? [y/N]").strip().lower()
    except (KeyboardInterrupt, EOFError):
        reply = ""
    if reply not in ("y", "yes"):
        ui.say("Nothing scanned.")
        return 0
    devices = scan(network, own_ip, tools, say=ui.say)
    ui.say(f"\nFound {len(devices)} devices:\n")
    ui.say(f"  {'IP ADDRESS':<16} {'MAC ADDRESS':<18} NAME")
    for d in devices:
        note = "  (private MAC: often a phone or laptop)" if netinfo.is_randomized_mac(d.mac) else ""
        ui.say(f"  {d.ip:<16} {d.mac or '?':<18} {clean_text(d.hostname) or '-'}{note}")
    ui.say("\nQuiet devices may be missing: some only answer when they are in use.")
    return 0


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

    scan_p = sub.add_parser("scan", help="find devices on your local network (read-only)")
    scan_p.add_argument("--range", default="",
                        help="private range to scan, e.g. 192.168.1.0/24 (default: your /24)")
    scan_p.set_defaults(func=cmd_scan)

    run_p = sub.add_parser("run", help="run the full internet-outage test on your home")
    run_p.add_argument("--out", default=".", help="folder for the report files (default: here)")
    run_p.add_argument("--state", default=str(DEFAULT_STATE),
                       help=f"progress file (default: {DEFAULT_STATE})")
    run_p.add_argument("--fresh", action="store_true", help="ignore saved progress, start over")
    run_p.set_defaults(func=cmd_run)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except BrokenPipeError:
        # Happens when output is piped into a command that stops reading early,
        # like `unplug-test demo | head`. Not an error worth a traceback.
        return 0
