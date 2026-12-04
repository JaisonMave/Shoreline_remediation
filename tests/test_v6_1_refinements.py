"""V6.1 refinement study: anti-leakage, exact-reduction and output-guard tests for the three new model classes."""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from validation import v6_1_refinement_experiments as V  # noqa: E402

MB, EMB, H, PU = V.MB, V.E.mb, V.H, V.PU
CLASSES = ("heavy", "moderate", "light")
SHIFT = {"heavy": -1.0, "moderate": 0.5, "light": 1.5}


# ---------------------------------------------------------------------------------------------------------------
# Synthetic 4-basin frame (the leakage properties do not depend on the engine or the real panels)

def _frame(seed=0, n_basins=4, n_stations=10, n_rows=4) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for b, s in itertools.product(range(n_basins), range(n_stations)):
        cls = CLASSES[s % 3]
        for _ in range(n_rows):
            x1, x2 = rng.normal(size=2)
            rows.append({"basin": f"b{b}", "block": f"b{b}s{s}", "oil_class": cls, "x1": x1, "x2": x2,
                         "y": 0.8 * x1 - 0.3 * x2 + SHIFT[cls] + 0.2 * b + rng.normal(0, 0.3)})
    d = pd.DataFrame(rows)
    d["code"] = pd.factorize(d.block)[0]
    return d


SPEC = MB.TaskSpec(("x1", "x2"), "y", "block", "oil_class", {}, inner_splits=4, seed=1)
DF = _frame()
_rng = np.random.default_rng(7)
D3 = _rng.normal(DF.y.to_numpy()[None, None, :], 1.0, size=(60, 3, len(DF)))


def _factories() -> dict:
    cands = {"Mean": MB.MeanModel, "OLS_x1": lambda: MB.OLSModel(("x1",))}
    codes, classes = DF.code.to_numpy(), DF.oil_class.to_numpy()
    return {
        "ClassMean": lambda: V.ClassBiasCentered(MB.OLSModel, "mean"),
        "ClassMedian": lambda: V.ClassBiasCentered(MB.OLSModel, "median"),
        "Stack_LOTBO": lambda: V.BasinGroupedConvexStack(MB.OLSModel, cands, group_col="basin"),
        "Stack_Block": lambda: V.BasinGroupedConvexStack(MB.OLSModel, cands, group_col=None),
        "ClassGeometry": lambda: V.ClassGeometryProcessModel(D3, codes, classes),
        "ClassGeometry_G1": lambda: V.ClassGeometryProcessModel(D3[:, :1, :], codes, classes),
    }


NAMES = list(_factories())


def _run(df):
    return MB.run_outer_cv(df, SPEC, _factories(), "basin", folds=["b0"], conformal_schemes=("cross",),
                           calib_col="basin", keep_artifacts=True, n_jobs=1)


def _corrupt(df, basin, seed):
    d = df.copy()
    m = d.basin.eq(basin)
    d.loc[m, "y"] = np.random.default_rng(seed).normal(50, 20, m.sum())
    return d


@pytest.fixture(scope="module")
def leakage_runs():
    return {"clean": _run(DF), "test_bad": _run(_corrupt(DF, "b0", 1)), "train_bad": _run(_corrupt(DF, "b2", 2))}


@pytest.mark.parametrize("i", range(len(NAMES)), ids=NAMES)
def test_outer_test_target_corruption_leaves_every_inner_fit_offset_and_weight_identical(leakage_runs, i):
    a, b = leakage_runs["clean"][i], leakage_runs["test_bad"][i]
    assert a.model == b.model == NAMES[i]
    assert a.artifacts.keys() == b.artifacts.keys()
    for k in a.artifacts:
        np.testing.assert_array_equal(a.artifacts[k], b.artifacts[k], err_msg=f"{a.model}: artifact {k}")
    assert a.conformal["cross"]["offsets"] == b.conformal["cross"]["offsets"]
    np.testing.assert_array_equal(a.conformal["cross"]["resid"], b.conformal["cross"]["resid"])
    assert a.info == b.info
    np.testing.assert_array_equal(a.pred, b.pred)
    if a.native_lo is not None:
        np.testing.assert_array_equal(a.native_lo, b.native_lo)
        np.testing.assert_array_equal(a.native_hi, b.native_hi)


@pytest.mark.parametrize("i", range(len(NAMES)), ids=NAMES)
def test_training_target_corruption_does_change_the_fit(leakage_runs, i):
    a, b = leakage_runs["clean"][i], leakage_runs["train_bad"][i]
    assert any(not np.array_equal(a.artifacts[k], b.artifacts[k]) for k in a.artifacts)


