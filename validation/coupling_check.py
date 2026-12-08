"""V6 Session 7, Phase C: gated cross-endpoint coupling diagnostic (retreat x vegetation cover x soil concentration).

Pre-specified before the first run. Diagnostic only: nothing here enters Scenario Studio, run_decision(), models/registry.json
or any frozen artifact. Inputs are read only; outputs go to results/ml_benchmarks/coupling_* only. Scenario Studio keeps the
three endpoints uncoupled by default whatever the verdict; a passing coupling could only ever be offered as a separate,
versioned research equation selected explicitly by the owner.

(a) Does observed marsh vegetation cover improve held-out marsh-edge retreat prediction over exposure/baseline alone?

  Eligible paired data in the repository
    Zengel et al. 2022 (GRIIDC doi:10.7266/VF524143, CC0), data/external/zengel2022/zengel2022_griidc_erosion.xlsx:
      outcome   'DSAS annual' plot erosion rate (m/yr; positive = retreat), Bay Jimmy, 33 plots, periods 2010-2011,
                2011-2012, 2012-2013, 2013-2015, 2015-2016 (autumn-to-autumn imagery, see the 'Aerial imagery' sheet).
      baseline  the plot's pre-spill 'DSAS lumped' rates 1956-2004 and 2005-2010 (m/yr).
      exposure  'Wave Power' WE_WM (W/m) of the lumped period containing the annual period (2010-2012 or 2012-2018), as
                ln(WE_WM); OILED flag (oiled vs unoiled reference).
    Zengel et al. 2015, data/external/zengel2015/zengel2015_group_means.csv, study 'main', 'Total Vegetation Cover (%)'
      surveyed in autumn 2011 and 2012, as TREATMENT-GROUP means (no plot-level values are in the repository). A plot gets
      the mean of its group: REFERENCE -> Reference, UNTREATED -> No Treatment, TREATED - MANUAL -> Manual Treatment,
      TREATED - MECHANICAL -> Mechanical Treatment. TREATED - PLANTED plots are ineligible (the planting study reports
      Spartina cover only, not total cover).
    CRMS (data/external/crms/crms_marsh_site_year.csv) has field cover but no marsh-edge retreat or shoreline-position
      variable, so it contributes 0 eligible pairs (recorded, not imputed).

  Leakage rule (no post-outcome information): a period starting in year S uses the most recent cover survey of year
    Y < S (strictly earlier: a survey in the autumn of S would coincide with the start of an autumn-to-autumn period) and
    only if S - Y <= 1. Primary set: 2012-2013 (2011 cover) and 2013-2015 (2012 cover). The 2010-2011 period has no
    earlier vegetation-cover survey. Sensitivities (diagnostic, not gated): 'same_season' allows Y <= S (adds 2011-2012
    and uses the 2012 survey for 2012-2013); 'any_lag' drops the lag limit (adds 2015-2016 with 2012 cover).

  Models (ordinary least squares, fitted on the training plots only)
    M_mean  per-period training mean (reference).
    M0      exposure/baseline alone: intercept + period indicators + pre-spill rates (1956-2004, 2005-2010) + ln(WE_WM)
            + oiled.
    M1      M0 + cover/100.
    M0g/M1g (diagnostic) the same with treatment-group indicators, which shows whether cover adds anything beyond the
            group identity it is derived from.
  Validation: leave-one-plot-out (every cell of the held-out plot is predicted by a model that never saw that plot).
  Scoring: plot-weighted MAE and bias (mean over plots of the plot's cell mean, the F5 convention), paired 90% plot
    bootstrap (N_BOOT, SEED) of MAE(M1) - MAE(M0).
  Gate (primary set only): n_plots >= 20 and >= 3 cover groups; MAE(M1) < MAE(M0) with bootstrap 90% upper bound < 0;
    |bias(M1)| <= |bias(M0)| + 0.05 m/yr. PASS only if all hold.

(b) Retreat -> soil PAH physical export (cross-reference of V6 Session 4; nothing is re-fitted)
  results/f5_process_v3/station_predictions.csv, held-out calibrated predictions of ln(PAH/first PAH). P_v3b_erosion adds
  shoreline-retreat export to P_v3a_obs. Station-weighted MAE (reproduced against ablation_cv.csv to 1e-9) and the paired
  90% station bootstrap (f5_process_v3 seed and N_BOOT) of MAE(P_v3b) - MAE(P_v3a) and of MAE(P_v3b) - MAE(B_emp_fold),
  core (gated in F5) and extended sets. Supported only if, on core, P_v3b beats both with the 90% upper bound < 0.

Overall: coupling_gate = 'pass' if (a) or (b) is supported, else 'fail'. Either way Scenario Studio stays uncoupled.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

ZENGEL22 = ROOT / "data" / "external" / "zengel2022" / "zengel2022_griidc_erosion.xlsx"
ZENGEL15 = ROOT / "data" / "external" / "zengel2015" / "zengel2015_group_means.csv"
CRMS = ROOT / "data" / "external" / "crms" / "crms_marsh_site_year.csv"
F5_DIR = ROOT / "results" / "f5_process_v3"
OUT_DIR = ROOT / "results" / "ml_benchmarks"
SUMMARY = OUT_DIR / "coupling_summary.txt"
REPORT = OUT_DIR / "coupling_check.json"

SEED = 20260807
N_BOOT = 2000
MAX_LAG = 1
BIAS_MARGIN = 0.05
MIN_PLOTS = 20
MIN_GROUPS = 3
COVER_METRIC = "Total Vegetation Cover (%)"
GROUP = {"REFERENCE": "Reference", "UNTREATED": "No Treatment", "TREATED - MANUAL": "Manual Treatment",
         "TREATED - MECHANICAL": "Mechanical Treatment"}
WAVE_PERIOD = {"2010-2011": "2010-2012", "2011-2012": "2010-2012", "2012-2013": "2012-2018", "2013-2015": "2012-2018",
               "2015-2016": "2012-2018"}
SETS = {"primary": dict(strict=True, max_lag=MAX_LAG), "same_season": dict(strict=False, max_lag=MAX_LAG),
        "any_lag": dict(strict=True, max_lag=None)}
F5_MODELS = ("B_emp_fold", "P_v3a_obs_calibrated", "P_v3b_erosion_calibrated")


# ---- (a) vegetation cover -> marsh-edge retreat --------------------------------------------------------------------

def load_cover() -> dict:
    g = pd.read_csv(ZENGEL15)
    g = g[(g.study == "main") & (g.metric == COVER_METRIC) & g["mean"].notna()]
    return {(str(t), int(y)): float(v) for t, y, v in zip(g.treatment, g.year, g["mean"])}


def load_plots() -> pd.DataFrame:
    annual = pd.read_excel(ZENGEL22, "DSAS annual")
    lumped = pd.read_excel(ZENGEL22, "DSAS lumped")
    wave = pd.read_excel(ZENGEL22, "Wave Power")
    for f in (annual, lumped, wave):                    # 'Wave Power' writes '1 - 2' where the DSAS sheets write '1-2'
        f["PLOT_ID"] = f.PLOT_ID.astype(str).str.replace(" ", "", regex=False)
    base = lumped.pivot_table(index="PLOT_ID", columns="TIME_PERIOD", values="EROSION_RATE")
    we = wave.pivot_table(index="PLOT_ID", columns="TIME_PERIOD", values="WE_WM")
    out = annual.rename(columns=str.lower)[["plot_id", "plot_type", "oiled", "time_period", "erosion_rate"]].copy()
    out["plot_type"] = out.plot_type.str.strip().str.upper()
    out["oiled"] = (out.oiled.str.strip().str.lower() == "oiled").astype(float)
    out["rate_1956_2004"] = out.plot_id.map(base["1956-2004"])
    out["rate_2005_2010"] = out.plot_id.map(base["2005-2010"])
    out["ln_wave"] = [float(np.log(we.loc[p, WAVE_PERIOD[t]])) for p, t in zip(out.plot_id, out.time_period)]
    out["start_year"] = out.time_period.str[:4].astype(int)
    out["group"] = out.plot_type.map(GROUP)
    return out.sort_values(["plot_id", "start_year"]).reset_index(drop=True)


def attach_cover(plots: pd.DataFrame, cover: dict, strict: bool, max_lag: int | None) -> pd.DataFrame:
    rows = []
    for r in plots.itertuples():
        years = sorted(y for (grp, y) in cover if grp == r.group and (y < r.start_year if strict else y <= r.start_year))
        y = years[-1] if years else None
        reason = ("no total-vegetation-cover group (planting study reports Spartina cover only)" if not isinstance(r.group, str)
                  else "no earlier cover survey" if y is None
                  else f"cover lag {r.start_year - y} > {max_lag} years" if max_lag is not None and r.start_year - y > max_lag
                  else "")
        rows.append({"cover_year": y, "cover_pct": cover[(r.group, y)] if not reason else np.nan, "ineligible": reason})
    return pd.concat([plots, pd.DataFrame(rows, index=plots.index)], axis=1)


def design(frame: pd.DataFrame, periods: list, groups: list, cover: bool, group_ind: bool) -> np.ndarray:
    cols = [np.ones(len(frame))]
    cols += [(frame.time_period == p).to_numpy(float) for p in periods[1:]]
    cols += [frame[c].to_numpy(float) for c in ("rate_1956_2004", "rate_2005_2010", "ln_wave", "oiled")]
    if group_ind:
        cols += [(frame.group == g).to_numpy(float) for g in groups[1:]]
    if cover:
        cols.append(frame.cover_pct.to_numpy(float) / 100.0)
    return np.column_stack(cols)


def lopo(frame: pd.DataFrame) -> pd.DataFrame:
    """Leave-one-plot-out predictions of every model; each held-out plot's cells never enter its model."""
    periods = sorted(frame.time_period.unique())
    groups = sorted(frame.group.unique())
    pred = {m: np.full(len(frame), np.nan) for m in ("M_mean", "M0", "M1", "M0g", "M1g")}
    y = frame.erosion_rate.to_numpy(float)
    for plot in sorted(frame.plot_id.unique()):
        test = (frame.plot_id == plot).to_numpy()
        tr = frame[~test]
        means = tr.groupby("time_period").erosion_rate.mean()
        pred["M_mean"][test] = frame[test].time_period.map(means).to_numpy(float)
        for name, cov, gi in (("M0", False, False), ("M1", True, False), ("M0g", False, True), ("M1g", True, True)):
            beta, *_ = np.linalg.lstsq(design(tr, periods, groups, cov, gi), y[~test], rcond=None)
            pred[name][test] = design(frame[test], periods, groups, cov, gi) @ beta
    return frame.assign(**{f"pred_{m}": v for m, v in pred.items()})


