"""Tests for the V8.3 standardised regression metrics engine."""
import hashlib
import json
import math

import numpy as np
import pandas as pd
import pytest

from src.shoreline_remediation import v8_3_metrics as m

Y = np.array([1.0, 2.0, 3.0, 4.0, 10.0])
P = np.array([1.5, 1.0, 3.5, 5.0, 8.0])


def test_hand_computed_basic():
    r = m.regression_metrics(Y, P)
    err = P - Y  # [.5,-1,.5,1,-2]
    sse = float(np.sum(err ** 2))  # 0.25+1+0.25+1+4 = 6.5
    sst = float(np.sum((Y - Y.mean()) ** 2))  # mean 4 -> 9+4+1+0+36 = 50
    assert sse == 6.5 and sst == 50.0
    assert r["r2"] == pytest.approx(1 - 6.5 / 50)
    assert r["rmse"] == pytest.approx(math.sqrt(6.5 / 5))
    assert r["mae"] == pytest.approx(5.0 / 5)
    assert r["medae"] == pytest.approx(1.0)
    assert r["bias"] == pytest.approx(-0.2)  # sum err = -1
    assert r["obs_sd"] == pytest.approx(math.sqrt(10.0))
    assert r["nrmse_sd"] == pytest.approx(r["rmse"] / math.sqrt(10))
    assert r["nrmse_range"] == pytest.approx(r["rmse"] / 9)
    assert r["n"] == 5 and r["n_eff_weight"] == pytest.approx(5)
    assert r["r2_status"] == "ok" and r["weighting"] == "unweighted"


def test_bias_sign_positive_is_overprediction():
    assert m.regression_metrics([1, 2, 3], [2, 3, 4])["bias"] == pytest.approx(1.0)


def test_matches_sklearn_unweighted_and_weighted():
    skm = pytest.importorskip("sklearn.metrics")
    rng = np.random.default_rng(3)
    y = rng.normal(size=40)
    p = y + rng.normal(scale=0.7, size=40)
    w = rng.uniform(0.1, 3, 40)
    for ww in (None, w):
        r = m.regression_metrics(y, p, weights=ww)
        assert r["r2"] == pytest.approx(skm.r2_score(y, p, sample_weight=ww))
        assert r["rmse"] == pytest.approx(math.sqrt(skm.mean_squared_error(y, p, sample_weight=ww)))
        assert r["mae"] == pytest.approx(skm.mean_absolute_error(y, p, sample_weight=ww))


def test_negative_r2_preserved_and_not_squared_correlation():
    y = np.array([1.0, 2.0, 3.0, 4.0])
    p = np.array([4.0, 3.0, 2.0, 1.0])  # perfectly anti-correlated
    r = m.regression_metrics(y, p)
    assert r["r2"] == pytest.approx(1 - 20 / 5)  # -3
    assert r["pearson_r"] == pytest.approx(-1.0)
    # pred worse than mean but positively correlated: still negative, != r^2
    p2 = np.array([11.0, 12.0, 13.0, 14.0])
    r2 = m.regression_metrics(y, p2)
    assert r2["r2"] < 0 and r2["pearson_r"] == pytest.approx(1.0)


def test_constant_target():
    r = m.regression_metrics([5, 5, 5], [4, 5, 6])
    assert r["r2"] is None and r["r2_status"] == "undefined_constant_target"
    assert r["nrmse_sd"] is None and r["nrmse_range"] is None and r["pearson_r"] is None
    assert r["rmse"] == pytest.approx(math.sqrt(2 / 3))


def test_nan_dropping_and_errors():
    r = m.regression_metrics([1, np.nan, 3, 4], [1, 2, np.nan, 5], weights=[1, 1, 1, np.nan])
    assert r["n"] == 1 and r["n_dropped_missing"] == 3
    with pytest.raises(ValueError):
        m.regression_metrics([1, 2], [1])
    with pytest.raises(ValueError):
        m.regression_metrics([1, 2], [1, 2], weights=[1, -1])
    with pytest.raises(ValueError):
        m.regression_metrics([1, 2], [1, 2], weights=[0, 0])
    with pytest.raises(ValueError):
        m.regression_metrics([np.nan], [1.0])


def test_unit_weights_equal_unweighted():
    a = m.regression_metrics(Y, P)
    b = m.regression_metrics(Y, P, weights=np.ones(5))
    for k in ("r2", "rmse", "mae", "medae", "bias", "pearson_r", "lin_ccc", "obs_sd"):
        assert a[k] == pytest.approx(b[k])
    assert b["weighting"] == "weighted"


def test_weighted_hand_case_uses_weighted_mean_in_sst():
    y = np.array([0.0, 10.0])
    p = np.array([1.0, 9.0])
    w = np.array([3.0, 1.0])
    r = m.regression_metrics(y, p, weights=w)
    ybar = 2.5
    sst = 3 * 2.5 ** 2 + 1 * 7.5 ** 2  # 75
    sse = 3 * 1 + 1 * 1  # 4
    assert r["obs_mean"] == pytest.approx(ybar)
    assert r["r2"] == pytest.approx(1 - sse / sst)
    assert r["n_eff_weight"] == pytest.approx(16 / 10)
    assert r["medae"] == pytest.approx(1.0)


