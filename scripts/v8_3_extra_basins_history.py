"""V8.3 X-LT6: HIST features for the training-only extra-basin cells (decision D14).

Thin wrapper: imports the UNCHANGED functions of scripts/v8_3_history_features.py (same USGS ScienceBase composite,
same cache data/raw/v8_3_history_cache/, git-ignored) and only substitutes the cell table and the output directory.
The history module's own outputs (data/external/v8_3_history/) are never written.  FEATURE CONSTRUCTION ONLY.

Usage: python scripts/v8_3_extra_basins_history.py [basin ...]     (default: all built basins)
       python scripts/v8_3_extra_basins_history.py --check          (recompute original cells, compare exactly)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import v8_3_history_features as H  # noqa: E402

EXTRA = ROOT / "data" / "external" / "v8_3_extra_basins"
BASINS = ("pontchartrain", "teche_vermilion", "mermentau")
ORIG = ROOT / "data" / "external" / "v8_3_history" / "cell_history_features.csv"


def cells_of(basin: str) -> pd.DataFrame:
    d = pd.read_csv(EXTRA / basin / "cells.csv", usecols=["cell", "basin", "ix", "iy", "cell_2km", "lat", "lon"])
    sp = d.cell.str.split("_", expand=True).astype(int)
    assert (sp[0].to_numpy() == d.ix.to_numpy()).all() and (sp[1].to_numpy() == d.iy.to_numpy()).all()
    return d[["cell", "basin", "ix", "iy", "cell_2km", "lat", "lon"]]


def run(cells: pd.DataFrame, out_dir: Path) -> pd.DataFrame:
    H.load_cells = lambda: cells
    H.OUT = out_dir
    H.stage_features()
    return pd.read_csv(out_dir / "cell_history_features.csv")


def check(n: int = 40) -> dict:
    """Recompute a sample of original cells through this wrapper and compare with the shipped original file."""
    import tempfile
    o = pd.read_csv(ORIG)
    s = o[o.basin == "breton"].sample(n // 2, random_state=0)
    s = pd.concat([s, o[o.basin == "barataria"].sample(n // 2, random_state=0)])
    cells = s[["cell", "basin", "ix", "iy", "cell_2km", "lat", "lon"]].reset_index(drop=True)
    with tempfile.TemporaryDirectory() as td:
        new = run(cells, Path(td))
    m = new.merge(o, on="cell", suffixes=("_new", "_old"), validate="1:1")
    res = {"n_cells": len(m), "max_abs_diff": {}, "n_mismatch": 0}
    cols = [c for c in o.columns if c.startswith("hist_") and c != "hist_source"]
    for c in cols:
        a, b = m[c + "_new"].to_numpy(float), m[c + "_old"].to_numpy(float)
        same = (a == b) | (np.isnan(a) & np.isnan(b))
        res["n_mismatch"] += int((~same).sum())
        res["max_abs_diff"][c] = float(np.nanmax(np.abs(a - b))) if np.isfinite(a - b).any() else 0.0
    return res


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--check"]:
        r = check()
        print(r)
        sys.exit(0 if r["n_mismatch"] == 0 else 1)
    for b in (args or BASINS):
        out = run(cells_of(b), EXTRA / b)
        print(b, out.shape)
