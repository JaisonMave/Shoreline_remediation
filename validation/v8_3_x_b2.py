"""V8.3 X-B2: do site process conditions predict year-ahead change in CRMS marsh vegetation cover beyond persistence?

Pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv (row X-B2) and decision D15. New benchmark B2, Louisiana CRMS
site-year pairs only (Texas not used). NOT B-BENCH and NOT a test of oiled-marsh recovery: the DWH oiling stratum is descriptive.
GB1-GB4 do not apply; no gate is defined; metrics are reported for all arms and no winner is selected.

Target   dcover = cover_total(t+1) - cover_total(t) for consecutive survey years of the same site.
Family F forecast-time: values at year t only. Family H (hindcast, never a forecast): F + year t+1 storm and drought/precip.
Arms     OLS, HGBR_L1, ExtraTrees (X-P1 parameters, v8_3_long_term.ET_PARAMS); comparator A1 = OLS on cover_t + marsh type.
Protocols  LOBO (primary, CPRA/CWPPRA basin), site-GroupKFold5, temporal (train t+1 <= 2017, test t+1 >= 2018; sites overlap).

Usage: python validation/v8_3_x_b2.py [pre|run]     pre: write DEVIATIONS + cohort before any scoring; run: pre + scoring.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "src", ROOT / "validation", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
from shoreline_remediation import ml_benchmark as mb  # noqa: E402
from shoreline_remediation import v8_3_metrics as M  # noqa: E402

SITEYEAR = ROOT / "data/external/crms/crms_marsh_site_year.csv"
B2 = ROOT / "data/external/v8_3_crms_b2"
OUT = ROOT / "results/v8_3_experiments/x_b2"
SEED = mb.DEFAULT_SEED
ET_PARAMS = dict(n_estimators=300, max_depth=6, min_samples_leaf=50, n_jobs=1, max_features=1.0)  # == v8_3_long_term.ET_PARAMS (test-asserted)
HGBR_PARAMS = dict(max_depth=3, max_iter=200, min_samples_leaf=20, l2_regularization=1.0)  # learning_rate = ml_benchmark TREE_PARAMS 0.05
MARSH = ["Brackish", "Freshwater", "Intermediate", "Saline"]
WEATHER = ["sal_gs_mean", "sal_gs_p95", "flood_gs_pct", "wlm_gs_mean", "ndvi_gs_mean", "pdsi_gs_mean", "precip_gs_in"]
ENV = ["elev_median_m", "mn_tidal_range_m"]
F_COLS = ["cover_t"] + [f"mt_{m}" for m in MARSH] + [f"{c}_t" for c in WEATHER] + ENV
H_EXTRA = ["storm_wind_proxy_kt_t1", "storm_min_dist_km_t1", "storm_before_survey_t1", "storm_any_t1", "pdsi_gs_mean_t1",
           "precip_gs_in_t1"]
H_COLS = F_COLS + H_EXTRA
A1_COLS = ["cover_t"] + [f"mt_{m}" for m in MARSH]
N_BOOT, BOOT_SEED, LEVEL = 2000, 0, 0.90
TEMPORAL_SPLIT = 2017

DEVIATIONS = [
    "D1 Site coordinates: 4 sites carry more than one lat/lon value across years; the median over years is used for basin assignment and "
    "environment features (scripts/v8_3_crms_b2.py).",
    "D2 Basin layer: the cached ArcGIS layer cwppra_basins (identical to scripts/v8_3_extra_basins.py); polygons dissolved by UNIT; 339 "
    "sites inside a polygon, 2 assigned to the nearest polygon within 2 km, 0 dropped. 'Pearl' (1 site) and 'Atchafalaya' (11) are small "
    "LOBO folds; they are reported, not merged.",
    "D3 Pairs: consecutive calendar years only (year t and t+1 both surveyed). Pairs with a missing cover_total in either year are dropped. "
    "Survey dates within a year vary, so the interval is about one year, not exactly one.",
    "D4 Storm columns: storm_* are empty in 74% of site-years because no storm affected that site-year; they are treated as 'no storm': "
    "storm_wind_proxy_kt = 0, storm_before_survey = 0, storm_any = 1 if a storm is named else 0. storm_min_dist_km stays missing when there "
    "is no storm (distance undefined) and is handled by the arm's missing-value rule (D6). Storm and drought values enter only family H, "
    "from year t+1.",
    "D5 All four marsh_type_base one-hots are kept in F (OLS uses least-squares minimum-norm solution, no dropped reference level).",
    "D6 Missing values: HGBR_L1 uses native NaN support. OLS and ExtraTrees use training-fold median imputation plus a missing indicator for "
    "every feature with a missing value in the training fold, both fitted inside the fold only (an all-missing training column imputes 0). "
    "A1 has no missing inputs.",
    "D7 Elevation and tidal range: both were computed identically for all 341 sites with the existing code (CoNED 1 m, 100 m window "
    "median, scripts/v8_3_process_features._f1_group; CO-OPS MHW/mean tidal range, IDW of 3 nearest NAVD88 stations, stage_f2). They are "
    "site constants. Tidal range is interpolated from stations up to ~150 km away, so it is a coarse regional covariate.",
    "D8 HGBR_L1: learning_rate 0.05 (ml_benchmark.TREE_PARAMS; the register does not fix it), loss absolute_error, no monotone constraints, "
    "seed ml_benchmark.DEFAULT_SEED. ExtraTrees: n_estimators 300, max_depth 6, min_samples_leaf 50, max_features 1.0, n_jobs 1 "
    "(= v8_3_long_term.ET_PARAMS), same seed. OLS and ExtraTrees are not standardised.",
    "D9 Comparator A1 = OLS on cover_t + marsh-type one-hots, fitted in training folds. The register names it 'AR(1) mean reversion'; it is "
    "an OLS regression of change on cover_t (equivalent to AR(1) on cover with marsh-type intercepts).",
    "D10 Folds: LOBO = one fold per basin (whole sites); GroupKFold5 = ml_benchmark.grouped_folds on site (deterministic, version-independent; "
    "'seeded' in the register is realised as this fixed assignment rule, which has no random component); temporal = one fold (train t+1 <= 2017, "
    "test t+1 >= 2018), sites overlap between train and test, so it is a temporal-only test.",
    "D11 Pooled R2 = 1 - SSE/SST over all held-out rows of a protocol with SST around the pooled held-out mean (v8_3_metrics). Per-basin R2 uses "
    "the basin's own mean and is undefined or strongly negative for small basins. dR2 vs A1 uses a site-cluster bootstrap (2000 draws, seed 0, "
    "90% percentile) on the pooled held-out rows.",
    "D12 DWH oiling stratum is descriptive only (never a predictor): nearest SCAT segment max oiling from the existing "
    "data/external/scat_dwh/crms_scat_match.csv if the surveyed SCAT shoreline is within 500 m, else 'no_SCAT_within_500m'.",
    "D13 Reliability ceiling: plot-level cover from the public CPRA CIMS bulk file CRMS_Marsh_Vegetation.zip (not in the repository before; "
    "raw under git-ignored data/raw/). Plots of a site are split into two random halves (100 seeded splits, seeds 0..99; plots present in both "
    "surveys not required); half-dcover = mean half cover(t+1) - mean half cover(t). Reliability = Spearman-Brown 2r/(1+r) of the "
    "between-half Pearson r over pairs with >= 1 plot per half in both surveys. It is a sampling-noise ceiling on explainable variance, not "
    "a model gate; plots are spatially nested within a site, so sampling noise may be over- or under-stated.",
    "D14 No winner is selected and no gate is applied (GB1-GB4 do not apply). Texas data are not used.",
]


# ------------------------------------------------------------------------------------------ pure helpers
def build_pairs(panel: pd.DataFrame, sites: pd.DataFrame, env: pd.DataFrame | None) -> pd.DataFrame:
    """One row per (site, t, t+1). F columns use only values of row t; *_t1 columns only the t+1 row (family H)."""
    p = panel.copy()
    p["storm_any"] = p.storm_name.notna().astype(float)
    for c in ("storm_wind_proxy_kt", "storm_before_survey"):
        p[c] = pd.to_numeric(p[c].map({True: 1.0, False: 0.0, "True": 1.0, "False": 0.0}) if p[c].dtype == object else p[c],
                             errors="coerce").fillna(0.0)
    p["storm_wind_proxy_kt"] = p.storm_wind_proxy_kt.fillna(0.0)
    cur = p[["site", "year", "cover_total", "marsh_type_base"] + WEATHER].rename(
        columns={**{c: f"{c}_t" for c in WEATHER}, "cover_total": "cover_t"})
    nxt = p[["site", "year", "cover_total", "storm_wind_proxy_kt", "storm_min_dist_km", "storm_before_survey", "storm_any",
             "pdsi_gs_mean", "precip_gs_in"]].copy()
    nxt["year"] = nxt.year - 1                                   # join key = year t
    nxt = nxt.rename(columns={"cover_total": "cover_t1", **{c: f"{c}_t1" for c in nxt.columns if c not in ("site", "year", "cover_total")}})
    d = cur.merge(nxt, on=["site", "year"], how="inner").rename(columns={"year": "year_t"})
    d = d.dropna(subset=["cover_t", "cover_t1"]).copy()
    d["year_t1"] = d.year_t + 1
    d["dcover"] = d.cover_t1 - d.cover_t
    for m in MARSH:
        d[f"mt_{m}"] = (d.marsh_type_base == m).astype(float)
    d = d.merge(sites[["site", "basin", "dwh_oiling_stratum"]], on="site", how="left")
    if env is not None:
        d = d.merge(env[["site"] + ENV], on="site", how="left")
    return d.dropna(subset=["basin"]).reset_index(drop=True)


def families(have_env: bool = True):
    f = [c for c in F_COLS if have_env or c not in ENV]
    return {"F": f, "H": f + H_EXTRA}


class ImputeWrap(mb.Model):
    """Training-fold median imputation + missing indicators around any ml_benchmark model (fitted inside the fold only)."""

    def __init__(self, inner_factory):
        super().__init__()
        self.inner_factory = inner_factory

    def _aug(self, df):
        out = df[self.cols_].copy()
        for c in self.cols_:
            out[c] = out[c].fillna(self.med_[c])
        for c in self.ind_:
            out[f"miss_{c}"] = df[c].isna().astype(float)
        return out

    def fit(self, train, spec):
        self.cols_ = list(spec.features)
        self.med_ = {c: (float(train[c].median()) if train[c].notna().any() else 0.0) for c in self.cols_}
        self.ind_ = [c for c in self.cols_ if train[c].isna().any()]
        aug = self._aug(train)
        aug[spec.target] = train[spec.target].to_numpy()
        spec2 = replace(spec, features=tuple(aug.columns.drop(spec.target)))
        self.inner_ = self.inner_factory().fit(aug, spec2)
        self.spec2_ = spec2
        return self

    def predict(self, X):
        return self.inner_.predict(self._aug(X))


def arm_factories():
    return {"OLS": lambda: ImputeWrap(mb.OLSModel),
            "HGBR_L1": lambda: mb.HGBRModel(loss="absolute_error", monotone=False, **HGBR_PARAMS),
            "ExtraTrees": lambda: ImputeWrap(lambda: mb.ForestModel("et", **ET_PARAMS))}


def make_folds(d: pd.DataFrame, protocol: str):
    if protocol == "LOBO":
        return mb.leave_one_group_out(d.basin.to_numpy())
    if protocol == "GroupKFold5":
        return mb.grouped_folds(d.site.to_numpy(), 5)
    if protocol == "temporal":
        tr = np.flatnonzero(d.year_t1.to_numpy() <= TEMPORAL_SPLIT)
        te = np.flatnonzero(d.year_t1.to_numpy() >= TEMPORAL_SPLIT + 1)
        return [(tr, te)]
    raise ValueError(protocol)


def fit_predict(d: pd.DataFrame, folds, feats, factory) -> np.ndarray:
    """Held-out prediction for each row that appears in some test fold (NaN elsewhere)."""
    spec = mb.TaskSpec(features=tuple(feats), target="dcover", block_col="site", seed=SEED)
    pred = np.full(len(d), np.nan)
    for tr, te in folds:
        m = factory().fit(d.iloc[tr], spec)
        pred[te] = m.predict(d.iloc[te].drop(columns=["dcover"]))
    return pred


def pooled_metrics(y, p) -> dict:
    m = M.regression_metrics(y, p)
    return {k: m[k] for k in ("n", "r2", "rmse", "mae", "bias") if k in m}


def sklearn_recompute(y, p) -> dict:
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
    y, p = np.asarray(y, float), np.asarray(p, float)
    return {"n": int(len(y)), "r2": float(r2_score(y, p)), "rmse": float(np.sqrt(mean_squared_error(y, p))),
            "mae": float(mean_absolute_error(y, p)), "bias": float(np.mean(p - y))}


def split_half_reliability(plots: pd.DataFrame, pairs: pd.DataFrame, n_splits: int = 100, seed0: int = 0) -> dict:
    """Spearman-Brown split-half reliability of dcover over plots. plots: site, plot_id, year, cover. pairs: site, year_t."""
    from scipy.stats import spearmanr
    pl = plots.groupby(["site", "plot_id", "year"], as_index=False).cover.mean()
    by_site = {s: g for s, g in pl.groupby("site")}
    rel, relS, rr, npairs = [], [], [], []
    for k in range(n_splits):
        rng = np.random.default_rng(seed0 + k)
        half = {}
        for s, g in by_site.items():
            ids = np.array(sorted(g.plot_id.unique()))
            perm = rng.permutation(len(ids))
            half[s] = dict(zip(ids[perm], (np.arange(len(ids)) % 2)))
        pl2 = pl.copy()
        pl2["half"] = [half[s][pid] for s, pid in zip(pl2.site, pl2.plot_id)]
        hm = pl2.groupby(["site", "year", "half"]).cover.mean().unstack("half")
        hm.columns = ["a", "b"]
        t0 = hm.reset_index().rename(columns={"a": "a0", "b": "b0"})
        t1 = hm.reset_index().assign(year=lambda x: x.year - 1).rename(columns={"a": "a1", "b": "b1"})
        q = pairs[["site", "year_t"]].rename(columns={"year_t": "year"}).merge(t0, on=["site", "year"]).merge(t1, on=["site", "year"])
        q = q.dropna(subset=["a0", "b0", "a1", "b1"])
        da, db = (q.a1 - q.a0).to_numpy(), (q.b1 - q.b0).to_numpy()
        r = float(np.corrcoef(da, db)[0, 1]); rs = float(spearmanr(da, db)[0])
        rr.append(r); rel.append(2 * r / (1 + r)); relS.append(2 * rs / (1 + rs)); npairs.append(len(q))
    q5, q50, q95 = np.quantile(rel, [0.05, 0.5, 0.95])
    return {"n_splits": n_splits, "n_pairs_used": int(np.median(npairs)), "half_correlation_median": float(np.median(rr)),
            "reliability_spearman_brown_median": float(q50), "reliability_p05": float(q5), "reliability_p95": float(q95),
            "reliability_rank_based_median": float(np.median(relS)),
            "interpretation": "split-half (plots) sampling-noise ceiling on the explainable variance share of dcover; not a gate"}


def cohort_tables(d: pd.DataFrame):
    g = d.groupby("basin")
    by_basin = pd.DataFrame({"n_sites": g.site.nunique(), "n_pairs": g.size(), "year_t_min": g.year_t.min(), "year_t_max": g.year_t.max(),
                             "dcover_mean": g.dcover.mean(), "dcover_sd": g.dcover.std()}).reset_index()
    h = d.groupby("marsh_type_base")
    by_mt = pd.DataFrame({"n_sites": h.site.nunique(), "n_pairs": h.size(), "dcover_mean": h.dcover.mean(),
                          "dcover_sd": h.dcover.std()}).reset_index()
    o = d.groupby("dwh_oiling_stratum")
    by_oil = pd.DataFrame({"n_sites": o.site.nunique(), "n_pairs": o.size(), "dcover_mean": o.dcover.mean(),
                           "dcover_sd": o.dcover.std()}).reset_index()
    return by_basin, by_mt, by_oil


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------ orchestration
def load_inputs():
    panel = pd.read_csv(SITEYEAR)
    sites = pd.read_csv(B2 / "site_table.csv")
    envp = B2 / "site_env_features.csv"
    env = pd.read_csv(envp) if envp.exists() else None
    return panel, sites, env


def pre(d: pd.DataFrame, have_env: bool) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    by_basin, by_mt, by_oil = cohort_tables(d)
    by_basin.to_csv(OUT / "cohort_by_basin.csv", index=False)
    by_mt.to_csv(OUT / "cohort_by_marsh_type.csv", index=False)
    by_oil.to_csv(OUT / "cohort_by_dwh_oiling_stratum_descriptive.csv", index=False)
    d.to_csv(OUT / "pairs.csv", index=False)
    info = {"stage": "pre-scoring (written before any model was fitted)", "written_utc": time.strftime("%FT%TZ", time.gmtime()),
            "n_pairs": int(len(d)), "n_sites": int(d.site.nunique()), "year_t_range": [int(d.year_t.min()), int(d.year_t.max())],
            "environment_features_built": bool(have_env), "families": families(have_env), "DEVIATIONS": DEVIATIONS,
            "pairs_csv_sha256": sha(OUT / "pairs.csv")}
    (OUT / "deviations_prescoring.json").write_text(json.dumps(info, indent=1))
    return info


def run():
    panel, sites, env = load_inputs()
    have_env = env is not None
    d = build_pairs(panel, sites, env)
    info = pre(d, have_env)
    fam = families(have_env)
    arms = arm_factories()
    protocols = ["LOBO", "GroupKFold5", "temporal"]
    rows, preds, lb, boots, basin_rows, recompute = [], {}, [], [], [], []
    for proto in protocols:
        folds = make_folds(d, proto)
        test_idx = np.sort(np.concatenate([te for _, te in folds]))
        frame = d.loc[test_idx, ["site", "basin", "year_t", "year_t1", "marsh_type_base", "dwh_oiling_stratum", "cover_t", "cover_t1",
                                 "dcover"]].rename(columns={"dcover": "obs"}).reset_index(drop=True)
        frame["protocol"] = proto
        cols = {}
        cols["A1"] = fit_predict(d, folds, A1_COLS, mb.OLSModel)[test_idx]
        for famname, feats in fam.items():
            for arm, fac in arms.items():
                t0 = time.time()
                cols[f"{famname}:{arm}"] = fit_predict(d, folds, feats, fac)[test_idx]
                print(f"{proto} {famname} {arm} {time.time() - t0:.1f}s", flush=True)
        for k, v in cols.items():
            frame[f"pred_{k}"] = v
        preds[proto] = frame
        y = frame.obs.to_numpy()
        for k, v in cols.items():
            fam_k, _, arm_k = k.partition(":") if ":" in k else ("F+H", "", k)
            m = pooled_metrics(y, v)
            sk = sklearn_recompute(y, v)
            ok = bool(m["n"] == sk["n"] and all(np.isclose(m[q], sk[q], rtol=1e-9, atol=1e-9) for q in ("r2", "rmse", "mae", "bias")))
            recompute.append({"protocol": proto, "family": fam_k, "arm": arm_k, **{f"sklearn_{q}": sk[q] for q in ("r2", "rmse", "mae", "bias")},
                              "match": ok})
            lb.append({"protocol": proto, "family": fam_k, "arm": arm_k, "forecast_or_hindcast": {"F": "forecast", "H": "hindcast"}.get(fam_k, "forecast (t only)"),
                       **m})
            if k != "A1":
                lo, hi, pt = M.paired_diff_ci(frame, "obs", f"pred_{k}", "pred_A1", "r2", group="site", n_boot=N_BOOT, seed=BOOT_SEED,
                                              level=LEVEL)
                boots.append({"protocol": proto, "family": fam_k, "arm": arm_k, "dR2_vs_A1": pt, "ci90_lo": lo, "ci90_hi": hi,
                              "n_site_clusters": int(frame.site.nunique())})
            for b, g in frame.groupby("basin"):
                mm = M.regression_metrics(g.obs.to_numpy(), g[f"pred_{k}"].to_numpy())
                basin_rows.append({"protocol": proto, "family": fam_k, "arm": arm_k, "basin": b, "n": mm["n"], "n_sites": int(g.site.nunique()),
                                   "r2": mm["r2"], "rmse": mm["rmse"], "mae": mm["mae"], "bias": mm["bias"]})
    long = pd.concat(preds.values(), ignore_index=True)
    long.to_csv(OUT / "heldout_predictions.csv", index=False)
    lbd = pd.DataFrame(lb)
    lbd.to_csv(OUT / "leaderboard.csv", index=False)
    pd.DataFrame(boots).to_csv(OUT / "paired_dR2_vs_A1.csv", index=False)
    pd.DataFrame(basin_rows).to_csv(OUT / "per_basin_metrics.csv", index=False)
    pd.DataFrame(recompute).to_csv(OUT / "sklearn_recompute.csv", index=False)
    # descriptive DWH-oiling-stratum residual bias on the LOBO F predictions
    lobo = preds["LOBO"]
    strat = []
    for s, g in lobo.groupby("dwh_oiling_stratum"):
        row = {"stratum": s, "n_pairs": len(g), "n_sites": int(g.site.nunique()), "obs_mean": float(g.obs.mean())}
        for k in [c for c in g.columns if c.startswith("pred_")]:
            row[f"bias_{k[5:]}"] = float((g[k] - g.obs).mean())
        strat.append(row)
    pd.DataFrame(strat).to_csv(OUT / "lobo_by_dwh_oiling_stratum_descriptive.csv", index=False)
    # reliability
    plp = B2 / "plot_cover.csv"
    if plp.exists():
        rel = split_half_reliability(pd.read_csv(plp), d)
        rel["status"] = "computed"
        rel["source"] = json.loads((B2 / "plot_cover_status.json").read_text())
    else:
        rel = {"status": "unavailable: no plot-level data"}
    (OUT / "reliability.json").write_text(json.dumps(rel, indent=1))
    summary = {"experiment": "X-B2", "decision": "D15", "register_row": "X-B2", "no_winner_selected": True,
               "gates": "none (GB1-GB4 are B-BENCH gates and do not apply)",
               "n_pairs": info["n_pairs"], "n_sites": info["n_sites"], "environment_features_built": have_env,
               "families": fam, "arms": list(arms) + ["A1"], "protocols": protocols,
               "leaderboard_rows": len(lbd), "sklearn_recompute_all_match": bool(all(r["match"] for r in recompute)),
               "reliability": rel, "DEVIATIONS": DEVIATIONS, "deviations_written_before_scoring": info["written_utc"],
               "pairs_csv_sha256": info["pairs_csv_sha256"], "seed": SEED, "bootstrap": {"draws": N_BOOT, "seed": BOOT_SEED, "level": LEVEL,
                                                                                           "cluster": "site"},
               "et_params": ET_PARAMS, "hgbr_params": HGBR_PARAMS}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    return summary


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "run"
    if stage == "pre":
        p, s, e = load_inputs()
        print(json.dumps({k: v for k, v in pre(build_pairs(p, s, e), e is not None).items() if k != "DEVIATIONS"}, indent=1))
    else:
        print(json.dumps({k: v for k, v in run().items() if k not in ("DEVIATIONS",)}, indent=1, default=float))