def test_new_models_expose_the_artifacts_the_leakage_test_relies_on(leakage_runs):
    arts = {r.model: r.artifacts for r in leakage_runs["clean"]}
    for m in ("ClassMean", "ClassMedian"):
        assert {"oof", "offsets", "pooled_offset", "base.beta"} <= arts[m].keys()
    for m in ("Stack_LOTBO", "Stack_Block"):
        assert {"w", "oof_base", "oof_cand.Mean", "oof_cand.OLS_x1"} <= arts[m].keys()
    for m in ("ClassGeometry", "ClassGeometry_G1"):
        assert {f"w.{c}" for c in CLASSES} | {f"geom_post.{c}" for c in CLASSES} <= arts[m].keys()


# ---------------------------------------------------------------------------------------------------------------
# Experiment B: leave-one-training-basin-out inner folds

def test_lotbo_inner_folds_hold_out_exactly_one_training_basin():
    train = DF[DF.basin != "b0"]
    s = V.BasinGroupedConvexStack(MB.OLSModel, {"Mean": MB.MeanModel}, group_col="basin")
    folds = s.inner_folds(train, SPEC)
    assert s.inner_label_ == "leave-one-basin-out" and len(folds) == 3
    held = []
    for tr, va in folds:
        vb = set(train.basin.iloc[va])
        assert len(vb) == 1 and vb.isdisjoint(set(train.basin.iloc[tr]))
        held += list(vb)
    assert sorted(held) == ["b1", "b2", "b3"]


@pytest.mark.parametrize("group_col,label", [("basin", "fallback:block-groupkfold4"), (None, "block-groupkfold4")])
def test_inner_folds_fall_back_to_block_groupkfold(group_col, label):
    one = DF[DF.basin == "b1"]
    train = one if group_col else DF
    s = V.BasinGroupedConvexStack(MB.OLSModel, {"Mean": MB.MeanModel}, group_col=group_col)
    folds = s.inner_folds(train, SPEC)
    assert s.inner_label_ == label
    ref = MB.grouped_folds(train.block, SPEC.inner_splits)
    assert len(folds) == len(ref)
    for (a, b), (c, d) in zip(folds, ref):
        np.testing.assert_array_equal(a, c)
        np.testing.assert_array_equal(b, d)


def test_block_variant_reproduces_the_committed_convex_stack_exactly():
    cands = {"Mean": EMB.MeanModel, "OLS_x1": lambda: EMB.OLSModel(("x1",))}
    train, test = DF[DF.basin != "b0"], DF[DF.basin == "b0"].drop(columns="y")
    a = EMB.ConvexStack(EMB.OLSModel, cands).fit(train, SPEC)
    b = V.BasinGroupedConvexStack(EMB.OLSModel, cands, group_col=None).fit(train, SPEC)
    for k, v in a.artifacts().items():
        np.testing.assert_array_equal(v, b.artifacts()[k])
    np.testing.assert_array_equal(a.predict(test), b.predict(test))


# ---------------------------------------------------------------------------------------------------------------
# Experiment A: class-specific geometry posterior

def test_single_geometry_weights_and_predictions_equal_process_model_exactly():
    train, test = DF[DF.basin != "b0"], DF[DF.basin == "b0"].drop(columns="y")
    codes, classes = DF.code.to_numpy(), DF.oil_class.to_numpy()
    g = V.ClassGeometryProcessModel(D3[:, :1, :], codes, classes).fit(train, SPEC)
    p = H.ProcessModel(D3[:, 0, :], codes).fit(train, SPEC)
    for c in CLASSES:
        np.testing.assert_array_equal(g.w_[c], p.w_)
    np.testing.assert_array_equal(g.predict(test), p.predict(test))
    for x, y in zip(g.predict_interval(test), p.predict_interval(test)):
        np.testing.assert_array_equal(x, y)


