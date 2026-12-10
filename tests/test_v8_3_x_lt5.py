"""Tests for validation/v8_3_x_lt5.py (X-LT5).  All fixtures are SYNTHETIC (labelled, generated here); no real
observation is read.  They check software behaviour only, not scientific validity."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(_p))
from shoreline_remediation import ml_benchmark as mb  # noqa: E402
import v8_3_x_lt5 as V  # noqa: E402
import v8_3_x_lt4 as F4  # noqa: E402
import v8_3_long_term as L  # noqa: E402


def synthetic_frame(n_per_basin: int = 120, seed: int = 0) -> pd.DataFrame:
    """SYNTHETIC: 3 basins, 2 km-block groups, 3 numeric features, hist columns with NaN, target y."""
    rng = np.random.default_rng(seed)
    rows = []
    for b in V.BASINS:
        k = n_per_basin
        d = pd.DataFrame({"basin": b, "unit": [f"{b}_{i}" for i in range(k)],
                          "grp": [f"{b}|{i // 6}" for i in range(k)],
                          "f1": rng.normal(size=k), "f2": rng.normal(size=k),
                          "hist_loss_rate_cell": rng.normal(size=k),
                          "hist_years_since_last_loss": rng.integers(1, 20, size=k).astype(float),
                          "oil_mode": rng.choice(["Heavy", "NOO"], size=k)})
        d.loc[rng.random(k) < 0.3, "hist_years_since_last_loss"] = np.nan
        d["y"] = 0.5 * d.f1 + 0.3 * d.hist_loss_rate_cell + rng.normal(scale=0.1, size=k)
        rows.append(d)
    df = pd.concat(rows, ignore_index=True)
    df["w_oil"] = np.where(df.oil_mode == "Heavy", 3.0, 1.0)
    return df


def synth_spec(feats):
    return mb.TaskSpec(features=tuple(feats), target="y", block_col="grp", monotone={"hist_loss_rate_cell": 1},
                       inner_splits=3, seed=1)


# ------------------------------------------------------------------------------------------ family composition
def test_family_composition():
    f = V.make_families()
    assert f["E8"] == f["E6"] + V.OIL + V.HIST
    assert f["E8_nooil"] == f["E6"] + V.HIST
    assert not set(f["E6"]) & set(V.HIST)
    assert not set(f["E6"]) & set(V.OIL)
    assert set(V.OIL) == {"oil_heavy", "oil_moderate", "oil_light"}
    # only the 2009 per-year fraction is allowed; the spec's 11 HIST columns
    assert len(V.HIST) == 11 and "hist_land_frac_2009" in V.HIST
    assert not [c for c in V.HIST if c.startswith("hist_land_frac_") and not c.endswith("2009")]
    assert f["E0"] == ["water_1km_2010", "water_250m_2010", "log_fetch", "pre_rate"]


def test_arm_table_is_registered_set():
    arms = V.build_arms(V.make_families())
    expected = {V.COMP} | {f"{fam}:{s}" for fam in ("E6", "E8", "E8_nooil")
                           for s in ("OLS", "HGBR_L1_Mono", "HGBR_L1_Mono+W", "ExtraTrees", "STACK")}
    assert set(arms) == expected and len(arms) == 16
    assert arms["E8:HGBR_L1_Mono+W"]["variant"] == "+W" and arms["E8:HGBR_L1_Mono"]["variant"] == ""
    assert arms[V.COMP]["feats"] == V.make_families()["E0"]
    assert F4.HEAVY_WEIGHT == 3.0


def test_leakage_check_flags_outcome_names_and_exempts_pre_rate():
    fams = V.make_families()
    assert V.assert_no_leakage(fams)                         # real families pass
    bad = V.leakage_violations(["pre_rate", "rate_lt", "t3_se", "hind_storm", "lt_2023", "land_2015", "x_2021",
                                "hist_land_frac_2008", "hist_loss_rate_cell", "slope_A", "oil_moderate",
                                "water_1km_2010"])
    assert set(bad) == {"rate_lt", "t3_se", "hind_storm", "lt_2023", "land_2015", "x_2021", "hist_land_frac_2008",
                        "slope_A"}
    assert "pre_rate" not in bad and "oil_moderate" not in bad and "water_1km_2010" not in bad
    assert "pre_rate" in fams["E0"]                          # exempt by design (pre-2010 Landsat trend)


# ------------------------------------------------------------------------------------------ imputation
class _Capture(mb.Model):
    """Stub inner model recording the frame it was fitted/predicted on."""

    def fit(self, train, spec):
        self.fit_df, self.fit_spec = train.copy(), spec
        return self

    def predict(self, X):
        self.pred_df = X.copy()
        return np.zeros(len(X))


def test_median_imputation_uses_training_rows_only():
    col = "hist_years_since_last_loss"
    train = pd.DataFrame({"f1": [1.0, 2, 3, 4, 5], col: [10.0, 20, np.nan, 30, 40], "y": 0.0})
    test = pd.DataFrame({"f1": [1.0, 2, 3], col: [np.nan, 1000.0, 2000.0]})
    cap = _Capture()
    m = V.Imp(cap).fit(train, synth_spec(["f1", col]))
    assert m.med_[col] == 25.0                                # median of train non-NaN {10,20,30,40}, not of test
    assert not cap.fit_df[col].isna().any()
    assert cap.fit_df["miss_" + col].tolist() == [0, 0, 1, 0, 0]
    assert "miss_" + col in cap.fit_spec.features
    m.predict(test)
    assert cap.pred_df[col].tolist() == [25.0, 1000.0, 2000.0]   # test NaN filled with the TRAIN median
    assert cap.pred_df["miss_" + col].tolist() == [1, 0, 0]
    assert test[col].isna().iloc[0]                           # caller's frame is not mutated


def test_imputation_skips_columns_not_in_family():
    train = pd.DataFrame({"f1": [1.0, 2, 3], "y": 0.0})
    cap = _Capture()
    V.Imp(cap).fit(train, synth_spec(["f1"]))
    assert list(cap.fit_df.columns) == ["f1", "y"] and cap.fit_spec.features == ("f1",)


def test_hgbr_keeps_nan_and_runs_with_monotone_hist():
    df = synthetic_frame()
    feats = ["f1", "f2", "hist_loss_rate_cell", "hist_years_since_last_loss"]
    spec = synth_spec(feats)
    assert df.hist_years_since_last_loss.isna().any()
    m = mb.HGBRModel().fit(df, spec)                          # native NaN handling, no imputation
    p = m.predict(df.drop(columns=["y"]))
    assert np.isfinite(p).all()


# ------------------------------------------------------------------------------------------ stack
def test_stack_is_equal_weight_mean_of_hgbr_and_extratrees():
    df = synthetic_frame(150)
    feats = ["f1", "f2", "hist_loss_rate_cell", "hist_years_since_last_loss"]
    spec = synth_spec(feats)
    train, test = df[df.basin != "breton"], df[df.basin == "breton"].drop(columns=["y"])
    st = V.Stack().fit(train, spec)
    h = mb.HGBRModel().fit(train, spec).predict(test)
    e = V.Imp(mb.ForestModel("et", **L.ET_PARAMS)).fit(train, spec).predict(test)
    assert np.allclose(st.predict(test), 0.5 * h + 0.5 * e)
    assert not np.allclose(h, e)                              # members really differ (the mean is not trivial)


# ------------------------------------------------------------------------------------------ monotone dictionary
def test_monotone_dictionary_signs():
    assert set(V.MONO.values()) == {1}
    for k, v in V.T.MONO.items():                             # X-LT3 constraints kept
        assert V.MONO[k] == v == 1
    for c in V.HIST:
        if c.startswith(("hist_loss_rate_", "hist_frac_converted_")):
            assert V.MONO[c] == 1
        else:
            assert c not in V.MONO                            # unconstrained: dist, years-since, any-loss, 2009 frac
    assert not set(V.OIL) & set(V.MONO)
    assert len([c for c in V.MONO if c.startswith("hist_loss_rate_")]) == 4
    assert len([c for c in V.MONO if c.startswith("hist_frac_converted_")]) == 3
    spec = V.F4.spec_for(V.MONO, V.make_families()["E8"])
    cst = mb._monotone(spec, spec.features)
    assert set(cst) <= {0, 1} and sum(cst) == len(V.MONO)


# ------------------------------------------------------------------------------------------ folds
def test_lobo_and_interpolation_folds_have_no_group_overlap():
    df = synthetic_frame()
    folds = F4.make_folds(df, "LOBO")
    assert len(folds) == 3
    for fold, train, test in folds:
        assert not set(train.basin) & set(test.basin)
        assert set(test.basin) == {fold}
        assert len(train) + len(test) == len(df)
    for fold, train, test in F4.make_folds(df, "interp"):
        assert set(train.basin) == set(test.basin) and not set(train.grp) & set(test.grp)
    with pytest.raises(AssertionError):
        L.assert_disjoint(df, df[df.basin == "breton"])       # overlapping basins must be rejected
