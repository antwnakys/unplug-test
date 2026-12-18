"""The standalone HTML report and the shareable SVG score card.

Design decisions:
 * ONE self-contained file: CSS is inside the page, there are no images,
   fonts, scripts or links to load. It opens offline and works forever.
 * No JavaScript at all. A report does not need it, and a page without
   scripts cannot run injected scripts either.
 * EVERY piece of text that did not come from this file goes through `_e()`,
   which cleans it and then escapes it with html.escape(). For example
   `<script>` becomes `&lt;script&gt;`, which the browser shows as text instead
   of running it. This is the standard defence against "XSS" (cross-site
   scripting).
 * The score card is built only from the privacy-safe ShareCard (privacy.py),
   so it cannot contain IPs, MACs or personal names.
"""

from __future__ import annotations

import html

from unplug_test import __version__
from unplug_test.advice import advise
from unplug_test.models import Answer, Device, TestRun, Verdict
from unplug_test.privacy import ShareCard
from unplug_test.sanitize import clean_text
from unplug_test.scoring import assess, score

COLORS = {
    Verdict.SURVIVES: "#1a7f37",
    Verdict.PARTIAL: "#9a6700",
    Verdict.FAILS: "#cf222e",
    Verdict.UNKNOWN: "#6e7781",
}

_ANSWER_TEXT = {
    None: "not checked",
    Answer.WORKS: "worked",
    Answer.REDUCED: "worked, fewer features",
    Answer.BROKEN: "did not work",
    Answer.UNSURE: "not sure",
    Answer.SKIPPED: "skipped",
}


def _e(value: object, max_length: int = 64) -> str:
    """Clean untrusted text, then escape it for HTML/SVG. Use for ALL dynamic text."""
    return html.escape(clean_text(value, max_length=max_length), quote=True)


# ---------------------------------------------------------------- score card


def render_card_svg(card: ShareCard) -> str:
    """A standalone SVG image. Opens in any browser; easy to screenshot or share."""
    s = card.score
    width = 560
    row_h = 22
    top = 222
    height = top + row_h * max(len(card.rows), 1) + 76

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{_e(s.headline, 120)}">',
        f'<rect width="{width}" height="{height}" rx="16" fill="#ffffff" stroke="#d0d7de"/>',
        '<g font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif" fill="#1f2328">',
        '<text x="28" y="42" font-size="16" fill="#57606a">unplug-test - internet outage check</text>',
    ]
    # The headline is too long for one line, so show "4 of 10" big, then the rest.
    if s.tested:
        noun = "device" if s.tested == 1 else "devices"
        parts.append(
            f'<text x="28" y="94" font-size="40" font-weight="700">'
            f"{s.survives} of {s.tested}</text>"
            f'<text x="28" y="122" font-size="18">tested {noun} survived this test</text>'
        )
    else:
        parts.append(f'<text x="28" y="100" font-size="22" font-weight="700">{_e(s.headline)}</text>')
    if card.simulated:
        parts.append(
            f'<text x="{width - 28}" y="42" font-size="14" font-weight="700" '
            'text-anchor="end" fill="#cf222e">SIMULATED DEMO</text>'
        )

    # A horizontal bar split into coloured parts, one per verdict.
    total = s.tested + s.unknown
    x = 28.0
    bar_w = width - 56
    for verdict, count in (
        (Verdict.SURVIVES, s.survives),
        (Verdict.PARTIAL, s.partial),
        (Verdict.FAILS, s.fails),
        (Verdict.UNKNOWN, s.unknown),
    ):
        if total and count:
            w = bar_w * count / total
            parts.append(
                f'<rect x="{x:.1f}" y="138" width="{w:.1f}" height="14" fill="{COLORS[verdict]}"/>'
            )
            x += w
    parts.append(
        f'<text x="28" y="178" font-size="14">Survives {s.survives}   Partial {s.partial}   '
        f"Fails {s.fails}   Unknown {s.unknown} (not counted)</text>"
    )

    y = top - 14
    for row in card.rows:
        y += row_h
        parts.append(
            f'<text x="28" y="{y}" font-size="14" font-weight="700" '
            f'fill="{COLORS[row.verdict]}">{_e(row.verdict.value)}</text>'
            f'<text x="130" y="{y}" font-size="14">{_e(row.type_label)}</text>'
        )
    parts.append(
        f'<text x="28" y="{height - 40}" font-size="12" fill="#57606a">'
        f"Short internet outage test on {_e(card.date)}.</text>"
        f'<text x="28" y="{height - 22}" font-size="12" fill="#57606a">'
        "Survived this test - not a guarantee for a permanent cloud shutdown.</text>"
    )
    parts += ["</g>", "</svg>"]
    return "\n".join(parts)


# --------------------------------------------------------------- full report

_CSS = """
body { font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif;
       margin: 0 auto; max-width: 980px; padding: 24px; color: #1f2328; line-height: 1.5; }
h1 { margin-bottom: 4px; }
.muted { color: #57606a; }
.banner { padding: 12px 16px; border-radius: 8px; margin: 16px 0; font-weight: 600; }
.sim { background: #ffebe9; border: 1px solid #cf222e; color: #82071e; }
.private { background: #fff8c5; border: 1px solid #d4a72c; }
table { border-collapse: collapse; width: 100%; font-size: 14px; }
th, td { text-align: left; padding: 8px; border-bottom: 1px solid #d0d7de; vertical-align: top; }
th { background: #f6f8fa; }
.v { font-weight: 700; white-space: nowrap; }
.card { margin: 16px 0; }
.card svg { max-width: 100%; height: auto; }
"""


