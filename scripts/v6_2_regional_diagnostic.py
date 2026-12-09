"""V6.2 Session 3: read-only regional diagnostic of marsh-edge retreat prediction (no fitting, no network).

Reads only already-scored, stored per-unit results:
  data/demo/p5_sites.csv                              Louisiana in-scope cells, edge_loss_v1 leave-one-basin-out predictions
  results/p2_basin_holdout/predictions.csv            P2 held-out predictions (cross-check of the above)
  results/txy_edge_v3/cell_results.csv                Texas cells, opened under TXY-3.0 (2012-2016 and 2012-2018 outcomes)
  results/map_point_external_check_v1/*               MPX-1.0 Grand Bay units and transect rates
  results/ml_benchmarks/*, results/hier_transfer_v1/* stored benchmark tables
  data/external/map_points_v6_2*/                     Session 2 habitat categories and NWI Louisiana sample
Writes only to results/v6_2_regional/diagnostic/. Texas outcomes are post-hoc diagnostics of already-opened data, never a
new test. Quantities such as calibration slopes are descriptive statistics of stored predictions, not fitted models.

Run: python scripts/v6_2_regional_diagnostic.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "v6_2_regional" / "diagnostic"
SEED = 20261209
BAND = (0.1, 0.9)
CARD = json.loads((ROOT / "models" / "p5_edge_loss_v1.json").read_text(encoding="utf-8"))
OFF_LO, OFF_HI = CARD["interval_offsets"]


def rd(rel: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / rel, encoding="utf-8-sig")


def xy_km(lat, lon):
    lat = np.asarray(lat, float); lon = np.asarray(lon, float)
    return np.c_[lon * np.cos(np.deg2rad(np.nanmean(lat))) * 111.32, lat * 110.57]


def morans_i(e, pts, k=8, nperm=499, seed=SEED):
    """Moran's I of residuals with row-standardised k-nearest-neighbour weights; permutation p (two-sided)."""
    e = np.asarray(e, float); n = len(e)
    if n < k + 3:
        return dict(n=n, I=np.nan, p_perm=np.nan, k=k, median_nn_km=np.nan)
    tree = cKDTree(pts); d, idx = tree.query(pts, k=k + 1)
    idx = idx[:, 1:]; z = e - e.mean(); den = (z ** 2).sum()
    stat = lambda zz: (zz * zz[idx].mean(axis=1)).sum() / den if den > 0 else np.nan
    I = stat(z); rng = np.random.default_rng(seed)
    perm = np.array([stat(rng.permutation(z)) for _ in range(nperm)])
    p = (1 + (np.abs(perm) >= abs(I)).sum()) / (nperm + 1)
    return dict(n=n, I=float(I), p_perm=float(p), k=k, median_nn_km=float(np.median(d[:, 1])))


def icc_neff(e, groups):
    """One-way ANOVA intraclass correlation of residuals by group, design effect and effective sample size."""
    df = pd.DataFrame({"e": np.asarray(e, float), "g": np.asarray(groups)})
    g = df.groupby("g").e; ni = g.size().to_numpy(float); N = ni.sum(); G = len(ni)
    if G < 2:
        return dict(n=int(N), groups=G, icc=np.nan, design_effect=np.nan, n_eff=np.nan, mean_cluster=np.nan)
    m = g.mean().to_numpy(); gm = df.e.mean()
    msb = (ni * (m - gm) ** 2).sum() / (G - 1)
    msw = ((df.e - df.g.map(g.mean())) ** 2).sum() / (N - G)
    k0 = (N - (ni ** 2).sum() / N) / (G - 1)
    icc = max((msb - msw) / (msb + (k0 - 1) * msw), 0.0)
    deff = 1 + (N / G - 1) * icc
    return dict(n=int(N), groups=int(G), icc=float(icc), design_effect=float(deff), n_eff=float(N / deff), mean_cluster=float(N / G))


