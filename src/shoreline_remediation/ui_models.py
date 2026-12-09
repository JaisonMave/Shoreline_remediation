"""Model validation page (V5.2). Presentation only.

Authority: registry.governance_table() (through model_validation_data) for every model's state, scope, data, baseline, uncertainty and
gates; genuine result files for the charts. The page never promotes, demotes or recomputes a state or a metric. A value that cannot be
read is shown as unavailable. A validated model with a failed gate shows that gate; a failed gate is never dropped.

Entry point: render_models(). Widget keys are listed in STATE_KEYS so the dashboard can keep them when the page changes.
"""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from . import model_validation_data as MV
from . import ui_components as C
from . import ui_model_overview as OV
from . import ui_theme as T

STATE_KEYS = ("mv_model",) + OV.STATE_KEYS

INTRO = ("What each model has actually demonstrated, taken from the model registry and from result files in this repository. "
         "This is not a performance showcase: failed promotion gates are shown as failed, and 'validated' always means validated within the "
         "stated scope only.")
SCOPE_NOTE = ("Numerical validation is narrow: heavily oiled northern Gulf salt-marsh edge loss (whole Louisiana basins held out) and "
              "Deepwater Horizon soil PAH-sum decline (whole stations held out), each from one spill. Everything else is experimental, "
              "screening-only or literature-only.")

_BASELINE_COLOUR = T.NEUTRAL
_MODEL_COLOUR = T.PALETTE["teal"]
_FAIL_COLOUR = "#E0A83A"


def _state_chip(state: str) -> str:
    return T.grade_html("validated" if state == "validated" else "experimental", "Validated (within scope)" if state == "validated" else "Experimental")


def _inventory_table() -> pd.DataFrame:
    rows = []
    for m in MV.sorted_inventory():
        rows.append({"Model": m["title"], "State (registry)": m["state"], "Habitat scope": m["habitat_scope"] or MV.UNAVAILABLE,
                     "Gates passed": f"{m['n_gates'] - m['n_gates_failed']} of {m['n_gates']}",
                     "Failed gates": ", ".join(g["gate_id"] for g in m["gates"] if not g.get("passed")) or "none"})
    return pd.DataFrame(rows)


def _gate_table(m: dict) -> pd.DataFrame:
    return pd.DataFrame([{"Gate": g["gate_id"], "Result": "passed" if g.get("passed") else "FAILED",
                          "Blocks promotion": "yes" if g.get("blocks_promotion") else "no",
                          "What it tests": g.get("description", MV.UNAVAILABLE), "Source": g.get("source", MV.UNAVAILABLE)} for g in m["gates"]])


def _model_detail(m: dict) -> None:
    with st.container(border=True):
        st.markdown(f"{_state_chip(m['state'])}", unsafe_allow_html=True)
        st.markdown(f"#### {m['title']}  \n`{m['model_id']}` version {m['model_version'] or MV.UNAVAILABLE}")
        if m["state"] != m["declared_state"]:
            st.warning(f"Declared as {m['declared_state']} but held at {m['state']} by the registry.")
        st.markdown(f"**Intended use.** {m['intended_use'] or MV.UNAVAILABLE}")
        a, b = st.columns(2)
        with a:
            st.markdown(f"**Habitat scope.** {m['habitat_scope'] or MV.UNAVAILABLE}")
            st.markdown(f"**Geographic scope.** {m['geographic_scope'] or MV.UNAVAILABLE}")
            st.markdown(f"**Training data.** {m['training_data'] or MV.UNAVAILABLE}")
        with b:
            st.markdown(f"**Validation data.** {m['validation_data'] or MV.UNAVAILABLE}")
            st.markdown(f"**Hold-out design.** {m['validation_design'] or MV.UNAVAILABLE}")
            st.markdown(f"**Baseline comparison.** {m['baseline'] or MV.UNAVAILABLE}")
        st.markdown(f"**Uncertainty method.** {m['uncertainty_method'] or MV.UNAVAILABLE}")
        st.markdown(f"**Interval status.** {m['interval_status'] or MV.UNAVAILABLE}")
        st.markdown(f"**Known limitations.** {m['limitations'] or MV.UNAVAILABLE}")
        failed = [g for g in m["gates"] if not g.get("passed")]
        if failed:
            st.error("**Failed gates** (shown for every model, including validated ones): "
                     + "; ".join(f"{g['gate_id']}{' (blocks promotion)' if g.get('blocks_promotion') else ' (does not block promotion)'}" for g in failed))
        if m["reasons_not_validated"]:
            with st.expander("Why this model is not validated"):
                for r in m["reasons_not_validated"]:
                    st.markdown(f"- {r}")
        if m["governance_gaps"]:
            st.warning("Governance fields missing in the registry: " + ", ".join(map(str, m["governance_gaps"])))
        if m["gates"]:
            st.markdown("**Promotion gates**")
            st.dataframe(_gate_table(m), hide_index=True, width="stretch")
        st.caption(f"Registry entry: models/registry.json; model card: {m['card'] or MV.UNAVAILABLE}. "
                   f"{'Wrapped by a registry adapter.' if m['has_adapter'] else 'Card only: no adapter, not wired into the decision engine.'}")


