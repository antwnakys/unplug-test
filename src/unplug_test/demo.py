"""A realistic, SIMULATED home for `unplug-test demo`.

Every device and answer here is made up. Nothing is scanned. The results are
labelled "simulated" everywhere they appear.

Notes on the made-up data:
 * IPs use 192.168.1.x, a common private home range.
 * MAC addresses start with 02:, which marks a "locally administered" address,
   so they can never belong to a real manufacturer.
 * No brands or models: the point is the shape of a typical home, not claims
   about any real product.
"""

from __future__ import annotations

from unplug_test.models import Answer, Device, DeviceType, PhaseResult, TestRun

W, R, B, U = Answer.WORKS, Answer.REDUCED, Answer.BROKEN, Answer.UNSURE


def _device(
    n: int,
    name: str,
    hostname: str,
    device_type: DeviceType,
    baseline: Answer | None,
    offline: Answer | None,
    *,
    offline_reachable: bool | None = True,
    note: str = "",
    excluded: bool = False,
) -> Device:
    return Device(
        id=f"d{n:02d}",
        ip=f"192.168.1.{100 + n}",
        mac=f"02:00:5e:10:00:{n:02x}",
        hostname=hostname,
        name=name,
        device_type=device_type,
        excluded=excluded,
        baseline=PhaseResult(reachable=None if excluded else True, answer=baseline),
        offline=PhaseResult(
            reachable=None if excluded else offline_reachable, answer=offline, note=note
        ),
    )


def demo_run(started_at: str = "") -> TestRun:
    T = DeviceType
    devices = [
        _device(1, "Light bridge", "light-bridge", T.HUB, W, W,
                note="The bridge kept responding to the local app."),
        _device(2, "Hallway bulbs", "", T.LIGHT, W, W,
                note="Wall switch and local app both worked."),
        _device(3, "Bedroom sensor", "temp-sensor-2", T.SENSOR, W, W,
                note="Its own display kept updating."),
        _device(4, "Home media server", "nas", T.MEDIA_SERVER, W, W,
                note="Films still played on the TV."),
        _device(5, "Living room TV", "living-room-tv", T.TV, W, R,
                note="HDMI and local media worked; streaming apps did not."),
        _device(6, "Front door camera", "cam-front", T.CAMERA, W, R,
                note="Kept recording to its memory card; the phone app showed nothing."),
        _device(7, "Robot vacuum", "vacuum", T.VACUUM, W, R,
                note="Button on the robot worked; app and schedule did not."),
        _device(8, "Kitchen plug", "smartplug-k", T.PLUG, W, B,
                note="App said 'device offline'; the button on the plug still worked."),
        _device(9, "Kitchen speaker", "speaker-kitchen", T.SPEAKER, W, B,
                note="Voice commands answered 'I'm having trouble connecting'."),
        _device(10, "Garage plug", "smartplug-g", T.PLUG, W, B, offline_reachable=False,
                note="Disappeared from the network a minute after the outage started."),
        _device(11, "Garden sprinkler", "sprinkler", T.APPLIANCE, B, B,
                note="Was not working even with the internet on."),
        _device(12, "Air purifier", "purifier", T.APPLIANCE, W, U,
                note="Fan kept running, but not sure the auto mode worked."),
        _device(13, "Smoke detector", "smoke-1", T.SMOKE_CO, None, None, excluded=True),
        _device(14, "Thermostat", "thermostat", T.HEATING, None, None, excluded=True),
        _device(15, "My laptop", "laptop", T.COMPUTER, None, None, excluded=True),
    ]
    return TestRun(devices=devices, simulated=True, started_at=started_at)