def block_boot_diff(err_a, err_b, blocks, nboot=2000, seed=SEED):
    """Paired block bootstrap of MAE(a) - MAE(b); returns diff and 90% percentile interval."""
    df = pd.DataFrame({"a": np.abs(err_a), "b": np.abs(err_b), "g": blocks})
    s = df.groupby("g").agg(a=("a", "sum"), b=("b", "sum"), n=("a", "size"))
    A, B, Nn = s.a.to_numpy(), s.b.to_numpy(), s.n.to_numpy(); G = len(s)
    rng = np.random.default_rng(seed); out = np.empty(nboot)
    for i in range(nboot):
        j = rng.integers(0, G, G); out[i] = (A[j].sum() - B[j].sum()) / Nn[j].sum()
    d = (A.sum() - B.sum()) / Nn.sum()
    return d, np.percentile(out, 5), np.percentile(out, 95)


def mets(err):
    err = np.asarray(err, float); err = err[np.isfinite(err)]
    return dict(n=len(err), mae=np.abs(err).mean(), rmse=np.sqrt((err ** 2).mean()), mean_err=err.mean(), median_err=np.median(err))


# ----------------------------------------------------------------------------------------------------------------------
# Louisiana
# ----------------------------------------------------------------------------------------------------------------------
s = rd("data/demo/p5_sites.csv")
la = s[s.status == "in_scope"].copy()
assert len(la) == 12696 and la.lobo_pred.notna().all()
la["err"] = la.lobo_pred - la.observed_rate             # forecast - observed (positive = over-prediction of loss)
la["err_zero"] = 0.0 - la.observed_rate
la["err_trend"] = la.pre_rate - la.observed_rate
la["log_fetch"] = np.log(la.fetch_mean_m + CARD["fetch_offset_m"])
p2 = rd("results/p2_basin_holdout/predictions.csv")
chk = la.merge(p2[["cell", "M1"]], on="cell", how="inner")
la_p2_consistency = dict(n_common=len(chk), max_abs_diff_lobo_vs_p2_M1=float((chk.lobo_pred - chk.M1).abs().max()))

mlb = rd("results/ml_benchmarks/edge_loss_per_basin.csv")
ml_m0 = mlb[(mlb.model == "M0") & mlb.scope.isin(["terrebonne", "barataria", "breton", "pooled_3basin"])].set_index("scope")
ml_ols = mlb[(mlb.model == "OLS_M1") & mlb.scope.isin(["terrebonne", "barataria", "breton", "pooled_3basin"])].set_index("scope")
ml_gam = mlb[(mlb.model == "Spline_GAM_L1") & mlb.scope.isin(["terrebonne", "barataria", "breton", "pooled_3basin"])].set_index("scope")

rows = []
for b, g in list(la.groupby("basin")) + [("pooled_3basin", la)]:
    m = mets(g.err); z = mets(g.err_zero); t = mets(g.err_trend)
    d0 = block_boot_diff(g.err, g.err_zero, g.basin + "|" + g.cell_2km)
    d1 = block_boot_diff(g.err, g.err_trend, g.basin + "|" + g.cell_2km)
    rho = spearmanr(g.lobo_pred, g.observed_rate).statistic
    rows.append(dict(
        scope=b, n_cells=m["n"], n_blocks_2km=g.basin.add("|").add(g.cell_2km).nunique(),
        obs_mean=g.observed_rate.mean(), obs_median=g.observed_rate.median(), obs_sd=g.observed_rate.std(),
        pred_mean=g.lobo_pred.mean(), pred_sd=g.lobo_pred.std(),
        edge_loss_v1_mae=m["mae"], edge_loss_v1_mean_err=m["mean_err"], edge_loss_v1_median_err=m["median_err"],
        no_change_mae=z["mae"], local_trend_mae=t["mae"], local_trend_mean_err=t["mean_err"],
        train_mean_M0_mae_ml_benchmark=ml_m0.loc[b, "MAE"], ols_M1_mae_ml_benchmark=ml_ols.loc[b, "MAE"],
        spline_gam_l1_mae_ml_benchmark=ml_gam.loc[b, "MAE"],
        diff_vs_no_change=d0[0], diff_vs_no_change_lo90=d0[1], diff_vs_no_change_hi90=d0[2],
        diff_vs_local_trend=d1[0], diff_vs_local_trend_lo90=d1[1], diff_vs_local_trend_hi90=d1[2],
        spearman_pred_obs=rho, share_of_pooled_abs_error=np.abs(g.err).sum() / np.abs(la.err).sum() if b != "pooled_3basin" else 1.0,
        share_of_cells=len(g) / len(la)))
la_basin = pd.DataFrame(rows)
la_basin.to_csv(OUT / "la_basin_errors.csv", index=False, float_format="%.4f")

