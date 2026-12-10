"""V8.2 WP11 (E-V82-11a): committed tide-control artifacts are internally consistent with the pre-registered rule."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "results/v8_2_tide"


def test_checksums():
    for line in (OUT / "SHA256SUMS.txt").read_text().splitlines():
        h, name = line.split("  ")
        assert hashlib.sha256((OUT / name).read_bytes()).hexdigest() == h, name


def test_c0_reproduces_v7_5_exactly():
    s = json.loads((OUT / "summary.json").read_text())
    r = s["c0_reproduces_v7_5"]
    assert r["max_abs_diff"] == 0.0 and r["missing"] == 0 and r["n_compared"] > 5000


def test_decision_follows_frozen_rule():
    s = json.loads((OUT / "summary.json").read_text())
    t = pd.read_csv(OUT / "tide_effect.csv")
    n_blocks = int((t.share_pos_sig >= 0.5).sum())
    assert n_blocks == s["blocks_with_majority_positive_significant_tide_coef"]
    u = s["usable"]
    for ctl, v in u.items():
        assert v["usable"] == (v["share_of_c0_cells"] >= 0.70 and v["min_years_any_block"] >= 6), ctl
    expect = ("SHOW_C4_NEXT_TO_C0" if u["C4"]["usable"] and n_blocks >= 4 else
              "SHOW_C1_NEXT_TO_C0" if u["C1"]["usable"] else "KEEP_C0_DESCRIPTIVE_WITH_UPDATED_CAVEAT")
    assert s["decision"] == expect and s["status"] == "DESCRIPTIVE"