def _inventory_tab() -> None:
    counts = MV.state_counts()
    st.markdown(f"**{counts.get('validated', 0)}** validated within a narrow scope, **{counts.get('experimental', 0)}** experimental "
                f"(registry states; no other state exists).")
    st.info(SCOPE_NOTE)
    st.dataframe(_inventory_table(), hide_index=True, width="stretch")
    st.caption("Intended use, geographic scope, data, baseline and uncertainty for each model are in the detail view below.")
    models = MV.sorted_inventory()
    ids = [m["model_id"] for m in models]
    if st.session_state.get("mv_model") not in ids:
        st.session_state.pop("mv_model", None)
    title = {m["model_id"]: f"{m['title']} ({m['state']})" for m in models}
    pick = st.selectbox("Inspect a model", ids, format_func=title.get, key="mv_model", index=0)
    _model_detail(next(m for m in models if m["model_id"] == pick))


def _unavailable(res: dict, what: str) -> bool:
    if res.get("available"):
        return False
    st.warning(f"{what}: unavailable. {res.get('reason', '')} (expected in {res.get('source', 'the repository')}).")
    return True


def _bar(df: pd.DataFrame, x: str, y: str, colour: str, order: list, title: str, domain: list | None = None) -> alt.Chart:
    base = alt.Chart(df).encode(
        x=alt.X(f"{x}:N", sort=order, title=None, axis=alt.Axis(labelAngle=0, labelLimit=140)),
        y=alt.Y(f"{y}:Q", title=title),
        color=alt.Color(f"{colour}:N", legend=alt.Legend(orient="bottom", title=None, direction="vertical"), scale=alt.Scale(domain=domain) if domain else alt.Undefined),
        tooltip=list(df.columns))
    return base.mark_bar().properties(height=240)


def _edge_loss_block() -> None:
    res = MV.edge_loss_holdout()
    st.markdown("#### Marsh-edge loss: whole-basin hold-out")
    if _unavailable(res, "Edge-loss hold-out results"):
        return
    long = []
    for r in res["rows"]:
        for key, label in (("MAE_M0", "M0 baseline"), ("MAE_M1", "M1 exposure only"), ("MAE_M2", "M2 exposure + oiling")):
            long.append({"Basin": str(r["basin"]).capitalize(), "Model": label, "MAE": round(float(r[key]), 3)})
    df = pd.DataFrame(long)
    chart = _bar(df, "Basin", "MAE", "Model", ["Barataria", "Breton", "Pooled"], "Error, m/yr (MAE)",
                 ["M0 baseline", "M1 exposure only", "M2 exposure + oiling"]).encode(xOffset="Model:N")
    st.altair_chart(chart, theme="streamlit", width="stretch")
    pooled = next(r for r in res["rows"] if r["basin"] == "pooled")
    st.caption(f"Lower is better. Pooled over the two held-out basins ({int(pooled['cells'])} cells): baseline {float(pooled['MAE_M0']):.3f}, "
               f"exposure only {float(pooled['MAE_M1']):.3f}, exposure + oiling {float(pooled['MAE_M2']):.3f}; 90% interval coverage "
               f"{float(pooled['coverage_90']):.3f}. Barataria and Breton are the only basins held out; {', '.join(b.capitalize() for b in res['not_tested'])} "
               f"was used for training only (not tested). Models: " + "; ".join(f"{k} = {v}" for k, v in res["definitions"].items()) + ".")
    verdict = _verdict_line(res["verdict_file"])
    if verdict:
        st.caption(f"Recorded verdict ({res['verdict_file']}): {verdict}")
    per_basin = "; ".join(f"{str(r['basin']).capitalize()}: baseline {float(r['MAE_M0']):.3f}, exposure only {float(r['MAE_M1']):.3f}, "
                          f"exposure + oiling {float(r['MAE_M2']):.3f}, {int(r['heavy'])} heavily oiled cells" for r in res["rows"] if r["basin"] != "pooled")
    st.caption(f"By basin: {per_basin}. Source: {res['source']}. {res['scope']}")
    st.divider()
    _scatter_block()