cls = []
for (b, c), g in la.groupby(["basin", "max_oiling"]):
    m = mets(g.err)
    cls.append(dict(basin=b, oiling_class=c, n=m["n"], obs_mean=g.observed_rate.mean(), mae=m["mae"], mean_err=m["mean_err"],
                    no_change_mae=np.abs(g.observed_rate).mean(), local_trend_mae=np.abs(g.err_trend).mean()))
pd.DataFrame(cls).to_csv(OUT / "la_basin_by_oiling_class.csv", index=False, float_format="%.4f")

# ----------------------------------------------------------------------------------------------------------------------
# Texas (opened under TXY-3.0; post-hoc diagnostic only)
# ----------------------------------------------------------------------------------------------------------------------
tx = rd("results/txy_edge_v3/cell_results.csv")
tx["in_band"] = tx.land_fraction_2012.between(*BAND)
tx["band_group"] = np.where(tx.in_band, "in_band_0.1_0.9", np.where(tx.land_fraction_2012 > BAND[1], "land_only_gt_0.9", "water_only_lt_0.1"))
tx_rows = []
for per, col in (("2012-2018", "rate_2018"), ("2012-2016", "rate_2016")):
    t0 = tx[tx[col].notna()].copy()
    t0["obs"] = t0[col]
    t0["e_m1"] = t0.M1 - t0.obs; t0["e_zero"] = -t0.obs; t0["e_m0"] = t0.M0 - t0.obs; t0["e_trend"] = t0.pre_rate - t0.obs
    for grp, g in [("all", t0)] + [(k, v) for k, v in t0.groupby("band_group")] + [("in_band_vs_out_of_band: out", t0[~t0.in_band])]:
        r = dict(period=per, group=grp, n=len(g), n_blocks=g.block.nunique(), obs_mean=g.obs.mean(), obs_median=g.obs.median(),
                 obs_sd=g.obs.std(), share_obs_exactly_zero=(g.obs == 0).mean(), share_obs_negative=(g.obs < 0).mean(),
                 pred_m1_mean=g.M1.mean(), pred_m1_sd=g.M1.std(),
                 m1_mae=g.e_m1.abs().mean(), zero_mae=g.e_zero.abs().mean(), m0_mae=g.e_m0.abs().mean(),
                 local_trend_mae=g.e_trend.abs().mean(), m1_mean_err=g.e_m1.mean(), m1_median_err=g.e_m1.median(),
                 spearman_m1_obs=spearmanr(g.M1, g.obs).statistic if len(g) > 5 else np.nan,
                 spearman_trend_obs=spearmanr(g.pre_rate, g.obs).statistic if len(g) > 5 else np.nan,
                 m1_card_interval_coverage=((g.obs >= g.M1 + OFF_LO) & (g.obs <= g.M1 + OFF_HI)).mean())
        if grp == "all":
            d, lo, hi = block_boot_diff(g.e_m1, g.e_zero, g.block)
            r.update(m1_minus_zero_mae=d, m1_minus_zero_lo90=lo, m1_minus_zero_hi90=hi)
        tx_rows.append(r)
tx_sum = pd.DataFrame(tx_rows)
tx_sum.to_csv(OUT / "tx_transfer_summary.csv", index=False, float_format="%.4f")
both = tx.dropna(subset=["rate_2016", "rate_2018"])
tx_reproduc = dict(n=len(both), spearman_rate2016_rate2018=float(spearmanr(both.rate_2016, both.rate_2018).statistic),
                   pearson=float(np.corrcoef(both.rate_2016, both.rate_2018)[0, 1]),
                   mae_between_period_rates=float((both.rate_2016 - both.rate_2018).abs().mean()))