def test_class_weights_are_the_brute_force_joint_posterior_marginals():
    """With one geometry per class, p(i, g_h, g_m, g_l) is proportional to prod_c exp(ll_c(i, g_c)); each class
    model must use that joint posterior's (i, g_c) marginal."""
    train = DF[DF.basin != "b0"]
    n, G, m = 6, 3, len(DF)
    D = D3[:n]
    codes, classes = DF.code.to_numpy(), DF.oil_class.to_numpy()
    model = V.ClassGeometryProcessModel(D, codes, classes).fit(train, SPEC)
    obs = np.full(m, np.nan)
    obs[train.index] = train.y
    tmask = np.zeros(m, bool)
    tmask[train.index] = True
    flat = D.reshape(-1, m)
    ll = {c: PU._station_loglik(flat, obs, codes, tmask & (classes == c)).reshape(n, G) for c in CLASSES}
    joint = np.zeros((n, G, G, G))
    for i, gh, gm, gl in itertools.product(range(n), range(G), range(G), range(G)):
        joint[i, gh, gm, gl] = ll["heavy"][i, gh] + ll["moderate"][i, gm] + ll["light"][i, gl]
    p = np.exp(joint - joint.max())
    p /= p.sum()
    marg = {"heavy": p.sum(axis=(2, 3)), "moderate": p.sum(axis=(1, 3)), "light": p.sum(axis=(1, 2))}
    for c in CLASSES:
        np.testing.assert_allclose(model.w_[c].reshape(n, G), marg[c], rtol=1e-10, atol=1e-15)
        np.testing.assert_allclose(model.geom_post_[c], marg[c].sum(axis=0), rtol=1e-10, atol=1e-15)


def test_each_class_predicts_from_its_own_weights():
    train, test = DF[DF.basin != "b0"], DF[DF.basin == "b0"].drop(columns="y")
    model = V.ClassGeometryProcessModel(D3, DF.code.to_numpy(), DF.oil_class.to_numpy()).fit(train, SPEC)
    pred = model.predict(test)
    flat = D3.reshape(-1, len(DF))
    for c in CLASSES:
        sel = (test.oil_class == c).to_numpy()
        np.testing.assert_array_equal(pred[sel], PU._weighted_median(flat[:, test.index[sel]], model.w_[c]))


def test_arm_selection_matches_the_protocol_grid():
    assert len(V.GEOMS) == 18
    for c in CLASSES:
        d = V.default_band(c)
        assert V.arm_selection("P_v4_default_only")[c] == [V.GEOMS.index((d, 1.0))]
        assert [V.GEOMS[g][1] for g in V.arm_selection("P_v4_band_only")[c]] == [1.0] * 6
        assert {V.GEOMS[g][0] for g in V.arm_selection("P_v4_retreat_only")[c]} == {d}
    assert {c: V.default_band(c) for c in CLASSES} == {"heavy": 13, "moderate": 8, "light": 5}


# ---------------------------------------------------------------------------------------------------------------
# Experiment C: training-fold class-bias centring

def test_class_offsets_remove_a_class_shift_the_base_model_cannot_see():
    d = _frame(seed=3, n_stations=12)
    d["y"] = d.oil_class.map(SHIFT) + np.random.default_rng(4).normal(0, 0.05, len(d))
    train, test = d[d.basin != "b0"], d[d.basin == "b0"].drop(columns="y")
    base = MB.MeanModel().fit(train, SPEC).predict(test)
    for stat in ("mean", "median"):
        m = V.ClassBiasCentered(MB.MeanModel, stat).fit(train, SPEC)
        pred = m.predict(test)
        for c in CLASSES:
            sel = (test.oil_class == c).to_numpy()
            assert abs(pred[sel].mean() - SHIFT[c]) < 0.2
        for c in ("heavy", "light"):
            sel = (test.oil_class == c).to_numpy()
            assert abs(base[sel].mean() - SHIFT[c]) > 0.4
    unknown = test.head(2).assign(oil_class="very_light")
    m = V.ClassBiasCentered(MB.MeanModel, "mean").fit(train, SPEC)
    np.testing.assert_array_equal(m.predict(unknown), m.base_.predict(unknown) - m.pooled_)


def test_class_offsets_weight_stations_not_rows():
    d = _frame(seed=5)
    big = d.block.eq("b1s0")
    d = pd.concat([d, *[d[big]] * 20], ignore_index=True)
    train = d[d.basin != "b0"]
    m = V.ClassBiasCentered(MB.MeanModel, "mean").fit(train, SPEC)
    st = (pd.DataFrame({"g": train.block, "c": train.oil_class, "e": m.oof_ - train.y.to_numpy()})
          .groupby(["g", "c"]).e.mean().reset_index())
    assert m.offsets_["heavy"] == pytest.approx(st[st.c == "heavy"].e.mean(), abs=1e-12)
    heavy = (train.oil_class == "heavy").to_numpy()
    row_weighted = float(np.mean((m.oof_ - train.y.to_numpy())[heavy]))
    assert abs(m.offsets_["heavy"] - row_weighted) > 1e-3


def test_class_bias_rejects_unknown_statistic():
    with pytest.raises(ValueError):
        V.ClassBiasCentered(MB.MeanModel, "trimmed")