def scatter_chart(res: dict, height: int = 320, highlight: tuple | None = None) -> alt.Chart:
    """Leave-one-basin-out predicted against observed edge loss, from MV.edge_loss_scatter(). Shared by the Models page and the
    Assessment page. `highlight` is an optional (observed, predicted) pair for ONE cell, drawn as a ringed marker; it is a point
    already in the data source, not a new prediction."""
    lo, hi = res["axis_min"], res["axis_max"]
    dom = alt.Scale(domain=[lo, hi], nice=False)
    pts = alt.Chart(res["points"]).mark_circle(size=14, opacity=0.35).encode(
        x=alt.X("observed_rate:Q", title="Observed edge loss, m/yr", scale=dom),
        y=alt.Y("lobo_pred:Q", title="Leave-one-basin-out prediction, m/yr", scale=dom),
        color=alt.Color("basin:N", title="Basin", legend=alt.Legend(orient="bottom", title=None)),
        tooltip=["basin", alt.Tooltip("observed_rate:Q", format=".2f"), alt.Tooltip("lobo_pred:Q", format=".2f")])
    line = alt.Chart(pd.DataFrame({"v": [lo, hi]})).mark_line(strokeDash=[5, 4], color=T.NEUTRAL).encode(x="v:Q", y="v:Q")
    layers = pts + line
    if highlight is not None:
        mark = pd.DataFrame({"observed_rate": [float(highlight[0])], "lobo_pred": [float(highlight[1])], "label": ["This cell"]})
        layers = layers + alt.Chart(mark).mark_point(size=150, filled=False, strokeWidth=2.5, color="#FFFFFF").encode(
            x="observed_rate:Q", y="lobo_pred:Q", tooltip=["label", alt.Tooltip("observed_rate:Q", format=".2f"),
                                                            alt.Tooltip("lobo_pred:Q", format=".2f")])
    return layers.properties(height=height)


INDIVIDUAL_ERROR_NOTE = ("Overall validation metrics (the mean absolute error and n above) describe the model over all of these cells. "
                         "The error at one site is a single point on this plot: it shows how far one cell was from the 1:1 line and says "
                         "nothing about the overall accuracy.")


def _scatter_block() -> None:
    """Leave-one-basin-out predicted vs observed edge loss (lobo_pred only). Descriptive; not a new validation."""
    res = MV.edge_loss_scatter()
    st.markdown("#### Marsh-edge loss: predicted against observed (leave-one-basin-out)")
    if _unavailable(res, "Predicted-versus-observed edge loss"):
        return
    st.altair_chart(scatter_chart(res), theme="streamlit", width="stretch")
    per = "; ".join(f"{r['basin'].capitalize()}: n={r['n']}, MAE {r['MAE']:.3f}" for r in res["per_basin"])
    pct = (f"Mean absolute percentage error {res['MAPE_pct']:.0f}% over the {res['n_nonzero_observed']} cells whose observed rate is not zero "
           f"(percentage error is undefined where the observation is 0)." if res["MAPE_pct"] is not None else "")
    st.caption(f"Dashed line: 1:1 (perfect agreement). n = {res['n']} cells with both a prediction and an observation; mean absolute error "
               f"{res['MAE']:.3f} m/yr on all {res['n']} cells. {per}. {pct} The plot shows a fixed random subset of {res['n_plotted']} points "
               f"for speed; the numbers use all rows. This all-cell error is not comparable with the P2 table above (different cell set, "
               f"Terrebonne included). Source: {res['source']}.")
    st.caption(INDIVIDUAL_ERROR_NOTE)
    st.caption(res["caption"])