# ----------------------------------------------------------------------------------------------------------------------
# Grand Bay (MPX-1.0 units and transects)
# ----------------------------------------------------------------------------------------------------------------------
uf = rd("results/map_point_external_check_v1/unit_forecasts.csv")
gb = uf[(uf.location_id == "GB-1.0") & uf.edge_loss_v1.notna()].copy()
gb["err_zero"] = -gb.observed
inv = rd("data/external/map_points_v6_2/qualified_inventory.csv")
inv = inv[inv.location_id == "GB-1.0"]
P = xy_km(np.r_[gb.lat, inv.lat], np.r_[gb.lon, inv.lon]); Pg, Pi = P[: len(gb)], P[len(gb):]
dist, j = cKDTree(Pi).query(Pg)
gb["nearest_point_id"] = inv.point_id.to_numpy()[j]; gb["nearest_dist_m"] = dist * 1000
gb["habitat_category"] = inv.habitat_category.to_numpy()[j]; gb["v6_1_marsh_edge"] = inv.v6_1_marsh_edge.astype(str).to_numpy()[j]
gb["input_grade"] = inv.input_grade.to_numpy()[j]
gb.loc[gb.nearest_dist_m > 300, ["habitat_category", "v6_1_marsh_edge", "input_grade"]] = "no point within 300 m"
tr = rd("results/map_point_external_check_v1/transect_rates_GB-1.0.csv")
tr = tr.merge(gb[["unit_id", "edge_loss_v1", "ht_rev2"]], on="unit_id", how="inner")
tr["e_el"] = tr.edge_loss_v1 - tr.rate; tr["e_zero"] = -tr.rate
gb_unit_cols = ["unit_id", "n_transects", "observed", "edge_loss_v1", "ht_rev2", "edge_loss_v1_error", "ht_rev2_error", "no_change_error",
                "pre_rate", "water_1km", "fetch_mean_m", "nearest_dist_m", "habitat_category", "v6_1_marsh_edge", "input_grade"]
gb[gb_unit_cols].to_csv(OUT / "gb_unit_errors.csv", index=False, float_format="%.4f")
gb_within_sd = tr.groupby("unit_id").rate.std()
gb_stats = dict(
    n_units=len(gb), obs_mean=gb.observed.mean(), obs_median=gb.observed.median(), pred_mean=gb.edge_loss_v1.mean(),
    mean_err=gb.edge_loss_v1_error.mean(), median_err=gb.edge_loss_v1_error.median(), mae=gb.edge_loss_v1_error.abs().mean(),
    no_change_mae=gb.no_change_error.abs().mean(), ht_mean_err=gb.ht_rev2_error.mean(), ht_mae=gb.ht_rev2_error.abs().mean(),
    n_units_underpredicted=int((gb.edge_loss_v1_error < 0).sum()),
    spearman_pred_obs=float(spearmanr(gb.edge_loss_v1, gb.observed).statistic),
    spearman_trend_obs=float(spearmanr(gb.pre_rate, gb.observed).statistic),
    n_transects_in_scored_units=len(tr), transect_level_mae=float(tr.e_el.abs().mean()), transect_level_mean_err=float(tr.e_el.mean()),
    transect_level_no_change_mae=float(tr.e_zero.abs().mean()), transect_obs_sd=float(tr.rate.std()),
    median_within_unit_transect_sd=float(gb_within_sd.median()), obs_rate_unit_sd=float(gb.observed.std()),
    window_years_min=float(tr.years.min()), window_years_max=float(tr.years.max()),
    transect_window_start_min=str(tr.start.min()), transect_window_start_max=str(tr.start.max()), transect_window_end_max=str(tr.end.max()),
    gb_pred_card_interval_coverage=float(((gb.observed >= gb.edge_loss_v1 + OFF_LO) & (gb.observed <= gb.edge_loss_v1 + OFF_HI)).mean()),
    stored_mpx_interval_coverage=float(((gb.observed >= gb.edge_loss_v1_lo) & (gb.observed <= gb.edge_loss_v1_hi)).mean()),
    stored_mpx_interval_mean_width=float((gb.edge_loss_v1_hi - gb.edge_loss_v1_lo).mean()))
# by habitat category and by observed tercile
gbh = gb.groupby("habitat_category").agg(n=("unit_id", "size"), obs_mean=("observed", "mean"), mean_err=("edge_loss_v1_error", "mean"),
                                         mae=("edge_loss_v1_error", lambda x: x.abs().mean()),
                                         no_change_mae=("no_change_error", lambda x: x.abs().mean())).reset_index()
gbh.to_csv(OUT / "gb_by_habitat_category.csv", index=False, float_format="%.4f")

