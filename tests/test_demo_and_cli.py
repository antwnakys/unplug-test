from unplug_test.cli import main
from unplug_test.demo import demo_run
from unplug_test.scoring import score


def test_demo_home_score():
    s = score(demo_run().devices)
    assert (s.survives, s.partial, s.fails, s.unknown, s.excluded) == (4, 3, 3, 2, 3)
    assert s.headline == "4 of 10 tested devices survived this test"


def test_demo_safety_critical_devices_are_excluded():
    from unplug_test.safety import is_safety_critical

    for device in demo_run().devices:
        if is_safety_critical(device.device_type):
            assert device.excluded


def test_demo_command_writes_both_files(tmp_path, capsys):
    assert main(["demo", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "SIMULATED" in out
    assert "4 OF 10 TESTED DEVICES SURVIVED THIS TEST" in out
    assert (tmp_path / "unplug-report-demo.html").read_text(encoding="utf-8").startswith(
        "<!DOCTYPE html>"
    )
    assert (tmp_path / "unplug-card-demo.svg").read_text(encoding="utf-8").startswith("<svg")


def test_terminal_output_is_ascii(tmp_path, capsys):
    main(["demo", "--out", str(tmp_path)])
    summary = capsys.readouterr().out.split("Full report")[0]
    summary.encode("ascii")  # raises if a non-ASCII character sneaked in


def test_every_command_exists():
    from unplug_test.cli import build_parser

    for command in ("demo", "scan", "run", "report"):
        assert build_parser().parse_args([command]).command == command


# ---- interactive demo, resume prompts and the report command (Milestone 2)

import argparse

from unplug_test.cli import run_demo_interactive
from unplug_test.prompts import ScriptedPrompter
from unplug_test.state import DEMO_STATE, Step, load


def demo_args(tmp_path, fresh=False):
    return argparse.Namespace(state=str(tmp_path / "s.json"), fresh=fresh, out=str(tmp_path))


def test_interactive_demo_stops_and_resumes(tmp_path):
    ui = ScriptedPrompter(["", "", "", "My bridge"])  # then the script ends, like Ctrl-D
    assert run_demo_interactive(demo_args(tmp_path), ui) == 130
    assert "progress is saved" in ui.text
    assert load(tmp_path / "s.json").step is Step.SCANNED

    ui2 = ScriptedPrompter(["n", "n"])  # don't continue, don't start over
    assert run_demo_interactive(demo_args(tmp_path), ui2) == 0
    assert "Found an unfinished test" in ui2.text
    assert load(tmp_path / "s.json").step is Step.SCANNED  # untouched


def test_interactive_demo_reports_damaged_state(tmp_path):
    (tmp_path / "s.json").write_text("{oops", encoding="utf-8")
    ui = ScriptedPrompter([])
    assert run_demo_interactive(demo_args(tmp_path), ui) == 1
    assert "--fresh" in ui.text


def test_report_command_marks_unfinished_tests(tmp_path, capsys):
    run_demo_interactive(demo_args(tmp_path), ScriptedPrompter(["", "", ""]))
    assert main(["report", "--state", str(tmp_path / "s.json"), "--out", str(tmp_path)]) == 0
    assert "not finished" in capsys.readouterr().out
    page = (tmp_path / "unplug-report-demo.html").read_text(encoding="utf-8")
    assert "INCOMPLETE TEST" in page


def test_report_command_without_state(tmp_path, capsys):
    assert main(["report", "--state", str(tmp_path / "none.json")]) == 1
    assert "no saved test" in capsys.readouterr().out


def test_demo_state_lives_in_its_own_file():
    assert DEMO_STATE.name == "demo-state.json"
