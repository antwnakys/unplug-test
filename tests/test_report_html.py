"""The HTML report must escape everything that comes from devices or users."""

import re

from unplug_test.demo import demo_run
from unplug_test.models import Answer, Device, DeviceType, PhaseResult, TestRun
from unplug_test.privacy import build_share_card
from unplug_test.report_html import render_card_svg, render_report

HOSTILE = [
    "<script>alert(1)</script>",
    '"><img src=x onerror=alert(1)>',
    "' onmouseover='alert(1)",
    "</title><style>body{display:none}</style>",
]


def hostile_run():
    devices = []
    for i, text in enumerate(HOSTILE):
        devices.append(
            Device(
                id=f"d{i}",
                ip="192.168.1.10",
                hostname=text,  # untrusted: from the network
                name="",
                device_type=DeviceType.PLUG,
                baseline=PhaseResult(True, Answer.WORKS, note=text),
                offline=PhaseResult(True, Answer.BROKEN, note=text),
            )
        )
    devices.append(Device(id="dx", name=HOSTILE[0], excluded=True))
    return TestRun(devices=devices)


def render(run):
    card = build_share_card(run, date="2026-12-18")
    return render_report(run, card, generated_at="2026-12-18 10:30")


def test_hostile_names_are_escaped():
    page = render(hostile_run())
    for text in HOSTILE:
        assert text not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page
    # Our page has exactly zero script tags and zero event-handler attributes.
    assert "<script" not in page.lower()
    assert not re.search(r"<[^>]+\son\w+\s*=", page, flags=re.IGNORECASE)
    assert "<img" not in page.lower()


def test_report_is_self_contained():
    page = render(demo_run())
    lower = page.lower()
    assert "<script" not in lower
    assert "<link" not in lower
    assert "@import" not in lower
    assert not re.search(r"(src|href)\s*=\s*[\"']?\s*(https?:)?//", lower)
    assert "default-src 'none'" in page  # Content-Security-Policy blocks loading anything


def test_simulated_runs_are_clearly_labelled():
    page = render(demo_run())
    assert "SIMULATED" in page
    svg = render_card_svg(build_share_card(demo_run(), date="2026-12-18"))
    assert "SIMULATED" in svg


def test_real_runs_are_not_labelled_simulated():
    page = render(hostile_run())
    assert "SIMULATED" not in page


def test_report_explains_limits_honestly():
    page = render(demo_run())
    assert "survived this test" in page.lower()
    assert "not &quot;safe forever&quot;" in page
