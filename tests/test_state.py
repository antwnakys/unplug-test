import json

import pytest

from unplug_test import state as st
from unplug_test.demo import demo_run
from unplug_test.state import Progress, StateError, Step


def test_round_trip_keeps_everything(tmp_path):
    path = tmp_path / "state.json"
    original = Progress(run=demo_run(started_at="2026-12-18T10:00"), step=Step.BASELINE_DONE,
                        scan_range="192.168.1.0/24")
    st.save(original, path)
    loaded = st.load(path)
    assert loaded.step is Step.BASELINE_DONE
    assert loaded.scan_range == "192.168.1.0/24"
    assert loaded.run == original.run  # dataclasses compare field by field


def test_save_leaves_no_temp_files(tmp_path):
    path = tmp_path / "state.json"
    st.save(Progress(run=demo_run()), path)
    st.save(Progress(run=demo_run()), path)
    assert [p.name for p in tmp_path.iterdir()] == ["state.json"]


def test_failed_save_keeps_old_file(tmp_path, monkeypatch):
    path = tmp_path / "state.json"
    st.save(Progress(run=demo_run(), step=Step.SCANNED), path)

    def broken_replace(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(st.os, "replace", broken_replace)
    with pytest.raises(OSError):
        st.save(Progress(run=demo_run(), step=Step.CONFIGURED), path)
    assert st.load(path).step is Step.SCANNED  # old state is intact
    assert [p.name for p in tmp_path.iterdir()] == ["state.json"]  # temp file cleaned up


def test_missing_file(tmp_path):
    with pytest.raises(StateError, match="no saved test"):
        st.load(tmp_path / "nope.json")


@pytest.mark.parametrize(
    "content, message",
    [
        ("{not json", "damaged"),
        ('{"format": "something-else"}', "not an unplug-test state"),
        ('{"format": "unplug-test-state", "version": 99}', "unsupported state version"),
    ],
)
def test_bad_files_give_clear_errors(tmp_path, content, message):
    path = tmp_path / "state.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(StateError, match=message):
        st.load(path)


def _valid_dict():
    return st.to_dict(Progress(run=demo_run(), step=Step.SCANNED))


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda d: d.update(step="flying"), "unknown value"),
        (lambda d: d["devices"][0].update(device_type="toaster-9000"), "unknown value"),
        (lambda d: d["devices"][0]["baseline"].update(answer="maybe"), "unknown value"),
        (lambda d: d["devices"][0].update(excluded="yes"), "wrong type"),
        (lambda d: d["devices"][0]["offline"].update(reachable="yes"), "wrong type"),
        (lambda d: d["devices"][0].pop("ip"), "missing field"),
        (lambda d: d["devices"][1].update(id=d["devices"][0]["id"]), "same id"),
        (lambda d: d.update(devices="many"), "wrong type"),
    ],
)
def test_tampered_fields_are_rejected(tmp_path, change, message):
    data = _valid_dict()
    change(data)
    path = tmp_path / "state.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(StateError, match=message):
        st.load(path)


def test_step_order():
    assert Step.OFFLINE_DONE.at_least(Step.BASELINE_DONE)
    assert not Step.SCANNED.at_least(Step.CONFIGURED)
    assert Step.DONE.at_least(Step.DONE)