def _verdict_line(rel: str) -> str:
    try:
        return (MV.ROOT / rel).read_text(encoding="utf-8").strip().splitlines()[0]
    except (OSError, IndexError):
        return ""


def _pah_block() -> None:
    res = MV.pah_holdout()
    st.markdown("#### Soil PAH-sum decline: whole-station hold-out")
    if _unavailable(res, "PAH hold-out results"):
        return
    a, b, c = st.columns(3)
    a.metric("Baseline error (M0, no change)", f"{res['MAE_M0']:.3f}", border=True)
    b.metric("Model error (M1)", f"{res['MAE_M1']:.3f}", border=True)
    c.metric("Model minus baseline", f"{res['diff']:+.3f}", delta=f"90% interval {res['diff_lo90']:+.3f} to {res['diff_hi90']:+.3f}",
             delta_color="off", delta_arrow="off", border=True)
    st.caption(f"Error is the mean absolute error in {res['unit'].split('(')[0].strip()}; lower is better. {res['heldout_stations']} held-out stations. "
               f"The 90% prediction interval covered {res['pi90_coverage']:.2f} of held-out cells (reported in the plan's validation, one spill). "
               f"Source: {res['source']}. {res['scope']}")


def _f5_block() -> None:
    res = MV.f5_comparison()
    st.markdown("#### F5 process model: promotion gate failed")
    if _unavailable(res, "F5 comparison"):
        return
    df = pd.DataFrame([{"Model": "Prior (uncalibrated)", "MAE": res["prior"]}, {"Model": "Empirical decline curve", "MAE": res["empirical"]},
                       {"Model": "Calibrated process model", "MAE": res["calibrated"]}])
    bars = alt.Chart(df).mark_bar().encode(
        y=alt.Y("Model:N", sort=None, title=None, axis=alt.Axis(labelLimit=220)),
        x=alt.X("MAE:Q", title="Held-out error (MAE, lower is better)", scale=alt.Scale(domain=[0, 1])),
        color=alt.Color("Model:N", legend=None, scale=alt.Scale(domain=list(df.Model), range=[_BASELINE_COLOUR, _MODEL_COLOUR, _FAIL_COLOUR])),
        tooltip=["Model", "MAE"])
    labels = alt.Chart(df).mark_text(align="left", dx=4, color="#F4F7FA").encode(y=alt.Y("Model:N", sort=None), x="MAE:Q",
                                                                                  text=alt.Text("MAE:Q", format=".3f"))
    chart = (bars + labels).properties(height=150)
    st.altair_chart(chart, theme="streamlit", width="stretch")
    st.error(f"Held-out error {res['calibrated']:.3f} for the calibrated process model against {res['empirical']:.3f} for the empirical comparison: "
             f"it does not beat the empirical curve, so the gate failed. The process model is illustrative and does not enter the decision path.")
    st.caption(f"{res['stations']} held-out stations, {res['cells']} cells; {res['unit']}. The axis starts at zero, so the differences are small; read the labels. "
               f"Source: {res['source']}.")


def _bias_block() -> None:
    res = MV.bias_gates()
    st.markdown("#### Scenario composer: heavy-cell bias gate failed")
    if _unavailable(res, "Bias gates"):
        return
    by = {r["gate_id"]: r for r in res["rows"]}
    stages = (("R3-heavy-bias", "Before literature scaling (R3)"), ("D32-heavy-bias", "After D32 literature scaling"))
    if any(g not in by for g, _ in stages):
        st.warning("Bias gates: unavailable. The registry does not hold both the R3 and D32 heavy-bias gates.")
        return
    df = pd.DataFrame([{"Stage": label, "Pooled heavy-cell bias": by[g]["observed"], "Limit": by[g]["limit"],
                        "Result": "FAILED" if not by[g]["passed"] else "passed"} for g, label in stages])
    limit = float(df.Limit.iloc[0])
    bars = alt.Chart(df).mark_bar(color=_FAIL_COLOUR).encode(x=alt.X("Stage:N", sort=None, title=None, axis=alt.Axis(labelAngle=0, labelLimit=200)),
                                                              y=alt.Y("Pooled heavy-cell bias:Q", title="Bias, m per year"),
                                                              tooltip=list(df.columns)).properties(height=220)
    rule = alt.Chart(pd.DataFrame({"y": [limit]})).mark_rule(strokeDash=[5, 4], color=T.NEUTRAL).encode(y="y:Q")
    st.altair_chart(bars + rule, theme="streamlit", width="stretch")
    before, after = float(df["Pooled heavy-cell bias"].iloc[0]), float(df["Pooled heavy-cell bias"].iloc[1])
    verb = "reduced" if after < before else "did not reduce"
    outcome = "failed" if (df.Result == "FAILED").any() else "passed"
    st.error(f"D32 scaling {verb} the heavy-cell bias from {before:+.3f} to {after:+.3f} m/yr; the pre-specified gate is within +/-{limit:.2f} m/yr and "
             f"the D32 gate {outcome}" + (", so the composer stays experimental." if outcome == "failed" else "."))
    st.caption(f"The dashed line marks the +{limit:.2f} limit. Values and gate wording are the registry's gate records ({res['source']}); each gate cites its "
               f"findings section and summary file in the gate table of the model detail.")