def test_lin_ccc_hand_case():
    y = np.array([1.0, 2.0, 3.0])
    p = np.array([2.0, 3.0, 4.0])  # perfect correlation, shift of 1
    r = m.regression_metrics(y, p)
    # var=2/3 each, cov=2/3 -> 2*(2/3)/(4/3 + 1) = (4/3)/(7/3) = 4/7
    assert r["lin_ccc"] == pytest.approx(4 / 7)
    assert m.regression_metrics(y, y)["lin_ccc"] == pytest.approx(1.0)


def test_winkler_and_coverage_hand_case():
    y = np.array([1.0, 5.0, 9.0])
    lo = np.array([0.0, 0.0, 0.0])
    up = np.array([2.0, 4.0, 6.0])
    r = m.regression_metrics(y, y, lower=lo, upper=up, alpha=0.10)
    # widths 2,4,6; y=1 inside; y=5>4 -> +20*1; y=9>6 -> +20*3
    scores = [2.0, 4.0 + 20.0, 6.0 + 60.0]
    assert r["winkler"] == pytest.approx(np.mean(scores))
    assert r["coverage"] == pytest.approx(1 / 3)
    assert r["mean_width"] == pytest.approx(4.0)
    assert r["nominal"] == pytest.approx(0.9)
    # below lower
    r2 = m.regression_metrics([-1.0], [0.0], lower=[0.0], upper=[1.0], alpha=0.5)
    assert r2["winkler"] == pytest.approx(1.0 + 4 * 1.0)
    with pytest.raises(ValueError):
        m.regression_metrics([1], [1], lower=[2], upper=[1])


def test_skill_vs_baseline():
    base = np.full(5, Y.mean())
    r = m.regression_metrics(Y, P, baseline=base)
    assert r["baseline_rmse"] == pytest.approx(math.sqrt(10.0))
    assert r["skill_mse"] == pytest.approx(1 - 1.3 / 10.0)
    assert r["skill_rmse"] == pytest.approx(1 - math.sqrt(1.3) / math.sqrt(10.0))
    assert r["baseline_mae"] == pytest.approx(np.mean(np.abs(Y - 4.0)))
    assert r["skill_mae"] == pytest.approx(1 - 1.0 / np.mean(np.abs(Y - 4.0)))
    # model identical to baseline -> zero skill
    assert m.regression_metrics(Y, P, baseline=P)["skill_rmse"] == pytest.approx(0.0)


def _frame():
    return pd.DataFrame({
        "y": [1.0, 2.0, 3.0, 4.0, 5.0, 7.0],
        "p": [1.2, 1.9, 3.5, 3.0, 5.5, 6.0],
        "g": ["a", "a", "a", "b", "b", "c"],
    })


def test_group_metrics_and_group_weighted():
    df = _frame()
    gm = m.group_metrics(df, "y", "p", "g")
    assert list(gm["g"]) == ["a", "b", "c"] and list(gm["n"]) == [3, 2, 1]
    assert gm.loc[gm.g == "a", "rmse"].iloc[0] == pytest.approx(
        m.regression_metrics(df.y[:3], df.p[:3])["rmse"])
    gw = m.group_weighted(df, "y", "p", "g")
    w = np.array([1 / 3] * 3 + [1 / 2] * 2 + [1.0])
    man = m.regression_metrics(df.y, df.p, weights=w)
    for k in ("r2", "rmse", "mae", "bias", "lin_ccc"):
        assert gw[k] == pytest.approx(man[k])
    assert gw["weighting"] == "equal_per_group(g)"
    assert gw["n_groups"] == 3
    with pytest.raises(ValueError):
        m.group_weighted(df, "y", "p", "g", weights="y")


def test_bootstrap_determinism_and_cluster():
    df = _frame()
    a = m.bootstrap_ci(df, "y", "p", n_boot=200, seed=5)
    b = m.bootstrap_ci(df, "y", "p", n_boot=200, seed=5)
    c = m.bootstrap_ci(df, "y", "p", n_boot=200, seed=6)
    assert a == b and a != c
    lo, hi, pt = m.bootstrap_ci(df, "y", "p", metric="rmse", group="g", n_boot=300, seed=1)
    assert lo <= hi and pt == pytest.approx(m.regression_metrics(df.y, df.p)["rmse"])
    assert m.bootstrap_ci(df, "y", "p", metric="rmse", group="g", n_boot=300, seed=1) == (lo, hi, pt)
    # point estimate of r2 is the full-sample r2
    assert pt is not None
    df["base"] = df.y.mean()
    s = m.bootstrap_ci(df, "y", "p", metric="skill_rmse", baseline="base", n_boot=100, seed=2)
    assert s[2] == pytest.approx(m.regression_metrics(df.y, df.p, baseline=df.base)["skill_rmse"])