# ----------------------------------------------------------------------------------------------------------------------
# Eligibility / habitat effects
# ----------------------------------------------------------------------------------------------------------------------
nwi = rd("data/external/map_points_v6_2_reference/louisiana_nwi_sample.csv")
nw = nwi.merge(la[["cell", "err", "err_zero", "err_trend", "observed_rate", "lobo_pred"]], left_on="cell", right_on="cell", how="inner")
nwi_rows = []
for lab, g in [("all_sampled", nw)] + list(nw.groupby("ref_label")):
    nwi_rows.append(dict(ref_label=lab, n=len(g), obs_mean=g.observed_rate.mean(), mae_edge_loss_v1=g.err.abs().mean(),
                         mean_err=g.err.mean(), no_change_mae=g.err_zero.abs().mean(), local_trend_mae=g.err_trend.abs().mean()))
pd.DataFrame(nwi_rows).to_csv(OUT / "la_error_by_nwi_label.csv", index=False, float_format="%.4f")

# ----------------------------------------------------------------------------------------------------------------------
# Feature signal (Spearman with observed rate) per region
# ----------------------------------------------------------------------------------------------------------------------
fs = []
def add_fs(region, df, obs, feats, pred):
    for name, col in feats.items():
        v = df[col]
        fs.append(dict(region=region, feature=name, n=int(v.notna().sum()), spearman_with_observed=spearmanr(v, df[obs], nan_policy="omit").statistic))
    fs.append(dict(region=region, feature="edge_loss_v1 prediction", n=len(df), spearman_with_observed=spearmanr(df[pred], df[obs]).statistic))
for b, g in list(la.groupby("basin")) + [("louisiana_pooled", la)]:
    add_fs(f"LA {b}", g, "observed_rate", dict(water_1km="water_1km_2010", water_250m="water_250m_2010", log_fetch="log_fetch", pre_rate="pre_rate"), "lobo_pred")
t18 = tx[tx.rate_2018.notna()]
add_fs("TX 2012-2018 all", t18, "rate_2018", dict(water_1km="water_1km_t0", water_250m="water_250m_t0", log_fetch="log_fetch", pre_rate="pre_rate"), "M1")
add_fs("TX 2012-2018 in band", t18[t18.in_band], "rate_2018", dict(water_1km="water_1km_t0", water_250m="water_250m_t0", log_fetch="log_fetch", pre_rate="pre_rate"), "M1")
add_fs("GB-1.0 (11 units; descriptive)", gb, "observed", dict(water_1km="water_1km", water_250m="water_250m", fetch_mean_m="fetch_mean_m", pre_rate="pre_rate"), "edge_loss_v1")
pd.DataFrame(fs).to_csv(OUT / "feature_signal.csv", index=False, float_format="%.4f")

# ----------------------------------------------------------------------------------------------------------------------
# Spatial autocorrelation of held-out residuals and effective sample size
# ----------------------------------------------------------------------------------------------------------------------
sa = []
for b, g in list(la.groupby("basin")) + [("louisiana_pooled", la)]:
    mi = morans_i(g.err, xy_km(g.lat, g.lon)); ic = icc_neff(g.err, g.basin + "|" + g.cell_2km)
    sa.append(dict(region=f"LA {b}", unit="cell residual (LOBO)", **mi, icc_2km_block=ic["icc"], n_blocks=ic["groups"],
                   mean_cells_per_block=ic["mean_cluster"], design_effect=ic["design_effect"], n_eff_blocks_icc=ic["n_eff"]))
tt = t18.copy(); tt["err"] = tt.M1 - tt.rate_2018
mi = morans_i(tt.err, xy_km(tt.center_lat, tt.center_lon)); ic = icc_neff(tt.err, tt.block)
sa.append(dict(region="TX 2012-2018 (M1 residual)", unit="cell", **mi, icc_2km_block=ic["icc"], n_blocks=ic["groups"],
               mean_cells_per_block=ic["mean_cluster"], design_effect=ic["design_effect"], n_eff_blocks_icc=ic["n_eff"]))
mi = morans_i(tt.rate_2018, xy_km(tt.center_lat, tt.center_lon)); ic = icc_neff(tt.rate_2018, tt.block)
sa.append(dict(region="TX 2012-2018 (observed rate, not residual)", unit="cell", **mi, icc_2km_block=ic["icc"], n_blocks=ic["groups"],
               mean_cells_per_block=ic["mean_cluster"], design_effect=ic["design_effect"], n_eff_blocks_icc=ic["n_eff"]))