def _results_tab() -> None:
    st.markdown("Charts below use result files that exist in this repository. Where a file cannot be read the block says unavailable instead "
                "of showing a substitute.")
    _edge_loss_block()
    st.divider()
    _pah_block()
    st.divider()
    _f5_block()
    st.divider()
    _bias_block()


def _uncertainty_tab() -> None:
    st.warning(MV.HEURISTIC_CONFIDENCE_NOTE)
    st.markdown("The uncertainty method and interval status recorded in the registry for each model are listed here. "
                "An interval whose status says 'not validated' must not be read as a coverage guarantee.")
    rows = [{"Model": m["title"], "Uncertainty method": m["uncertainty_method"] or MV.UNAVAILABLE,
             "Interval status": m["interval_status"] or MV.UNAVAILABLE, "Scope": m["habitat_scope"] or MV.UNAVAILABLE}
            for m in MV.sorted_inventory()]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.markdown("**Appropriate use.** A validated model may be used as a reference number inside its stated scope. An experimental model "
                "is shown with its Experimental label and does not by itself support a recommendation. Nothing on this page validates a "
                "model for another habitat, coast or spill, and no expert review has been carried out.")


# ---------------------------------------------------------------------------------------------------------------
# V6 process v3 and ML / GP benchmark (Sessions 4 to 6). Read-only; nothing here changes a registry state.

V6_TAB = "V6 process & ML benchmark"
GLANCE_TAB = "Models at a glance"
_VERDICT_TEXT = {"reference": "reference", "candidate_for_owner_promotion_review": "candidate for owner review",
                 "point_gain_fails_gates": "point gain, gates failed", "not_better_than_B_emp_fold": "not better than baseline",
                 "not_better_than_OLS_M1": "not better than baseline",
                 "bottleneck_reduced_fails_gates": "bottleneck reduced, gates failed"}
_FAILED_BADGE = ":red-badge[:material/block: Gate failed]"
_DIAG_BADGE = ":gray-badge[:material/science: Diagnostic only]"


def _verdict_text(v) -> str:
    v = str(v)
    diag = v.startswith("diagnostic")
    core = v.replace("diagnostic:", "").replace("diagnostic_", "")
    text = _VERDICT_TEXT.get(core, core.replace("_", " "))
    return f"{text} (diagnostic)" if diag else text


def _ml_frame(df: pd.DataFrame, cols: dict) -> pd.DataFrame:
    out = df[[c for c in cols if c in df.columns]].rename(columns=cols)
    for c in out.columns:
        if c == "Verdict":
            out[c] = out[c].map(_verdict_text)
        elif pd.api.types.is_float_dtype(out[c]):
            out[c] = out[c].round(3)
    return out


def _gate_summary(res: dict) -> str:
    parts = [f"{n} {_verdict_text(v)}" for v, n in sorted(res["verdicts"].items())]
    cands = res["candidates"]
    return (f"Candidates for owner review: {', '.join(cands) if cands else 'none'}. Verdicts: " + "; ".join(parts) + ".")