# Per-plot MAE differences within this tolerance (m/yr) are ties: they arise where the compared models coincide in
# exact arithmetic (for example M1g and M0g when cover is collinear with the group-by-year indicators), and their sign
# is floating-point noise that differs between platforms and library versions.
TIE_TOL = 1e-9


def plot_table(frame: pd.DataFrame, model: str) -> pd.DataFrame:
    err = frame[f"pred_{model}"] - frame.erosion_rate
    return (frame[["plot_id"]].assign(ae=err.abs(), err=err).groupby("plot_id", as_index=True)
            .agg(mae=("ae", "mean"), bias=("err", "mean")))


def paired(frame: pd.DataFrame, model: str, ref: str, rng: np.random.Generator) -> dict:
    a, b = plot_table(frame, model), plot_table(frame, ref)
    diff = (a.mae - b.mae.loc[a.index]).to_numpy()
    boots = np.array([diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(N_BOOT)])
    tied = np.abs(diff) <= TIE_TOL
    return {"diff": float(diff.mean()), "lo90": float(np.quantile(boots, 0.05)), "hi90": float(np.quantile(boots, 0.95)),
            "plots_better": int(((diff < 0) & ~tied).sum()), "plots_worse": int(((diff > 0) & ~tied).sum()),
            "plots_tied": int(tied.sum())}


