"""Tests for validation/v8_3_long_term.py (X-LT1/X-LT2). ALL data here are SYNTHETIC test fixtures, not observations."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(p))
import v8_3_long_term as L  # noqa: E402
from shoreline_remediation import ml_benchmark as mb  # noqa: E402


def synth_panel():
    """SYNTHETIC: 4 cells with known land fractions / dates."""
    return pd.DataFrame({
        "cell": ["a", "b", "c", "d"], "basin": ["terrebonne"] * 4,
        "land_fraction_2010": [0.5, 0.5, 0.95, 0.5], "valid_fraction_2010": [1.0, 1.0, 1.0, 1.0],
        "block_land_fraction_2010": [0.4, 0.4, 0.4, 0.4], "flight_date_2010": ["2010-01-01"] * 4,
        "land_fraction_t": [0.4, 0.4, 0.9, 0.4], "flight_date_t": ["2015-01-01"] * 4, "rate": [1.0, 1.0, 0.0, 1.0]})


def synth_lt():
    """SYNTHETIC LT records (year Y flight 2022-12-31 ~ 13 years after 2010-01-01)."""
    return pd.DataFrame({
        "cell": ["a", "b", "c", "d"], "land_fraction": [0.3, 0.3, 0.3, np.nan],
        "valid_fraction": [1.0, 0.5, 1.0, 1.0], "flight_date": ["2023-01-01"] * 4,
        "block_land_fraction": [0.45, 0.45, 0.45, 0.45]})


def test_rate_and_filters_synthetic():
    d = L.lt_cell_rates(synth_panel(), synth_lt())
    yrs = (pd.Timestamp("2023-01-01") - pd.Timestamp("2010-01-01")).days / 365.25
    a = d.set_index("cell").loc["a"]
    assert a.rate_lt == pytest.approx((0.5 - 0.3) * 100 / yrs)
    assert a.rate_1523 == pytest.approx((0.4 - 0.3) * 100 / ((pd.Timestamp("2023-01-01") - pd.Timestamp("2015-01-01")).days / 365.25))
    f = d.set_index("cell")
    assert bool(f.loc["a", "pass_block"])
    assert not f.loc["b", "pass_valid"]          # valid_fraction 0.5 < 0.9
    assert not f.loc["c", "pass_edge"]           # land_2010 0.95 outside [0.1, 0.9]
    assert not f.loc["d", "has_lt"]              # no record
    # block-share filter: |0.45 - 0.4| = 0.05 passes; 0.6 fails
    lt = synth_lt(); lt["block_land_fraction"] = 0.6
    assert not L.lt_cell_rates(synth_panel(), lt).pass_block.any()
    att = L.attrition_table(d).set_index("basin").loc["ALL"]
    assert (att.n_panel, att.has_record, att["pass_edge_0.1_0.9"], att["pass_valid_0.9_both"],
            att["pass_block_share_0.15"]) == (4, 3, 2, 1, 1)


def synth_cells():
    """SYNTHETIC cells: 2 basins, known units."""
    rng = np.random.default_rng(0)
    rows = []
    for b, seg_n in (("terrebonne", 2), ("barataria", 1)):
        for s in range(seg_n):
            for i in range(7 if s == 0 else 3):
                rows.append({"basin": b, "segment": f"S{s}", "ix": 10 * s + i // 4, "iy": 5, "max_oiling": "Heavy",
                             "rate_lt": float(i + 10 * s), "f": float(i)})
    return pd.DataFrame(rows)


def test_aggregation_synthetic():
    c = synth_cells()
    seg = L.aggregate_units(c, "seg", "rate_lt", ["f"])
    # segment S1 has only 3 cells (< 5) and is dropped; S0 of each basin has 7 cells with mean target 3
    assert sorted(seg.unit) == ["barataria|S0", "terrebonne|S0"]
    assert seg.y.tolist() == [3.0, 3.0] and seg.n_cells.tolist() == [7, 7]
    blk = L.aggregate_units(c, "blk", "rate_lt", ["f"], min_cells=4)
    # S0: ix = 0 (i=0..3) and 1 (i=4..6) -> 1 km block (ix//10, iy//10) is the same for both -> 7 cells
    assert (blk.n_cells == 7).sum() == 2
    assert set(blk.basin) == {"terrebonne", "barataria"}


def test_pm1_constraint_a_nonnegative():
    rng = np.random.default_rng(1)
    P = rng.uniform(0.1, 5, 300)
    for slope in (-2.0, 0.0, 1.5):                       # SYNTHETIC data with negative, zero and positive true slope
        df = pd.DataFrame({L.P_COL: P, "y": slope * P + rng.normal(0, 0.3, 300)})
        m = L.PM1().fit(df, mb.TaskSpec(features=(L.P_COL,), target="y", block_col="y"))
        assert m.a_ >= 0
        if slope < 0:
            assert m.a_ == 0.0 and m.b_ == pytest.approx(np.median(df.y))
        if slope > 0:
            assert m.a_ == pytest.approx(slope, abs=0.2)


def test_pm2_bounds_and_all_rows_predicted():
    rng = np.random.default_rng(2)
    n = 400
    df = pd.DataFrame({L.P_COL: rng.uniform(0.1, 5, n), L.EDGE_COL: rng.uniform(50, 800, n)})
    df["y"] = 0.5 * df[L.P_COL] ** 1.2 * (df[L.EDGE_COL] / 400) ** 0.5 * np.exp(rng.normal(0, 0.1, n)) - 0.3  # SYNTHETIC
    spec = mb.TaskSpec(features=(L.P_COL,), target="y", block_col="y")
    m = L.PM2().fit(df, spec)
    assert 0.5 <= m.theta_[1] <= 2.0 and 0.0 <= m.theta_[2] <= 2.0
    pr = m.predict(df.drop(columns=["y"]))
    assert len(pr) == n and np.isfinite(pr).all() and (pr > 0).all()      # predictions exist for R <= 0 rows too


def test_no_basin_in_both_train_and_test():
    df = pd.DataFrame({"basin": ["terrebonne"] * 4 + ["barataria"] * 3 + ["breton"] * 2, "x": range(9)})  # SYNTHETIC
    folds = L.lobo_folds(df)
    assert [f[0] for f in folds] == ["barataria", "breton", "terrebonne"]
    for b, tr, te in folds:
        assert set(df.basin.iloc[te]) == {b} and b not in set(df.basin.iloc[tr])
    with pytest.raises(AssertionError):
        L.assert_disjoint(df.iloc[:5], df.iloc[3:])


def test_run_protocol_lobo_and_interp_synthetic():
    rng = np.random.default_rng(3)
    n = 240
    df = pd.DataFrame({"basin": np.repeat(["terrebonne", "barataria", "breton"], n // 3),
                       "grp": [f"g{i // 4}" for i in range(n)]})
    df["x"] = rng.normal(size=n); df["y"] = 2 * df.x + rng.normal(0, 0.1, n)      # SYNTHETIC
    df["unit"] = np.arange(n); df["oil_mode"] = "NA"
    arms = {"OLS": (["x"], mb.OLSModel)}
    P = L.run_protocol(df, arms, "LOBO", n_jobs=1)
    assert len(P) == n and (P.fold == P.basin).all()           # each row predicted once, by a model that excluded its basin
    assert np.corrcoef(P.pred, P.y)[0, 1] > 0.99
    Q = L.run_protocol(df, arms, "interp", n_jobs=1)
    assert len(Q) == n and Q.row.is_unique
