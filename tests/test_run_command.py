"""`unplug-test run`, with a fake network standing in for the real one."""

import argparse

from unplug_test.cli import run_real
from unplug_test.netinfo import RangeError
from unplug_test.network import SimulatedNetwork
from unplug_test.prompts import ScriptedPrompter
from unplug_test.state import Step, load


class FakeRealNetwork(SimulatedNetwork):
    simulated = False  # behaves like a real home network as far as the flow knows

    def __init__(self, say=None):
        super().__init__()


def args(tmp_path):
    return argparse.Namespace(out=str(tmp_path), state=str(tmp_path / "state.json"), fresh=False)


def test_run_saves_real_state_and_says_how_to_resume(tmp_path):
    ui = ScriptedPrompter(["", "", ""])
    assert run_real(args(tmp_path), ui, network_factory=FakeRealNetwork) == 130
    progress = load(tmp_path / "state.json")
    assert progress.step is Step.SCANNED
    assert progress.run.simulated is False
    assert "plug it back in" not in ui.text  # still at step 1: nothing is unplugged
    assert "SIMULATED" not in ui.text  # no simulated hints in a real run


def test_run_reports_when_not_on_a_network(tmp_path):
    def no_network(say=None):
        raise RangeError("Could not find this computer's network address.")

    ui = ScriptedPrompter([])
    assert run_real(args(tmp_path), ui, network_factory=no_network) == 1
    assert "Cannot start" in ui.text


def test_warning_mentions_internet_check_and_phone_lines(tmp_path):
    ui = ScriptedPrompter(["n"])
    run_real(args(tmp_path), ui, network_factory=FakeRealNetwork)
    assert "1.1.1.1" in ui.text and "no telemetry" in ui.text
    assert "phone" in ui.text and "smoke" in ui.text


def test_stop_while_unplugged_reminds_to_reconnect(tmp_path):
    answers = ["", "", ""] + ["", "", ""] * 15  # accept every device with defaults
    ui = ScriptedPrompter(answers)
    run_real(args(tmp_path), ui, network_factory=FakeRealNetwork)
    progress = load(tmp_path / "state.json")
    assert progress.step is Step.CONFIGURED
    ui2 = ScriptedPrompter([""] + ["w", ""] * 15 + [""])  # continue, baseline, unplug, then stop
    assert run_real(args(tmp_path), ui2, network_factory=FakeRealNetwork) == 130
    assert "IMPORTANT: if your internet is still unplugged" in ui2.text