# ---------------------------------------------------------------------------------------------------------------
# Output guards, protocol and registry isolation

@pytest.mark.parametrize("sub", ["f5_process_v3", "ml_benchmarks", "ml_benchmarks/x", "f5_process"])
def test_runner_refuses_protected_result_directories(sub):
    with pytest.raises(SystemExit):
        V.check_out(ROOT / "results" / sub, official=True)
    with pytest.raises(SystemExit):
        V.check_out(ROOT / "models", official=True)


def test_only_official_runs_may_write_the_v6_1_results(tmp_path):
    with pytest.raises(SystemExit):
        V.check_out(V.OUT, official=False)
    assert V.check_out(V.OUT, official=True) == V.OUT.resolve()
    assert V.check_out(tmp_path, official=False) == tmp_path.resolve()
    with pytest.raises(SystemExit):
        V.main(["--smoke", "--experiments", "C"])


def test_committed_results_match_the_unedited_protocol_and_promote_nothing():
    j = json.loads((V.OUT / "v6_1_refinements.json").read_text(encoding="utf-8"))
    assert j["protocol_sha256"] == V.file_sha256(V.PROTOCOL, V.PORTABLE_TEXT_V1)
    assert j["status"] == "diagnostic; nothing promoted" and j["registry_changed"] is False
    assert set(j["experiments"]) == {"A", "B", "C"}
    for k, e in j["experiments"].items():
        assert e["reproduction_checks"], f"experiment {k} ran without reproduction checks"
        assert not e.get("smoke", False)
    assert j["experiments"]["A"]["n_draws"] == V.F.N_DRAWS


def test_new_models_are_not_in_the_registry_or_the_decision_pipeline():
    """Owner decision after V6.1: only the Experiment C primary arm HGBR_L1_Mono_ClassMean is registered, as the card-only
    experimental entry pah_hgbr_l1_mono_v1. Every other V6.1 arm stays out of the registry, and nothing V6.1 reaches the
    decision pipeline or Scenario Studio."""
    registered = V.C_PRIMARY[0]
    others = (V.A_PRIMARY, *V.A_DIAGNOSTIC, V.B_PRIMARY, V.B_CONTROL, *V.C_PRIMARY[1:], *V.C_DIAGNOSTIC)
    registry_text = (ROOT / "models" / "registry.json").read_text(encoding="utf-8")
    pipeline = (ROOT / "src" / "shoreline_remediation" / "decision_pipeline.py").read_text(encoding="utf-8")
    studio = "\n".join(p.read_text(encoding="utf-8") for p in
                       [*(ROOT / "src" / "shoreline_remediation" / "scenario_studio").rglob("*.py"),
                        *(ROOT / "src" / "shoreline_remediation").glob("ui_scenario*.py")])
    for n in (*others, registered, "v6_1_refinement", "pah_hgbr_l1_mono"):
        assert n not in pipeline and n not in studio, n
    for n in others:
        assert n not in registry_text, n

    spec = json.loads(registry_text)
    assert "pah_hgbr_l1_mono_v1" not in {m["model_id"] for m in spec["models"]}          # no adapter
    entry = next(e for e in spec["cards_without_adapter"] if e["model_id"] == "pah_hgbr_l1_mono_v1")
    assert entry["declared_state"] == "experimental"
    card = json.loads((ROOT / entry["card"]).read_text(encoding="utf-8"))
    assert card["benchmark_arm"] == registered and card["decision_path"] is False and card["scenario_studio"] is False
    gates = {g["gate_id"]: g for g in entry["governance"]["gates"]}
    assert all(gates[f"V6.1-C-{k}"]["passed"] for k in "abcd")
    hold = gates["independent-spill-or-prospective-holdout"]
    assert hold["passed"] is False and hold["blocks_promotion"] is True

    from src.shoreline_remediation import registry
    row = next(r for r in registry.governance_table() if r["model_id"] == "pah_hgbr_l1_mono_v1")
    assert row["state"] == "experimental" and row["has_adapter"] is False
    assert row["blocking_failed_gates"] == ["independent-spill-or-prospective-holdout"]
    assert {m.model_id for m in registry.validated_only()} == {"edge_loss_v1", "pah_decline_v1"}
    assert "pah_hgbr_l1_mono_v1" not in registry.model_ids()
    # card numbers are the committed Experiment C core row
    c = json.loads((V.OUT / "v6_1_refinements.json").read_text(encoding="utf-8"))["experiments"]["C"]["core"][registered]
    for k in ("MAE", "bias_heavy", "bias_moderate", "cross_conformal_winkler"):
        assert card["core_metrics"][registered][k] == c[k], k
