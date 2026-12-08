"""V6 Session 5: anti-leakage, reproduction and determinism tests for the ML benchmark."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from shoreline_remediation import ml_benchmark as mb  # noqa: E402

RESULTS = ROOT / "results" / "ml_benchmarks"
FEATS = ("x1", "x2", "x3", "x4")
SPEC = mb.TaskSpec(FEATS, "y", "block", "cls", {"x3": 1, "x4": 1}, inner_splits=4, seed=7)


def synth(seed=0, blocks=10, cells=14):
    rng = np.random.default_rng(seed)
    rows = []
    for basin in "ABC":
        for b in range(blocks):
            shift = rng.normal(size=4)
            eff = rng.normal(0, 0.5)
            for c in range(cells):
                x = shift + rng.normal(size=4)
                cls = "NOO" if c < 9 else ("Light" if c < 12 else "Heavy")
                y = 0.6 * x[2] + 0.3 * x[3] - 0.2 * x[0] + eff + rng.normal(0, 1)
                rows.append({"basin": basin, "block": f"{basin}|{b}", "cls": cls, "y": y,
                             **dict(zip(FEATS, x))})
    return pd.DataFrame(rows)


def _ols():
    return mb.OLSModel()


def _hgbr():
    return mb.HGBRModel(max_iter=25)


def _gp():
    return mb.BlockGP(min_cells=3, restarts=0)


FAST = {
    "Ridge": lambda: mb.LinearModel("ridge", grid=(0.1, 10.0)),
    "Spline_Huber": lambda: mb.LinearModel("huber", spline={"n_knots": 4}, grid=(1e-2, 1.0)),
    "Spline_L1": lambda: mb.QuantileLinear(spline={"n_knots": 4}, alpha_grid=(1e-3, 1e-2), intervals=True),
    "HGBR_Q": lambda: mb.HGBRModel(intervals=True, max_iter=25),
    "XGB_Q": lambda: mb.XGBModel(intervals=True, n_estimators=25),
    "Forest": lambda: mb.ForestModel("rf", n_estimators=15),
    "BlockGP": _gp,
    "Nystroem": lambda: mb.NystroemGP(n_components=40, alphas=(0.1, 10.0)),
    "Hybrid_GP": lambda: mb.ResidualHybrid(_ols, _gp),
    "Hybrid_HGBR": lambda: mb.ResidualHybrid(_ols, _hgbr),
    "Stack": lambda: mb.ConvexStack(_ols, {"hgbr": _hgbr, "gp": _gp, "huber": lambda: mb.LinearModel("huber")}),
}


def _run(df, factories, fold="A", **kw):
    return mb.run_outer_cv(df, SPEC, factories, "basin", folds=[fold], conformal_schemes=("cross", "split"),
                           calib_col="basin", class_levels=("NOO", "Light", "Heavy"), min_cal=30,
                           keep_artifacts=True, **kw)


def _same_fit(a: mb.FoldResult, b: mb.FoldResult, with_pred=True) -> None:
    assert a.artifacts.keys() == b.artifacts.keys()
    for k in a.artifacts:
        np.testing.assert_array_equal(a.artifacts[k], b.artifacts[k], err_msg=f"{a.model}: artifact {k}")
    for s in a.conformal:
        assert a.conformal[s]["offsets"] == b.conformal[s]["offsets"], f"{a.model}: {s} offsets"
        np.testing.assert_array_equal(a.conformal[s]["resid"], b.conformal[s]["resid"])
    assert a.info == b.info
    if with_pred:
        np.testing.assert_array_equal(a.pred, b.pred)
        for s in a.conformal:
            np.testing.assert_array_equal(a.conformal[s]["lo"], b.conformal[s]["lo"])
        if a.native_lo is not None:
            np.testing.assert_array_equal(a.native_lo, b.native_lo)


def _differs(a: mb.FoldResult, b: mb.FoldResult) -> bool:
    return any(not np.array_equal(a.artifacts[k], b.artifacts[k]) for k in a.artifacts) or any(
        a.conformal[s]["offsets"] != b.conformal[s]["offsets"] for s in a.conformal)


@pytest.fixture(scope="module")
def leakage_runs():
    df = synth()
    test = df.basin.eq("A").to_numpy()
    rng = np.random.default_rng(99)
    y_bad = df.copy()
    y_bad.loc[test, "y"] = rng.normal(1000, 500, test.sum())
    x_bad = df.copy()
    x_bad.loc[test, list(FEATS)] = rng.normal(50, 20, (test.sum(), len(FEATS)))
    train_bad = df.copy()
    train_bad.loc[df.basin.eq("B"), "y"] += rng.normal(5, 3, df.basin.eq("B").sum())
    return {k: _run(v, FAST) for k, v in
            {"clean": df, "y_bad": y_bad, "x_bad": x_bad, "train_bad": train_bad}.items()}


@pytest.mark.parametrize("i", range(len(FAST)), ids=list(FAST))
def test_corrupting_outer_test_targets_changes_nothing(leakage_runs, i):
    _same_fit(leakage_runs["clean"][i], leakage_runs["y_bad"][i], with_pred=True)


@pytest.mark.parametrize("i", range(len(FAST)), ids=list(FAST))
def test_corrupting_outer_test_features_leaves_every_fitted_artifact_unchanged(leakage_runs, i):
    _same_fit(leakage_runs["clean"][i], leakage_runs["x_bad"][i], with_pred=False)


@pytest.mark.parametrize("i", range(len(FAST)), ids=list(FAST))
def test_corrupting_training_targets_does_change_the_fit(leakage_runs, i):
    assert _differs(leakage_runs["clean"][i], leakage_runs["train_bad"][i])


def test_named_inner_artifacts_are_exposed_for_the_leakage_tests(leakage_runs):
    arts = {r.model: r.artifacts for r in leakage_runs["clean"]}
    assert {"scaler_mean", "scaler_sd", "param"} <= arts["Ridge"].keys()
    assert any(k.startswith("knots_") for k in arts["Spline_L1"]) and "coef_q0.95" in arts["Spline_L1"]
    assert {"kernel_theta", "gp_X"} <= arts["BlockGP"].keys()
    assert {"landmarks", "gamma"} <= arts["Nystroem"].keys()
    assert "oof_resid" in arts["Hybrid_GP"] and "resid.kernel_theta" in arts["Hybrid_GP"]
    assert {"w", "oof_base"} <= arts["Stack"].keys()
    assert 0.0 <= float(arts["Stack"]["w"][0]) <= 1.0


class _NoTarget(mb.MeanModel):
    def predict(self, X):
        assert "y" not in X.columns
        return super().predict(X)


def test_outer_and_inner_predictions_never_receive_the_target():
    mb.run_outer_cv(synth(), SPEC, {"m": _NoTarget, "h": lambda: mb.ResidualHybrid(_NoTarget, _NoTarget),
                                    "s": lambda: mb.ConvexStack(_NoTarget, {"a": _NoTarget})},
                    "basin", conformal_schemes=("cross", "split"), calib_col="basin")


def test_hybrid_residual_learner_is_trained_on_inner_oof_residuals_not_in_sample():
    tr = synth()
    tr = tr[tr.basin != "A"]
    h = mb.ResidualHybrid(_ols, _gp).fit(tr, SPEC)
    y = tr.y.to_numpy()
    np.testing.assert_allclose(h.oof_resid_, y - mb.oof_predictions(_ols, tr, SPEC))
    in_sample = y - _ols().fit(tr, SPEC).predict(tr.drop(columns="y"))
    assert not np.allclose(h.oof_resid_, in_sample)


def test_convex_stack_weight_bounds_and_identical_candidate_gives_zero_weight():
    tr = synth()
    s = mb.ConvexStack(_ols, {"same": _ols}).fit(tr, SPEC)
    assert s.w_ == 0.0
    np.testing.assert_array_equal(s.predict(tr.drop(columns="y")), _ols().fit(tr, SPEC).predict(tr.drop(columns="y")))
    s2 = mb.ConvexStack(mb.MeanModel, {"ols": _ols}).fit(tr, SPEC)
    assert 0.5 < s2.w_ <= 1.0 and s2.choice_ == "ols"


def test_nystroem_landmarks_are_training_rows_only():
    tr = synth()
    tr = tr[tr.basin != "A"]
    m = mb.NystroemGP(n_components=30, alpha=1.0).fit(tr, SPEC)
    Z = m.scaler_.transform(tr[list(FEATS)].to_numpy())
    for row in m.ny_.components_:
        assert np.isclose(np.abs(Z - row).sum(axis=1), 0).any()


def test_exact_gp_refuses_cell_level_dense_kernel():
    rng = np.random.default_rng(0)
    n = mb.MAX_EXACT_GP_ROWS + 1
    df = pd.DataFrame(rng.normal(size=(n, 4)), columns=list(FEATS)).assign(y=rng.normal(size=n),
                                                                         block=np.arange(n).astype(str), cls="NOO")
    with pytest.raises(ValueError, match="exact GP refused"):
        mb.BlockGP(min_cells=1).fit(df, SPEC)


def test_conformal_helpers_match_v5_phase0():
    from validation import v5_p0_common as v5
    rng = np.random.default_rng(3)
    for n in (5, 19, 99, 100, 1234):
        r = rng.standard_t(3, n)
        assert mb.conformal_offsets(r) == v5.conformal_offsets(r)
    r = rng.normal(size=900)
    cls = rng.choice(list(v5.CLASSES), 900, p=[0.7, 0.1, 0.1, 0.05, 0.05])
    assert mb.class_offsets(r, cls, v5.CLASSES) == v5.class_offsets(r, cls)
    lo, hi, y = rng.normal(-1, 1, 50), rng.normal(1, 1, 50), rng.normal(0, 2, 50)
    np.testing.assert_array_equal(mb.winkler(lo, hi, y), v5.winkler(lo, hi, y))


def test_parallel_and_serial_runs_are_identical():
    df = synth(seed=5)
    fac = {"ols": _ols, "hgbr": _hgbr, "gp": _gp}
    a = mb.collect_predictions(mb.run_outer_cv(df, SPEC, fac, "basin", calib_col="basin"), df, SPEC)
    b = mb.collect_predictions(mb.run_outer_cv(df, SPEC, fac, "basin", calib_col="basin", n_jobs=2), df, SPEC)
    pd.testing.assert_frame_equal(a, b)


def test_block_bootstrap_is_paired_and_deterministic():
    rng = np.random.default_rng(1)
    a = rng.random(300)
    strata, blocks = np.repeat(["x", "y"], 150), np.repeat(np.arange(30), 10)
    assert mb.block_bootstrap_mae_diff(a, a, strata, blocks) == (0.0, 0.0, 0.0)
    r1 = mb.block_bootstrap_mae_diff(a, a + 0.1, strata, blocks)
    assert r1 == mb.block_bootstrap_mae_diff(a, a + 0.1, strata, blocks)
    assert np.allclose(r1, -0.1)


# ---------------------------------------------------------------------------------------------------------------
# Real-data reproduction and committed artefacts

@pytest.fixture(scope="module")
def bench():
    from validation import ml_edge_loss_benchmark as b
    return b


@pytest.fixture(scope="module")
def cheap_run(bench, tmp_path_factory):
    out = tmp_path_factory.mktemp("mlb")
    bench.main(["--models", "M0,OLS_M1,Huber,Quantile_L1", "--out", str(out), "--skip-within", "--skip-beach",
                "--n-jobs", "4"])
    return out


def test_ols_m1_reproduces_edge_loss_v1_and_p2_exactly(bench):
    d = bench.load_panel()
    assert len(d) == 12696 and d.block.nunique() == 575
    res = mb.run_outer_cv(d, bench.SPEC, {"M0": mb.MeanModel, "OLS_M1": mb.OLSModel}, "basin",
                          calib_col="basin", class_levels=bench.CLASSES)
    P = mb.collect_predictions(res, d, bench.SPEC).merge(d[["basin"]], left_on="row", right_index=True)
    card = json.loads(bench.CARD.read_text(encoding="utf-8"))
    mae = P.assign(ae=(P.pred - P.rate).abs()).groupby("model").ae.mean()
    assert abs(mae["OLS_M1"] - card["lobo_mae"]) < 1e-12
    assert abs(mae["M0"] - card["lobo_mae_no_predictor"]) < 1e-12
    o = P[P.model == "OLS_M1"]
    g = o[o.basin.isin(bench.GATED)]
    assert round((g.pred - g.rate).abs().mean(), 4) == bench.P2_REF["pooled_gated"]
    for b in bench.GATED:
        s = o[o.basin == b]
        assert round((s.pred - s.rate).abs().mean(), 4) == bench.P2_REF[b]
    im = mb.interval_metrics(o.rate, o.cross_lo, o.cross_hi)
    assert (round(im["coverage"], 3), round(im["mean_width"], 2), round(im["winkler"], 2)) == (0.901, 6.33, 11.30)


def test_cheap_rerun_matches_committed_benchmark_rows(cheap_run):
    for name, key in (("edge_loss_per_basin.csv", ["model", "scope"]),
                      ("edge_loss_intervals.csv", ["model", "interval_type", "scope", "basin", "class"])):
        new = pd.read_csv(cheap_run / name)
        old = pd.read_csv(RESULTS / name)
        old = old[old.model.isin(new.model.unique())]
        pd.testing.assert_frame_equal(new.sort_values(key).reset_index(drop=True),
                                      old[new.columns].sort_values(key).reset_index(drop=True))
    new = pd.read_csv(cheap_run / "edge_loss_leaderboard.csv").drop(columns="rank_pooled_mae").set_index("model")
    old = pd.read_csv(RESULTS / "edge_loss_leaderboard.csv").drop(columns="rank_pooled_mae").set_index("model")
    pd.testing.assert_frame_equal(new, old.loc[new.index, new.columns])


def test_partial_runs_cannot_overwrite_committed_results(bench):
    with pytest.raises(SystemExit):
        bench.main(["--models", "OLS_M1"])


def test_committed_leaderboard_is_complete_and_honest(bench):
    lb = pd.read_csv(RESULTS / "edge_loss_leaderboard.csv")
    assert set(lb.model) == set(bench.MODELS)
    assert set(lb.verdict) <= {"reference", "candidate_for_owner_promotion_review", "point_gain_fails_gates",
                               "not_better_than_OLS_M1"}
    assert (lb.loc[lb.model.isin(["OLS_M1", "M0"]), "verdict"] == "reference").all()
    w = pd.read_csv(RESULTS / "edge_loss_within_basin_diagnostic.csv")
    assert (w.diagnostic == bench.WITHIN_LABEL).all()
    assert not set(w.model) & set(lb.model) - set(bench.WITHIN_MODELS)
    summary = (RESULTS / "edge_loss_summary.txt").read_text(encoding="utf-8")
    assert bench.WITHIN_LABEL in summary and "registry" in summary


def test_beach_reproductions_and_ridge_wrapper(bench):
    from validation import v5_beach_sand as vb
    t = pd.read_csv(RESULTS / "beach_loso_diagnostic.csv")
    pooled = t[t.holdout == "pooled"].set_index("model").ibs
    for m, ref in bench.BEACH_REF.items():
        assert round(pooled[m], 4) == ref
    assert set(t.model) == set(bench.BEACH_MODELS)
    d = vb.load()
    assert len(d) == 1007
    np.testing.assert_allclose(bench.fit_pe_ridge(d, 0.01)["theta"], vb.fit_model(d)["theta"], atol=1e-6)


def test_benchmark_is_not_wired_into_decisions_or_registry():
    src = (ROOT / "src" / "shoreline_remediation" / "decision_pipeline.py").read_text(encoding="utf-8")
    assert "ml_benchmark" not in src
    assert "ml_benchmarks" not in (ROOT / "models" / "registry.json").read_text(encoding="utf-8")


def test_grouped_folds_keep_the_committed_tie_order_whatever_the_scikit_learn_version():
    """60 groups of 1-3 rows (many equal-sized groups). The expected assignment is the unshuffled GroupKFold rule that
    produced the committed V6/V6.1 results (NumPy default argsort of group sizes, reversed, lightest fold first).
    scikit-learn 1.9 orders ties differently; grouped_folds must not follow it."""
    rng = np.random.default_rng(7)
    sizes = rng.integers(1, 4, size=60)
    g = np.repeat(np.arange(60), sizes)
    folds = mb.grouped_folds(g, 4)
    fold_of_group = np.empty(60, int)
    for i, (tr, va) in enumerate(folds):
        fold_of_group[np.unique(g[va])] = i
        assert not set(g[tr]) & set(g[va])
    assert "".join(map(str, fold_of_group)) == "311002323012123031020201312330211023120132012303103312230201"
    assert sorted(np.concatenate([va for _, va in folds]).tolist()) == list(range(len(g)))