def _v6_process_block() -> None:
    res = MV.process_v3_gate()
    st.markdown("#### Process model v3 (burial and edge erosion): soil PAH decline")
    if _unavailable(res, "Process model v3 results"):
        return
    st.markdown(T.grade_md("experimental", "Experimental") + " " + (_FAILED_BADGE if not res["gate_pass"] else
                                                                     ":green-badge[Gate passed: eligible for owner review only]"))
    df = pd.DataFrame([{"Set": r["set"], "Model": "Empirical decline curve (B_emp_fold)" if r["model"] == "B_emp_fold" else
                        "Process v3, calibrated (P_v3c)", "Stations": r["stations"], "Cells": r["cells"], "MAE": round(r["MAE"], 4),
                        "Bias": round(r["bias"], 4), "MAE moderate": round(r["MAE_moderate"], 4), "MAE heavy": round(r["MAE_heavy"], 4),
                        "Difference vs empirical [90% interval]": "reference" if r["model"] == "B_emp_fold" else
                        f"{r['diff']:+.4f} [{r['diff_lo90']:+.4f}, {r['diff_hi90']:+.4f}]"} for r in res["rows"]])
    st.dataframe(df, hide_index=True, width="stretch")
    core = {r["model"]: r for r in res["rows"] if r["set"] == "core"}
    p, b = core["P_v3c_burial_calibrated"], core["B_emp_fold"]
    st.caption(f"Core set ({p['stations']} stations, {p['cells']} cells, heavy and moderate oiling, Louisiana): the calibrated process model "
               f"has error {p['MAE']:.4f} against {b['MAE']:.4f} for the empirical curve, and over-depletes moderately oiled stations "
               f"(moderate MAE {p['MAE_moderate']:.4f} against {b['MAE_moderate']:.4f}). Card status: {res['card_status']}; not in the "
               f"registry or the decision path. Unit: {res['unit']}. Source: {res['source']}.")


def _v6_edge_block() -> None:
    res = MV.ml_edge_loss()
    st.markdown("#### ML-T1 marsh-edge loss: leave-one-basin-out (Session 5)")
    if _unavailable(res, "ML-T1 edge-loss leaderboard"):
        return
    st.markdown(T.grade_md("experimental", "Experimental") + " " + (_FAILED_BADGE if not res["candidates"] else
                                                                     ":orange-badge[Candidate: owner review pending]"))
    st.dataframe(_ml_frame(res["table"], {"model": "Model", "family": "Family", "mae_pooled_3basin": "MAE, 3 basins",
                                          "mae_gated_pooled": "MAE, gated basins", "heavy_bias": "Heavy-cell bias",
                                          "cross_conformal_coverage": "90% coverage", "cross_conformal_winkler": "Winkler",
                                          "verdict": "Verdict"}), hide_index=True, width="stretch")
    ref = f"{res['reference_mae']:.3f}" if res["reference_mae"] is not None else MV.UNAVAILABLE
    gates = ("No model passes every gate: point gains come with heavy-cell bias or interval-gate failures. " if not res["candidates"]
             else "")
    st.caption(f"Lower is better; {res['unit']}. Baseline: {res['reference']}, MAE {ref}. {gates}{_gate_summary(res)} "
               f"Source: {res['source']}.")


