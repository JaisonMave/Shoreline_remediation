"""Tests for validation/v8_3_x_lt6.py (X-LT6).  Fixtures are SYNTHETIC (generated here, labelled); they check software
behaviour only (training-set construction, scored-row identity, family composition), not scientific validity.
Checks on the built outputs run only if results/v8_3_experiments/x_lt6/ exists."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(_p))
import v8_3_x_lt6 as W  # noqa: E402
import v8_3_x_lt5 as V  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "x_lt6"


def synth(basins, n=40, seed=0, start=0):
    """SYNTHETIC rows: two numeric features, grp, y."""
    rng = np.random.default_rng(seed)
    rows = []
    for b in basins:
        rows.append(pd.DataFrame({"basin": b, "unit": [f"{b}|{i}" for i in range(n)], "grp": [f"{b}|{i // 5}" for i in range(n)],
                                  "oil_mode": "NOO", "n_cells": 1, "f1": rng.normal(size=n), "f2": rng.normal(size=n)}))
    d = pd.concat(rows, ignore_index=True)
    d["y"] = d.f1 + 0.1 * rng.normal(size=len(d))
    return d


def test_family_composition():
    f = W.make_families()
    assert len(f["EP"]) == 24 and f["EPH"] == f["EP"] + V.HIST and len(f["EPH"]) == 35
    assert not set(f["EP"]) & set(V.HIST)
    assert set(f["E0"]) <= set(f["EP"])
    assert W.mono_for(f["EP"]) == {k: 1 for k in ("log_fetch", "pre_rate", "log_wave_power_onshore", "inundation_depth_m")}
    assert "crms_sy_flood_gs_pct" not in W.mono_for(f["EPH"])
    assert all(c in W.mono_for(f["EPH"]) for c in ("hist_loss_rate_1km", "hist_frac_converted_250m"))
    assert not V.leakage_violations(f["EP"]) and not V.leakage_violations(f["EPH"])


def test_arm_table():
    arms = W.build_arms(W.make_families())
    assert set(arms) == {"E0:OLS"} | {f"{f}:{a}" for f in W.FAMILY_ORDER for a in ("OLS", "HGBR_L1_Mono", "ExtraTrees", "STACK")}


def test_extra_rows_never_scored_and_a_b_same_test_rows():
    orig = synth(W.BASINS, seed=1)
    extra = synth(W.EXTRA_BASINS, seed=2)
    allf = W.combine(orig, extra)
    fa, fb = W.make_folds(allf, "a"), W.make_folds(allf, "b")
    assert [x[0] for x in fa] == list(W.BASINS)
    for (b1, tra, tea), (b2, trb, teb) in zip(fa, fb):
        assert b1 == b2 and list(tea.index) == list(teb.index)         # identical scored rows
        assert (tea.role == "orig").all() and set(tea.basin) == {b1}   # only held-out original basin scored
        assert b1 not in set(tra.basin) and b1 not in set(trb.basin)
        assert set(tra.role) == {"orig"}
        assert set(trb.role) == {"orig", "extra"}
        assert set(trb.index) == set(tra.index) | set(allf[allf.role == "extra"].index)
        assert not set(trb.index) & set(teb.index)


def test_combine_rejects_collisions():
    orig = synth(W.BASINS)
    bad = synth(("barataria",))
    with pytest.raises(AssertionError):
        W.combine(orig, bad)
    ex = synth(W.EXTRA_BASINS)
    ex["unit"] = orig.unit.iloc[: len(ex)].to_numpy()
    with pytest.raises(AssertionError):
        W.combine(orig, ex)


def test_run_set_scores_only_original_rows_and_matches_ab_rows():
    from sklearn.linear_model import LinearRegression  # noqa: F401
    orig, extra = synth(W.BASINS, seed=3), synth(W.EXTRA_BASINS, seed=4)
    allf = W.combine(orig, extra)
    from shoreline_remediation import ml_benchmark as mb
    arms = {"OLS": dict(factory=mb.OLSModel, spec=mb.TaskSpec(features=("f1", "f2"), target="y", block_col="grp",
                                                               inner_splits=3, seed=1), feats=["f1", "f2"],
                        family="X", kind="OLS")}
    P = W.run_set(allf, arms, ("a", "b"), 1)
    assert set(P.basin) == set(W.BASINS)
    assert P.row.max() < len(orig)
    ra = P[P.tset == "a"].sort_values("row").row.to_numpy()
    rb = P[P.tset == "b"].sort_values("row").row.to_numpy()
    assert (ra == rb).all() and len(ra) == len(orig)


@pytest.mark.skipif(not (OUT / "leaderboard.csv").exists(), reason="X-LT6 outputs not built")
def test_built_outputs_consistent():
    lb = pd.read_csv(OUT / "leaderboard.csv")
    ir = pd.read_csv(OUT / "independent_recompute.csv")
    pd_ = pd.read_csv(OUT / "paired.csv")
    assert (ir.n == ir.n_leaderboard).all() and ir.r2_abs_diff.max() < 1e-4
    # identical scored rows across training sets
    n = lb.groupby(["set", "arm"]).n.nunique()
    assert (n == 1).all()
    assert set(lb.train_set) == {"a", "b", "c"}
    assert set(pd_.comparison) == {"(b) - (a)", "(c) - (a)"}
    ob = pd.read_csv(OUT / "observed.csv.gz")
    assert set(ob.basin) == set(W.BASINS)
