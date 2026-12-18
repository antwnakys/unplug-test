"""The shareable card must never contain private details."""

from unplug_test.demo import demo_run
from unplug_test.models import Answer, Device, DeviceType, PhaseResult, TestRun
from unplug_test.privacy import build_share_card
from unplug_test.report_html import render_card_svg

SECRET_IP = "192.168.77.123"
SECRET_MAC = "aa:bb:cc:dd:ee:ff"
SECRET_HOSTNAME = "johns-iphone-secret-host"
SECRET_NAME = "Grandma Room Camera"
SECRET_NOTE = "spare key under the mat"


def private_run():
    device = Device(
        id="d1",
        ip=SECRET_IP,
        mac=SECRET_MAC,
        hostname=SECRET_HOSTNAME,
        name=SECRET_NAME,
        device_type=DeviceType.CAMERA,
        baseline=PhaseResult(True, Answer.WORKS, note=SECRET_NOTE),
        offline=PhaseResult(True, Answer.BROKEN, note=SECRET_NOTE),
    )
    excluded = Device(id="d2", ip="10.0.0.9", name="Hidden laptop", excluded=True)
    return TestRun(devices=[device, excluded])


def test_card_data_has_no_private_fields():
    card = build_share_card(private_run(), date="2026-12-18T10:30")
    text = repr(card)
    for secret in (SECRET_IP, SECRET_MAC, SECRET_HOSTNAME, SECRET_NAME, SECRET_NOTE,
                   "10.0.0.9", "Hidden laptop", "10:30"):
        assert secret not in text


def test_card_svg_has_no_private_fields():
    svg = render_card_svg(build_share_card(private_run(), date="2026-12-18"))
    for secret in (SECRET_IP, SECRET_MAC, SECRET_HOSTNAME, SECRET_NAME, SECRET_NOTE):
        assert secret not in svg
    assert "Camera / doorbell" in svg  # the generic type IS shown


def test_card_uses_date_only():
    card = build_share_card(private_run(), date="2026-12-18T10:30")
    assert card.date == "2026-12-18"


def test_demo_card_has_no_ips_or_macs():
    run = demo_run()
    svg = render_card_svg(build_share_card(run, date="2026-12-18"))
    for device in run.devices:
        assert device.ip not in svg
        assert device.mac not in svg
        assert device.name not in svg or device.name == device.device_type.label


def test_excluded_devices_are_not_on_card():
    card = build_share_card(private_run(), date="2026-12-18")
    assert len(card.rows) == 1
