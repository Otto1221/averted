"""Serial messages from the computer to the Arduino.

One line per update: ``<pan,tilt>\\n`` in degrees with one decimal place,
for example ``<-42.5,-8.0>``. The angle brackets make it easy for the
Arduino to throw away half-received lines.
"""

from __future__ import annotations

import re

PAN_LIMIT = 90.0
TILT_LIMIT = 45.0

_LINE = re.compile(r"^<(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)>$")


def encode(pan: float, tilt: float) -> bytes:
    pan = max(-PAN_LIMIT, min(PAN_LIMIT, pan))
    tilt = max(-TILT_LIMIT, min(TILT_LIMIT, tilt))
    return f"<{pan:.1f},{tilt:.1f}>\n".encode("ascii")


def decode(line: bytes | str) -> tuple[float, float] | None:
    if isinstance(line, bytes):
        line = line.decode("ascii", errors="ignore")
    m = _LINE.match(line.strip())
    if not m:
        return None
    return float(m.group(1)), float(m.group(2))
