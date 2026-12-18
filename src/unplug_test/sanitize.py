"""Cleaning text that we did not write ourselves.

Device names come from the network (hostnames, mDNS and UPnP announcements).
Anyone - including a buggy or malicious device - can choose those names. We
therefore treat them as UNTRUSTED and clean them before showing them:

 * In the terminal, invisible "control characters" such as ESC (\\x1b) can move
   the cursor, change colours, or hide text. We remove them.
 * In HTML, characters like < > " & could inject tags or scripts. That is
   handled by html.escape() in report_html.py, at the moment of writing HTML.

Rule of thumb: clean for the place where the text is SHOWN, at the last moment.
"""

from __future__ import annotations

import unicodedata

MAX_LENGTH = 64


def clean_text(value: object, max_length: int = MAX_LENGTH) -> str:
    """Return a single printable line, without control characters, of bounded length."""
    text = "" if value is None else str(value)
    kept = []
    for char in text:
        category = unicodedata.category(char)
        # "C*" categories are control, format, surrogate, private-use and
        # unassigned characters. Tabs and newlines become spaces.
        if char in "\t\r\n":
            kept.append(" ")
        elif not category.startswith("C"):
            kept.append(char)
    cleaned = " ".join("".join(kept).split())  # collapse runs of spaces
    if len(cleaned) > max_length:
        cleaned = cleaned[: max_length - 3] + "..."
    return cleaned
