"""V8.3 WP4/WP9 experiment X-P0 (pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv before this script ran).

Incremental predictor families for 2010-2015 marsh-edge retreat (m/yr) on a FIXED common cohort and the frozen ML-T1
leave-one-basin-out folds (Terrebonne, Barataria, Breton):

  E0  four exposure terms of edge_loss_v1 (water_1km_2010, water_250m_2010, log fetch, pre_rate)
  E1  + hydrodynamics: fetch-limited wave power (total and onshore), direction-weighted fetch, pre-2010 storm distance
  E2  + geomorphology: shoreline orientation exposure, land fraction 100/250/500 m, edge density, fragmentation
  E3  + sediment: CRMS pre-2010 bulk density, organic matter, organic density, moisture (0-24 cm, IDW <= 10 km)
  E4  + vegetation / hydrology: CRMS pre-2010 NDVI, cover, flooding %, water level, salinity
  E5  + SCAT oiling class (heavy, moderate, light indicators)
  E6  physics-informed: E_phys = b0 + a * P_onshore (a >= 0, L1 fit in the training basins) plus an HGBR L1 residual
      learner on E5 features trained on out-of-fold (inner 5-fold grouped by 2 km block) physical residuals.
  R1  retrospective arm (NOT forecast-time; never gated): E5 + storm forcing inside 2010-2015 (Isaac 2012 etc.).

Algorithms per family: OLS, Spline_GAM_L1 (cubic B-spline, 5 knots, L1 penalty by inner grouped CV) and HGBR_L1_Mono
(monotone + on log fetch and pre_rate), from shoreline_remediation.ml_benchmark; all tuning inside training folds.
Feature transforms are fixed formulas (no fitted preprocessing). Outputs: results/v8_3_experiments/physical/.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
from shoreline_remediation import ml_benchmark as mb  # noqa: E402
from shoreline_remediation import v8_3_metrics as M  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "physical"
PHYS = ROOT / "data/external/v8_3_physical/cell_physical_features.csv"
CRMS = ROOT / "data/external/v8_3_crms_features/cell_crms_features.csv"
SEED, N_BOOT = mb.DEFAULT_SEED, 2000
SPL = {"n_knots": 5, "degree": 3}
BASINS = ("terrebonne", "barataria", "breton")

E0 = ["water_1km_2010", "water_250m_2010", "log_fetch", "pre_rate"]
HYDRO = ["log_wave_power", "log_wave_power_onshore", "log_dir_fetch", "wave_height_mean_m",
         "prestorm_gustav2008_min_dist_km", "prestorm_ike2008_min_dist_km"]
GEOMORPH = ["shore_cos_to_dom_wave_dir", "land_frac_100m", "land_frac_500m", "edge_px_density_250m_per_km2",
            "n_land_patches_500m_min10px", "shore_gradmag_per_m"]
SOIL = ["crms_soil_bulk_density_gcm3_0_24cm", "crms_soil_organic_matter_pct_0_24cm",
        "crms_soil_organic_density_gcm3_0_24cm", "crms_soil_moisture_pct_0_24cm"]
VEGHYD = ["crms_sy_ndvi_gs_mean", "crms_sy_cover_total_pct", "crms_sy_flood_gs_pct", "crms_sy_wlm_gs_mean",
          "crms_sy_sal_gs_mean_ppt"]
OIL = ["oil_heavy", "oil_moderate", "oil_light"]
RETRO = ["retro_isaac2012_min_dist_km", "retro_isaac2012_vmax_kt_at_closest", "retro_storm_min_dist_km_2010_2015_any",
         "retro_max_vmax_kt_within_200km_2010_2015"]
FAMILIES = {"E0": E0, "E1": E0 + HYDRO, "E2": E0 + HYDRO + GEOMORPH, "E3": E0 + HYDRO + GEOMORPH + SOIL,
            "E4": E0 + HYDRO + GEOMORPH + SOIL + VEGHYD, "E5": E0 + HYDRO + GEOMORPH + SOIL + VEGHYD + OIL}
FAMILIES["R1"] = FAMILIES["E5"] + RETRO


def load() -> pd.DataFrame:
    from validation import ml_edge_loss_benchmark as E
    d = E.load_panel()
    ph = pd.read_csv(PHYS)
    cr = pd.read_csv(CRMS)
    d = d.merge(ph.drop(columns=["basin"]), on="cell", how="left", validate="1:1")
    d = d.merge(cr[["cell"] + SOIL + VEGHYD], on="cell", how="left", validate="1:1")
    d["log_wave_power"] = np.log1p(d.wave_power_mean_w_m)
    d["log_wave_power_onshore"] = np.log1p(d.wave_power_onshore_w_m)
    d["log_dir_fetch"] = np.log(d.exposure_dir_weighted_fetch_m + 16.0)
    for k, v in (("heavy", "Heavy"), ("moderate", "Moderate"), ("light", "Light")):
        d[f"oil_{k}"] = d.max_oiling.eq(v).astype(float)
    return d


class PhysResidual(mb.Model):
    """E6: E = b0 + a * P_onshore (L1, a >= 0) + HGBR_L1 residual on out-of-fold physical residuals."""

    def __init__(self, power_col: str = "wave_power_onshore_w_m", features=None):
        super().__init__(features)
        self.power_col = power_col

    @staticmethod
    def _phys_fit(P, y):
        from sklearn.linear_model import QuantileRegressor
        q = QuantileRegressor(quantile=0.5, alpha=0.0, solver="highs").fit(P[:, None], y)
        b0, a = float(q.intercept_), float(q.coef_[0])
        if a < 0:                       # physical constraint: erosion does not decrease with wave power
            b0, a = float(np.median(y)), 0.0
        return b0, a

    def fit(self, train, spec):
        X, y = self._setup(train, spec)
        P = train[self.power_col].to_numpy(float)
        self.b0_, self.a_ = self._phys_fit(P, y)
        resid = np.empty(len(y))
        # out-of-fold physical residuals (never in-sample): grouped 5-fold over 2 km blocks inside the training rows
        for tr_i, te_i in mb.grouped_folds(train[spec.block_col].to_numpy(), 5):
            b0, a = self._phys_fit(P[tr_i], y[tr_i])
            resid[te_i] = y[te_i] - (b0 + a * P[te_i])
        rtrain = train.copy()
        rtrain[spec.target] = resid
        self.res_ = mb.HGBRModel().fit(rtrain, spec)
        return self

    def predict(self, X):
        return self.b0_ + self.a_ * X[self.power_col].to_numpy(float) + self.res_.predict(X)

    def describe(self):
        return {"b0": self.b0_, "a_per_W_m": self.a_}


def factories():
    return {"OLS": mb.OLSModel,
            "Spline_GAM_L1": lambda: mb.QuantileLinear(spline=SPL, alpha_grid=(1e-4, 1e-3, 1e-2)),
            "HGBR_L1_Mono": mb.HGBRModel}


def run(n_jobs: int = 4) -> dict:
    t0 = time.time()
    d = load()
    allf = sorted(set(sum(FAMILIES.values(), [])))
    ok = d[allf].notna().all(axis=1)
    attrition = {"n_panel": int(len(d)), "n_common_cohort": int(ok.sum()),
                 "by_basin": d.assign(ok=ok).groupby("basin").ok.agg(["sum", "size"]).astype(int).to_dict("index")}
    c = d[ok].reset_index(drop=True)
    preds = []
    runs = {f: FAMILIES[f] for f in FAMILIES}
    for fam, feats in runs.items():
        spec = mb.TaskSpec(features=tuple(feats), target="rate", block_col="block", class_col="max_oiling",
                           monotone={"log_fetch": 1, "pre_rate": 1}, inner_splits=5, seed=SEED)
        fac = factories() if fam not in ("R1",) else {"HGBR_L1_Mono": mb.HGBRModel, "OLS": mb.OLSModel}
        if fam == "E5":
            fac["E6_PhysResidual"] = PhysResidual
        res = mb.run_outer_cv(c, spec, fac, "basin", folds=list(BASINS), conformal_schemes=("cross",),
                              calib_col="basin", n_jobs=n_jobs)
        P = mb.collect_predictions(res, c, spec)
        P["family"] = "E6" if False else fam
        P.loc[P.model == "E6_PhysResidual", "family"] = "E6"
        preds.append(P)
        print(fam, "done", round(time.time() - t0), "s", flush=True)
    # E0 on the full panel (attrition check)
    spec0 = mb.TaskSpec(features=tuple(E0), target="rate", block_col="block", class_col="max_oiling",
                        monotone={"log_fetch": 1, "pre_rate": 1}, inner_splits=5, seed=SEED)
    full = mb.collect_predictions(mb.run_outer_cv(d, spec0, {"OLS": mb.OLSModel}, "basin", folds=list(BASINS),
                                                  conformal_schemes=("cross",), calib_col="basin", n_jobs=n_jobs), d, spec0)
    A = pd.concat(preds, ignore_index=True)
    A["arm"] = A.family + ":" + A.model
    A = A.merge(c[["block", "basin", "cell", "max_oiling"]].rename(columns={"max_oiling": "oil"}), left_on="row",
                right_index=True)
    ref = A[A.arm == "E0:OLS"].set_index("row")
    rows, diffs = [], []
    lab = {"units": "m/yr", "transform": "none", "target": "edge retreat rate 2010-2015"}
    for arm, s in A.groupby("arm", sort=False):
        s = s.set_index("row")
        r = M.regression_metrics(s.rate.to_numpy(), s.pred.to_numpy(), baseline=ref.pred.reindex(s.index).to_numpy(),
                                 lower=s.cross_lo.to_numpy(), upper=s.cross_hi.to_numpy(), **lab)
        lo, hi, _ = M.bootstrap_ci(s.reset_index(), "rate", "pred", "r2", group="block", n_boot=N_BOOT, seed=0)
        basin_rmse = {f"rmse_{b}": M.regression_metrics(g.rate, g.pred)["rmse"] for b, g in s.groupby("basin")}
        basin_r2 = {f"r2_{b}": M.regression_metrics(g.rate, g.pred)["r2"] for b, g in s.groupby("basin")}
        hv = s[s.oil == "Heavy"]
        hr = M.regression_metrics(hv.rate, hv.pred)
        rows.append({"arm": arm, "family": s.family.iloc[0], "model": s.model.iloc[0], **r, "r2_lo90": lo,
                     "r2_hi90": hi, **basin_r2, **basin_rmse, "heavy_mae": hr["mae"], "heavy_rmse": hr["rmse"],
                     "heavy_bias": hr["bias"], "heavy_n": hr["n"],
                     "basin_equal_r2": M.group_weighted(s.reset_index(), "rate", "pred", "basin")["r2"]})
        if arm != "E0:OLS":
            j = pd.DataFrame({"y": ref.rate, "a": s.pred.reindex(ref.index), "b": ref.pred, "block": ref.block})
            dlo, dhi, dpt = M.paired_diff_ci(j, "y", "a", "b", "r2", "block", n_boot=N_BOOT, seed=0)
            diffs.append({"arm": arm, "r2_minus_E0_OLS": dpt, "lo90": dlo, "hi90": dhi})
    tab = pd.DataFrame(rows).merge(pd.DataFrame(diffs), on="arm", how="left")
    tab["forecast_time_available"] = tab.family != "R1"
    OUT.mkdir(parents=True, exist_ok=True)
    tab.to_csv(OUT / "leaderboard.csv", index=False, lineterminator="\n", float_format="%.6g")
    pf = M.make_prediction_frame(
        observation_id=A.cell.to_numpy(), model_id=A.arm.to_numpy(), model_version="v8_3_physical_experiments",
        pillar="physical", target="edge_retreat_rate", units="m/yr", transform="none", observed=A.rate.to_numpy(),
        predicted=A.pred.to_numpy(), lower=A.cross_lo.to_numpy(), upper=A.cross_hi.to_numpy(),
        interval_method="cross-conformal 90% (basin)", fold=A.fold.to_numpy(), protocol="leave_one_basin_out",
        group_type="basin", group_id=A.basin.to_numpy(), basin=A.basin.to_numpy(), oiling_severity=A.oil.to_numpy(),
        provenance="X-P0 common cohort")
    M.write_predictions(pf, OUT / "heldout_predictions", config={"families": FAMILIES, "attrition": attrition,
                                                                 "seed": int(SEED), "experiment": "X-P0"})
    full_r = M.regression_metrics(full.rate.to_numpy(), full.pred.to_numpy())
    summary = {"attrition": attrition, "E0_OLS_full_panel": {"r2": full_r["r2"], "rmse": full_r["rmse"],
                                                            "n": full_r["n"]},
               "runtime_s": round(time.time() - t0)}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    s = run(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
    print(json.dumps(s, indent=1, default=str))
    t = pd.read_csv(OUT / "leaderboard.csv")
    print(t[["arm", "n", "r2", "r2_lo90", "r2_hi90", "rmse", "mae", "bias", "coverage", "heavy_mae",
             "r2_minus_E0_OLS", "lo90", "hi90"]].to_string(index=False))
