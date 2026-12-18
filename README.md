# unplug-test

> Work in progress. Only `unplug-test demo` works so far.

Find out which of your smart home devices keep working when the internet - and so the vendor's cloud - goes down.

## Try the demo (no smart devices needed)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
unplug-test demo --open
```

The demo uses a simulated home and labels every result as simulated.
