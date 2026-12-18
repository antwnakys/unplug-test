# unplug-test

> Work in progress. All four commands work; documentation is being finished.

Find out which of your smart home devices keep working when the internet - and so the vendor's cloud - goes down.

## Try the demo (no smart devices needed)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
unplug-test demo --open
```

The demo uses a simulated home and labels every result as simulated.

To walk through every step of a real test on the simulated home (you can stop
with Ctrl-C at any time and run the same command again to continue):

```bash
unplug-test demo --interactive
```

Rebuild the report from a saved demo test:

```bash
unplug-test report --state .unplug-test/demo-state.json --open
```

## List the devices on your network (read-only)

```bash
unplug-test scan
```

It shows your range (for example `192.168.1.0/24`) and asks before scanning.
It only scans private home ranges that contain your own computer, at most 1024
addresses, and needs no admin rights.

## Run the real test

Read the safety notes the tool shows first. Then:

```bash
unplug-test run
```

It guides you through all 7 steps and saves after every answer. Press Ctrl-C at
any time; run the same command again to continue.
