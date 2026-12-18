"""Instructions shown to the user during the test. Kept apart so they are easy to review."""

from __future__ import annotations

from unplug_test.models import DeviceType

# How to check each type's MAIN function. Generic on purpose.
MAIN_FUNCTION = {
    DeviceType.LIGHT: "switch it on and off the way you normally do (app, voice or switch)",
    DeviceType.PLUG: "switch it on and off from its app or schedule",
    DeviceType.SPEAKER: "ask it something simple, or play music on it",
    DeviceType.CAMERA: "open its live view, and check that it records",
    DeviceType.TV: "play something you normally watch",
    DeviceType.HUB: "control one device that is connected through it",
    DeviceType.VACUUM: "start a short clean from the app or the button",
    DeviceType.SENSOR: "check that its reading updates in the app or on its display",
    DeviceType.APPLIANCE: "use its main feature the way you normally do",
    DeviceType.MEDIA_SERVER: "open or play a file stored on it",
    DeviceType.COMPUTER: "use it the way you normally do",
    DeviceType.OTHER: "use its main feature the way you normally do",
}

UNPLUG_INSTRUCTIONS = """\
STEP 4 - UNPLUG THE INTERNET (keep Wi-Fi on)

Find the cable that brings the internet INTO your router, usually in a port
labelled WAN, Internet or with a globe icon, and unplug ONLY that cable.
Leave the router itself powered on, so your Wi-Fi keeps working.

Is your router also the modem or fiber box (one box, cable from the wall)?
Then there is no separate internet cable. Safe alternatives:
 * Unplug the line coming from the WALL into the box (phone/DSL line, coax
   cable, or the fiber cable's connector) - not the power cable.
 * Or, if you have a separate fiber box (ONT) AND a router, unplug the
   cable BETWEEN them.
 * Or use your router's own "pause internet" or parental-control feature
   to block internet for all devices. You make that change yourself, in your
   router's app; this tool never changes your router.
If none of these is possible, stop here: unplugging the power would also
turn off your Wi-Fi, and then the test cannot tell anything apart.

Also, on the phone you use to control your devices: TURN OFF MOBILE DATA.
Otherwise its apps reach the cloud over mobile data and devices look like
they work offline when they do not."""

INTERNET_STILL_UP = """\
The internet still seems to be working. Common reasons:
 * The wrong cable was unplugged, or the router has a mobile (4G/5G) backup.
 * This computer switched to another network, like a phone hotspot.
   Turn off "personal hotspot" auto-join, or check which Wi-Fi you are on.
 * Some routers take 30 seconds or so to notice. Wait a moment."""

LAN_DOWN = """\
This computer cannot see your local network right now. Did the router lose
power, or did this computer leave the Wi-Fi? Plug the router back in if
needed, rejoin your home Wi-Fi, wait until it is back, and try again."""

WAIT_FOR_DEVICES = """\
Confirmed: the internet is DOWN and your local network is UP.
Many devices take a minute or two to notice the internet is gone, so wait
about 2 minutes before you start checking them."""

RECONNECT_INSTRUCTIONS = """\
STEP 6 - RECONNECT
Plug the internet cable back in (or undo the change you made). Your phone
can use mobile data again. The router may need a minute or two."""

RECONNECT_HELP = """\
The internet is not back yet. Wait a minute and check again. If it stays
down: check the cable is firmly in the right port; as a last resort, restart
the router by unplugging its power for 10 seconds."""