def score_set(frame: pd.DataFrame) -> dict:
    out = {"n_plots": int(frame.plot_id.nunique()), "n_cells": int(len(frame)),
           "periods": sorted(frame.time_period.unique()), "cover_groups": sorted(frame.group.unique()),
           "n_cover_values": int(frame.cover_pct.nunique()), "models": {}}
    for m in ("M_mean", "M0", "M1", "M0g", "M1g"):
        t = plot_table(frame, m)
        out["models"][m] = {"MAE": float(t.mae.mean()), "bias": float(t.bias.mean())}
    rng = np.random.default_rng(SEED)
    out["M1_vs_M0"] = paired(frame, "M1", "M0", rng)
    out["M1g_vs_M0g"] = paired(frame, "M1g", "M0g", rng)
    out["M0_vs_M_mean"] = paired(frame, "M0", "M_mean", rng)
    return out


def gate_a(s: dict) -> dict:
    m0, m1, d = s["models"]["M0"], s["models"]["M1"], s["M1_vs_M0"]
    checks = {"enough_data": s["n_plots"] >= MIN_PLOTS and len(s["cover_groups"]) >= MIN_GROUPS,
              "beats_M0": m1["MAE"] < m0["MAE"] and d["hi90"] < 0,
              "bias_within_margin": abs(m1["bias"]) <= abs(m0["bias"]) + BIAS_MARGIN}
    return {"checks": checks, "verdict": "pass" if all(checks.values()) else "fail"}


