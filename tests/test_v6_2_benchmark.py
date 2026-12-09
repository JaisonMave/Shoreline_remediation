"""Tests for src/shoreline_remediation/benchmark_compare.py and validation/v6_2_benchmark_run.py.
Unit tests use hand-made fixtures; regression tests check overlap with published numbers (software tests, not validation)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.shoreline_remediation import benchmark_compare as BC
from validation import v6_2_benchmark_run as R

ROOT = Path(__file__).resolve().parents[1]


def fixture():
    return pd.DataFrame({
        "unit_id": list("abcdef"), "group": ["g1", "g1", "g2", "g2", "g3", "g3"], "region": "r",
        "observed": [1.0, 3.0, 0.0, 2.0, -1.0, 5.0], "pre_rate": [1.0, 1.0, 0.5, 0.5, 0.0, 2.0],
        "mdl": [1.0, 2.0, 0.0, 2.0, 0.0, 4.0]})


def preds():
    return BC.standard_baselines() + [BC.stored("M", "mdl", lo_offset=-1.0, hi_offset=1.0)]


def test_metrics_and_signs():
    r = BC.compare(fixture(), preds(), n_boot=200)
    s = r.summary.set_index("predictor")
    assert s.loc["B0", "MAE"] == pytest.approx(np.mean([1, 3, 0, 2, 1, 5]))
    assert s.loc["M", "MAE"] == pytest.approx(np.mean([0, 1, 0, 0, 1, 1]))
    assert s.loc["M", "mean_signed_error"] == pytest.approx(np.mean([0, -1, 0, 0, 1, -1]))
    assert s.loc["M", "RMSE"] == pytest.approx(np.sqrt(3 / 6))
    assert s.loc["M", "skill_vs_B0"] == pytest.approx(1 - (3 / 6) / (12 / 6))
    assert s.loc["M", "interval_coverage"] == 1.0 and s.loc["M", "interval_mean_width"] == pytest.approx(2.0)
    assert r.n_groups == 3


def test_regional_baseline_never_sees_own_fold():
    u = fixture()
    p = BC.b2_regional_mean()(u)["pred"]
    assert p[0] == pytest.approx(np.mean([0, 2, -1, 5]))          # g1 predicted from g2, g3 only
    u2 = u.copy(); u2.loc[u2.group == "g1", "observed"] = 1e6     # changing g1 outcomes must not change g1 predictions
    assert BC.b2_regional_mean()(u2)["pred"][:2].tolist() == p[:2].tolist()
    assert BC.b2m_regional_median()(u)["pred"][0] == pytest.approx(np.median([0, 2, -1, 5]))
    u3 = u.assign(region=["r1"] * 2 + ["r2"] * 4)                  # single fold in a region -> no value
    assert np.isnan(BC.b2_regional_mean()(u3)["pred"][:2]).all()


def test_identical_intersection_and_drops():
    u = fixture()
    u.loc[1, "mdl"] = np.nan
    u["eligible"] = [True, True, True, True, False, True]
    u["ineligible_reason"] = ["", "", "", "", "outside edge band", ""]
    r = BC.compare(u, preds(), n_boot=100)
    assert r.n_input == 6 and r.n_units == 4
    assert set(r.summary.n_units) == {4}
    assert sorted(r.drops.reason) == ["ineligible: outside edge band", "no value from M"]


def test_b0_required_and_unique_names():
    with pytest.raises(ValueError):
        BC.compare(fixture(), [BC.b1_local_trend()])
    with pytest.raises(ValueError):
        BC.compare(fixture(), [BC.b0_no_change(), BC.b0_no_change()])


def test_bootstrap_seed_determinism():
    a = BC.compare(fixture(), preds(), n_boot=300).summary
    b = BC.compare(fixture(), preds(), n_boot=300).summary
    c = BC.compare(fixture(), preds(), n_boot=300, seed=1).summary
    pd.testing.assert_frame_equal(a, b)
    assert not a["skill_vs_B0_lo95"].equals(c["skill_vs_B0_lo95"])
    assert BC.SEED == 20261209 and BC.N_BOOT == 2000


@pytest.fixture(scope="module")
def runs():
    return R.run(n_boot=200)


def _mae(runs, ds, pred):
    return runs[ds][1].summary.set_index("predictor").loc[pred, "MAE"]


def test_texas_matches_published_txy3(runs):
    res = json.loads((ROOT / "results/txy_edge_v3/txy_results.json").read_text())
    c = res["2018"]["metrics"]["cell"]
    assert _mae(runs, "TX_TXY3_2018", "edge_loss_v1") == pytest.approx(c["M1"]["mae"], abs=1e-9)
    assert _mae(runs, "TX_TXY3_2018", "B0") == pytest.approx(c["Zero"]["mae"], abs=1e-9)
    assert round(_mae(runs, "TX_TXY3_2018", "edge_loss_v1"), 3) == 2.129 and round(_mae(runs, "TX_TXY3_2018", "B0"), 3) == 1.946
    assert runs["TX_TXY3_2018"][1].n_units == c["n"] == 278
    c16 = res["2016"]["metrics"]["cell"]
    assert _mae(runs, "TX_TXY3_2016", "edge_loss_v1") == pytest.approx(c16["M1"]["mae"], abs=1e-9)


def test_p2_matches_published(runs):
    pooled = pd.read_csv(ROOT / "results/p2_basin_holdout/pooled.csv").iloc[0]
    assert _mae(runs, "LA_P2_heldout_basins", "edge_loss_v1") == pytest.approx(pooled.MAE_M1, abs=5e-4)
    assert _mae(runs, "LA_P2_heldout_basins", "P2_M0") == pytest.approx(pooled.MAE_M0, abs=5e-4)
    assert runs["LA_P2_heldout_basins"][1].n_units == int(pooled.cells)
    pb = pd.read_csv(ROOT / "results/p2_basin_holdout/per_basin.csv").set_index("basin")
    r = runs["LA_P2_heldout_basins"][1].by_breakdown
    b = r[(r.breakdown == "basin") & (r.predictor == "edge_loss_v1")].set_index("level").MAE
    assert b["barataria"] == pytest.approx(pb.loc["barataria", "MAE_M1"], abs=5e-4)
    assert b["breton"] == pytest.approx(pb.loc["breton", "MAE_M1"], abs=5e-4)


def test_grand_bay_matches_mpx(runs):
    m = pd.read_csv(ROOT / "results/map_point_external_check_v1/location_metrics.csv")
    m = m[m.location_id == "GB-1.0"].set_index("model").mae
    assert _mae(runs, "GB1_MPX_units", "B0") == pytest.approx(m["no_change"])
    assert _mae(runs, "GB1_MPX_units", "edge_loss_v1") == pytest.approx(m["edge_loss_v1"])
    assert _mae(runs, "GB1_MPX_units", "HT-1.0r2_prior") == pytest.approx(m["ht_rev2"])
