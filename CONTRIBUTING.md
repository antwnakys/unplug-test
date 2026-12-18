# Contributing to unplug-test

Thank you for helping. Small, focused pull requests are easiest to review.

## Set up

```bash
git clone https://github.com/antwnakys/unplug-test.git
cd unplug-test
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python -m pytest
```

## Ground rules

These keep the tool safe and trustworthy. Pull requests that break them cannot be merged.

1. **Read-only.** No password guessing, exploits, ARP spoofing, traffic
   interception, or changes to devices or routers.
2. **No admin rights** needed for any feature.
3. **Private home ranges only** (see `netinfo.py`). Do not loosen the range checks.
4. **No telemetry or uploads.** Nothing leaves the user's network except the
   internet checks described in the README.
5. **No new runtime dependencies** without a discussion first. The standard library
   is enough for version 1.
6. **Tests never touch a real network.** `tests/conftest.py` blocks sockets for every
   test. Pass fakes instead (see `ScanTools` in `scan.py` and `SimulatedNetwork`).
7. **Untrusted text stays untrusted.** Anything received from a device is cleaned
   with `clean_text()` for the terminal and escaped with `_e()` in HTML.
8. **Privacy by allow-list.** The share card is built only from fields copied in
   `privacy.py`. Never add IPs, MACs, hostnames or user-chosen names to it.
9. **Honest wording.** Say "survived this test", never "safe forever". No invented
   model-specific facts, support dates or firmware claims.

## Adding support for a new platform output

If a parser fails on your system (for example `arp -a` or `route` output), please
open an issue with the output, **after replacing your real IP and MAC addresses**
with made-up ones. Then add it to `tests/fixtures/` with a test.

## Style

Readable code over clever code. Explain *why* in comments where a beginner might
wonder. Keep modules small and single-purpose.
