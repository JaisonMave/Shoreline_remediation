"""V6 Session 6: ML-T2 soil PAH benchmark - anti-leakage, exact reproduction, committed artefacts, loaders and UI."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import model_validation_data as MV  # noqa: E402
from validation import f5_process_v3 as F  # noqa: E402
from validation import ml_pah_hybrid_benchmark as B  # noqa: E402

MB = B.MB
RESULTS = ROOT / "results" / "ml_benchmarks"
APP = str(ROOT / "src" / "shoreline_remediation" / "dashboard.py")
LEAK_MODELS = ["B_emp_fold", "P_v3c_burial_calibrated", "GP_Exact", "Hybrid_Pv3_Plus_ExactGP", "Hybrid_Bemp_Plus_ExactGP",
               "Hybrid_Pv3_Plus_HGBR_Mono", "Quantile_L1", "Convex_Stack"]


# ---------------------------------------------------------------------------------------------------------------
# Real core set with synthetic process draws (the leakage property does not depend on the engine)

@pytest.fixture(scope="module")
def core():
    df, f5 = B.build_f5_set("core")
    return df, f5, B.all_cells()


def _draws(df, n=120, seed=3):
    rng = np.random.default_rng(seed)
    k = rng.gamma(2.0, 0.15, size=(n, 1))
    return -k * df.elapsed.to_numpy(float)[None, :] + rng.normal(0, 0.2, size=(n, len(df)))


def _run(df, cells, draws, models, fold=0):
    spec = B.make_spec(loso=False)
    fac = B.factories(spec, cells, set(df.station), draws, df.code.to_numpy(), None, models)
    return MB.run_outer_cv(df, spec, fac, "fold", folds=[fold], conformal_schemes=("cross",), alpha=B.ALPHA,
                           keep_artifacts=True, n_jobs=4)


def _same_fit(a, b, with_pred=True) -> None:
    assert a.artifacts.keys() == b.artifacts.keys()
    for k in a.artifacts:
        np.testing.assert_array_equal(a.artifacts[k], b.artifacts[k], err_msg=f"{a.model}: artifact {k}")
    for s in a.conformal:
        assert a.conformal[s]["offsets"] == b.conformal[s]["offsets"], f"{a.model}: {s} offsets"
        np.testing.assert_array_equal(a.conformal[s]["resid"], b.conformal[s]["resid"])
    assert a.info == b.info
    if with_pred:
        np.testing.assert_array_equal(a.pred, b.pred)
        if a.native_lo is not None:
            np.testing.assert_array_equal(a.native_lo, b.native_lo)
            np.testing.assert_array_equal(a.native_hi, b.native_hi)


def _corrupt(df, cells, stations, rng):
    """Corrupt every target of `stations`: the evaluation rows and every station_campaign cell B_emp_fold reads."""
    d, c = df.copy(), cells.copy()
    m = d.station.isin(stations)
    d.loc[m, "obs"] = rng.normal(40, 20, m.sum())
    mc = c.station.isin(stations)
    c.loc[mc, "y"] = rng.normal(30, 10, mc.sum())
    return d, c


@pytest.fixture(scope="module")
def leakage_runs(core):
    df, _, cells = core
    draws = _draws(df)
    rng = np.random.default_rng(11)
    test_st = set(df.station[df.fold == 0])
    train_st = set(df.station[df.fold == 1])
    y_bad, c_bad = _corrupt(df, cells, test_st, rng)
    t_bad, ct_bad = _corrupt(df, cells, train_st, rng)
    return {"clean": _run(df, cells, draws, LEAK_MODELS), "test_bad": _run(y_bad, c_bad, draws, LEAK_MODELS),
            "train_bad": _run(t_bad, ct_bad, draws, LEAK_MODELS)}


@pytest.mark.parametrize("i", range(len(LEAK_MODELS)), ids=LEAK_MODELS)
def test_outer_test_target_corruption_changes_no_fit_residual_weight_or_offset(leakage_runs, i):
    _same_fit(leakage_runs["clean"][i], leakage_runs["test_bad"][i])


@pytest.mark.parametrize("i", range(len(LEAK_MODELS)), ids=LEAK_MODELS)
def test_training_target_corruption_does_change_the_fit(leakage_runs, i):
    a, b = leakage_runs["clean"][i], leakage_runs["train_bad"][i]
    assert any(not np.array_equal(a.artifacts[k], b.artifacts[k]) for k in a.artifacts) or \
        a.conformal["cross"]["offsets"] != b.conformal["cross"]["offsets"]


def test_inner_artifacts_named_for_the_leakage_tests(leakage_runs):
    arts = {r.model: r.artifacts for r in leakage_runs["clean"]}
    assert {"k", "n_excluded"} <= arts["B_emp_fold"].keys() and "weights" in arts["P_v3c_burial_calibrated"]
    assert {"kernel_theta", "gp_X", "gp_y", "scaler_mean"} <= arts["GP_Exact"].keys()
    for h in ("Hybrid_Pv3_Plus_ExactGP", "Hybrid_Bemp_Plus_ExactGP", "Hybrid_Pv3_Plus_HGBR_Mono"):
        assert "oof_resid" in arts[h]
    assert {"w", "oof_base"} <= arts["Convex_Stack"].keys() and 0.0 <= float(arts["Convex_Stack"]["w"][0]) <= 1.0
    res = {r.model: r for r in leakage_runs["clean"]}
    assert res["Hybrid_Pv3_Plus_ExactGP"].native_lo is not None and res["GP_Exact"].native_lo is not None
    assert res["Hybrid_Pv3_Plus_HGBR_Mono"].native_lo is None


def test_inner_oof_base_residuals_never_see_the_inner_validation_station(core):
    """B_emp_fold and P_v3c inner OOF residuals: each inner-validation station is predicted by a base fitted without it."""
    df, _, cells = core
    draws = _draws(df)
    spec = B.make_spec(loso=False)
    tr = df[df.fold != 0]
    fac = B.factories(spec, cells, set(df.station), draws, df.code.to_numpy(), None,
                      ["Hybrid_Bemp_Plus_ExactGP", "Hybrid_Pv3_Plus_ExactGP"])
    for name, base in (("Hybrid_Bemp_Plus_ExactGP", lambda: B.BempModel(cells, set(df.station))),
                       ("Hybrid_Pv3_Plus_ExactGP", lambda: B.ProcessModel(draws, df.code.to_numpy()))):
        h = fac[name]().fit(tr, spec)
        y = tr.obs.to_numpy(float)
        expected = np.empty(len(tr))
        for itr, iva in MB.grouped_folds(tr.station, spec.inner_splits):
            m = base().fit(tr.iloc[itr], spec)
            if isinstance(m, B.BempModel):
                assert set(tr.station.iloc[iva]) <= m.excluded_ and set(df.station[df.fold == 0]) <= m.excluded_
            expected[iva] = m.predict(tr.iloc[iva].drop(columns="obs"))
        np.testing.assert_allclose(h.oof_resid_, y - expected, rtol=0, atol=1e-12)
        in_sample = y - base().fit(tr, spec).predict(tr.drop(columns="obs"))
        assert not np.allclose(h.oof_resid_, in_sample)


def test_bemp_excludes_every_universe_station_outside_training_and_matches_fit_m1(core):
    df, _, cells = core
    spec = B.make_spec(loso=False)
    tr = df[~df.fold.isin([0, 3])]
    m = B.BempModel(cells, set(df.station)).fit(tr, spec)
    assert m.excluded_ == frozenset(set(df.station) - set(tr.station))
    ref = B.PD.fit_m1(cells[~cells.station.isin(m.excluded_)])
    assert m.m_["k"] == ref["k"] and m.m_["k_pooled"] == ref["k_pooled"]


def test_process_model_reproduces_f5_calibrate_fold_by_fold():
    rng = np.random.default_rng(5)
    st = np.repeat([f"s{i}" for i in range(30)], rng.integers(1, 4, 30))
    t = pd.DataFrame({"station": st, "obs": rng.normal(-0.5, 0.8, len(st))})
    t["code"] = pd.factorize(t.station)[0]
    t["fold"] = t.code % F.N_FOLDS
    pred = rng.normal(-0.5, 0.7, size=(80, len(t)))
    cal = F.calibrate(pred, t)
    spec = MB.TaskSpec(("code",), "obs", "station", None, {}, inner_splits=4, seed=1)
    for fold in range(F.N_FOLDS):
        test = t.fold.eq(fold)
        m = B.ProcessModel(pred, t.code.to_numpy()).fit(t[~test], spec)
        np.testing.assert_allclose(m.predict(t[test]), cal["calibrated"][test.to_numpy()], rtol=0, atol=1e-15)
        lo, hi = m.predict_interval(t[test])
        np.testing.assert_allclose(lo, cal["p05"][test.to_numpy()], rtol=0, atol=1e-15)
        np.testing.assert_allclose(hi, cal["p95"][test.to_numpy()], rtol=0, atol=1e-15)


def test_exact_gp_native_interval_and_row_limit():
    from scipy.stats import norm
    rng = np.random.default_rng(2)
    X = pd.DataFrame(rng.normal(size=(60, 3)), columns=["a", "b", "c"]).assign(g=np.arange(60) // 3)
    X["y"] = X.a - 0.5 * X.b + rng.normal(0, 0.3, 60)
    spec = MB.TaskSpec(("a", "b", "c"), "y", "g", None, {}, inner_splits=4, seed=4)
    m = MB.ExactGP(restarts=0).fit(X, spec)
    mu, sd = m.gp_.predict(m.scaler_.transform(X[["a", "b", "c"]].to_numpy(float)), return_std=True)
    lo, hi = m.predict_interval(X, 0.10)
    np.testing.assert_allclose(lo, mu - norm.ppf(0.95) * sd)
    np.testing.assert_allclose(hi, mu + norm.ppf(0.95) * sd)
    n = MB.MAX_EXACT_GP_ROWS + 1
    big = pd.DataFrame(rng.normal(size=(n, 3)), columns=["a", "b", "c"]).assign(g=np.arange(n), y=rng.normal(size=n))
    with pytest.raises(ValueError, match="exact GP refused"):
        MB.ExactGP().fit(big, spec)


def test_spline_basis_keeps_linear_columns_standardised_and_unsplined():
    rng = np.random.default_rng(8)
    X = np.column_stack([rng.normal(size=80), rng.integers(0, 5, 80), rng.normal(size=80)]).astype(float)
    b = MB._Basis({"n_knots": 4, "degree": 3, "linear_idx": [1]}).fit(X)
    Z = b.transform(X)
    plain = MB._Basis({"n_knots": 4, "degree": 3}).fit(X[:, [0, 2]]).transform(X[:, [0, 2]])
    np.testing.assert_allclose(Z[:, :-1], plain)
    np.testing.assert_allclose(Z[:, -1], MB.Standardizer().fit(X[:, [1]]).transform(X[:, [1]])[:, 0])
    assert {"lin_scaler_mean", "lin_scaler_sd"} <= b.artifacts().keys()


# ---------------------------------------------------------------------------------------------------------------
# Committed artefacts and cheap reproduction

@pytest.fixture(scope="module")
def lb():
    return pd.read_csv(RESULTS / "pah_hybrid_leaderboard.csv")


def test_committed_leaderboard_reproduces_f5_and_is_complete(lb):
    for s in ("core", "extended"):
        t = lb[lb.set == s].set_index("model")
        assert set(t.index) == set(B.MODELS)
        assert (t.n_stations.iloc[0], t.n_cells.iloc[0]) == {"core": (61, 130), "extended": (85, 188)}[s]
        for m, ref in B.REF[s].items():
            assert round(float(t.loc[m, "MAE"]), 4) == ref
    abl = pd.read_csv(ROOT / "results" / "f5_process_v3" / "ablation_cv.csv")
    for s in ("core", "extended"):
        for m in ("B_emp_fold", "P_v3c_burial_calibrated"):
            a = abl[(abl.set == s) & (abl.model == m)].iloc[0]
            r = lb[(lb.set == s) & (lb.model == m)].iloc[0]
            for c in ("MAE", "bias", "MAE_heavy", "MAE_moderate"):
                assert abs(r[c] - a[c]) < 1e-6, (s, m, c)


def test_verdicts_follow_the_prespecified_gates_and_promote_nothing(lb):
    core = lb[lb.set == "core"]
    allowed = {"reference", "candidate_for_owner_promotion_review", "point_gain_fails_gates", "not_better_than_B_emp_fold"}
    assert set(core.verdict) <= allowed
    assert (core[core.model.isin(B.REFERENCE)].verdict == "reference").all()
    gates = core[["gate_a_point", "gate_b_bias", "gate_c_winkler", "gate_d_class_coverage"]].astype(bool)
    nonref = ~core.model.isin(B.REFERENCE)
    cand = nonref & gates.all(axis=1)
    assert (core.verdict == "candidate_for_owner_promotion_review").eq(cand).all()
    assert (core.verdict[nonref & ~cand & gates.gate_a_point] == "point_gain_fails_gates").all()
    assert lb[lb.set == "extended"].verdict.str.startswith("diagnostic:").all()
    lo = pd.read_csv(RESULTS / "pah_loso_state_diagnostic.csv")
    assert set(lo.label.dropna()) == {"diagnostic_only", "not_applicable: no process scenario for the none/unknown classes outside LA"}
    assert set(lo[lo.label == "diagnostic_only"].holdout) == {*B.STATES, "pooled"}
    assert not (lo[lo.label == "diagnostic_only"].model.isin(B.PROCESS_MODELS)).any()
    iv = pd.read_csv(RESULTS / "pah_intervals.csv")
    assert set(iv.interval_type) == {"cross_conformal", "native"}
    assert set(iv[iv.interval_type == "native"].model) == {m for m in B.MODELS if (lb[lb.model == m].native_coverage.notna()).any()}
    summary = (RESULTS / "pah_summary.txt").read_text(encoding="utf-8")
    assert "Nothing is promoted" in summary and "registry" in summary


def test_cheap_rerun_matches_committed_rows(core, lb, tmp_path):
    df, f5, cells = core
    models = ["M0_zero", "B_emp_fold", "Quantile_L1", "Huber"]
    spec = B.make_spec(loso=False)
    fac = B.factories(spec, cells, set(df.station), None, None, None, models)
    res = MB.run_outer_cv(df, spec, fac, "fold", conformal_schemes=("cross",), alpha=B.ALPHA, n_jobs=4)
    new, _, preds = B.score_set("core", df, res, spec, list(fac))
    np.testing.assert_allclose(B._wide(preds, "B_emp_fold", df, "pred"), f5.B_emp_fold.to_numpy(float), rtol=0, atol=1e-12)
    B._round(new).to_csv(tmp_path / "lb.csv", index=False, lineterminator="\n")
    new = pd.read_csv(tmp_path / "lb.csv").drop(columns="rank_MAE").set_index("model").sort_index()
    old = lb[lb.set == "core"].drop(columns="rank_MAE").set_index("model").loc[new.index, new.columns]
    pd.testing.assert_frame_equal(new, old, check_exact=False, rtol=1e-9, atol=1e-12)


def test_partial_runs_cannot_overwrite_committed_results():
    with pytest.raises(SystemExit):
        B.main(["--models", "M0_zero"])
    with pytest.raises(SystemExit):
        B.main(["--skip-loso"])


def test_benchmark_is_not_wired_into_decisions_or_registry():
    src = (ROOT / "src" / "shoreline_remediation" / "decision_pipeline.py").read_text(encoding="utf-8")
    assert "ml_benchmark" not in src and "ml_pah" not in src and "model_validation_data" not in src
    reg = (ROOT / "models" / "registry.json").read_text(encoding="utf-8")
    assert "ml_benchmarks" not in reg and "pah_hybrid" not in reg and "process_model_v3" not in reg


# ---------------------------------------------------------------------------------------------------------------
# Read-only loaders

def test_v6_loaders_read_the_committed_results():
    p = MV.process_v3_gate()
    assert p["available"] and p["gate_pass"] is False and p["card_status"] == "experimental"
    core = {r["model"]: r for r in p["rows"] if r["set"] == "core"}
    assert round(core["B_emp_fold"]["MAE"], 4) == 0.7635 and round(core["P_v3c_burial_calibrated"]["MAE"], 4) == 0.7925
    e = MV.ml_edge_loss()
    assert e["available"] and e["candidates"] == [] and e["reference_mae"] is not None
    m = MV.ml_pah()
    assert m["available"] and round(m["reference_mae"], 4) == 0.7635 and m["candidates"] == []
    assert len(m["core"]) == len(B.MODELS) and len(m["extended"]) == len(B.MODELS)
    assert m["loso"] is not None and {"LA", "MS", "AL", "FL", "pooled"} <= set(m["loso"].columns)
    b = MV.ml_beach()
    assert b["available"] and round(b["baseline_ibs"], 4) == 0.2156 and b["baseline_best"] is True


def test_v6_loaders_report_missing_files(monkeypatch, tmp_path):
    monkeypatch.setattr(MV, "ROOT", tmp_path)
    for f in (MV.process_v3_gate, MV.ml_edge_loss, MV.ml_pah, MV.ml_beach, MV.v6_1_refinements):
        r = f()
        assert r["available"] is False and r["reason"] and r["source"]


def test_v6_1_loader_reads_the_committed_results_and_the_registered_card():
    r = MV.v6_1_refinements()
    assert r["available"] and r["status"] == "diagnostic; nothing promoted"
    c = {x["model"]: x for x in r["C"]["rows"]}
    p = c[r["C"]["primary"]]
    assert r["C"]["primary"] == "HGBR_L1_Mono_ClassMean" and p["folds_better"] == 5
    assert (round(p["MAE"], 4), round(c["B_emp_fold"]["MAE"], 4)) == (0.6834, 0.7635)
    assert (round(p["bias_heavy"], 4), round(p["bias_moderate"], 4)) == (0.0251, -0.0004)
    assert r["C"]["hypotheses"]["HGBR_L1_Mono_ClassMean"]["verdict"] == MV.CANDIDATE
    assert r["A"]["verdict"] == "bottleneck_reduced_fails_gates" and r["A"]["gates"]["a_point"] is False
    assert r["B"]["primary"] == "Stack_LOTBO_9" and r["B"]["verdict"] == "point_gain_fails_gates"
    assert r["card"] == {"model_id": "pah_hgbr_l1_mono_v1", "state": "experimental", "card": "models/pah_hgbr_l1_mono_v1.json",
                         "failed_gates": ["independent-spill-or-prospective-holdout"]}


def test_v6_pah_loader_survives_a_missing_loso_file(monkeypatch, tmp_path):
    d = tmp_path / "results" / "ml_benchmarks"
    d.mkdir(parents=True)
    (d / "pah_hybrid_leaderboard.csv").write_bytes((RESULTS / "pah_hybrid_leaderboard.csv").read_bytes())
    monkeypatch.setattr(MV, "ROOT", tmp_path)
    m = MV.ml_pah()
    assert m["available"] and m["loso"] is None and m["loso_reason"]


def test_registry_states_are_unchanged():
    # V6.1: the owner-approved pah_hgbr_l1_mono_v1 card adds one experimental entry; validated stays at 2
    assert MV.state_counts() == {"validated": 2, "experimental": 9}    # V6.1 adds the HT-1.0 rev. 2 card


# ---------------------------------------------------------------------------------------------------------------
# Models page

def _text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info] + \
            [w.value for w in at.warning] + [e.value for e in at.error]
    for t in at.dataframe:
        parts += [str(c) for c in t.value.columns] + [str(v) for v in t.value.to_numpy().ravel()]
    return re.sub(r"<[^>]+>", " ", re.sub(r"<style.*?</style>", " ", " ".join(parts), flags=re.S))


def _models_page():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=300)
    at.run()
    at.segmented_control(key="page").set_value("evidence").run()   # V6.2: models is a sub-page of Evidence & Confidence
    at.session_state["sr_subpage"] = "models"
    at.run()
    assert not at.exception, at.exception
    return at


def test_models_page_v6_tab_shows_experimental_failed_gates_and_leaderboards():
    at = _models_page()
    from src.shoreline_remediation import ui_models
    assert ui_models.V6_TAB in [t.label for t in at.tabs]
    txt = _text(at)
    for s in ("Process model v3", "ML-T1 marsh-edge loss", "ML-T2 soil PAH decline", "ML-T3 sand-beach persistence",
              "Gate failed", "Experimental", "Candidates for owner review: none", MV.V6_FINDINGS_DOC, "0.7635", "0.7925",
              "HGBR_L1_Mono", "Hybrid_Pv3_Plus_ExactGP", "Baseline_Turnbull_4cat", "not in the registry",
              "V6.1 Refinements", "HGBR_L1_Mono_ClassMean", "0.6834", "5/5 folds", "pah_hgbr_l1_mono_v1",
              "independent-spill-or-prospective-holdout", "P_v4_class_geometry", "Stack_LOTBO_9", "bottleneck reduced, gates failed"):
        assert s in txt, s
    assert "validated" not in " ".join(m.value for m in at.markdown if "ML-T" in m.value).lower()


def test_models_page_v6_tab_falls_back_when_results_are_missing(monkeypatch):
    miss = lambda: MV._missing("file not found", "results/ml_benchmarks/x.csv")  # noqa: E731
    for name in ("process_v3_gate", "ml_edge_loss", "ml_pah", "ml_beach", "v6_1_refinements"):
        monkeypatch.setattr(MV, name, miss)
    from src.shoreline_remediation import model_performance as MP      # V8.2 Model performance tab reads the same files

    def no_ml(rel):
        if "ml_benchmarks" in rel:
            raise FileNotFoundError(rel)
        return MP._csv.__wrapped__(rel)
    monkeypatch.setattr(MP, "_csv", no_ml)
    MP.entries.cache_clear()                                            # entries() is cached per process
    try:
        at = _models_page()
    finally:
        MP.entries.cache_clear()
    txt = _text(at)
    for s in ("Process model v3 results", "ML-T1 edge-loss leaderboard", "ML-T2 soil PAH leaderboard",
              "ML-T3 sand-beach diagnostic", "V6.1 refinement results"):
        assert s in txt, s
    assert "HGBR_L1_Mono" not in txt and "Model inventory" in [t.label for t in at.tabs]
