"""Drive the whole guided test with scripted answers and a simulated network."""

import pytest

from unplug_test import state as st
from unplug_test.flow import Flow, StopTest
from unplug_test.models import Answer, Device, TestRun, Verdict
from unplug_test.network import SimulatedNetwork
from unplug_test.prompts import ScriptedPrompter, ScriptEnded
from unplug_test.scoring import assess
from unplug_test.state import Progress, Step

# Type numbers in the menu (1-based, in DeviceType order).
PLUG, SPEAKER, COMPUTER, SMOKE = "2", "3", "11", "14"


def tiny_home():
    """Three devices: a plug, a speaker, a smoke detector, plus a laptop."""
    return TestRun(devices=[
        Device(id="a", ip="192.168.1.10", mac="02:00:00:00:00:0a", hostname="plug-a"),
        Device(id="b", ip="192.168.1.11", mac="02:00:00:00:00:0b", hostname="speaker-b"),
        Device(id="c", ip="192.168.1.12", mac="02:00:00:00:00:0c", hostname="smoke-c"),
        Device(id="d", ip="192.168.1.13", mac="02:00:00:00:00:0d", hostname="laptop-d"),
    ])


START = ["", "", ""]  # read the warning: yes; scan range: yes; no device to add
CONFIGURE = [
    "Kitchen plug", PLUG, "",  # name, type, include (default yes)
    "", SPEAKER, "",  # accept suggested name
    "", SMOKE,  # safety-critical: no include question, excluded automatically
    "", COMPUTER, "",  # computers default to NOT included
]
BASELINE = ["w", "", "w", "voice ok"]
UNPLUG = [""]  # press Enter when unplugged
OFFLINE = ["w", "", "n", "says trouble connecting"]
RECONNECT = [""]
ALL = START + CONFIGURE + BASELINE + UNPLUG + OFFLINE + RECONNECT


def make_flow(tmp_path, answers, progress=None, net=None):
    net = net or SimulatedNetwork(home=tiny_home())
    ui = ScriptedPrompter(answers)
    progress = progress or Progress(run=TestRun(devices=[], simulated=True))
    flow = Flow(progress, tmp_path / "state.json", net, ui, out_dir=tmp_path,
                report_suffix="-t",
                on_unplugged=lambda: setattr(net, "internet", False),
                on_reconnected=lambda: setattr(net, "internet", True))
    return flow, ui, net


def test_full_run(tmp_path):
    flow, ui, net = make_flow(tmp_path, ALL)
    flow.run()
    devices = {d.id: d for d in flow.p.run.devices}
    assert devices["a"].name == "Kitchen plug"
    assert devices["b"].name == "speaker-b"
    assert devices["c"].excluded and "Safety-critical" in ui.text
    assert devices["d"].excluded
    assert assess(devices["a"]).verdict is Verdict.SURVIVES
    assert assess(devices["b"]).verdict is Verdict.FAILS
    assert devices["b"].offline.note == "says trouble connecting"
    assert st.load(tmp_path / "state.json").step is Step.DONE
    assert (tmp_path / "unplug-report-t.html").exists()
    assert (tmp_path / "unplug-card-t.svg").exists()
    assert net.internet  # reconnected at the end


@pytest.mark.parametrize("stop_after", range(1, len(ALL)))
def test_interrupt_anywhere_then_resume_gives_same_result(tmp_path, stop_after):
    """Stop after N answers (like Ctrl-C), reload the saved file, finish the test.

    Whatever N is, the final verdicts must equal those of an uninterrupted run.
    """
    flow, _, net = make_flow(tmp_path, ALL[:stop_after])
    with pytest.raises(ScriptEnded):
        flow.run()

    saved = st.load(tmp_path / "state.json") if (tmp_path / "state.json").exists() else None
    progress = saved or Progress(run=TestRun(devices=[], simulated=True))
    # Answers the saved file already contains must not be asked again, so we
    # feed exactly the remaining answers. If the flow asks one too many or too
    # few, the script runs out or answers land on the wrong question.
    remaining = remaining_answers(progress, stop_after)
    flow2, _, _ = make_flow(tmp_path, remaining, progress=progress, net=net)
    flow2.run()

    reference, _, _ = make_flow(tmp_path / "ref", ALL)
    reference.run()
    verdicts = lambda f: [(d.id, d.excluded, assess(d).verdict) for d in f.p.run.devices]
    assert verdicts(flow2) == verdicts(reference)


def remaining_answers(progress, stop_after):
    """Which scripted answers are still needed, given what was saved.

    Saved answers are complete units (a device's whole configure block, or
    answer+note), so we replay only the part that was not saved.
    """
    asked = list(ALL[:stop_after])
    saved_units = 0
    step = progress.step
    if step.at_least(Step.SCANNED):
        saved_units += len(START)
    reviewed = [d for d in progress.run.devices if d.reviewed]
    config_sizes = [3, 3, 2, 3]
    saved_units += sum(config_sizes[: len(reviewed)])
    if step.at_least(Step.CONFIGURED):
        baseline_done = sum(1 for d in progress.run.devices if d.baseline.answer)
        saved_units += 2 * baseline_done
    if step.at_least(Step.UNPLUGGED):
        saved_units += len(UNPLUG)
        offline_done = sum(1 for d in progress.run.devices if d.offline.answer)
        saved_units += 2 * offline_done
    if step.at_least(Step.RECONNECTED):
        saved_units += len(RECONNECT)
    assert saved_units <= len(asked)
    # The resumed flow does not re-show the warning/scan prompts once scanned.
    return ALL[saved_units:]


