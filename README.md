# unplug-test

**Find out which of your smart home devices keep working when the internet - and the vendor's cloud - goes away.**

<!-- DEMO GIF: record ~20 seconds of `unplug-test demo --interactive` and put it here, e.g.
![unplug-test demo](docs/demo.gif) -->
*(Demo GIF coming soon.)*

Smart plugs, lights, cameras and speakers often depend on their maker's servers.
When the internet is down - or a company shuts its cloud down for good - some keep
working and some become useless. `unplug-test` guides you through a short, safe
experiment in your own home and tells you which is which.

> **Status:** early version (0.1, not yet released). It works on macOS, Windows and
> Linux with Python 3.11 or newer. It has been tested with automated tests and a
> simulated home; please report how it behaves on your real network.

## Quick start (no smart devices needed)

The demo uses a **simulated** home, so you can see everything before testing your own.

You need Python 3.11 or newer. On a Mac, check with `python3 --version`; if it is
older, install Python from [python.org](https://www.python.org/downloads/)
(Homebrew is not needed).

```bash
git clone https://github.com/antwnakys/unplug-test.git
cd unplug-test
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .
unplug-test demo --open
```

That prints a summary and writes two files:

* `unplug-report-demo.html` - the full report (open it in any browser, works offline);
* `unplug-card-demo.svg` - a score card you can share.

To walk through every step of a real test on the simulated home:

```bash
unplug-test demo --interactive
```

## Testing your own home

```bash
unplug-test scan    # optional: just list the devices on your network
unplug-test run     # the full guided test
unplug-test report  # rebuild the report from your saved test
```

`run` guides you through seven steps and saves after every answer. Press Ctrl-C at
any time; run the same command again to continue where you left off.

1. **Scan** your local network (it shows the range and asks first).
2. **Name** your devices, choose their type, and leave out anything you don't want tested.
3. **Baseline** with the internet on: for each device you check its main function.
4. **Unplug** only the internet cable from your router - Wi-Fi stays on. The tool
   confirms the internet is down and your local network is up. If your router is
   also your modem or fiber box, it explains safe alternatives.
5. **Check again** with the internet off.
6. **Reconnect**, and the tool confirms the internet is back.
7. **Results** in the terminal, a full HTML report, and a shareable card.

Plan about 15 minutes. The internet is off for the whole home for about 5 to 15 of them.

## What the results mean

| Result | Meaning |
|---|---|
| **SURVIVES** | You confirmed its main function works with the internet off. |
| **PARTIAL** | The main function works, but with fewer features. |
| **FAILS** | It worked with the internet on, but not off. |
| **UNKNOWN** | Not tested, unclear, or already not working with the internet on. |

The score reads **"X of Y tested devices survived this test"**. X counts only
SURVIVES. UNKNOWN devices are left out of Y and shown separately.

A device answering on the network ("reachable") is **never** enough for SURVIVES:
a device can be reachable and still useless without its cloud. Only your own check
of its main function counts.

Each device gets simple advice: **keep**, **isolate** (move it to a separate guest
or IoT Wi-Fi), **look for local control**, or **consider replacing**. The advice is
general on purpose: the tool does not know your exact models, so check your manuals
before buying or changing anything.

## How it works

* **Scan, without admin rights.** It tries a short TCP connection to ports 80 and
  443 on each address (a refusal still proves a device is there), then reads your
  computer's neighbour (ARP) table for MAC addresses. Names come from mDNS
  (Bonjour), SSDP (UPnP) and your router's reverse DNS.
* **Is the internet down?** It tries a connection to 1.1.1.1, 8.8.8.8 and 9.9.9.9
  by IP address, so a router's cached name lookups cannot fool it.
* **Is the local network up?** It checks that your router still answers.
* **Progress** is saved to `.unplug-test/state.json` after every answer, using an
  atomic write so a crash cannot leave a half-written file.
* **No dependencies.** Only Python's standard library.

The code is split into small modules: scanning (`scan.py`, `neighbors.py`,
`discovery.py`), the guided test (`flow.py`), scoring (`scoring.py`, `advice.py`)
and reporting (`report_text.py`, `report_html.py`, `privacy.py`).

## Safety

* **Do not test alarms, locks, medical devices, smoke or CO detectors, heating, or
  anything safety-critical.** If you choose one of those types, the device is
  excluded automatically.
* Unplugging the internet affects **the whole home**, not only the devices you test.
  Alarm monitoring and **internet phone lines (VoIP) may stop, including emergency
  calls**. Pick a suitable time and keep a mobile phone at hand.
* The tool is **read-only**: no password guessing, no exploits, no ARP spoofing, no
  traffic interception, and no changes to your devices or router.
* It only scans **private home ranges** (10.x, 172.16-31.x, 192.168.x) that contain
  your own computer, at most 1024 addresses, after showing you the range and asking.
* It needs **no admin rights**.

## Privacy

* **No telemetry, no accounts, no uploads.** The only connections outside your home
  are the internet checks to 1.1.1.1, 8.8.8.8 and 9.9.9.9, which send no data.
* The **full report** and the saved progress file contain your IP and MAC
  addresses and device names. They stay on your computer. Don't share them.
* The **score card** (`.svg`) contains only device types and results: no IP or MAC
  addresses, no names you chose, no times of day.
* Names that come from devices are treated as untrusted: they are cleaned before
  being shown in the terminal and escaped in the HTML report. The report contains
  no scripts and loads nothing from the internet.

## Limitations

* **"Survived this test" is not "safe forever".** A short outage does not perfectly
  imitate a vendor switching its cloud off for good. Devices can keep working on
  cached logins and fail later, for example after a restart or when a login expires.
* Results depend on your answers and on how carefully you checked each device.
* During step 5, your phone must be on Wi-Fi with **mobile data turned off**.
  Otherwise its apps reach the cloud over mobile data, and devices look like they
  work when they do not.
* Some quiet devices may not show up in the scan. You can add them by IP address.
* On networks with a proxy that accepts all connections (some offices), the internet
  check can say "up" when the internet is down. Home routers do not do this.
* IPv4 only. Routers with a mobile (4G/5G) backup will keep the internet up; turn the
  backup off for the test.

## Roadmap

See [ROADMAP.md](ROADMAP.md). Not in version 1: an online database, accounts, a
mobile app, AI features, automatic firmware flashing, and Home Assistant integration.

## Related work

These projects are related, and good companions. `unplug-test` contains no code or
data from any of them.

* [LastPatch](https://github.com/Enigmacker/lastpatch) - an open dataset of official
  end-of-security-support dates for routers and smart home devices, with a scanner.
  It tells you when a vendor stops patching; `unplug-test` tells you what still
  works without the internet.
* [Modigliani](https://github.com/ide-bloom/modigliani) - records a device's cloud
  traffic and runs a local replacement server, to keep devices alive after their
  cloud dies. Useful for devices that FAIL here.
* [ChaosHome](https://github.com/TheLoneSynapse/ChaosHome) - chaos engineering for a
  simulated smart home, including "internet down" scenarios.
* [IoT Inspector](https://github.com/nyu-mlab/iot-inspector-client) - a research tool
  from NYU that shows what your smart devices send and to whom.

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md). To report a
security problem, see [SECURITY.md](SECURITY.md).

## License

MIT - see [LICENSE](LICENSE).
