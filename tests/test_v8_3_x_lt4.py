"""Tests for validation/v8_3_x_lt4.py on SYNTHETIC, labelled fixtures (no field data; not scientific validation)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(_p))
import v8_3_x_lt4 as Z  # noqa: E402
from shoreline_remediation import ml_benchmark as mb  # noqa: E402


def synthetic(n_per_basin: int = 120, seed: int = 0) -> pd.DataFrame:
    """SYNTHETIC panel: 3 basins, 2 km blocks of 6 cells, heavy cells follow a different linear law than the rest."""
    rng = np.random.default_rng(seed)
    parts = []
    for bi, b in enumerate(Z.BASINS):
        x = rng.normal(size=n_per_basin)
        heavy = (rng.random(n_per_basin) < 0.15).astype(float)
        y = 1.0 * x + heavy * (2.0 * x + 3.0) + rng.normal(scale=0.3, size=n_per_basin)
        d = pd.DataFrame({"x1": x, "x2": rng.normal(size=n_per_basin), "basin": b, "oil_heavy": heavy, "y": y})
        d["oil_moderate"] = ((heavy == 0) & (rng.random(n_per_basin) < 0.2)).astype(float)
        d["oil_light"] = ((heavy == 0) & (d.oil_moderate == 0) & (rng.random(n_per_basin) < 0.2)).astype(float)
        d["oil_mode"] = np.where(d.oil_heavy == 1, "Heavy", np.where(d.oil_moderate == 1, "Moderate",
                                 np.where(d.oil_light == 1, "Light", "NOO")))
        d["grp"] = [f"{b}|{i // 6}" for i in range(n_per_basin)]
        d["unit"] = [f"{b}{i}" for i in range(n_per_basin)]
        parts.append(d)
    df = pd.concat(parts, ignore_index=True)
    df[Z.WCOL] = Z.sample_weights(df)
    return df


def spec(feats):
    return Z.spec_for({}, feats)


def test_weight_is_3_for_heavy_and_1_otherwise():
    df = synthetic()
    w = Z.sample_weights(df)
    assert set(np.unique(w)) == {1.0, 3.0}
    assert np.all(w[df.oil_heavy.to_numpy() == 1] == 3.0)
    assert np.all(w[df.oil_heavy.to_numpy() == 0] == 1.0)
    assert Z.HEAVY_WEIGHT == 3.0 and (df[Z.WCOL] == w).all()


def test_weighted_ols_matches_known_weighted_solution_and_differs_from_unweighted():
    df = synthetic()
    sp = spec(["x1"])
    wols = Z.model_factory("OLS", True)().fit(df, sp)
    ols = Z.model_factory("OLS", False)().fit(df, sp)
    A = np.column_stack([np.ones(len(df)), df.x1])
    sw = np.sqrt(df[Z.WCOL].to_numpy())
    beta, *_ = np.linalg.lstsq(A * sw[:, None], df.y.to_numpy() * sw, rcond=None)   # closed-form WLS
    assert np.allclose(wols.beta_, beta)
    assert not np.allclose(wols.beta_, ols.beta_)
    # with unit weights the weighted class reproduces the unweighted fit (the weight is really what differs)
    d1 = df.assign(**{Z.WCOL: 1.0})
    assert np.allclose(Z.model_factory("OLS", True)().fit(d1, sp).beta_, ols.beta_)


@pytest.mark.parametrize("kind", ["HGBR_L1_Mono", "ExtraTrees"])
def test_weights_reach_tree_estimators(kind, monkeypatch):
    df = synthetic()
    sp = spec(["x1", "x2"])
    seen = {}
    import sklearn.ensemble as ens
    cls = ens.HistGradientBoostingRegressor if kind == "HGBR_L1_Mono" else ens.ExtraTreesRegressor
    orig = cls.fit

    def spy(self, X, y, sample_weight=None, **kw):
        seen["w"] = None if sample_weight is None else np.asarray(sample_weight).copy()
        return orig(self, X, y, sample_weight=sample_weight, **kw)
    monkeypatch.setattr(cls, "fit", spy)
    wm = Z.model_factory(kind, True)().fit(df, sp)
    assert seen["w"] is not None and set(np.unique(seen["w"])) == {1.0, 3.0}
    seen.clear()
    um = Z.model_factory(kind, False)().fit(df, sp)
    assert seen.get("w") is None                              # base arm: no weights passed
    pw, pu = wm.predict(df.drop(columns=["y"])), um.predict(df.drop(columns=["y"]))
    assert not np.allclose(pw, pu)                            # the weighted fit differs from the unweighted fit


def test_oil_columns_only_in_oil_variants():
    base = ["x1", "x2"]
    for v in Z.VARIANTS:
        f = Z.arm_features(base, v)
        has = all(c in f for c in Z.OIL)
        assert has == ("+OIL" in v)
        assert (not any(c in f for c in Z.OIL)) or "+OIL" in v
    fams = {"E0": ["x1"], "E2": base}
    arms = Z.build_arms(fams, {"E2:OLS": ("E2", "OLS")}, {})
    assert set(arms) == {Z.COMP} | {"E2:OLS" + v for v in Z.VARIANTS}
    for name, a in arms.items():
        assert any(c in a["feats"] for c in Z.OIL) == ("+OIL" in name)
        assert a["family"] in ("E0", "E2")
    assert not any(c in arms[Z.COMP]["feats"] for c in Z.OIL)            # the comparator never sees oil
    assert arms["E2:OLS+W"]["feats"] == base                             # +W alone: weights only, no oil features


def test_no_basin_overlap_between_train_and_test_in_any_fold():
    df = synthetic()
    folds = Z.make_folds(df, "LOBO")
    assert len(folds) == 3
    for _, tr, te in folds:
        assert not set(tr.basin) & set(te.basin)
        assert len(tr) + len(te) == len(df)
    for _, tr, te in Z.make_folds(df, "interp"):                          # interpolation: within basin, block-disjoint
        assert not set(tr.grp) & set(te.grp)
        assert set(tr.basin) == set(te.basin) or len(te) == 0


def test_end_to_end_synthetic_lobo_and_leaderboard_columns():
    df = synthetic(n_per_basin=150)
    fams = {"E0": ["x1"], "E2": ["x1", "x2"]}
    arms = Z.build_arms(fams, {"E2:OLS": ("E2", "OLS")}, {})
    P = Z.run_protocol(df, arms, "LOBO", n_jobs=1)
    assert set(P.model) == set(arms) and len(P) == len(arms) * len(df)
    lb = Z.leaderboard(P, arms, {"set": "synthetic"}, n_boot=20)
    for c in ("r2", "rmse", "mae", "bias", "heavy_mae", "heavy_rmse", "heavy_bias", "heavy_n", "moderate_mae",
              "light_mae", "dR2_vs_E0_OLS", "dR2_vs_base_arm", "dHeavyMAE_vs_E0_OLS", "dHeavyMAE_vs_base_arm",
              "r2_terrebonne"):
        assert c in lb.columns
    base = lb[lb.arm == "E2:OLS"].iloc[0]
    assert base.dR2_vs_base_arm == 0.0 and lb[lb.arm == Z.COMP].iloc[0].dR2_vs_E0_OLS == 0.0
    assert base.heavy_n == int(df.oil_heavy.sum())
    # synthetic law: weighting heavy cells (which obey a steeper law) must change the held-out heavy bias
    hw = lb[lb.arm == "E2:OLS+W"].iloc[0]
    assert hw.heavy_bias != base.heavy_bias