def test_resume_offline_rechecks_internet(tmp_path):
    flow, ui, net = make_flow(tmp_path, START + CONFIGURE + BASELINE + UNPLUG + ["w", ""])
    with pytest.raises(ScriptEnded):
        flow.run()
    progress = st.load(tmp_path / "state.json")
    net.internet = True  # the internet came back while the user was away
    flow2, ui2, _ = make_flow(tmp_path, ["q"], progress=progress, net=net)
    with pytest.raises(StopTest):
        flow2.run()
    assert "still seems to be working" in ui2.text


def test_unplug_retries_until_internet_is_down(tmp_path):
    net = SimulatedNetwork(home=tiny_home())
    answers = START + CONFIGURE + BASELINE + UNPLUG + ["", ""] + OFFLINE + RECONNECT
    flow, ui, _ = make_flow(tmp_path, answers, net=net)
    calls = {"n": 0}
    real_internet_up = net.internet_up

    def slow_router():
        calls["n"] += 1
        # The router "notices" only on the 3rd check after unplugging.
        if not net.internet and calls["n"] < 3:
            return True
        return real_internet_up()

    flow.on_unplugged = lambda: setattr(net, "internet", False)
    net.internet_up = slow_router
    flow.run()
    assert ui.text.count("still seems to be working") >= 1
    assert flow.p.step is Step.DONE


def test_lan_down_is_explained(tmp_path):
    flow, ui, net = make_flow(tmp_path, START + CONFIGURE + BASELINE + UNPLUG + ["q"])
    flow.on_unplugged = lambda: setattr(net, "lan", False)
    with pytest.raises(StopTest):
        flow.run()
    assert "cannot see your local network" in ui.text


def test_baseline_waits_if_internet_already_down(tmp_path):
    net = SimulatedNetwork(home=tiny_home())
    net.internet = False
    flow, ui, _ = make_flow(tmp_path, START + CONFIGURE + ["q"], net=net)
    with pytest.raises(StopTest):
        flow.run()
    assert "down already" in ui.text


def test_invalid_answers_are_asked_again(tmp_path):
    answers = START + ["", "99", "abc", PLUG, "maybe", ""] + CONFIGURE[3:]
    flow, ui, _ = make_flow(tmp_path, answers + ["x", "w", ""])
    with pytest.raises(ScriptEnded):
        flow.run()
    assert "number from 1 to" in ui.text
    assert "Please answer y or n" in ui.text
    assert "Please type w, r, n, u or s" in ui.text
    assert flow.p.run.devices[0].baseline.answer is Answer.WORKS


def test_hostile_hostname_is_cleaned_in_terminal(tmp_path):
    home = TestRun(devices=[Device(id="x", ip="192.168.1.9", hostname="evil\x1b[2Jname")])
    net = SimulatedNetwork(home=home)
    flow, ui, _ = make_flow(tmp_path, START + ["", PLUG, ""], net=net)
    with pytest.raises(ScriptEnded):
        flow.run()
    assert "\x1b" not in ui.text
    assert "\x1b" not in flow.p.run.devices[0].name


def test_user_can_decline_scan(tmp_path):
    flow, _, _ = make_flow(tmp_path, ["", "n"])
    with pytest.raises(StopTest):
        flow.run()
    assert not (tmp_path / "state.json").exists()  # nothing scanned, nothing saved


# ---- Milestone 4: range change, adding devices, the router


def test_user_can_type_a_different_range(tmp_path):
    flow, ui, _ = make_flow(tmp_path, ["", "8.8.8.0/24", "", ""])
    with pytest.raises(ScriptEnded):
        flow.run()
    assert "Cannot use that range" in ui.text
    assert flow.p.scan_range == "192.168.1.0/24"


def test_user_can_add_a_missed_device(tmp_path):
    answers = ["", "", "hello", "10.0.0.5", "192.168.1.10", "192.168.1.99", ""]
    flow, ui, _ = make_flow(tmp_path, answers)
    with pytest.raises(ScriptEnded):
        flow.run()
    assert "not an IP address" in ui.text
    assert "not in the scanned range" in ui.text
    assert "already in the list" in ui.text
    added = flow.p.run.devices[-1]
    assert added.ip == "192.168.1.99" and added.id not in [d.id for d in flow.p.run.devices[:-1]]
    assert st.load(tmp_path / "state.json").step is Step.SCANNED


def test_router_is_excluded_by_default(tmp_path):
    net = SimulatedNetwork(home=tiny_home())
    net.gateway = "192.168.1.10"  # pretend device "a" is the router
    flow, ui, _ = make_flow(tmp_path, START + ["", PLUG, ""], net=net)
    with pytest.raises(ScriptEnded):
        flow.run()
    assert "This is your ROUTER" in ui.text
    assert flow.p.run.devices[0].excluded