def _v6_pah_block() -> None:
    res = MV.ml_pah()
    st.markdown("#### ML-T2 soil PAH decline: ML, exact GP and process hybrids (Session 6)")
    if _unavailable(res, "ML-T2 soil PAH leaderboard"):
        return
    st.markdown(T.grade_md("experimental", "Experimental") + " " + (_FAILED_BADGE if not res["candidates"] else
                                                                     ":orange-badge[Candidate: owner review pending]"))
    cols = {"model": "Model", "family": "Family", "MAE": "MAE", "bias": "Bias", "MAE_heavy": "MAE heavy",
            "MAE_moderate": "MAE moderate", "bias_moderate": "Bias moderate", "diff_hi90": "Upper 90% of difference",
            "folds_better": "Folds better", "cross_conformal_coverage": "90% coverage", "cross_conformal_winkler": "Winkler",
            "verdict": "Verdict"}
    st.markdown("**Core set (gated): heavy and moderate oiling, F5 v3 whole-station folds**")
    st.dataframe(_ml_frame(res["core"], cols), hide_index=True, width="stretch")
    ref = f"{res['reference_mae']:.4f}" if res["reference_mae"] is not None else MV.UNAVAILABLE
    core = res["core"].set_index("model")
    gp_note = ""
    if {"P_v3c_burial_calibrated", "Hybrid_Pv3_Plus_ExactGP"} <= set(core.index):
        p, h = core.loc["P_v3c_burial_calibrated"], core.loc["Hybrid_Pv3_Plus_ExactGP"]
        verb = "reduces" if h["MAE_moderate"] < p["MAE_moderate"] else "does not reduce"
        gp_note = (f" Adding an exact GP to the process model {verb} the moderate-class error ({p['MAE_moderate']:.3f} to "
                   f"{h['MAE_moderate']:.3f}).")
    st.caption(f"Lower is better; {res['unit']}. Baseline: the fold-refitted empirical decline curve (B_emp_fold), MAE {ref}. "
               f"A model passes only if it beats the baseline with a 90% station-bootstrap upper bound below zero in at least 3 of 5 "
               f"folds and also passes the bias, Winkler and per-class coverage gates.{gp_note} {_gate_summary(res)} Source: {res['source']}.")
    if not res["extended"].empty:
        with st.expander("Extended set (adds light oiling): diagnostic only"):
            st.dataframe(_ml_frame(res["extended"], cols), hide_index=True, width="stretch")
    with st.expander("Leave-one-state-out (LA, MS, AL, FL): diagnostic only"):
        if res["loso"] is None:
            st.warning(f"Leave-one-state-out diagnostic: unavailable. {res['loso_reason']} (expected in {res['loso_source']}).")
        else:
            st.markdown(_DIAG_BADGE)
            st.dataframe(_ml_frame(res["loso"], {"model": "Model", "LA": "LA", "MS": "MS", "AL": "AL", "FL": "FL",
                                                 "pooled": "Pooled"}), hide_index=True, width="stretch")
            st.caption("Station-weighted MAE by held-out state. The process model is not applicable outside Louisiana (no scenario for "
                       f"unknown or unoiled stations). Source: {res['loso_source']}.")


def _v6_beach_block() -> None:
    res = MV.ml_beach()
    st.markdown("#### ML-T3 sand-beach persistence: leave-one-state-out (Session 5)")
    if _unavailable(res, "ML-T3 sand-beach diagnostic"):
        return
    st.markdown(T.grade_md("experimental", "Experimental") + " " + _DIAG_BADGE)
    st.dataframe(_ml_frame(res["table"], {"model": "Model", "ibs": "Integrated Brier Score", "abs_diff_365_pp": "365-day error, points",
                                          "diagnostic_verdict": "Verdict"}), hide_index=True, width="stretch")
    base = f"{res['baseline_ibs']:.4f}" if res["baseline_ibs"] is not None else MV.UNAVAILABLE
    st.caption(f"{res['unit']}. The four-category baseline ({base}) "
               f"{'remains the best' if res['baseline_best'] else 'is not the best'} pooled model. Source: {res['source']}.")


def _v61_frame(rows: list, cols: dict) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    if "verdict" in df.columns:
        df["verdict"] = df["verdict"].map(lambda v: str(v).replace("diagnostic_arm:", "diagnostic:"))
    return _ml_frame(df, cols)


_V61_PAH_COLS = {"model": "Model", "MAE": "MAE", "bias": "Bias", "MAE_heavy": "MAE heavy", "bias_heavy": "Bias heavy",
                 "MAE_moderate": "MAE moderate", "bias_moderate": "Bias moderate", "diff_hi90": "Upper 90% of difference",
                 "folds_better": "Folds better", "cross_conformal_winkler": "Winkler", "verdict": "Verdict"}