def _verdict_cell(verdict: Verdict) -> str:
    return f'<td class="v" style="color:{COLORS[verdict]}">{_e(verdict.value)}</td>'


def _reachable_text(value: bool | None) -> str:
    return {None: "not checked", True: "reachable", False: "not reachable"}[value]


def _device_row(device: Device) -> str:
    a = assess(device)
    advice = advise(a.verdict, device.device_type)
    note = device.offline.note or device.baseline.note
    return (
        "<tr>"
        + _verdict_cell(a.verdict)
        + f"<td><strong>{_e(device.display_name)}</strong><br>"
        f'<span class="muted">{_e(device.device_type.label)} - {_e(device.ip)}</span></td>'
        f"<td>{_e(_ANSWER_TEXT[device.baseline.answer])}<br>"
        f'<span class="muted">{_e(_reachable_text(device.baseline.reachable))}</span></td>'
        f"<td>{_e(_ANSWER_TEXT[device.offline.answer])}<br>"
        f'<span class="muted">{_e(_reachable_text(device.offline.reachable))}</span></td>'
        f"<td>{_e(a.reason, 300)}"
        + (f'<br><span class="muted">Your note: {_e(note, 300)}</span>' if note else "")
        + f"</td><td><strong>{_e(advice.action.value)}</strong><br>{_e(advice.text, 400)}</td>"
        "</tr>"
    )


def render_report(
    run: TestRun, card: ShareCard, generated_at: str, complete: bool = True
) -> str:
    s = score(run.devices)
    order = [Verdict.SURVIVES, Verdict.PARTIAL, Verdict.FAILS, Verdict.UNKNOWN]
    tested = sorted(
        (d for d in run.devices if not d.excluded),
        key=lambda d: order.index(assess(d).verdict),
    )
    excluded = [d for d in run.devices if d.excluded]
    title = "unplug-test report" + (" (SIMULATED)" if run.simulated else "")

    body = [
        f"<h1>{_e(title)}</h1>",
        f'<p class="muted">Generated {_e(generated_at)} by unplug-test {_e(__version__)}</p>',
    ]
    if run.simulated:
        body.append(
            '<div class="banner sim">SIMULATED RESULTS: this is the built-in demo home. '
            "No real devices were scanned or tested.</div>"
        )
    if not complete:
        body.append(
            '<div class="banner sim">INCOMPLETE TEST: some steps were not finished, so '
            "some devices are UNKNOWN.</div>"
        )
    body.append(
        '<div class="banner private">This full report is PRIVATE: it contains your '
        "device names and network addresses. To share your result, use the score card "
        "below (also saved as a separate .svg file), which contains none of them.</div>"
    )
    body.append(f"<h2>{_e(s.headline, 120)}</h2>")
    body.append(f'<div class="card">{render_card_svg(card)}</div>')

    body.append("<h2>Devices</h2>")
    body.append(
        "<table><thead><tr><th>Result</th><th>Device</th><th>Internet on</th>"
        "<th>Internet off</th><th>Why</th><th>Advice</th></tr></thead><tbody>"
    )
    body += [_device_row(d) for d in tested]
    body.append("</tbody></table>")

    if excluded:
        items = "".join(
            f"<li>{_e(d.display_name)} ({_e(d.device_type.label)})</li>" for d in excluded
        )
        body.append(f"<h2>Excluded from the test</h2><ul>{items}</ul>")

    body.append(
        "<h2>How to read this</h2><ul>"
        "<li><strong>SURVIVES</strong>: you confirmed its main function worked with the "
        "internet off.</li>"
        "<li><strong>PARTIAL</strong>: the main function worked, with fewer features.</li>"
        "<li><strong>FAILS</strong>: it worked with the internet on, but not off.</li>"
        "<li><strong>UNKNOWN</strong>: not tested, unclear, or already not working with "
        "the internet on. Not counted in the score.</li>"
        "<li>&quot;Reachable&quot; only means the device answered on your local network. "
        "It never decides a result on its own: a device can be reachable and still useless "
        "without its cloud.</li></ul>"
        "<h2>Limitations</h2><ul>"
        "<li>This was a short outage. A permanent cloud shutdown can behave differently, "
        "for example after a device restarts or a login expires. &quot;Survived this "
        "test&quot; is not &quot;safe forever&quot;.</li>"
        "<li>Results depend on your answers and on the features you checked.</li>"
        "<li>Advice is general. We do not know your exact models, so check your manuals "
        "before buying or changing anything.</li></ul>"
    )

    return (
        "<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        # Tell the browser this page may not load anything from anywhere, nor run scripts.
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; "
        "style-src 'unsafe-inline'\">"
        f"<title>{_e(title)}</title><style>{_CSS}</style></head><body>\n"
        + "\n".join(body)
        + "\n</body></html>\n"
    )
