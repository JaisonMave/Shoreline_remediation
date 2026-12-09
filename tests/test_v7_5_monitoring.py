"""V7.5-3: committed monitoring outputs are internally consistent, carry their support, and infer nothing about oil."""
import hashlib
import json
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "results/v7_5_monitoring"


def test_checksums_match():
    for line in (OUT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256((OUT / name).read_bytes()).hexdigest() == digest, name


def test_summary_matches_tables_and_support_is_reported():
    s = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    cy = pd.read_csv(OUT / "cell_year_indicators.csv", dtype={"cell": str, "block": str})
    assert s["n_cell_years"] == len(cy) and s["status"] == "DESCRIPTIVE"
    assert (cy.median_clear_scenes >= 3).all() and (cy.n_pixels > 0).all()          # preregistered minimum
    assert cy.water_fraction.between(0, 1).all() and set(cy.year) <= set(range(2014, 2025))
    assert "Tide stage is not controlled" in s["interpretation"]


def test_no_oil_or_pah_columns():
    for f in ("cell_year_indicators.csv", "cell_trends.csv"):
        cols = " ".join(pd.read_csv(OUT / f, nrows=1).columns).lower()
        assert "oil" not in cols and "pah" not in cols, f