def _v61_block() -> None:
    res = MV.v6_1_refinements()
    st.markdown("#### V6.1 Refinements: pre-specified follow-up of the Session 4 to 6 bottlenecks")
    if _unavailable(res, "V6.1 refinement results"):
        return
    a, b, c = res["A"], res["B"], res["C"]
    card = res["card"]
    card_badge = (f":orange-badge[:material/science: Registered as experimental card {card['model_id']}]" if card else
                  ":gray-badge[Not registered]")
    st.markdown(f"**Exp C: class-bias-centred monotone boosting (ML-T2 soil PAH).** {T.grade_md('experimental', 'Experimental')} "
                f"{card_badge}")
    st.dataframe(_v61_frame(c["rows"], _V61_PAH_COLS), hide_index=True, width="stretch")
    rows = {r["model"]: r for r in c["rows"]}
    p, ref = rows.get(c["primary"]), rows.get("B_emp_fold")
    if p and ref:
        h = c["hypotheses"].get(c["primary"], {})
        gates = h.get("gates", {})
        passed = sum(bool(v) for v in gates.values())
        st.caption(f"{c['primary']}: core MAE {p['MAE']:.4f} against {ref['MAE']:.4f} for the empirical curve, better in "
                   f"{p['folds_better']}/5 folds; heavy bias {p['bias_heavy']:+.4f}, moderate bias {p['bias_moderate']:+.4f}; Winkler "
                   f"{p['cross_conformal_winkler']:.4f} against {ref['cross_conformal_winkler']:.4f}. Gates (a) to (d): {passed} of "
                   f"{len(gates)} passed. The offset per oiling class is estimated inside each training fold only.")
    if card:
        st.caption(f"Registry state: {card['state']} (card {card['card']}). Blocking gate not passed: "
                   f"{', '.join(card['failed_gates']) or 'none'}. A post-hoc hypothesis tested on the same 61 Deepwater Horizon "
                   "stations, with no treatment variable; it is not validated and is not used by any decision or by Scenario Studio.")
    st.markdown(f"**Exp A: class-specific band and retreat geometry (process model).** {_FAILED_BADGE}")
    st.dataframe(_v61_frame(a["rows"], _V61_PAH_COLS), hide_index=True, width="stretch")
    st.caption(f"{a['primary']}: the moderate-class bottleneck is reduced (hypothesis {'holds' if a['H_A_holds'] else 'fails'}), "
               f"but point gate (a) {'passes' if a['gates'].get('a_point') else 'fails'} against the empirical curve. Verdict: "
               f"{_verdict_text(a['verdict'])}. The band-only diagnostic shows the initial band width is the bottleneck.")
    st.markdown(f"**Exp B: leave-one-training-basin-out stack (ML-T1 marsh-edge loss).** {_FAILED_BADGE}")
    st.dataframe(_v61_frame(b["rows"], {"model": "Model", "mae_pooled_3basin": "MAE, 3 basins", "heavy_bias": "Heavy-cell bias",
                                        "pooled_diff_hi90": "Upper 90% of difference", "cross_conformal_coverage": "90% coverage",
                                        "cross_conformal_winkler": "Winkler", "verdict": "Verdict"}),
                 hide_index=True, width="stretch")
    bb = b["bootstrap"]
    st.caption(f"{b['primary']}: hypothesis {'supported' if b['H_B_supported'] else 'not supported'}; MAE against the 2 km block "
               f"stack {bb['mae_diff']:+.4f} (90% block bootstrap {bb['lo90']:+.4f} to {bb['hi90']:+.4f}). Verdict: "
               f"{_verdict_text(b['verdict'])}.")
    st.caption(f"Protocol written and hashed before any score; results and limitations: {res['doc']}. Source: {res['source']}.")


def _v6_tab() -> None:
    st.info(MV.V6_NOTE)
    _v6_process_block()
    st.divider()
    _v6_edge_block()
    st.divider()
    _v6_pah_block()
    st.divider()
    _v6_beach_block()
    st.divider()
    _v61_block()
    st.caption(f"Synthesis and methods: {MV.V6_FINDINGS_DOC}. Promotion status is set only in models/registry.json; the Session 4 to "
               "6 benchmarks did not change it, and the one V6.1 card is registered as experimental.")


def render_models(embedded: bool = False) -> None:
    """The Model validation tabs. `embedded` (used inside Evidence & Confidence) skips the page header and shows the intro as a caption."""
    if embedded:
        st.caption(INTRO)
    else:
        C.section_header("Model validation", kicker="What has been demonstrated", anchor="models", description=INTRO,
                         meta="Sources: model registry, results files")
    try:
        MV.inventory()
    except Exception as exc:   # noqa: BLE001 - report an unreadable registry instead of an empty page
        st.error(f"The model registry could not be read ({type(exc).__name__}: {exc}). No validation information is shown.")
        return
    t0, t1, t2, t3, t4 = st.tabs([GLANCE_TAB, "Model inventory", "Held-out results", "Uncertainty and appropriate use",
                                  V6_TAB])
    with t0:
        OV.render_overview()
    with t1:
        _inventory_tab()
    with t2:
        _results_tab()
    with t3:
        _uncertainty_tab()
    with t4:
        _v6_tab()
