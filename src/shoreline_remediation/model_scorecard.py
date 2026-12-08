"""Model scorecard: one plain-language record per model worked on so far (data layer; no Streamlit, no new calculation).

What it does
- Reads each model's held-out (out-of-sample) score and its baseline score from the result file or model card that
  already holds it. No metric is recomputed here except the two derived display numbers below.
- `improvement_pct` = (baseline score - model score) / baseline score x 100. Every score used here is "lower is better"
  (mean absolute error, integrated Brier score, Winkler interval score), so a positive value means the model's held-out
  error is that many percent smaller than the baseline's, and a negative value means it is larger.
- The registry (`models/registry.json`, through model_validation_data.inventory()) stays the only source of a model's
  state. Records for work that is not in the registry (process_model_v3, the MPX-1.0 external check, the V6 benchmark
  leaderboards) say so.

Every reader degrades to {"available": False, "reason": ...}; a record whose file cannot be read is left out of the
charts and shown as unavailable in the table, never filled with a substitute value.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import pandas as pd

from . import model_validation_data as MV

ROOT = Path(__file__).resolve().parents[2]

GROUP_VALIDATED = "Validated (within scope)"
GROUP_EXPERIMENTAL = "Experimental"
GROUP_RESEARCH = "Research model (not registered)"
GROUP_EXTERNAL = "External check (not a validation)"
GROUP_ORDER = (GROUP_VALIDATED, GROUP_EXPERIMENTAL, GROUP_RESEARCH, GROUP_EXTERNAL)

METRIC_TEXT = {
    "MAE": ("Mean absolute error", "The average size of the miss between prediction and observation, in the outcome's own "
            "unit. 0 would be perfect."),
    "IBS": ("Integrated Brier score", "The average squared miss of a predicted probability (0 to 1) over time. 0 would be "
            "perfect."),
    "Winkler": ("Winkler interval score", "Scores a 90% range: its width plus a penalty for every observation that falls "
                "outside it. Narrow ranges that still catch the observations score best."),
}
READING_GUIDE = (
    ("Held-out test", "The model is scored only on data it never saw while it was fitted: whole basins, whole sampling "
                      "stations, whole studies or whole states are held back, never single rows."),
    ("Baseline", "The simplest reasonable guess, such as 'no change' or 'the average of the training data'. A model is only "
                 "useful if it beats this."),
    ("Error", "Mean absolute error unless stated: the average size of the miss, in the outcome's own unit. Lower is better."),
    ("Improvement", "How much smaller the model's held-out error is than the baseline's, in percent. Above 0: better than "
                    "the baseline. Below 0: worse."),
    ("90% range coverage", "The share of held-out observations that fell inside the model's 90% range. Close to 0.90 is "
                           "right; much lower means the ranges are too narrow, and near 1.00 means they are too wide."),
)
VALIDATION_NOTE = ("Beating a baseline on held-out data is necessary but not sufficient for validation. 'Validated' also "
                   "needs a pre-specified gate, an independent test and a documented scope, and it holds only within that "
                   "scope (one spill, one region). A small improvement whose uncertainty range crosses zero is not a "
                   "demonstrated gain.")


def _missing(reason: str, source: str) -> dict:
    return {"available": False, "reason": reason, "source": source}


def _json(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _csv(rel: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / rel, encoding="utf-8-sig")


def improvement_pct(model: float, baseline: float) -> float:
    """(baseline - model) / baseline x 100 for a lower-is-better score."""
    return (float(baseline) - float(model)) / float(baseline) * 100.0


def _rec(**kw) -> dict:
    kw.setdefault("available", True)
    kw.setdefault("coverage90", None)
    kw.setdefault("coverage_note", "")
    kw.setdefault("diff_ci90", None)
    kw.setdefault("label", kw.get("title"))
    kw.setdefault("improvement_ci90", None)
    if kw.get("model_score") is not None and kw.get("baseline_score") is not None:
        kw["improvement_pct"] = improvement_pct(kw["model_score"], kw["baseline_score"])
        if kw["diff_ci90"] is not None and kw["improvement_ci90"] is None:
            # a 90% interval on (model - baseline) in score units, rescaled to percent of the baseline score
            lo, hi = kw["diff_ci90"]
            base = float(kw["baseline_score"])
            kw["improvement_ci90"] = (-float(hi) / base * 100.0, -float(lo) / base * 100.0)
    else:
        kw["improvement_pct"] = None
    return kw


def _state(model_id: str) -> str:
    m = next((m for m in MV.inventory() if m["model_id"] == model_id), None)
    return m["state"] if m else "not registered"


def _group(model_id: str) -> str:
    return GROUP_VALIDATED if _state(model_id) == "validated" else GROUP_EXPERIMENTAL


# ---------------------------------------------------------------------------------------------------------------
# One reader per model. Each returns a list of records (most return one; a model scored on several outcomes or
# held-out units returns one per outcome so that no outcome is hidden).

def _edge_loss_v1() -> list:
    src = ("models/p5_edge_loss_v1.json; results/p2_basin_holdout/pooled.csv; "
           "results/ml_benchmarks/edge_loss_leaderboard.csv (row M0: paired 90% interval)")
    card = _json("models/p5_edge_loss_v1.json")
    lb = _csv("results/ml_benchmarks/edge_loss_leaderboard.csv").set_index("model")
    m0 = lb.loc["M0"]
    if abs(float(m0["mae_pooled_3basin"]) - float(card["lobo_mae_no_predictor"])) > 1e-4:
        raise ValueError("leaderboard M0 does not match the card's no-predictor error")
    pooled = _csv("results/p2_basin_holdout/pooled.csv").iloc[0]
    per = _csv("results/p2_basin_holdout/per_basin.csv")
    held = per[per["tested"].astype(str).str.lower() == "true"]
    detail = pd.DataFrame(
        [{"Group": str(r["basin"]).capitalize(), "Series": s, "Value": float(r[c])}
         for _, r in held.iterrows() for c, s in (("MAE_M0", "Baseline (training-basin mean)"), ("MAE_M1", "Model"))]
        + [{"Group": "Both held-out basins", "Series": s, "Value": float(pooled[c])}
           for c, s in (("MAE_M0", "Baseline (training-basin mean)"), ("MAE_M1", "Model"))])
    return [_rec(
        model_id="edge_loss_v1", title="Marsh-edge loss v1", group=_group("edge_loss_v1"), state=_state("edge_loss_v1"),
        predicts="Natural marsh-edge retreat rate (m/yr, 2010-2015) of one 100 m salt-marsh edge cell.",
        method="Linear regression on exposure: open water within 1 km and 250 m, wave fetch, pre-spill retreat trend.",
        trained_on=f"{int(card['training_cells']):,} NAIP aerial-image edge cells in three Louisiana basins (Terrebonne, "
                   "Barataria, Breton), 2010-2015 land change.",
        tested_by="Each whole basin held out in turn (leave-one-basin-out); pre-specified P2 gate on Barataria and Breton.",
        n_test=f"{int(card['training_cells']):,} cells, 3 basins", metric="MAE", unit="m/yr",
        model_score=float(card["lobo_mae"]), baseline_score=float(card["lobo_mae_no_predictor"]),
        baseline_name="training-basin mean (no predictor)",
        # leaderboard row M0 holds (M0 - OLS_M1) and its 90% interval; model - baseline is its negative
        diff_ci90=(-float(m0["pooled_diff_hi90"]), -float(m0["pooled_diff_lo90"])),
        coverage_note="deployed range: 0.90 pooled, true by construction (in sample); 0.76-0.99 by basin and oiling "
                      "class on held-out cells; not independently validated",
        verdict="Beats the baseline; P2 gate passed. Validated for Louisiana salt-marsh edges only; the per-class "
                "interval gate failed.",
        detail=detail, detail_unit="Mean absolute error, m/yr",
        detail_caption=f"Pre-specified P2 test: Barataria and Breton each held out whole. Pooled over both "
                       f"({int(pooled['cells']):,} cells): model {float(pooled['MAE_M1']):.3f} against baseline "
                       f"{float(pooled['MAE_M0']):.3f} m/yr.",
        source=src)]


def _pah_decline_v1() -> list:
    src = "results/pah_decline/summary.csv"
    d = _csv(src)
    r = d[d["outcome"] == "PAH sum"].iloc[0]
    detail = pd.DataFrame([{"Group": "Held-out stations", "Series": "Baseline (no change)", "Value": float(r["MAE_M0"])},
                           {"Group": "Held-out stations", "Series": "Model", "Value": float(r["MAE_M1"])}])
    return [_rec(
        model_id="pah_decline_v1", title="Soil PAH decline", group=_group("pah_decline_v1"), state=_state("pah_decline_v1"),
        predicts="Decline of the total PAH (oil compound) concentration in oiled marsh soil over time, by oiling class.",
        method="First-order (exponential) decline by SCAT oiling class, fitted as a censored (Tobit) regression "
               "with organic-carbon and campaign terms.",
        trained_on=f"NOAA DIVER marsh-soil chemistry: {int(r['n_stations'])} sampling stations, {int(r['n_cells'])} "
                   "station-campaign values, Deepwater Horizon, 2011-2013.",
        tested_by="Whole sampling stations held out (never splitting a station's samples).",
        n_test=f"{int(r['n_heldout_stations'])} stations, {int(r['n_heldout_cells'])} values", metric="MAE",
        unit="ln units",
        model_score=float(r["MAE_M1"]), baseline_score=float(r["MAE_M0"]), baseline_name="no change",
        diff_ci90=(float(r["diff_lo90"]), float(r["diff_hi90"])),
        coverage90=float(r["pi90_coverage"]), coverage_note="held-out values",
        verdict="Beats the baseline, and the 90% interval of the gain stays above zero. Validated for Deepwater "
                "Horizon marsh soil only.",
        detail=detail, detail_unit="Mean absolute error, ln units",
        detail_caption=f"Model minus baseline {float(r['diff_M1_minus_M0']):+.3f} (90% interval "
                       f"{float(r['diff_lo90']):+.3f} to {float(r['diff_hi90']):+.3f}): the whole interval is below "
                       "zero, so the gain is demonstrated, though small.",
        source=src)]


def _veg_recovery_v1() -> list:
    src = "models/veg_recovery_v1.json"
    c = _json(src)
    mae, diff = c["study_averaged_mae"], c["m2_minus_m0"]
    names = {"M0": "Baseline (M0, no trend)", "M1": "M1 (alternative form)", "M2": "Model (M2 recovery curve)",
             "M3": "M3 (alternative form)"}
    detail = pd.DataFrame([{"Group": f"Leave-one-study-out, {int(c['n_units'])} units", "Series": names.get(k, k),
                            "Value": float(v)} for k, v in mae.items()])
    return [_rec(
        model_id="veg_recovery_v1", title="Vegetation recovery curve", group=_group("veg_recovery_v1"),
        state=_state("veg_recovery_v1"),
        predicts="Vegetation cover of oiled marsh relative to unoiled reference marsh, against years since the spill.",
        method="Exponential recovery curve on the log cover ratio.",
        trained_on=f"{int(c['n_units'])} study-year-zone results from {len(c['training_studies'])} published "
                   "Deepwater Horizon field studies.",
        tested_by="Each whole study held out in turn (leave-one-study-out).",
        n_test=f"{int(c['n_units'])} study-year-zone units, {len(c['training_studies'])} studies", metric="MAE",
        unit="ln cover ratio", model_score=float(mae["M2"]), baseline_score=float(mae["M0"]),
        baseline_name="no trend", diff_ci90=(float(diff["lo"]), float(diff["hi"])),
        verdict="Slightly lower error than the baseline, but the 90% interval of the gain includes zero: no "
                "demonstrated gain, and it is worse than the baseline for heavy oiling. Experimental.",
        detail=detail, detail_unit="Study-averaged mean absolute error, ln cover ratio",
        detail_caption=f"Difference M2 minus M0 {float(diff['diff']):+.3f} (90% interval {float(diff['lo']):+.3f} to "
                       f"{float(diff['hi']):+.3f}).",
        source=src)]


_MANGROVE_SHORT = {"root_documented_dead_share": "dead prop roots (share)", "leaves_per_shoot": "leaves per shoot",
                   "root_oil_cover": "root oil cover (%)"}


def _mangrove_verdict(diff: dict) -> str:
    if float(diff["hi"]) < 0:
        head = "Lower error than the baseline (the 90% interval of the gain is above zero)"
    elif float(diff["lo"]) > 0:
        head = "Higher error than the baseline (the 90% interval of the gain is below zero)"
    else:
        head = "No demonstrated difference from the baseline (the 90% interval of the gain includes zero)"
    return (f"{head}, within the one spill. No second, independent mangrove spill exists to test it, so the model "
            "stays experimental.")


def _mangrove_damage_v1() -> list:
    src = "models/mangrove_damage_v1.json"
    c = _json(src)
    out, rows = [], []
    for key, o in c["outcomes"].items():
        short = _MANGROVE_SHORT.get(key, key)
        rows += [{"Group": short, "Series": "Baseline (ignores oiling)", "Value": float(o["mae_m0"])},
                 {"Group": short, "Series": "Model", "Value": float(o["mae_m1"])}]
        cov = o.get("interval_coverage", {}).get("M1")
        out.append(_rec(
            model_id="mangrove_damage_v1", title="Mangrove oiling damage", label=f"Mangrove damage: {short}",
            group=_group("mangrove_damage_v1"), state=_state("mangrove_damage_v1"),
            predicts="Difference between oiled and unoiled red-mangrove fringe indicators after one spill, years "
                     + ("3 to 5" if key == "leaves_per_shoot" else "1 to 5") + ".",
            method="Mixed model with year-since-spill and oiling terms.",
            trained_on="Galeta / Bahia Las Minas, Panama (1986 spill) site-year monitoring (NCEI 9400033).",
            tested_by="Held-out sites within the same spill.",
            n_test=f"{int(o['n_oiled']) + int(o['n_unoiled'])} sites", metric="MAE", unit=short,
            model_score=float(o["mae_m1"]), baseline_score=float(o["mae_m0"]), baseline_name="unoiled-group mean",
            diff_ci90=(float(o["m1_minus_m0"]["lo"]), float(o["m1_minus_m0"]["hi"])),
            coverage90=None if cov is None else float(cov), coverage_note="as reported in the card; not gated",
            verdict=_mangrove_verdict(o["m1_minus_m0"]) + (" The card rates this outcome 'not usable'."
                                                            if o.get("verdict") == "not usable" else ""),
            source=src))
    detail = pd.DataFrame(rows)
    for r in out:
        r["detail"], r["detail_unit"] = detail, "Mean absolute error (each outcome in its own unit)"
        r["detail_caption"] = ("Each outcome has its own unit and its own scale; compare the two bars within an "
                               "outcome, not across outcomes.")
        r["detail_kind"] = "own_scale"
    return out


def _beach() -> list:
    src = "models/beach_sand_persistence_v1.json"
    c = _json(src)
    p = c["per_state_results"]["pooled"]
    rows = []
    for h in (90, 180, 365, 730):
        rows += [{"Group": f"{h} days", "Series": "Baseline (curve by oiling category)", "Value": float(p[f"brier_base_{h}"])},
                 {"Group": f"{h} days", "Series": "Model", "Value": float(p[f"brier_model_{h}"])}]
    return [_rec(
        model_id="beach_sand_persistence_v1", title="Sand-beach oil persistence", group=_group("beach_sand_persistence_v1"),
        state=_state("beach_sand_persistence_v1"),
        predicts="Probability that visible oil is still recorded on a sand-beach segment, against days since first oiling.",
        method="Survival (time-to-clean) model with beach exposure and oiling terms.",
        trained_on=f"{int(c['data']['n_series']):,} Deepwater Horizon SCAT beach-segment series (AL, MS, FL), "
                   f"{c['data']['survey_period']}.",
        tested_by="Each whole state held out in turn (leave-one-state-out).",
        n_test=f"{int(p['n_series']):,} segment series, 3 states", metric="IBS", unit="probability score (0-1)",
        model_score=float(p["ibs_model"]), baseline_score=float(p["ibs_base"]),
        baseline_name="curve by first-oiling category",
        verdict="Worse than the simple baseline in every state; calibration gate failed. Experimental.",
        detail=pd.DataFrame(rows), detail_unit="Brier score at each horizon (lower is better)",
        detail_caption="Pooled over the three held-out states. The baseline is better at every horizon.",
        source=src)]


def _oil_excess() -> list:
    src = "models/oil_excess_oos_v1.json"
    c = _json(src)
    out, rows = [], []
    for g in c["gate"]["rows"]:
        if not g.get("gated"):
            continue
        b = str(g["basin"]).capitalize()
        rows += [{"Group": f"{b} ({int(g['n_heavy'])} heavy cells)", "Series": "Baseline (no oil excess)",
                  "Value": float(g["mae_no_excess"])},
                 {"Group": f"{b} ({int(g['n_heavy'])} heavy cells)", "Series": "Model", "Value": float(g["mae_oos_excess"])}]
        out.append(_rec(
            model_id="oil_excess_oos_v1", title="Heavy-oiling excess (out-of-sample)", label=f"Oil excess: {b}",
            group=_group("oil_excess_oos_v1"), state=_state("oil_excess_oos_v1"),
            predicts="Extra marsh-edge loss of heavily oiled cells over unoiled cells nearby.",
            method="Oiled-minus-unoiled difference within 2 km blocks, estimated without the target basin.",
            trained_on="12,696 Louisiana NAIP edge cells (data/demo/p5_sites_clean_lobo.csv).",
            tested_by="Each whole basin held out in turn; heavy-cell error and bias gate.",
            n_test=f"{int(g['n_heavy'])} heavy cells", metric="MAE", unit="m/yr",
            model_score=float(g["mae_oos_excess"]), baseline_score=float(g["mae_no_excess"]),
            baseline_name="no oil excess", diff_ci90=tuple(float(x) for x in g["mae_diff_boot90"]),
            verdict="Gate failed: no lower heavy-cell error in either gated basin. Not adopted for single-cell use.",
            source=src))
    detail = pd.DataFrame(rows)
    for r in out:
        r["detail"], r["detail_unit"], r["detail_caption"] = detail, "Heavy-cell mean absolute error, m/yr", (
            "Gated basins only (30 or more heavy cells). Terrebonne has 20 heavy cells and was not gated.")
    return out


def _edge_loss_v2() -> list:
    src = "models/p5_edge_loss_v2.json"
    c = _json(src)
    pooled = next(r for r in c["held_out_by_basin"] if r["basin"] == "pooled")
    rows = [{"Group": f"{str(r['basin']).capitalize()} {r['oiling_class']}", "Series": "Model coverage",
             "Value": float(r["coverage"])} for r in c["held_out_by_basin_class"] if r.get("gated_group")]
    return [_rec(
        model_id="edge_loss_v2", title="Marsh-edge loss v2 (per-class ranges)", group=_group("edge_loss_v2"),
        state=_state("edge_loss_v2"),
        predicts="90% ranges for the edge-loss rate, separately by oiling class.",
        method="edge_loss_v1 prediction with per-class conformal offsets from the other two basins.",
        trained_on="The same 12,696 Louisiana edge cells as edge_loss_v1.",
        tested_by="Each whole basin held out in turn, scored by oiling class.",
        n_test=f"{int(pooled['n_cells']):,} cells", metric="Winkler", unit="m/yr",
        model_score=float(pooled["winkler"]), baseline_score=float(pooled["m0_winkler"]),
        baseline_name="no-predictor range",
        coverage_note="0.76-0.99 by basin and oiling class (the pooled figure is not a validation)",
        verdict="Gate failed: coverage fell outside 80-97% in 3 of 12 basin-class groups, and the Winkler score was "
                "not better than the baseline in Breton. Not adopted.",
        detail=pd.DataFrame(rows), detail_unit="Share of held-out cells inside the 90% range", detail_kind="coverage",
        detail_caption="Each dot is one basin and oiling class (amber: outside the gate). The shaded band is the 0.80-0.97 gate; the line is 0.90.",
        source=src)]


def _process_v2() -> list:
    res = MV.f5_comparison()
    if not res.get("available"):
        return [_missing(res.get("reason", ""), res.get("source", ""))]
    detail = pd.DataFrame([{"Group": "Held-out stations", "Series": "Prior (uncalibrated)", "Value": res["prior"]},
                           {"Group": "Held-out stations", "Series": "Baseline (empirical curve, all stations)",
                            "Value": res["empirical"]},  # B_emp_full: fitted on all stations
                           {"Group": "Held-out stations", "Series": "Model", "Value": res["calibrated"]}])
    return [_rec(
        model_id="process_model_v2", title="Shoreline process model v2", group=_group("process_model_v2"),
        state=_state("process_model_v2"),
        predicts="Soil PAH decline from a physical advection-diffusion-reaction model of the shoreline.",
        method="Mechanistic process model; parameters from literature priors, calibrated on soil PAH.",
        trained_on="Literature parameter priors; calibration on NOAA DIVER soil PAH.",
        tested_by="Whole sampling stations held out (heavy and moderate oiling).",
        n_test=f"{res['stations']} stations, {res['cells']} values", metric="MAE", unit="ln units",
        model_score=res["calibrated"], baseline_score=res["empirical"],
        baseline_name="empirical decline curve (fitted on all stations)",
        verdict="Does not beat the simple empirical curve; gate failed. Illustrative only.",
        detail=detail, detail_unit="Mean absolute error, ln units", detail_caption="Lower is better.",
        source=res["source"])]


def _pah_hgbr() -> list:
    src = "models/pah_hgbr_l1_mono_v1.json"
    c = _json(src)
    m, b = c["core_metrics"]["HGBR_L1_Mono_ClassMean"], c["core_metrics"]["B_emp_fold"]
    e = c["extended_metrics_diagnostic"]
    detail = pd.DataFrame([
        {"Group": "Core: 61 stations (gated)", "Series": "Baseline (empirical decline curve)", "Value": float(b["MAE"])},
        {"Group": "Core: 61 stations (gated)", "Series": "Model", "Value": float(m["MAE"])},
        {"Group": "Extended: 85 stations (diagnostic)", "Series": "Baseline (empirical decline curve)",
         "Value": float(e["B_emp_fold"]["MAE"])},
        {"Group": "Extended: 85 stations (diagnostic)", "Series": "Model", "Value": float(e["HGBR_L1_Mono_ClassMean"]["MAE"])}])
    cov = c["interval_coverage"]
    return [_rec(
        model_id="pah_hgbr_l1_mono_v1", title="Soil PAH: monotone boosting", group=_group("pah_hgbr_l1_mono_v1"),
        state=_state("pah_hgbr_l1_mono_v1"),
        predicts="Log relative soil PAH concentration at oiled marsh stations over time (research benchmark).",
        method="Gradient-boosted trees with absolute-error loss and physical monotonic constraints, centred by "
               "oiling class.",
        trained_on="NOAA DIVER soil PAH: 61 Louisiana stations (130 station-campaign values), heavy and moderate oiling.",
        tested_by="Whole stations held out in 5 outer folds; class offsets, fits and conformal offsets estimated "
                  "inside training folds only; settings fixed in advance.",
        n_test="61 stations, 130 values", metric="MAE", unit="ln units",
        model_score=float(m["MAE"]), baseline_score=float(b["MAE"]), baseline_name="empirical decline curve (refit per fold)",
        diff_ci90=(float(m["diff_lo90"]), float(m["diff_hi90"])),
        coverage_note=f"cross-conformal: heavy {float(cov['heavy']):.2f}, moderate {float(cov['moderate']):.2f}",
        verdict=f"Beats the baseline in {m['folds_better']} folds and passes gates (a)-(d), but it was tested on the same "
                "stations it was developed on; the independent-spill gate is not passed. Experimental.",
        detail=detail, detail_unit="Mean absolute error, ln units",
        detail_caption=f"Core difference {float(m['diff_vs_B_emp_fold']):+.3f} (90% interval {float(m['diff_lo90']):+.3f} "
                       f"to {float(m['diff_hi90']):+.3f}). 90% range coverage: heavy {float(cov['heavy']):.3f}, "
                       f"moderate {float(cov['moderate']):.3f}.",
        source=src)]


def _hier_transfer() -> list:
    src = ("models/hier_transfer_v1.json; results/hier_transfer_v1/texas_calibration_diagnostic.csv; "
           "models/p5_edge_loss_v2.json")
    c = _json("models/hier_transfer_v1.json")
    tdiag = _csv("results/hier_transfer_v1/texas_calibration_diagnostic.csv")
    t = tdiag[tdiag["model"].astype(str).str.startswith("HT primary")].iloc[0]
    v2 = {r["basin"]: r for r in _json("models/p5_edge_loss_v2.json")["held_out_by_basin"]}
    tx = c["diagnostics"]["texas_tier1"]
    rows = []
    for basin, d in c["diagnostics"]["louisiana_lobo"].items():
        g = f"Louisiana: {basin.capitalize()}"
        rows += [{"Group": g, "Series": "edge_loss_v1 (same held-out cells)", "Value": float(v2[basin]["mae"])},
                 {"Group": g, "Series": "Model (no data from this basin)", "Value": float(d["uncalibrated_mae"])},
                 {"Group": g, "Series": "Model (local term cross-fitted)", "Value": float(d["calibrated_mae"])}]
    rows += [{"Group": f"Texas 2012-2018 ({int(tx['n'])} cells)", "Series": "Baseline (no change)",
              "Value": float(tx["no_change_mae"])},
             {"Group": f"Texas 2012-2018 ({int(tx['n'])} cells)", "Series": "Model (local term cross-fitted)", "Value": float(tx["mae"])}]
    return [_rec(
        model_id="hier_transfer_v1", title="Marsh-edge loss HT-1.0 rev. 2", group=_group("hier_transfer_v1"),
        state=_state("hier_transfer_v1"),
        predicts="Natural marsh-edge retreat rate (m/yr) at any salt-marsh edge point, shown next to edge_loss_v1.",
        method="Shared physical slopes (open water, fetch, pre-spill trend) with a local site term per region. In "
               "Texas the fitted structure weight is 0, so the forecast there is the local site term only.",
        trained_on="12,696 Louisiana NAIP edge cells (2010-2015); Texas TXY-3.0 cells (2012-2018) for its local term.",
        tested_by="Louisiana: each basin held out in turn. Texas 2012-2018: opened as a diagnostic (Tier 1). The blind "
                  "Tier 2 test was not run.",
        n_test=f"{int(tx['n'])} Texas cells", metric="MAE", unit="m/yr",
        model_score=float(tx["mae"]), baseline_score=float(tx["no_change_mae"]), baseline_name="no change",
        improvement_ci90=(float(t["skill_vs_no_change_lo90"]) * 100.0, float(t["skill_vs_no_change_hi90"]) * 100.0),
        coverage90=float(t["coverage90"]), coverage_note=f"Texas, {int(t['n'])} cells",
        verdict="Beats edge_loss_v1 in all three Louisiana basins, but in Texas it is slightly worse than 'no change'. "
                "Development model, readiness gate failed; display only.",
        detail=pd.DataFrame(rows), detail_unit="Mean absolute error, m/yr",
        detail_caption="Louisiana: each basin held out whole; HT-1.0 is shown without any data from that basin and with a "
                       "local term cross-fitted inside it, next to edge_loss_v1 on the same cells. Texas: the local term is "
                       "cross-fitted, and the comparison is with no change (improvement "
                       f"{float(t['skill_vs_no_change']) * 100:+.1f}%, 90% interval "
                       f"{float(t['skill_vs_no_change_lo90']) * 100:+.1f}% to {float(t['skill_vs_no_change_hi90']) * 100:+.1f}%). "
                       f"Against edge_loss_v1 in Texas: {float(t['skill_vs_edge_loss_v1']) * 100:+.1f}% "
                       f"({float(t['skill_vs_edge_loss_v1_lo90']) * 100:+.1f}% to "
                       f"{float(t['skill_vs_edge_loss_v1_hi90']) * 100:+.1f}%).",
        source=src)]


def _composer() -> list:
    res = MV.bias_gates()
    if not res.get("available"):
        return [_missing(res.get("reason", ""), res.get("source", ""))]
    by = {r["gate_id"]: r for r in res["rows"]}
    d32 = by.get("D32-heavy-bias")
    if d32 is None:
        return [_missing("no D32-heavy-bias gate in the registry", res["source"])]
    return [_rec(
        model_id="composer_natural_recovery_v1", title="Scenario composer: natural recovery",
        group=_group("composer_natural_recovery_v1"), state=_state("composer_natural_recovery_v1"),
        predicts="Edge loss at heavily oiled marsh, with an oil excess and field-plot treatment differences.",
        method="Clean-edge regression plus an oil-excess term from Bay Jimmy field plots scaled by five studies.",
        trained_on="10,772 unoiled (NOO) or very lightly oiled Louisiana edge cells; Zengel et al. Bay Jimmy plots, "
                   "scaled by five field studies, for the oil excess.",
        tested_by="Whole basins held out; pre-specified coverage and bias gates on heavily oiled cells.",
        n_test="532 heavily oiled held-out cells", metric="bias", unit="m/yr",
        model_score=None, baseline_score=None, baseline_name="clean-edge baseline (no oil excess)",
        bias=float(d32["observed"]), bias_limit=float(d32["limit"]),
        verdict=f"Ranges are wide enough (coverage gate passed), but heavy-cell bias {float(d32['observed']):+.3f} m/yr "
                f"is outside the +/-{float(d32['limit']):.2f} limit; gate failed. Experimental.",
        source=res["source"])]


def _process_v3() -> list:
    src = "results/f5_process_v3/ablation_cv.csv; models/process_model_v3.json"
    d = _csv("results/f5_process_v3/ablation_cv.csv")
    core = d[d["set"] == "core"].set_index("model")
    p, b = core.loc["P_v3c_burial_calibrated"], core.loc["B_emp_fold"]
    card = _json("models/process_model_v3.json")
    detail = pd.DataFrame([
        {"Group": g, "Series": s, "Value": float(r[c])}
        for g, c in (("All core stations", "MAE"), ("Heavy oiling", "MAE_heavy"), ("Moderate oiling", "MAE_moderate"))
        for s, r in (("Baseline (empirical decline curve)", b), ("Model", p))])
    return [_rec(
        model_id="process_model_v3", title="Shoreline process model v3", group=GROUP_RESEARCH,
        state=f"not registered (card status: {card.get('status', 'unknown')})",
        predicts="Soil PAH decline from a process model with burial dilution and edge erosion.",
        method="Mechanistic model with a depth-aligned observation operator and per-fold calibration.",
        trained_on=f"NOAA DIVER soil PAH: {int(p['n_stations'])} Louisiana stations ({int(p['n_cells'])} values), heavy "
                   "and moderate oiling.",
        tested_by="Whole stations held out in folds; the empirical curve is refitted inside each fold.",
        n_test=f"{int(p['n_stations'])} stations, {int(p['n_cells'])} values", metric="MAE", unit="ln units",
        model_score=float(p["MAE"]), baseline_score=float(b["MAE"]), baseline_name="empirical decline curve (refit per fold)",
        diff_ci90=(float(p["diff_lo90"]), float(p["diff_hi90"])),
        verdict="Does not beat the empirical curve; it over-depletes moderately oiled stations. Gate failed.",
        detail=detail, detail_unit="Mean absolute error, ln units",
        detail_caption="The gap is largest at moderately oiled stations.", source=src)]


def _mpx() -> list:
    src = "results/map_point_external_check_v1/location_metrics.csv"
    d = _csv(src)
    gb = d[d["location_id"] == "GB-1.0"].set_index("model")
    base = float(gb.loc["no_change", "mae"])
    n = int(gb.loc["no_change", "n_units"])
    detail = pd.DataFrame([{"Group": f"Grand Bay, Mississippi ({n} shoreline units)", "Series": "Baseline (no change)",
                            "Value": base}]
                          + [{"Group": f"Grand Bay, Mississippi ({n} shoreline units)", "Series": s,
                              "Value": float(gb.loc[k, "mae"])}
                             for k, s in (("edge_loss_v1", "Model: edge_loss_v1"), ("ht_rev2", "Model: HT-1.0 rev. 2"))])
    out = []
    for key, title in (("edge_loss_v1", "edge_loss_v1"), ("ht_rev2", "HT-1.0 rev. 2")):
        r = gb.loc[key]
        out.append(_rec(
            model_id=f"mpx_{key}", title=f"MPX-1.0 check: {title}", label=f"{title} at Grand Bay (MPX-1.0)",
            group=GROUP_EXTERNAL, state="external check",
            predicts="Marsh-edge retreat at Grand Bay, Mississippi: a site outside the training data.",
            method=f"{title}{' (uncalibrated prior term)' if key == 'ht_rev2' else ''} run on inputs from "
                   "pre-window Landsat 5 only.",
            trained_on="Nothing new: both models used unchanged (no refit); HT-1.0 used its uncalibrated prior term. "
                       "Grand Bay never entered their fitting.",
            tested_by="Pre-registered check (protocol committed before scoring): forecasts against surveyed shoreline "
                      "positions.",
            n_test=f"{n} shoreline units", metric="MAE", unit="m/yr",
            model_score=float(r["mae"]), baseline_score=base, baseline_name="no change",
            diff_ci90=(float(r["ci90_lo"]), float(r["ci90_hi"])),
            coverage90=float(r["coverage_90"]),
            coverage_note=f"{n} units; reflects wide ranges, not evidence of good calibration",
            verdict="Beats no change, but under-predicts retreat, and 'no change' is a weak baseline here (the shore "
                    "retreats about 2 m/yr). Weak evidence: one reserve, one window, correlated units. Changes no "
                    "model's status.",
            detail=detail, detail_unit="Mean absolute error, m/yr",
            detail_caption="Guadalete, Wild Harbor and Ram Island could not be assessed (too few valid units).",
            source=src))
    return out


_READERS = (_edge_loss_v1, _pah_decline_v1, _hier_transfer, _pah_hgbr, _veg_recovery_v1, _mangrove_damage_v1, _beach,
            _composer, _oil_excess, _edge_loss_v2, _process_v2, _process_v3, _mpx)


@lru_cache(maxsize=1)
def records() -> tuple:
    """Every record, in display order (validated, experimental, research, external)."""
    out = []
    for reader in _READERS:
        try:
            out.extend(reader())
        except (OSError, ValueError, KeyError, TypeError, IndexError, StopIteration) as exc:
            out.append(_missing(f"{reader.__name__.strip('_')} could not be read ({type(exc).__name__})", ""))
    rank = {g: i for i, g in enumerate(GROUP_ORDER)}
    ok = sorted((r for r in out if r.get("available")), key=lambda r: rank.get(r["group"], 99))
    return tuple(ok + [r for r in out if not r.get("available")])


def unavailable() -> list:
    return [r for r in records() if not r.get("available")]


def skill_frame() -> pd.DataFrame:
    """One row per record with a model and a baseline score: the input of the improvement chart."""
    rows = []
    for r in records():
        if not r.get("available") or r.get("improvement_pct") is None:
            continue
        ci = r["improvement_ci90"]
        rows.append({"Model": r["label"], "Group": r["group"], "Improvement (%)": round(r["improvement_pct"], 2),
                     "CI low": None if ci is None else round(ci[0], 2), "CI high": None if ci is None else round(ci[1], 2),
                     "Model error": r["model_score"], "Baseline error": r["baseline_score"],
                     "Score": METRIC_TEXT[r["metric"]][0], "Unit": r["unit"], "Baseline": r["baseline_name"],
                     "Test": r["tested_by"], "Held-out data": r["n_test"],
                     "Direction": "Better than baseline" if r["improvement_pct"] > 0 else "Worse than baseline"})
    return pd.DataFrame(rows)


def _fmt(x: float) -> str:
    return f"{x:.4f}" if abs(x) < 0.1 else f"{x:.3f}"


def table() -> pd.DataFrame:
    """The models table: one row per model (per outcome where a model has several)."""
    rows = []
    for r in records():
        if not r.get("available"):
            continue
        if r["metric"] == "bias":
            err = f"Heavy-cell bias {r['bias']:+.3f} {r['unit']} (limit +/-{r['bias_limit']:.2f})"
        else:
            err = (f"{_fmt(r['model_score'])} vs {_fmt(r['baseline_score'])} {r['unit']} "
                   f"({METRIC_TEXT[r['metric']][0].lower()}; baseline: {r['baseline_name']})")
        if r["coverage90"] is not None:
            cov = f"{r['coverage90']:.2f}" + (f" ({r['coverage_note']})" if r["coverage_note"] else "")
        else:
            cov = r["coverage_note"]
        rows.append({"Model": r["label"], "Status": r["group"], "Predicts": r["predicts"], "Method": r["method"],
                     "Trained on": r["trained_on"], "How it was tested": r["tested_by"], "Held-out data": r["n_test"],
                     "Error: model vs baseline": err, "Improvement (%)": None if r["improvement_pct"] is None
                     else round(r["improvement_pct"], 1),
                     "Improvement, 90% interval": "" if r["improvement_ci90"] is None else
                     f"{r['improvement_ci90'][0]:+.1f}% to {r['improvement_ci90'][1]:+.1f}%",
                     "90% range coverage": cov or "no interval scored",
                     "Verdict": r["verdict"], "Source": r["source"]})
    return pd.DataFrame(rows)


BENCHMARK_BASELINE_NAMES = {"M0": "M0 (training-mean baseline)", "M0_zero": "M0_zero (no-change baseline)"}


def benchmark_frame() -> pd.DataFrame:
    """V6 machine-learning and Gaussian-process benchmark leaderboards (ML-T1 edge loss, ML-T2 soil PAH core set), as
    the improvement of each model's held-out MAE over the task's reference model."""
    rows = []
    e = MV.ml_edge_loss()
    if e.get("available") and e["reference_mae"]:
        for _, r in e["table"].iterrows():
            if r["model"] == "OLS_M1":
                continue
            rows.append({"Task": "Marsh-edge loss (3 basins held out in turn), reference edge_loss_v1 (OLS_M1)",
                         "Model": BENCHMARK_BASELINE_NAMES.get(r["model"], r["model"]), "Family": r.get("family", ""),
                         "MAE": float(r["mae_pooled_3basin"]),
                         "Reference MAE": e["reference_mae"],
                         "Improvement (%)": round(improvement_pct(r["mae_pooled_3basin"], e["reference_mae"]), 2),
                         "Passed all gates": r["verdict"] == MV.CANDIDATE})
    p = MV.ml_pah()
    if p.get("available") and p["reference_mae"]:
        for _, r in p["core"].iterrows():
            if r["model"] == "B_emp_fold":
                continue
            rows.append({"Task": "Soil PAH (61 stations held out in 5 folds), reference empirical decline curve",
                         "Model": BENCHMARK_BASELINE_NAMES.get(r["model"], r["model"]), "Family": r.get("family", ""),
                         "MAE": float(r["MAE"]),
                         "Reference MAE": p["reference_mae"],
                         "Improvement (%)": round(improvement_pct(r["MAE"], p["reference_mae"]), 2),
                         "Passed all gates": r["verdict"] == MV.CANDIDATE})
    return pd.DataFrame(rows)
