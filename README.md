# unplug-test

> Work in progress. `demo` and `report` work; `scan` and `run` are not built yet.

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
