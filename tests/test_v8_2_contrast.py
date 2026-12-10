"""V8.2 WP03: WCAG 2.1 contrast of the dashboard palette (text >= 4.5:1, non-text strokes >= 3:1) on all dark surfaces."""
from __future__ import annotations

import pytest

from src.shoreline_remediation import ui_theme as T

SURFACES = (T.PALETTE["background"], T.PALETTE["secondary_background"], T.PALETTE["card"])
TEXT = ("text", "text_secondary", "teal", "blue", "highlight")


def _lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ratio(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("name", [n for n in TEXT if n in T.PALETTE])
def test_text_colours_meet_aa(name):
    assert all(ratio(T.PALETTE[name], s) >= 4.5 for s in SURFACES)


def test_neutral_stroke_meets_non_text_minimum():
    assert all(ratio(T.NEUTRAL, s) >= 3.0 for s in SURFACES)