def crms_eligibility() -> dict:
    c = pd.read_csv(CRMS, usecols=lambda col: True, nrows=None)
    retreat_cols = [col for col in c.columns if any(w in col.lower() for w in ("retreat", "erosion", "shoreline", "edge"))]
    return {"site_years": int(len(c)), "sites": int(c.site.nunique()), "site_years_with_cover": int(c.cover_total.notna().sum()),
            "retreat_columns": retreat_cols, "eligible_pairs": 0,
            "reason": "no marsh-edge retreat or shoreline-position variable in the CRMS vegetation panel"}


def run_a() -> dict:
    cover = load_cover()
    plots = load_plots()
    sets, ledger = {}, {}
    for name, kw in SETS.items():
        f = attach_cover(plots, cover, **kw)
        ledger[name] = f[f.ineligible != ""].groupby("ineligible").size().astype(int).to_dict()
        sets[name] = score_set(lopo(f[f.ineligible == ""].reset_index(drop=True)))
    return {"source_plots": int(plots.plot_id.nunique()), "source_cells": int(len(plots)),
            "cover_by_group_year": {f"{g}|{y}": v for (g, y), v in sorted(cover.items())},
            "ineligible_cells": ledger, "sets": sets, "gate": gate_a(sets["primary"]), "crms": crms_eligibility()}


# ---- (b) retreat -> soil PAH (Session 4 cross-reference) -----------------------------------------------------------

def run_b() -> dict:
    from src.shoreline_remediation import process_uncertainty as PU
    from validation import f5_process_v3 as F5
    preds = pd.read_csv(F5_DIR / "station_predictions.csv")
    frozen = pd.read_csv(F5_DIR / "ablation_cv.csv").set_index(["set", "model"])
    out = {"source": "results/f5_process_v3/station_predictions.csv (read only)", "bootstrap": {"seed": int(PU.SEED),
                                                                                               "n_boot": int(F5.N_BOOT)}}
    for s in ("core", "extended"):
        t = preds[preds.set == s].reset_index(drop=True)
        tabs = {m: F5.station_table(t, t[m].to_numpy(float)) for m in F5_MODELS}
        row = {"n_stations": int(t.station.nunique()), "n_cells": int(len(t)), "models": {}}
        for m, tab in tabs.items():
            mae, bias = float(tab.mae.mean()), float(tab.bias.mean())
            assert abs(mae - frozen.loc[(s, m), "MAE"]) < 1e-9 and abs(bias - frozen.loc[(s, m), "bias"]) < 1e-9, (s, m)
            row["models"][m] = {"MAE": mae, "bias": bias}
        for ref in ("P_v3a_obs_calibrated", "B_emp_fold"):
            diff = tabs["P_v3b_erosion_calibrated"].mae.to_numpy() - tabs[ref].mae.to_numpy()
            rng = np.random.default_rng(PU.SEED)
            boots = np.array([diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(F5.N_BOOT)])
            row[f"v3b_vs_{ref}"] = {"diff": float(diff.mean()), "lo90": float(np.quantile(boots, 0.05)),
                                    "hi90": float(np.quantile(boots, 0.95))}
        out[s] = row
    core = out["core"]
    supported = all(core[f"v3b_vs_{r}"]["hi90"] < 0 for r in ("P_v3a_obs_calibrated", "B_emp_fold"))
    out["verdict"] = "supported" if supported else "not_supported"
    return out


# ---- report ----------------------------------------------------------------------------------------------------------