mi = morans_i(la.observed_rate, xy_km(la.lat, la.lon)); ic = icc_neff(la.observed_rate, la.basin + "|" + la.cell_2km)
sa.append(dict(region="LA pooled (observed rate, not residual)", unit="cell", **mi, icc_2km_block=ic["icc"], n_blocks=ic["groups"],
               mean_cells_per_block=ic["mean_cluster"], design_effect=ic["design_effect"], n_eff_blocks_icc=ic["n_eff"]))
pd.DataFrame(sa).to_csv(OUT / "spatial_autocorrelation.csv", index=False, float_format="%.4f")

# semivariogram of LA held-out residuals (random 4,000 cells; 2 km bins to 30 km)
rng = np.random.default_rng(SEED); ii = rng.choice(len(la), 4000, replace=False)
pp = xy_km(la.lat.to_numpy()[ii], la.lon.to_numpy()[ii]); ee = la.err.to_numpy()[ii]
dd = np.sqrt(((pp[:, None, :] - pp[None, :, :]) ** 2).sum(-1)); sq = 0.5 * (ee[:, None] - ee[None, :]) ** 2
iu = np.triu_indices(len(ii), 1); dd, sq = dd[iu], sq[iu]
edges = np.r_[0, 0.5, 1, 2, 4, 6, 8, 10, 15, 20, 30, 50, 100]
sv = []
for lo, hi in zip(edges[:-1], edges[1:]):
    m = (dd >= lo) & (dd < hi)
    sv.append(dict(lag_km_lo=lo, lag_km_hi=hi, n_pairs=int(m.sum()), semivariance=float(sq[m].mean()) if m.any() else np.nan))
sv = pd.DataFrame(sv); sv["residual_variance_sample"] = float(ee.var())
sv.to_csv(OUT / "la_semivariogram_residuals.csv", index=False, float_format="%.4f")

# ----------------------------------------------------------------------------------------------------------------------
# Systematic bias
# ----------------------------------------------------------------------------------------------------------------------
bias = []
def qbias(region, obs, pred, n=5):
    d = pd.DataFrame({"obs": np.asarray(obs, float), "pred": np.asarray(pred, float)})
    for by in ("obs", "pred"):
        d["q"] = pd.qcut(d[by].rank(method="first"), n, labels=False) + 1
        for q, g in d.groupby("q"):
            bias.append(dict(region=region, quantile_of=("observed rate" if by == "obs" else "predicted rate"), quantile=int(q),
                             n=len(g), obs_mean=g.obs.mean(), pred_mean=g.pred.mean(), mean_err=(g.pred - g.obs).mean(),
                             median_err=(g.pred - g.obs).median(), mae=(g.pred - g.obs).abs().mean(), obs_lo=g.obs.min(), obs_hi=g.obs.max()))
for b, g in list(la.groupby("basin")) + [("pooled", la)]:
    qbias(f"LA {b}", g.observed_rate, g.lobo_pred)
qbias("TX 2012-2018", t18.rate_2018, t18.M1)
pd.DataFrame(bias).to_csv(OUT / "bias_by_quantile.csv", index=False, float_format="%.4f")
cal = []
for name, o, p in [(f"LA {b}", g.observed_rate, g.lobo_pred) for b, g in la.groupby("basin")] + [("LA pooled", la.observed_rate, la.lobo_pred),
                                                                                              ("TX 2012-2018", t18.rate_2018, t18.M1),
                                                                                              ("GB-1.0 units (n=11)", gb.observed, gb.edge_loss_v1)]:
    o = np.asarray(o, float); p = np.asarray(p, float)
    slope_obs_on_pred = np.polyfit(p, o, 1)[0]
    cal.append(dict(region=name, n=len(o), slope_obs_on_pred=slope_obs_on_pred, sd_pred=p.std(), sd_obs=o.std(),
                    sd_ratio_pred_over_obs=p.std() / o.std(), mean_err=(p - o).mean(), median_err=np.median(p - o),
                    median_obs=np.median(o), median_pred=np.median(p),
                    r2_of_pred=1 - ((o - p) ** 2).sum() / ((o - o.mean()) ** 2).sum()))
pd.DataFrame(cal).to_csv(OUT / "calibration_summary.csv", index=False, float_format="%.4f")

