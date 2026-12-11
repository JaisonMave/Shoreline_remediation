"""V8.3 X-PM3: the coupled mechanistic simulator (src/shoreline_remediation/v8_3_marsh_simulator.py) run through the X-PM2
harnesses (validation/v8_3_x_pm2.py) for vegetation (X-B2 CRMS pairs, B-BENCH scenarios) and PAH (C-BENCH forward from each
station's first sample), plus descriptive coupling ablations.  Nothing is fitted (D17).  Parameters: v8_3_pm_params (erosion /
elevation, frozen sha256) overridden by v8_3_pm2_params (vegetation / PAH / coupling, frozen sha256).
Usage: OMP_NUM_THREADS=1 python validation/v8_3_x_pm3.py     Outputs: results/v8_3_experiments/x_pm3/.   No Texas / EVTHD / Refugio.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(_p))
from shoreline_remediation import v8_3_marsh_simulator as S  # noqa: E402
import v8_3_x_pm2 as X2  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "x_pm3"
PM1 = ROOT / "data" / "external" / "v8_3_pm_params" / "parameters.csv"
PM2 = ROOT / "data" / "external" / "v8_3_pm2_params" / "parameters.csv"
FROZEN = {"parameters.csv@pm1": "f601400f1b5994e91e93776c21bef6e742940684e76560f4b0cedc494786e495",
          "parameters.csv@pm2": "ae8fc747cd4148bdd2b8eed1ad5150418cc49e3fe71ff396fb89b2d5c97f673f"}
S50_KEY = {"Freshwater": "fresh", "Intermediate": "intermediate", "Brackish": "brackish", "Saline": "saline"}
SEED_FRAC = 0.01          # minimum starting biomass fraction so logistic regrowth is not stuck at exactly 0 (assumption)
DT = 0.05

DEVIATIONS = [
    "D1 (parameters): erosion/elevation table (v8_3_pm_params, frozen 05:45Z) overridden by the PM2 table (v8_3_pm2_params, sha256 "
    "pinned) for vegetation/PAH names.  Overrides: use_alizad=1 (MEM in RELATIVE depth, Alizad 2016 a,b,c = North Inlet SC, the only "
    "verified set), use_logistic=1 (regrowth r = 1.25 /yr, S. alterniflora), mem_bmax_kg_m2 = 1.088, oil EC50 = 50 mg/kg PAH "
    "(PM2: unverified), mixing depth = 2 cm, salinity stress S50 by marsh type with exponent 3 (all unverified, PM2).  "
    "organic_share_of_accretion = 0.4 and the 1% seed biomass are NEW assumptions made here.",
    "D2 (cover <-> biomass, X-B2): B0 = max(cover_t/100, 0.01) x Bref (Bref = MEM maximum 1.088 kg m-2); cover_t+1 = 100 x min(1, "
    "B1/Bref).  One annual step; D = MHW - elev_median_m (CoNED 100 m window median, a mix of water and land pixels, so often too "
    "deep), Dr = D / TR.  Missing elevation/MHW/TR -> no-change prediction (cover_t+1 = cover_t); missing salinity -> no stress.  "
    "The count of fallback rows is reported.",
    "D3 (B-BENCH scenario): no coordinates, so the unit is a generic Spartina edge at the MEM optimum depth (Dr = Dopt, TR 0.3 m) "
    "with pre-spill B = B_eq(Dopt); initial PAH = median first DIVER sample of C-BENCH stations of that class (heavy; oiled_all = all "
    "stations), converted from ng/g to mg/kg (units ASSUMED); decay k(t) = 3.5 /yr for the first 1.5 yr after the 2010 spill then 0.66 /yr "
    "(PM2 table), burial dilution with the Jankowski median accretion 0.95 cm/yr over 2 cm; marsh zone/study/time-since-spill are the "
    "only inputs; lnRR = ln((cover_oiled+1)/(cover_ref+1)), reference = unoiled B_eq.  DT = 0.05 yr.",
    "D4 (C-BENCH): C(t0) = first-sample PAH (observation as initial condition only; ng/g -> mg/kg ASSUMED); then biodegradation k(tau) "
    "as in D3 (tau = years since 2010-04-20) + burial dilution (accretion/mixing depth) + vegetation feedback on accretion; pred_change = "
    "ln C(t) - ln C(t0).  The PM2 loss rates are 'all-process' rates, so adding burial on top may double count: the primary run follows "
    "D17 literally (biodegradation + burial); 'burial off' is reported as an ablation.",
    "D5 (ablations, descriptive): each coupling switched off in turn (oil_to_veg, veg_to_erosion, veg_to_accretion, burial, export, "
    "biodeg), on the vegetation, B-BENCH and C-BENCH runs.  Export affects only reported mass and cannot change C or cover.",
    "D6 (comparators): harness context models (A1, F HGBR/ExtraTrees, M0, C0, C1, H0r) and the frozen process_model_v3 are loaded as "
    "is (read-only); nothing refit.  Gates are reported descriptively; no model is promoted.",
    "D7 (erosion): the X-PM1 results use the erosion parameter table only (not re-run here).  The vegetation here uses a different MEM "
    "(Alizad) than the erosion run (Dmin/Dmax window), so the two are NOT one jointly consistent parameterisation; this is a known "
    "limitation of the staged build.",
]


def build_params():
    P, _, shas1 = S.load_params([PM1])
    P2, R2, shas2 = S.load_params([PM2])
    assert shas1["parameters.csv"] == FROZEN["parameters.csv@pm1"], "erosion table changed"
    assert shas2["parameters.csv"] == FROZEN["parameters.csv@pm2"], "PM2 table changed"
    P = {**P, **P2}
    P.update(use_alizad=1.0, use_logistic=1.0, mem_bmax_kg_m2=P2["mem_Bmax"] / 1000.0,
             oil_ec50_mg_kg=P2["oil_mortality_dose_response_PAH_C50"], pah_mix_depth_m=P2["sediment_mixing_depth"] / 100.0,
             organic_share_of_accretion=0.4)
    return P, {"pm1": shas1["parameters.csv"], "pm2": shas2["parameters.csv"]}


def salinity_factor(sal, mtype, P) -> np.ndarray:
    s50 = np.array([P[f"salinity_stress_S50_{S50_KEY[m]}"] for m in mtype])
    n = P["salinity_stress_exponent_n"]
    sal = np.nan_to_num(np.asarray(sal, float), nan=0.0)
    return 1.0 / (1.0 + (np.maximum(sal, 0.0) / s50) ** n)


def k_pah(tau, P) -> np.ndarray:
    return np.where(np.asarray(tau) < 1.5, P["pah_loss_rate_early_surface"], P["pah_loss_rate_long_term_marsh"])


# ------------------------------------------------------------------ vegetation: X-B2 pairs
def simulate_veg(inp: pd.DataFrame, P, flags=None) -> tuple[pd.DataFrame, int]:
    n = len(inp)
    bref = P["mem_bmax_kg_m2"]
    tr = inp.mn_tidal_range_m.to_numpy(float)
    D = inp.mhw_navd88_m.to_numpy(float) - inp.elev_median_m.to_numpy(float)
    bad = ~np.isfinite(D) | ~np.isfinite(tr) | (tr <= 0)
    D = np.where(bad, 0.0, D)
    tr = np.where(bad, 0.3, tr)
    B0 = np.maximum(inp.cover_t.to_numpy(float) / 100.0, SEED_FRAC) * bref
    st = S.init_state(D, np.ones(n), 0.0, B0=B0, tidal_range_m=tr, P=P)
    fo = {"rslr_mm_yr": np.zeros(n), "tidal_range_m": tr, "power_onshore_w_m": np.zeros(n),
          "salinity_factor": salinity_factor(inp.sal_gs_mean_t, inp.marsh_type_base, P)}
    new, _ = S.step(st, fo, P, flags, 1.0)
    cover1 = 100.0 * np.minimum(1.0, new["B"] / bref)
    cover1 = np.where(bad, inp.cover_t.to_numpy(float), cover1)
    return pd.DataFrame({"site": inp.site.to_numpy(), "year_t": inp.year_t.to_numpy(), "pred_cover_t1": np.clip(cover1, 0, 100)}), int(bad.sum())


# ------------------------------------------------------------------ PAH / B-BENCH scenario
def first_sample_mg_kg(Pc: pd.DataFrame, oil_class: str | None) -> float:
    g = Pc.drop_duplicates("station")
    if oil_class is not None:
        g = g[g.oil_class == oil_class]
    return float(np.exp(np.median(g.ln_pah0)) / 1000.0)          # ng/g -> mg/kg (ASSUMED unit)


def pah_trajectory(C0_mg_kg: float, tau0: float, tau_end: float, P, flags=None, with_veg=True, bref_state=None):
    """Integrate one unit from tau0 to tau_end (years since the spill) with dt = DT.  Returns arrays (tau, C, B, Bref)."""
    tr = 0.3
    dopt = P["mem_Dopt"] * tr
    st = S.init_state(np.array([dopt]), np.array([1.0]), np.array([C0_mg_kg]), tidal_range_m=tr, P=P)
    beq_ref = float(S.mem_alizad(dopt, tr, P))
    st["B"] = np.array([beq_ref if bref_state is None else bref_state])   # pre-spill / undisturbed MEM equilibrium
    taus, Cs, Bs = [tau0], [st["C"][0]], [st["B"][0]]
    tau = tau0
    nstep = int(round((tau_end - tau0) / DT))
    for _ in range(nstep):
        fo = {"rslr_mm_yr": np.zeros(1), "tidal_range_m": np.array([tr]), "power_onshore_w_m": np.zeros(1),
              "accretion_ref_m_yr": np.array([P["accretion_louisiana_median"] / 100.0]),
              "pah_k_bio_per_yr": k_pah(tau + DT / 2, P)}
        st, _ = S.step(st, fo, P, flags, DT)
        # hold the platform at the optimum depth: the scenario isolates the oil / PAH / vegetation couplings
        st["D"] = np.array([dopt])
        tau += DT
        taus.append(tau)
        Cs.append(st["C"][0])
        Bs.append(st["B"][0])
    return np.array(taus), np.array(Cs), np.array(Bs), beq_ref


def simulate_bbench(inp: pd.DataFrame, Pc: pd.DataFrame, P, flags=None) -> pd.DataFrame:
    tmax = float(inp.t.max())
    out = []
    cache = {}
    bref = P["mem_bmax_kg_m2"]
    for cls in inp.oil_class.unique():
        c0 = first_sample_mg_kg(Pc, "heavy" if cls == "heavy" else None)
        beq_ref = float(S.mem_alizad(P["mem_Dopt"] * 0.3, 0.3, P))
        taus, Cs, Bs, _ = pah_trajectory(c0, 0.0, tmax + DT, P, flags, bref_state=beq_ref)
        cache[cls] = (taus, Bs, beq_ref, c0)
    for r in inp.itertuples():
        taus, Bs, beq_ref, _ = cache[r.oil_class]
        i = int(np.argmin(np.abs(taus - r.t)))
        cov_o = 100.0 * min(1.0, Bs[i] / bref)
        cov_r = 100.0 * min(1.0, beq_ref / bref)
        out.append({"subset": r.subset, "unit": r.unit, "pred_lnRR": float(np.log((cov_o + 1.0) / (cov_r + 1.0)))})
    return pd.DataFrame(out), {k: v[3] for k, v in cache.items()}


def simulate_cbench(inp: pd.DataFrame, P, flags=None) -> pd.DataFrame:
    rows = []
    for r in inp.itertuples():
        c0 = float(np.exp(r.ln_pah0) / 1000.0)
        taus, Cs, _, _ = pah_trajectory(c0, r.t0, r.t, P, flags)
        rows.append({"station": r.station, "t": r.t, "pred_change": float(np.log(max(Cs[-1], 1e-300) / c0))})
    return pd.DataFrame(rows)


def flat_scores(res: dict, tag: str) -> list[dict]:
    rows = []
    for k, v in res.items():
        if isinstance(v, pd.DataFrame) and not v.empty and k in ("leaderboard", "primary_later_interval", "secondary_change_scale",
                                                                    "paired_dR2_vs_A1", "per_basin", "per_marsh_type"):
            rows.append({"table": f"{tag}:{k}", "frame": v})
    return rows


def main() -> None:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    P, shas = build_params()
    pre = {"stage": "pre-comparison", "written_utc": time.strftime("%FT%TZ", time.gmtime()), "param_sha256": shas, "DEVIATIONS": DEVIATIONS}
    (OUT / "deviations_prescoring.json").write_text(json.dumps(pre, indent=1))

    # ---- vegetation (X-B2 CRMS pairs)
    d = X2.load_veg_pairs()
    inp = X2.veg_sim_inputs(d)
    sim, n_fallback = simulate_veg(inp, P)
    veg = X2.score_veg(d, sim, name="PM3")
    veg["leaderboard"].to_csv(OUT / "veg_xb2_leaderboard.csv", index=False, float_format="%.6g")
    veg["paired_dR2_vs_A1"].to_csv(OUT / "veg_xb2_dR2_vs_A1.csv", index=False, float_format="%.6g")
    veg["per_basin"].to_csv(OUT / "veg_xb2_per_basin.csv", index=False, float_format="%.6g")
    veg["per_marsh_type"].to_csv(OUT / "veg_xb2_per_marsh_type.csv", index=False, float_format="%.6g")
    veg["predictions"].to_csv(OUT / "veg_xb2_predictions.csv.gz", index=False, float_format="%.6g")
    abl_rows = []
    # ---- B-BENCH scenario
    units = X2.load_bbench()
    Pc = X2.load_cbench()
    bsim, c0s = simulate_bbench(X2.bbench_sim_inputs(units), Pc, P)
    bb = X2.score_bbench(units, bsim, name="PM3")
    for k, v in bb.items():
        if isinstance(v, pd.DataFrame):
            v.to_csv(OUT / f"bbench_{k}.csv", index=False, float_format="%.6g")
    # ---- C-BENCH
    csim = simulate_cbench(X2.cbench_sim_inputs(Pc), P)
    cb = X2.score_cbench(Pc, {"PM3": csim})
    for k in ("primary_later_interval", "secondary_change_scale"):
        cb[k].to_csv(OUT / f"cbench_{k}.csv", index=False, float_format="%.6g")
    cb["later_intervals"].to_csv(OUT / "cbench_later_interval_predictions.csv", index=False, float_format="%.8g")
    # ---- frozen v3 reference (read-only; cached regeneration of x_pm2)
    # ---- ablations
    ab = []
    for label, fl in [("all couplings on", None)] + [(f"off: {c}", {c: False}) for c in S.COUPLINGS]:
        s_, _ = simulate_veg(inp, P, fl)
        r = X2.score_veg(d, s_, name="PM3", n_boot=200)["leaderboard"].set_index("model").loc["PM3"]
        b_, _ = simulate_bbench(X2.bbench_sim_inputs(units), Pc, P, fl)
        bbs = X2.score_bbench(units, b_, name="PM3", n_boot=200)
        c_ = simulate_cbench(X2.cbench_sim_inputs(Pc), P, fl)
        cbs = X2.score_cbench(Pc, {"PM3": c_}, n_boot=200)
        prim = cbs["primary_later_interval"].set_index("model").loc["PM3"]
        sec = cbs["secondary_change_scale"].set_index("model").loc["PM3"]
        lb = bbs["leaderboard"]
        row = {"coupling": label, "veg_r2": r["r2"], "veg_rmse": r["rmse"], "veg_bias": r["bias"],
               "cbench_primary_r2": prim["r2"], "cbench_primary_rmse": prim["rmse"], "cbench_secondary_r2": sec["r2"],
               "cbench_secondary_bias": sec["bias"],
               "bbench_all_rmse_study": float(lb[(lb.subset == "all") & (lb.model == "PM3")].rmse_study.iloc[0]),
               "bbench_heavy_rmse_study": float(lb[(lb.subset == "heavy") & (lb.model == "PM3")].rmse_study.iloc[0])}
        ab.append(row)
    pd.DataFrame(ab).to_csv(OUT / "ablations.csv", index=False, float_format="%.6g")
    from sklearn.metrics import mean_squared_error, r2_score
    pv = pd.read_csv(OUT / "veg_xb2_predictions.csv.gz")
    cl = pd.read_csv(OUT / "cbench_later_interval_predictions.csv")
    rec = {"veg_xb2": {"r2": float(r2_score(pv.dcover, pv.PM3)), "rmse": float(np.sqrt(mean_squared_error(pv.dcover, pv.PM3)))},
           "cbench_primary": {"r2": float(r2_score(cl.obs, cl.PM3)), "rmse": float(np.sqrt(mean_squared_error(cl.obs, cl.PM3)))}}
    summary = {**pre, "independent_recompute_sklearn": rec, "n_veg_fallback_rows": n_fallback, "bbench_initial_pah_mg_kg": c0s, "bounds_veg": veg["bounds"],
               "runtime_s": round(time.time() - t0, 1), "texas_evthd_refugio_used": False,
               "note": "No model is promoted; gates unchanged; coupling not wired into dashboard or run_decision()."}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    pd.set_option("display.width", 250)
    print(veg["leaderboard"].round(4).to_string())
    print(veg["paired_dR2_vs_A1"].round(4).to_string())
    for k, v in bb.items():
        if isinstance(v, pd.DataFrame):
            print("BBENCH", k)
            print(v.round(4).to_string())
    print(cb["primary_later_interval"].round(4).to_string())
    print(cb["secondary_change_scale"].round(4).to_string())
    print(pd.DataFrame(ab).round(4).to_string())


if __name__ == "__main__":
    main()