def summary_text(rep: dict) -> str:
    a, b = rep["a_cover_to_retreat"], rep["b_retreat_to_pah"]
    L = ["V6 Phase C coupling check (diagnostic; validation/coupling_check.py). Pre-specification: module docstring.",
         "Nothing here enters Scenario Studio, run_decision() or models/registry.json. Endpoints stay uncoupled by default.",
         "",
         "(a) Observed marsh vegetation cover -> held-out marsh-edge retreat (Zengel 2022 DSAS annual plots, Bay Jimmy;",
         "    cover = Zengel 2015 treatment-group means of total vegetation cover; leave-one-plot-out OLS; m/yr)",
         f"  source: {a['source_plots']} plots, {a['source_cells']} plot-period cells. CRMS: {a['crms']['site_years']} "
         f"site-years with cover, {a['crms']['eligible_pairs']} eligible pairs ({a['crms']['reason']}).",
         "  set          plots cells  periods                          M_mean MAE   M0 MAE/bias      M1 MAE/bias      "
         "M1-M0 [90% CI]              M1g-M0g [90% CI]"]
    for name, s in a["sets"].items():
        m = s["models"]
        d, dg = s["M1_vs_M0"], s["M1g_vs_M0g"]
        L.append(f"  {name:<12} {s['n_plots']:>5} {s['n_cells']:>5}  {', '.join(s['periods']):<32} {m['M_mean']['MAE']:>6.3f}"
                 f"   {m['M0']['MAE']:.3f}/{m['M0']['bias']:+.3f}   {m['M1']['MAE']:.3f}/{m['M1']['bias']:+.3f}   "
                 f"{d['diff']:+.3f} [{d['lo90']:+.3f}, {d['hi90']:+.3f}]   {dg['diff']:+.3f} [{dg['lo90']:+.3f}, {dg['hi90']:+.3f}]")
    for name, led in a["ineligible_cells"].items():
        L.append(f"  excluded cells ({name}): " + "; ".join(f"{k}: {v}" for k, v in led.items()))
    g = a["gate"]
    L += [f"  gate (primary): " + ", ".join(f"{k} {v}" for k, v in g["checks"].items()) + f" -> {g['verdict'].upper()}",
          "",
          "(b) Shoreline retreat -> soil PAH export (V6 Session 4 F5 process v3 ablation, cross-referenced, not re-fitted;",
          "    held-out station-weighted MAE of ln(PAH / first PAH); MAE reproduced from station_predictions.csv to 1e-9)"]
    for s in ("core", "extended"):
        r = b[s]
        m = r["models"]
        v, e = r["v3b_vs_P_v3a_obs_calibrated"], r["v3b_vs_B_emp_fold"]
        L.append(f"  {s:<9} {r['n_stations']} stations, {r['n_cells']} cells: B_emp_fold {m['B_emp_fold']['MAE']:.4f}, "
                 f"P_v3a_obs {m['P_v3a_obs_calibrated']['MAE']:.4f}, P_v3b_erosion {m['P_v3b_erosion_calibrated']['MAE']:.4f}"
                 f" (bias {m['P_v3b_erosion_calibrated']['bias']:+.4f}); v3b-v3a {v['diff']:+.4f} [{v['lo90']:+.4f}, "
                 f"{v['hi90']:+.4f}]; v3b-B_emp_fold {e['diff']:+.4f} [{e['lo90']:+.4f}, {e['hi90']:+.4f}]")
    L += [f"  verdict: {b['verdict'].upper().replace('_', ' ')}", "",
          f"COUPLING GATE: {rep['coupling_gate'].upper()}. {rep['decision']}"]
    return "\n".join(L) + "\n"


def run() -> dict:
    a, b = run_a(), run_b()
    passed = a["gate"]["verdict"] == "pass" or b["verdict"] == "supported"
    rep = {"check": "v6_phase_c_coupling", "script": "validation/coupling_check.py", "status": "diagnostic",
           "decision_path": False, "scenario_studio_default": "uncoupled",
           "a_cover_to_retreat": a, "b_retreat_to_pah": b, "coupling_gate": "pass" if passed else "fail",
           "decision": ("A coupling passed its gate; it may only be offered as a separate, versioned research equation "
                        "explicitly selected by the owner. Scenario Studio stays uncoupled by default." if passed else
                        "Neither coupling passed its gate. Scenario Studio keeps the three endpoints uncoupled; no coupled "
                        "research equation is offered.")}
    return rep


def main() -> int:
    rep = run()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    text = summary_text(rep)
    SUMMARY.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