# ----------------------------------------------------------------------------------------------------------------------
# Interval coverage (stored intervals only)
# ----------------------------------------------------------------------------------------------------------------------
cv = []
la["card_lo"] = la.lobo_pred + OFF_LO; la["card_hi"] = la.lobo_pred + OFF_HI
la["covered"] = (la.observed_rate >= la.card_lo) & (la.observed_rate <= la.card_hi)
for b, g in list(la.groupby("basin")) + [("pooled_3basin", la)]:
    cv.append(dict(source="edge_loss_v1 card offsets applied to LOBO prediction (calibrated on these residuals: in-sample by construction pooled)",
                   region=f"LA {b}", n=len(g), nominal=0.90, empirical=g.covered.mean(), mean_width=OFF_HI - OFF_LO))
for (b, c), g in la.groupby(["basin", "max_oiling"]):
    if len(g) >= 100:
        cv.append(dict(source="edge_loss_v1 card offsets, basin x oiling class (n>=100)", region=f"LA {b} / {c}", n=len(g), nominal=0.90,
                       empirical=g.covered.mean(), mean_width=OFF_HI - OFF_LO))
for per, col in (("2012-2018", "rate_2018"), ("2012-2016", "rate_2016")):
    t0 = tx[tx[col].notna()]
    cov = (t0[col] >= t0.M1 + OFF_LO) & (t0[col] <= t0.M1 + OFF_HI)
    cv.append(dict(source="edge_loss_v1 card offsets applied to stored TXY M1", region=f"TX {per} all", n=len(t0), nominal=0.90,
                   empirical=cov.mean(), mean_width=OFF_HI - OFF_LO))
    for k, g in t0.groupby("band_group"):
        c2 = (g[col] >= g.M1 + OFF_LO) & (g[col] <= g.M1 + OFF_HI)
        cv.append(dict(source="same, by 2012 land-fraction band", region=f"TX {per} {k}", n=len(g), nominal=0.90, empirical=c2.mean(), mean_width=OFF_HI - OFF_LO))
cv.append(dict(source="MPX-1.0 stored edge_loss_v1_lo/hi (unit_forecasts.csv)", region="GB-1.0 units", n=gb_stats["n_units"], nominal=0.90,
               empirical=gb_stats["stored_mpx_interval_coverage"], mean_width=gb_stats["stored_mpx_interval_mean_width"]))
ie = rd("results/ml_benchmarks/edge_loss_intervals.csv")
ie = ie[(ie.model == "OLS_M1") & (ie.interval_type == "cross_conformal") & (ie.scope.isin(["terrebonne", "barataria", "breton", "pooled_3basin", "gated_pooled"]))]
for _, r in ie.iterrows():
    cv.append(dict(source="ml_benchmarks OLS_M1 cross-conformal (per-class offsets, stored)", region=f"LA {r.scope}", n=int(r.n), nominal=0.90,
                   empirical=r.coverage, mean_width=r.mean_width))
p2b = rd("results/p2_basin_holdout/per_basin.csv"); p2b = p2b[p2b.tested.astype(str) == "True"]
for _, r in p2b.iterrows():
    cv.append(dict(source="p2_basin_holdout stored M2 interval (not the deployed card interval)", region=f"LA {r.basin}", n=int(r.cells), nominal=0.90,
                   empirical=r.coverage_90, mean_width=np.nan))
pd.DataFrame(cv).to_csv(OUT / "interval_coverage.csv", index=False, float_format="%.4f")

# ----------------------------------------------------------------------------------------------------------------------
# JSON roll-up for the report
# ----------------------------------------------------------------------------------------------------------------------
summary = dict(
    la_p2_consistency=la_p2_consistency, la_obs_overall=dict(n=len(la), mean=la.observed_rate.mean(), median=la.observed_rate.median(), sd=la.observed_rate.std()),
    texas_reproducibility_2016_vs_2018=tx_reproduc, texas_n_in_band=int(tx.in_band.sum()), texas_n=len(tx),
    texas_band_counts=tx.band_group.value_counts().to_dict(), grand_bay=gb_stats,
    gb_pooled_unit_n_by_category=gbh.set_index("habitat_category").n.to_dict(),
    card_interval_offsets=[OFF_LO, OFF_HI],
    semivariogram_note="see la_semivariogram_residuals.csv")
(OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=float), encoding="utf-8")
print("done ->", OUT)