def test_paired_diff_ci():
    df = _frame()
    df["q"] = df["y"] + 0.05  # much better model
    lo, hi, pt = m.paired_diff_ci(df, "y", "q", "p", metric="rmse", group="g", n_boot=200, seed=0)
    assert pt < 0 and lo <= hi
    pt_exp = m.regression_metrics(df.y, df.q)["rmse"] - m.regression_metrics(df.y, df.p)["rmse"]
    assert pt == pytest.approx(pt_exp)
    assert m.paired_diff_ci(df, "y", "q", "p", metric="rmse", group="g", n_boot=200, seed=0) == (lo, hi, pt)


def test_back_transform():
    assert m.back_transform_log([0.0, 1.0]) == pytest.approx([1.0, math.e])
    assert m.back_transform_log([2.0], base="10", offset=1.0) == pytest.approx([99.0])
    assert m.back_transform_log([0.0], smearing=2.0) == pytest.approx([2.0])
    assert m.duan_smearing([0.0, 0.0]) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        m.back_transform_log([1.0], base="2")


def test_log_change_property():
    rng = np.random.default_rng(0)
    init = rng.normal(5, 2, 30)
    obs = init + rng.normal(-0.5, 0.4, 30)
    pred = init + rng.normal(-0.4, 0.4, 30) * 0.8
    out = m.log_change_metrics(obs, pred, init)
    a, c = out["absolute"], out["change"]
    assert a["rmse"] == pytest.approx(c["rmse"])
    assert a["mae"] == pytest.approx(c["mae"])
    assert a["bias"] == pytest.approx(c["bias"])
    assert a["r2"] != pytest.approx(c["r2"])
    sst_c = np.sum(((obs - init) - (obs - init).mean()) ** 2)
    assert c["r2"] == pytest.approx(1 - np.sum((obs - pred) ** 2) / sst_c)
    # baseline of "no change" (= initial) gives change-scale baseline of zeros
    out2 = m.log_change_metrics(obs, pred, init, baseline=init)
    assert out2["change"]["baseline_rmse"] == pytest.approx(math.sqrt(np.mean((obs - init) ** 2)))


def _pf(**over):
    base = dict(observation_id=["a", "b"], model_id="m1", target="t",
                observed=[1.0, 2.0], predicted=[1.5, 1.0], fold=["f1", "f2"],
                protocol="leave_one_basin_out")
    base.update(over)
    return m.make_prediction_frame(**base)


def test_prediction_frame_ok_and_columns():
    df = _pf()
    assert list(df.columns) == m.PREDICTION_EXPORT_COLUMNS
    assert df["residual"].tolist() == [-0.5, 1.0]  # observed - predicted
    assert df["basin"].isna().all() and len(df) == 2
    assert m.PREDICTION_EXPORT_COLUMNS[:3] == ["observation_id", "model_id", "model_version"]


def test_prediction_frame_validation_errors():
    with pytest.raises(ValueError, match="missing required"):
        m.make_prediction_frame(observation_id=["a"], model_id="m", target="t",
                                observed=[1.0], predicted=[1.0], fold=["f"])
    with pytest.raises(ValueError, match="unknown"):
        _pf(bogus=1)
    with pytest.raises(ValueError, match="inconsistent"):
        _pf(observed=[1.0, 2.0, 3.0])
    with pytest.raises(ValueError, match="numeric"):
        _pf(predicted=["x", "y"])
    with pytest.raises(ValueError, match="non-null"):
        _pf(model_id=[None, "m"])
    with pytest.raises(ValueError, match="duplicate"):
        _pf(observation_id=["a", "a"], fold="f1")
    with pytest.raises(ValueError, match="lower exceeds"):
        _pf(lower=[2.0, 2.0], upper=[1.0, 3.0], interval_method="x")
    with pytest.raises(ValueError, match="interval_method"):
        _pf(lower=[0.0, 0.0], upper=[1.0, 3.0])


def test_write_predictions_manifest(tmp_path):
    df = _pf(basin=["x", "y"], lower=[0.0, 0.0], upper=[2.0, 3.0], interval_method="split_conformal")
    man = m.write_predictions(df, tmp_path / "out" / "preds", config={"seed": 1})
    csv = tmp_path / "out" / "preds.csv"
    assert csv.exists()
    disk = json.loads((tmp_path / "out" / "preds.manifest.json").read_text())
    assert disk["rows"] == 2 and disk["config"] == {"seed": 1}
    assert disk["csv_sha256"] == hashlib.sha256(csv.read_bytes()).hexdigest() == man["csv_sha256"]
    assert disk["columns"] == m.PREDICTION_EXPORT_COLUMNS
    back = pd.read_csv(csv)
    assert list(back.columns) == m.PREDICTION_EXPORT_COLUMNS
    try:
        import pyarrow  # noqa: F401
    except ImportError:
        assert "parquet" not in disk
    else:
        assert (tmp_path / "out" / "preds.parquet").exists()
        assert disk["parquet_sha256"]
