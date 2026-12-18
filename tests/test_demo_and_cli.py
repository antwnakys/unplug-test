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


def test_unbuilt_commands_say_so(capsys):
    assert main(["scan"]) == 2
    assert "not built yet" in capsys.readouterr().out
