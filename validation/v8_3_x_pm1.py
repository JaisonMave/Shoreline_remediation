"""V8.3 experiment X-PM1 (pre-registered D16, redesigned D17): the mechanistic marsh simulator
(src/shoreline_remediation/v8_3_marsh_simulator.py) evaluated against every erosion dataset.  NOTHING is fitted to an outcome
(PM-C and PM-H were dropped by D17).  PM-L = literature/assumption-fixed parameters, frozen (sha256) before any comparison.
Machine-learning results are shown only as context on identical rows.

Datasets (rows identical to the original experiments):
  PBENCH   P-BENCH 2010-2015 cell retreat (all 12,696 cells; target `rate`)
  LT       X-LT1/X-LT4 E6 cohort, 2010-2023 LT-cell rate (9,914 cells; rows from x_lt5/observed.csv.gz)
  T3cell   X-LT5 T3-cell|common (9,821) ; T3km X-LT5 T3-1km|common (696 units, mean of cell predictions)
  EXTRA    extra-basin T3 cohort (Pontchartrain, Teche-Vermilion, Mermentau; X-LT6 rows)
  LANDSAT  Landsat 1999-2008 pre_rate (original basins; start = HIST 1999 land fraction, D shifted back by RSLR x elapsed years)
  HIST     USGS 1985-2009 hist_loss_rate_cell (original basins; start = HIST 1985 land fraction, D shifted back)
Usage: OMP_NUM_THREADS=1 python validation/v8_3_x_pm1.py      Outputs: results/v8_3_experiments/x_pm1/.   No Texas data.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(_p))
from shoreline_remediation import v8_3_marsh_simulator as S  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "x_pm1"
PM = ROOT / "data" / "external" / "v8_3_pm_params"
EXP = ROOT / "results" / "v8_3_experiments"
EXTRA = ROOT / "data" / "external" / "v8_3_extra_basins"
ORIG = ("terrebonne", "barataria", "breton")
EXTRA_BASINS = ("pontchartrain", "teche_vermilion", "mermentau")
N_BOOT, SEED = 2000, 0
FROZEN_SHA = {"parameters.csv": "f601400f1b5994e91e93776c21bef6e742940684e76560f4b0cedc494786e495",
              "gauge_rslr_trends.csv": "a8206ff71b5668117024560e2685e61ac05dd22d5fc4b4d38b3ed402d5ed87f1"}
YEARS = {"PBENCH": None, "LT": 13, "T3cell": 15, "T3km": 15, "EXTRA": 15, "LANDSAT": 9, "HIST": 24}
ELAPSED = {"LANDSAT": 2010.0 - 1999.55, "HIST": 2010.0 - 1985.0}

DEVIATIONS = [
    "D1 (frozen before comparison): parameters.csv / gauge_rslr_trends.csv were written and hashed at 05:45Z on 2026-12-11, "
    "before any simulator output was compared with an observation.  Only alpha (Marani 2011, Venice), the RSLR gauge trends and "
    "the Jankowski 2017 range are numerically verified; every other value is a labelled assumption.",
    "D2 (platform elevation): z = CoNED elev_p90_m of the 100 m cell (upper decile of the 1 m pixels, a proxy for the land "
    "platform because the median mixes water and land pixels); D0 = mhw_navd88_m - z.  CoNED is a mixed-epoch composite "
    "(2002-2020 topography), so the start state is NOT strictly 2010.  MSL is taken as MHW - TR/2.",
    "D3 (MEM window): Dmin = 0 (z at MHW) and Dmax = 0.73 TR - 0.092 m (depth below MHW) from a secondary source; the window "
    "coefficients were calibrated at a macrotidal site.  Platforms above MHW (D < 0) receive B_eq = 0 under this literal "
    "window; that is a property of the frozen table, reported as is (sensitivity: Dmin at its range end).",
    "D4 (edge length): 100 m per cell, i.e. land-fraction loss x 100 / yr == retreat m/yr (units of every target).  Observed "
    "targets are 100 x land-fraction loss per year (T3, LT, P-BENCH) so no further conversion is applied.",
    "D5 (horizons): P-BENCH uses round(years) annual steps per cell (5), LT 13, T3 15 (2010-2025), Landsat 9 (1999.55-2008.55), "
    "HIST 24 (1985-2009).  Forcing (RSLR, waves, MHW, TR) is constant in time; storms are not represented.",
    "D6 (waves): wave_power_onshore_w_m of E2 (fetch-limited, constant depth 1.5 m, two wind stations) is used as P_i; it is NOT "
    "the tide-gated incident power of Marani 2011.  Extra basins use wind/tide forcing from distant stations (X-LT6 D8).",
    "D7 (RSLR): nearest of four NOAA gauges with long records (Grand Isle, New Canal, Bay Waveland, Sabine Pass); Eugene Island, "
    "Amerada Pass, Calcasieu Pass, Pilots Station have no trend product.  Gauge trends include subsidence at the gauge only.",
    "D8 (oil): SCAT max_oiling Heavy/Moderate/Light -> initial C from assumed concentrations; Very_Light and NOO -> 0; extra "
    "basins have no oil.  Oil only acts through toxicity on B and thence on erodibility/accretion.",
    "D9 (Landsat/HIST rows): all original-basin cells with a finite target and a finite HIST start land fraction (no prior cohort "
    "exists for these targets); the Landsat start fraction is the USGS 30 m HIST 1999 value, the target is the Landsat pre_rate "
    "(30 m Landsat epochs 1999.55-2008.55).  Elevation shift back in time = RSLR x elapsed years (accretion ignored): approximation.",
    "D10 (comparators): ML numbers are loaded from saved held-out predictions (X-P0 E0:OLS and E2:OLS for P-BENCH on its 11,048-cell "
    "common cohort; X-LT5 E0:OLS and E8_nooil:STACK; X-LT6 EPH:HGBR_L1_Mono training set (b)); nothing is refit.  dR2 pairs use "
    "the intersection of rows with 90% 2 km-block bootstrap (seed 0, 2000).  Extra basins: constant = mean T3 of the original-basin cohort.",
    "D11 (1 km units): mean of cell predictions over the cohort cells of each 1 km unit; the unit set is asserted equal to the "
    "scored X-LT5 set.",
    "D12: PM-C, PM-H and VEG-C are dropped (D17).  The ablations and parameter-range sensitivities are descriptive scenario "
    "ranges, not prediction intervals.",
]


# ------------------------------------------------------------------ helpers
def haversine_km(lat1, lon1, lat2, lon2):
    r = np.pi / 180.0
    a = np.sin((lat2 - lat1) * r / 2) ** 2 + np.cos(lat1 * r) * np.cos(lat2 * r) * np.sin((lon2 - lon1) * r / 2) ** 2
    return 12742.0 * np.arcsin(np.sqrt(a))


def nearest_gauge_rslr(lat, lon, gauges: pd.DataFrame) -> np.ndarray:
    dist = np.stack([haversine_km(lat, lon, g.latitude, g.longitude) for g in gauges.itertuples()], axis=1)
    return gauges.rslr_mm_yr.to_numpy()[dist.argmin(axis=1)]


def r2_stats(y, p) -> dict:
    y, p = np.asarray(y, float), np.asarray(p, float)
    from scipy.stats import spearmanr
    return {"n": int(len(y)), "R2": float(r2_score(y, p)), "RMSE": float(np.sqrt(mean_squared_error(y, p))),
            "MAE": float(mean_absolute_error(y, p)), "bias": float(np.mean(p - y)),
            "spearman": float(spearmanr(y, p)[0]) if np.std(p) > 0 else float("nan"),
            "sign_acc": float(np.mean(np.sign(y) == np.sign(p)))}


def block_boot_dr2(y, pa, pb, grp, n_boot=N_BOOT, seed=SEED):
    """90% 2 km-block cluster bootstrap of R2(a) - R2(b) on identical rows (a = simulator, b = comparator)."""
    y, pa, pb = (np.asarray(v, float) for v in (y, pa, pb))
    codes, uniq = pd.factorize(pd.Series(grp))
    g = len(uniq)
    cnt = np.bincount(codes, minlength=g).astype(float)
    sy, syy = np.bincount(codes, y, g), np.bincount(codes, y * y, g)
    ea, eb = np.bincount(codes, (y - pa) ** 2, g), np.bincount(codes, (y - pb) ** 2, g)
    rng = np.random.default_rng(seed)
    out = np.empty(n_boot)
    for i in range(n_boot):
        w = np.bincount(rng.integers(0, g, g), minlength=g).astype(float)
        n, s, ss = w @ cnt, w @ sy, w @ syy
        sst = ss - s * s / n
        out[i] = (w @ eb - w @ ea) / sst
    d = 1 - ea.sum() / (syy.sum() - sy.sum() ** 2 / cnt.sum()) - (1 - eb.sum() / (syy.sum() - sy.sum() ** 2 / cnt.sum()))
    lo, hi = np.percentile(out, [5, 95])
    return float(d), float(lo), float(hi)


def c0_from_oil(oil: pd.Series, P) -> np.ndarray:
    m = {"Heavy": P["oil_c0_heavy_mg_kg"], "Moderate": P["oil_c0_moderate_mg_kg"], "Light": P["oil_c0_light_mg_kg"]}
    return oil.astype(str).map(m).fillna(0.0).to_numpy(float)


def simulate_cells(df: pd.DataFrame, f0, n_years, P, flags=None, shift_years: float = 0.0, oil=True):
    """Predict m/yr retreat for the rows of df (needs lat, lon, elev_p90_m, mhw_navd88_m, mn_tidal_range_m,
    wave_power_onshore_w_m, max_oiling) over n_years (int or per-row array)."""
    rslr = nearest_gauge_rslr(df.lat.to_numpy(float), df.lon.to_numpy(float), GAUGES)
    D0 = df.mhw_navd88_m.to_numpy(float) - df.elev_p90_m.to_numpy(float) - shift_years * rslr / 1000.0
    tr = df.mn_tidal_range_m.to_numpy(float)
    C0 = c0_from_oil(df.max_oiling, P) if oil else 0.0
    st0 = S.init_state(D0, np.asarray(f0, float), C0, tidal_range_m=tr, P=P)
    forcing = {"rslr_mm_yr": rslr, "tidal_range_m": tr, "power_onshore_w_m": df.wave_power_onshore_w_m.to_numpy(float)}
    n_arr = np.broadcast_to(np.asarray(n_years), (len(df),))
    pred = np.full(len(df), np.nan)
    for n in np.unique(n_arr):
        m = n_arr == n
        sub = {k: v[m] for k, v in st0.items()}
        fo = {k: v[m] for k, v in forcing.items()}
        st, tot = S.simulate(sub, fo, P, int(n), flags)
        pred[m] = S.predicted_rate_m_yr(sub["f"], st["f"], n)
    return pred


# ------------------------------------------------------------------ data
def load_original() -> pd.DataFrame:
    from validation import ml_edge_loss_benchmark as E
    d = E.load_panel()
    pr = pd.read_csv(ROOT / "data/external/v8_3_process/cell_process_features.csv")
    ph = pd.read_csv(ROOT / "data/external/v8_3_physical/cell_physical_features.csv")[["cell", "wave_power_onshore_w_m"]]
    hi = pd.read_csv(ROOT / "data/external/v8_3_history/cell_history_features.csv")
    hi = hi[["cell", "hist_land_frac_1985", "hist_land_frac_1999", "hist_loss_rate_cell", "hist_n_years_cell"]]
    d = d.merge(pr[["cell", "lat", "lon", "elev_p90_m", "mhw_navd88_m", "mn_tidal_range_m"]], on="cell", validate="1:1")
    d = d.merge(ph, on="cell", validate="1:1").merge(hi, on="cell", validate="1:1")
    assert len(d) == 12696 and d.cell.is_unique
    need = ["lat", "lon", "elev_p90_m", "mhw_navd88_m", "mn_tidal_range_m", "wave_power_onshore_w_m", "land_fraction_2010"]
    assert d[need].notna().all().all()
    return d


def load_extra_cohort() -> pd.DataFrame:
    import v8_3_x_lt6 as X6
    fams = X6.make_families()
    d = X6.load_extra(fams)
    coh = X6.extra_cohort(d, fams)
    raw = []
    for b in EXTRA_BASINS:
        pr = pd.read_csv(EXTRA / b / "cell_process_features.csv.gz")[["cell", "lat", "lon", "elev_p90_m", "mhw_navd88_m", "mn_tidal_range_m"]]
        t3 = pd.read_csv(EXTRA / b / "t3_target.csv.gz")[["cell", "land_2010"]]
        raw.append(pr.merge(t3, on="cell", validate="1:1"))
    raw = pd.concat(raw)
    coh = coh.drop(columns=[c for c in raw.columns if c != "cell" and c in coh.columns]).merge(raw, on="cell", how="left", validate="1:1")
    coh["max_oiling"] = "NOO"
    need = ["lat", "lon", "elev_p90_m", "mhw_navd88_m", "mn_tidal_range_m", "wave_power_onshore_w_m", "land_2010"]
    assert coh[need].notna().all().all(), coh[need].isna().sum()
    return coh


def saved_preds(path, model, set_=None, proto=None, tset=None):
    p = pd.read_csv(path)
    m = p.model == model
    if set_ is not None:
        m &= p["set"] == set_
    if proto is not None:
        m &= p.protocol == proto
    if tset is not None:
        m &= p.tset == tset
    return p[m].drop_duplicates("unit").set_index("unit").pred


# ------------------------------------------------------------------ main
GAUGES = pd.read_csv(PM / "gauge_rslr_trends.csv")


def main() -> None:
    t_start = time.time()
    P, RNG, SHAS = S.load_params([PM / "parameters.csv"], FROZEN_SHA)
    gsha = S.sha256_file(PM / "gauge_rslr_trends.csv")
    assert gsha == FROZEN_SHA["gauge_rslr_trends.csv"], "gauge table changed"
    SHAS["gauge_rslr_trends.csv"] = gsha
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {"experiment": "X-PM1", "decisions": ["D16", "D17"], "DEVIATIONS": DEVIATIONS, "param_sha256": SHAS,
               "written_before_comparison": True}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))      # DEVIATIONS on disk before any comparison

    d = load_original()
    obs5 = pd.read_csv(EXP / "x_lt5" / "observed.csv.gz")
    obs6 = pd.read_csv(EXP / "x_lt6" / "observed.csv.gz")

    datasets = {}   # name -> dict(frame with unit,y,basin,grp,pred ; comparators)
    # P-BENCH
    n_pb = np.maximum(1, np.round(d.years.to_numpy(float))).astype(int)
    pred = simulate_cells(d, d.land_fraction_2010, n_pb, P)
    datasets["PBENCH"] = pd.DataFrame({"unit": d.cell, "y": d.rate, "basin": d.basin, "grp": d.block, "pred": pred})
    # LT + T3 cell
    dd = d.set_index("cell")
    for name, key, yrs in (("LT", "LT-cell|E6cohort", 13), ("T3cell", "T3-cell|common", 15)):
        o = obs5[obs5.set == key].drop_duplicates("unit")
        assert len(o) == (9914 if name == "LT" else 9821)
        sub = dd.loc[o.unit].reset_index()
        p_ = simulate_cells(sub, sub.land_fraction_2010, yrs, P)
        datasets[name] = pd.DataFrame({"unit": o.unit.to_numpy(), "y": o.y.to_numpy(), "basin": o.basin.to_numpy(),
                                       "grp": o.grp.to_numpy(), "pred": p_})
    # T3 1 km
    t3c = datasets["T3cell"].merge(d[["cell", "ix", "iy"]], left_on="unit", right_on="cell")
    t3c["u1"] = t3c.basin + "|" + (t3c.ix // 10).astype(int).astype(str) + "_" + (t3c.iy // 10).astype(int).astype(str)
    agg = t3c.groupby("u1").pred.mean()
    o1 = obs5[obs5.set == "T3-1km|common"].drop_duplicates("unit")
    assert len(o1) == 696 and set(o1.unit) <= set(agg.index), "1 km unit mismatch"
    datasets["T3km"] = pd.DataFrame({"unit": o1.unit.to_numpy(), "y": o1.y.to_numpy(), "basin": o1.basin.to_numpy(),
                                     "grp": o1.grp.to_numpy(), "pred": agg.loc[o1.unit].to_numpy()})
    # extra basins
    ex = load_extra_cohort()
    ex_o = obs_extra = None
    p_ex = simulate_cells(ex, ex.land_2010, 15, P)
    datasets["EXTRA"] = pd.DataFrame({"unit": ex.cell, "y": ex.t3, "basin": ex.basin, "grp": ex.block, "pred": p_ex})
    assert len(ex) > 0
    # Landsat / HIST (original basins)
    for name, fcol, ycol in (("LANDSAT", "hist_land_frac_1999", "pre_rate"), ("HIST", "hist_land_frac_1985", "hist_loss_rate_cell")):
        m = d[fcol].notna() & d[ycol].notna()
        sub = d[m].reset_index(drop=True)
        p_ = simulate_cells(sub, sub[fcol], YEARS[name], P, shift_years=ELAPSED[name])
        datasets[name] = pd.DataFrame({"unit": sub.cell, "y": sub[ycol], "basin": sub.basin, "grp": sub.block, "pred": p_})

    # comparators (saved predictions; nothing refit)
    comp = {}
    xp0 = pd.read_csv(EXP / "physical" / "heldout_predictions.csv")
    xp0 = xp0[xp0.provenance.eq("X-P0 common cohort")] if "provenance" in xp0 else xp0
    for mid in ("E0:OLS", "E2:OLS"):
        comp[("PBENCH", f"X-P0 {mid}")] = xp0[xp0.model_id == mid].drop_duplicates("observation_id").set_index("observation_id").predicted
    p5 = EXP / "x_lt5" / "heldout_predictions.csv.gz"
    p6 = EXP / "x_lt6" / "heldout_predictions.csv.gz"
    for name, key in (("LT", "LT-cell|E6cohort"), ("T3cell", "T3-cell|common"), ("T3km", "T3-1km|common")):
        comp[(name, "X-LT5 E0:OLS")] = saved_preds(p5, "E0:OLS", key, "LOBO")
        comp[(name, "X-LT5 E8_nooil:STACK")] = saved_preds(p5, "E8_nooil:STACK", key, "LOBO")
        if name != "LT":
            comp[(name, "X-LT6 EPH:HGBR_L1_Mono (b)")] = saved_preds(p6, "EPH:HGBR_L1_Mono", key, tset="b")
    orig_mean = float(datasets["T3cell"].y.mean())
    rows, per_basin, preds_out = [], [], []
    for name, df in datasets.items():
        df = df.copy()
        assert df.pred.notna().all(), name
        preds_out.append(df.assign(dataset=name, variant="PM-L"))
        rows.append({"dataset": name, "variant": "PM-L", "comparator": "", **r2_stats(df.y, df.pred)})
        for b, g in df.groupby("basin"):
            per_basin.append({"dataset": name, "variant": "PM-L", "basin": b, **r2_stats(g.y, g.pred)})
        # baseline: constant = mean of the scored rows is R2 0 by construction; report the extra-basin constant instead
        if name == "EXTRA":
            cst = np.full(len(df), orig_mean)
            rows.append({"dataset": name, "variant": "constant (original-basin T3 mean)", "comparator": "", **r2_stats(df.y, cst)})
            for b, g in df.groupby("basin"):
                per_basin.append({"dataset": name, "variant": "constant (original-basin T3 mean)", "basin": b,
                                  **r2_stats(g.y, np.full(len(g), orig_mean))})
        for (dn, cname), cp in comp.items():
            if dn != name:
                continue
            ix = df.unit.isin(cp.index)
            g = df[ix]
            cpv = cp.loc[g.unit].to_numpy()
            dr, lo, hi = block_boot_dr2(g.y, g.pred, cpv, g.grp)
            rows.append({"dataset": name, "variant": "PM-L (same rows as comparator)", "comparator": cname, **r2_stats(g.y, g.pred),
                         "dR2_vs_comparator": dr, "dR2_lo90": lo, "dR2_hi90": hi})
            rows.append({"dataset": name, "variant": "COMPARATOR: " + cname, "comparator": cname, **r2_stats(g.y, cpv)})
            for b, gb in g.groupby("basin"):
                per_basin.append({"dataset": name, "variant": "COMPARATOR: " + cname, "basin": b,
                                  **r2_stats(gb.y, cp.loc[gb.unit].to_numpy())})
                per_basin.append({"dataset": name, "variant": "PM-L (same rows as comparator)", "basin": b, **r2_stats(gb.y, gb.pred)})
    lead = pd.DataFrame(rows)
    pb = pd.DataFrame(per_basin)
    lead.to_csv(OUT / "leaderboard.csv", index=False, float_format="%.6g")
    pb.to_csv(OUT / "per_basin.csv", index=False, float_format="%.6g")
    pd.concat(preds_out).to_csv(OUT / "predictions_pml.csv.gz", index=False, float_format="%.6g")

    # sensitivity (one parameter at a time to its range end; scenario range, not a prediction interval) + coupling ablations
    sens = []
    base_sub = {k: datasets[k] for k in ("PBENCH", "T3cell")}
    def run_variant(label, Pv, flags=None, oil=True):
        out = {"label": label}
        for name in ("PBENCH", "T3cell", "EXTRA"):
            if name == "PBENCH":
                p_ = simulate_cells(d, d.land_fraction_2010, n_pb, Pv, flags, oil=oil)
                y = d.rate.to_numpy()
            elif name == "T3cell":
                sub = dd.loc[datasets["T3cell"].unit].reset_index()
                p_ = simulate_cells(sub, sub.land_fraction_2010, 15, Pv, flags, oil=oil)
                y = datasets["T3cell"].y.to_numpy()
            else:
                p_ = simulate_cells(ex, ex.land_2010, 15, Pv, flags, oil=oil)
                y = datasets["EXTRA"].y.to_numpy()
            s = r2_stats(y, p_)
            out.update({f"{name}_R2": s["R2"], f"{name}_RMSE": s["RMSE"], f"{name}_bias": s["bias"], f"{name}_meanpred": float(np.mean(p_))})
        return out
    sens.append(run_variant("base", P))
    for k, (lo, hi) in RNG.items():
        if k in ("tide_period_s", "tide_cycles_per_yr", "salinity_default_ppt", "salinity_s50_ppt", "leonardi_a_star_dimensionless",
                 "rslr_gauge_default_mm_yr") or lo == hi:
            continue
        for end, v in (("low", lo), ("high", hi)):
            r = run_variant(f"{k}={v:g} ({end})", S.with_values(P, **{k: v}))
            r.update(param=k, end=end)
            sens.append(r)
    for scale, lab in ((0.5, "RSLR x0.5"), (1.5, "RSLR x1.5")):
        GA = GAUGES.copy()
        orig_g = globals()["GAUGES"]
        globals()["GAUGES"] = GA.assign(rslr_mm_yr=GA.rslr_mm_yr * scale)
        r = run_variant(lab, P)
        globals()["GAUGES"] = orig_g
        r.update(param="rslr_scale", end=lab)
        sens.append(r)
    pd.DataFrame(sens).to_csv(OUT / "sensitivity.csv", index=False, float_format="%.6g")
    abl = [run_variant("all couplings on", P)]
    for c in S.COUPLINGS:
        r = run_variant(f"coupling off: {c}", P, flags={c: False})
        abl.append(r)
    abl.append(run_variant("oil = 0 everywhere", P, oil=False))
    pd.DataFrame(abl).to_csv(OUT / "ablations.csv", index=False, float_format="%.6g")

    # independent recompute from the saved predictions
    pp = pd.read_csv(OUT / "predictions_pml.csv.gz")
    rec = []
    for name, g in pp.groupby("dataset"):
        rec.append({"dataset": name, "n": len(g), "R2": r2_score(g.y, g.pred),
                    "RMSE": float(np.sqrt(mean_squared_error(g.y, g.pred))), "MAE": mean_absolute_error(g.y, g.pred)})
    pd.DataFrame(rec).to_csv(OUT / "independent_recompute.csv", index=False, float_format="%.6g")
    summary.update(runtime_s=round(time.time() - t_start, 1), datasets={k: int(len(v)) for k, v in datasets.items()})
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    pd.set_option("display.width", 250)
    print(lead.round(4).to_string())


if __name__ == "__main__":
    main()
