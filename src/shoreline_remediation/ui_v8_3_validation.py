"""Model validation (V8.3) view. Presentation only: every number is read by v8_3_validation_data from committed results files.

Nothing here fits or promotes a model. R^2 and RMSE on the same target and cohort are linked, so they are one piece of
evidence, not two. A model that ran is not thereby validated; the status column is an explicit mapping.
"""
from __future__ import annotations

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from . import ui_theme as T
from . import v8_3_validation_data as D

PAGE_ID = "validation_v8_3"
PAGE_LABEL = "Model validation (V8.3)"
STATE_KEYS = ("v83_source_physical", "v83_source_chemical", "v83_source_biological", "v83_cohort_physical", "v83_cohort_chemical",
              "v83_cohort_biological", "v83_model_physical", "v83_model_chemical", "v83_model_biological", "v83_groups_physical",
              "v83_groups_chemical", "v83_groups_biological", "v83_scale_chemical")
LINKED_CAPTION = ("R-squared and RMSE on the same target and cohort are linked (R-squared = 1 - SSE/SST with the held-out mean as reference) "
                  "and are not independent evidence. Negative R-squared means worse than predicting the held-out mean. "
                  "This view makes no claim of high accuracy.")
ABSOLUTE_CAPTION = ("On the absolute scale R-squared is inflated by the measured initial concentration (ln PAH at the first campaign), "
                    "which is an input, not a prediction. The change scale is the scientifically relevant one; RMSE is the same on both.")
NO_MODEL_TEXT = ("No coupled (integrated) or treatment-effect model has passed held-out validation. "
                 "See docs/V8_3_INTEGRATED_FRAMEWORK.md and docs/V8_3_RELEASE_REPORT.md.")
TAB_LABELS = ["Physical", "Chemical", "Biological", "Integrated", "Interventions"]
FOREGROUND = T.PALETTE["text"]
GRID = T.PALETTE_DERIVED["border"]


# ---- cached loaders (the only place streamlit caching is used; the data layer stays pure) -------------------------------
@st.cache_data(show_spinner=False)
def _leaderboard(pillar, source, cohort, scale):
    return D.pillar_leaderboard(pillar, source=source, cohort=cohort, scale=scale)


@st.cache_data(show_spinner=False)
def _frame(pillar, model, source, cohort, scale):
    return D.scatter_frame(pillar, model, source=source, cohort=cohort, scale=scale)


def _fmt(v, nd=3) -> str:
    return "n/a" if v is None or (isinstance(v, float) and not np.isfinite(v)) else f"{v:.{nd}f}"


def _style(chart: alt.Chart, title: str) -> alt.Chart:
    return (chart.properties(title=title, height=320)
            .configure(background=T.PALETTE["card"]).configure_view(stroke=None)
            .configure_axis(gridColor=GRID, labelColor=FOREGROUND, titleColor=FOREGROUND, domainColor=GRID, tickColor=GRID)
            .configure_title(color=FOREGROUND, anchor="start").configure_legend(labelColor=FOREGROUND, titleColor=FOREGROUND))


def _colour(kind: str) -> alt.Color:
    return alt.Color("group:N", title=kind, scale=alt.Scale(range=T.SERIES_COLOURS))


def scatter_figure(frame: pd.DataFrame, unit: str, kind: str = "group") -> alt.Chart:
    lo, hi = float(min(frame["observed"].min(), frame["predicted"].min())), float(max(frame["observed"].max(), frame["predicted"].max()))
    pts = alt.Chart(frame).mark_circle(size=28, opacity=0.6).encode(
        x=alt.X("predicted:Q", title=f"Predicted ({unit})", scale=alt.Scale(domain=[lo, hi])),
        y=alt.Y("observed:Q", title=f"Observed ({unit})", scale=alt.Scale(domain=[lo, hi])), color=_colour(kind),
        tooltip=["group", "observed", "predicted", "residual"])
    line = alt.Chart(pd.DataFrame({"x": [lo, hi], "y": [lo, hi]})).mark_line(color=T.PALETTE["highlight"], strokeDash=[6, 4]).encode(x="x:Q", y="y:Q")
    return _style(pts + line, "Observed vs predicted (held-out; dashed = 1:1 line)")


def residual_figure(frame: pd.DataFrame, unit: str, kind: str = "group") -> alt.Chart:
    pts = alt.Chart(frame).mark_circle(size=28, opacity=0.6).encode(
        x=alt.X("predicted:Q", title=f"Predicted ({unit})"), y=alt.Y("residual:Q", title=f"Residual, observed - predicted ({unit})"),
        color=_colour(kind), tooltip=["group", "observed", "predicted", "residual"])
    zero = alt.Chart(pd.DataFrame({"y": [0.0]})).mark_rule(color=T.PALETTE["highlight"], strokeDash=[6, 4]).encode(y="y:Q")
    return _style(pts + zero, "Residual vs predicted")


def histogram_figure(frame: pd.DataFrame, unit: str) -> alt.Chart:
    h = alt.Chart(frame).mark_bar(color=T.PALETTE["teal"]).encode(
        x=alt.X("residual:Q", bin=alt.Bin(maxbins=40), title=f"Residual, observed - predicted ({unit})"), y=alt.Y("count():Q", title="Count"))
    return _style(h, "Residual distribution")


def breakdown_figure(bd: pd.DataFrame, kind: str, unit: str) -> alt.Chart:
    c = alt.Chart(bd).mark_bar(color=T.PALETTE["blue"]).encode(
        x=alt.X("group:N", title=kind.capitalize(), sort=None), y=alt.Y("rmse:Q", title=f"RMSE ({unit})"), tooltip=["group", "n", "r2", "rmse", "mae", "bias"])
    return _style(c, f"Held-out RMSE by {kind}")


# ---- rendering ---------------------------------------------------------------------------------------------------------
def _unit(pillar: str, scale: str) -> str:
    return {"physical": "m/yr", "chemical": "ln PAH", "biological": "lnRR"}[pillar]


def _headline_table(lb: pd.DataFrame, pillar: str) -> pd.DataFrame:
    t = lb.copy()
    t["observations / groups"] = t["n_obs"].astype(int).astype(str) + " / " + t["n_groups"].map(lambda v: "n/a" if pd.isna(v) else str(int(v))) \
        + " " + t["group_kind"]
    t = t.rename(columns={"model": "Model", "status": "Status", "protocol": "Validation protocol", "r2": "Held-out R2", "rmse": "Held-out RMSE",
                          "mae": "MAE", "bias": "Bias (pred - obs)", "skill_rmse": "RMSE skill vs baseline", "coverage": "Interval coverage",
                          "baseline": "Baseline"})
    cols = ["Model", "Status", "Held-out R2", "Held-out RMSE", "observations / groups", "Validation protocol", "MAE", "Bias (pred - obs)",
            "RMSE skill vs baseline", "Baseline", "Interval coverage"]
    if "r2_study_weighted" in t:          # biological: study-weighted metrics are the primary benchmark statistics
        t = t.rename(columns={"Held-out R2": "Held-out R2 (observation-weighted)", "Held-out RMSE": "Held-out RMSE (observation-weighted)",
                              "r2_study_weighted": "Held-out R2 (study-weighted)", "rmse_study_weighted": "Held-out RMSE (study-weighted)"})
        cols = ["Model", "Status", "Held-out R2 (study-weighted)", "Held-out RMSE (study-weighted)", "Held-out R2 (observation-weighted)",
                "Held-out RMSE (observation-weighted)"] + cols[4:]
    return t[cols]


def _pillar_tab(pillar: str) -> None:
    st.markdown(f"**{D.PILLAR_LABELS[pillar]}** - {D.TARGETS[pillar]}")
    st.caption(f"{D.PROTOCOL_LABELS[pillar]}. Results are read from committed files; nothing is refitted here.")
    scale = "change"
    if pillar == "chemical":
        pick = st.radio("Scale", ["Change in ln PAH (default)", "Absolute ln PAH"], key="v83_scale_chemical", horizontal=True)
        scale = "change" if pick.startswith("Change") else "absolute"
        if scale == "absolute":
            st.warning(ABSOLUTE_CAPTION)
        else:
            st.caption(ABSOLUTE_CAPTION)
    c1, c2 = st.columns(2)
    sources = D.sources_for(pillar)
    source = c1.selectbox("Results set", sources, key=f"v83_source_{pillar}", format_func=D.SOURCE_LABELS.get)
    coh = D.cohorts(pillar, source)
    cohort = c2.selectbox("Cohort", list(coh), key=f"v83_cohort_{pillar}", format_func=coh.get)
    try:
        lb = _leaderboard(pillar, source, cohort, scale)
    except D.ValidationDataUnavailable as exc:
        st.warning(f"Unavailable: {exc}")
        return
    if lb.empty:
        st.info("Unavailable: the results file has no rows for this cohort.")
        return
    if source == D.VALIDATION and pillar == "physical":
        st.caption("Eight models are re-runs whose predictions differ slightly from the frozen benchmark (library versions); "
                   "see results/v8_3_validation/erosion/README.md.")
    if source == D.EXPERIMENTS:
        st.caption("V8.3 experiment arms are research results. None is promoted; a higher number here is not a validation.")
    st.dataframe(_headline_table(lb, pillar), hide_index=True, width="stretch",
                 column_config={c: st.column_config.NumberColumn(format="%.3f") for c in
                                ["Held-out R2", "Held-out RMSE", "MAE", "Bias (pred - obs)", "RMSE skill vs baseline", "Interval coverage"]})
    st.caption(LINKED_CAPTION)
    models = list(lb["model"])
    model = st.selectbox("Model to inspect", models, key=f"v83_model_{pillar}",
                         format_func=lambda m: f"{m}  [{D.model_status(pillar, source, m)}]")
    try:
        frame = _frame(pillar, model, source, cohort, scale)
    except D.ValidationDataUnavailable as exc:
        st.warning(f"Prediction-level data unavailable for this model: {exc}")
        return
    if frame.empty:
        st.info("This model has no held-out predictions in this cohort.")
        return
    opts = D.group_options(frame)
    kind = D.GROUP_KIND[pillar]
    sel = st.multiselect(f"Filter by {kind}", opts, default=[], key=f"v83_groups_{pillar}", placeholder="All")
    fr = D.filter_groups(frame, sel)
    if fr.empty:
        st.info("No held-out observations for this selection.")
        return
    m = D.frame_metrics(fr)
    st.markdown(f"**{model}**  -  status: {D.model_status(pillar, source, model)}  -  {D.PROTOCOL_LABELS[pillar]}")
    a, b, c, d = st.columns(4)
    a.metric("Held-out R2", _fmt(m.get("r2")))
    b.metric(f"Held-out RMSE ({_unit(pillar, scale)})", _fmt(m.get("rmse")))
    c.metric("Observations", str(m["n"]))
    d.metric(f"{kind.capitalize()} groups", str(m["n_groups"]))
    e, f, g, h = st.columns(4)
    e.metric("MAE", _fmt(m.get("mae")))
    f.metric("Bias (pred - obs)", _fmt(m.get("bias")))
    g.metric("RMSE skill vs baseline", _fmt(m.get("skill_rmse")), help=f"Baseline: {D.BASELINE_LABELS[(pillar, source)]}")
    h.metric("Interval coverage", _fmt(m.get("coverage")) if m.get("coverage") is not None else "n/a",
             help="Nominal 90 percent where the file has interval bounds; otherwise no interval is available.")
    if sel:
        st.caption("Metrics above are for the filtered subset only; R2 uses the subset's own mean.")
    unit = _unit(pillar, scale)
    p1, p2 = st.columns(2)
    p1.altair_chart(scatter_figure(fr, unit, kind), width="stretch")
    p2.altair_chart(residual_figure(fr, unit, kind), width="stretch")
    p3, p4 = st.columns(2)
    p3.altair_chart(histogram_figure(fr, unit), width="stretch")
    bd = D.group_breakdown(fr)
    p4.altair_chart(breakdown_figure(bd, kind, unit), width="stretch")
    with st.expander(f"Breakdown by {kind} (table)"):
        st.dataframe(bd, hide_index=True, width="stretch")
        st.caption("Per-group R2 uses each group's own mean and is unstable for small groups.")
    _extras(pillar, source)


def _extras(pillar: str, source: str) -> None:
    try:
        if pillar == "physical" and source == D.VALIDATION:
            with st.expander("R2 difference vs OLS_M1 (paired block bootstrap, 90 percent interval)"):
                st.dataframe(D.r2_diff_vs_ols(), hide_index=True, width="stretch")
        if pillar == "physical" and source == D.EXPERIMENTS:
            with st.expander("Pre-specified gate results (research arms)"):
                st.dataframe(D.physical_gates(), hide_index=True, width="stretch")
        if pillar == "chemical":
            with st.expander("Later intervals (regression to the mean check)", expanded=True):
                st.caption("Intervals that do not start at the first campaign. Scores are on the change scale; compare with the first-campaign table above.")
                st.dataframe(D.later_interval_table(), hide_index=True, width="stretch")
                try:
                    r = D.rtm_diagnostic()
                    st.caption("Regression-to-the-mean slope of change on initial ln PAH (90 percent interval): "
                               f"intervals from t0 {r['intervals_from_t0']['slope_rate_per_ln_pah0']:.3f} "
                               f"[{r['intervals_from_t0']['slope_lo90']:.3f}, {r['intervals_from_t0']['slope_hi90']:.3f}]; "
                               f"later intervals {r['later_intervals_without_t0']['slope_rate_per_ln_pah0']:.3f} "
                               f"[{r['later_intervals_without_t0']['slope_lo90']:.3f}, {r['later_intervals_without_t0']['slope_hi90']:.3f}].")
                except (D.ValidationDataUnavailable, KeyError) as exc:
                    st.info(f"Diagnostic unavailable: {exc}")
    except D.ValidationDataUnavailable as exc:
        st.info(f"Unavailable: {exc}")


def render_validation_v8_3() -> None:
    """Draw the page (read-only)."""
    st.subheader(PAGE_LABEL)
    st.warning("Held-out results read from committed files. Running a model is not validating it: only edge_loss_v1 and "
               "pah_decline_v1 are validated, within Deepwater Horizon scope; V8.3 experiments are research and are not promoted. "
               "A forecast here is not a recommendation.")
    tabs = st.tabs(TAB_LABELS)
    for i, pillar in enumerate(D.PILLARS):
        with tabs[i]:
            _pillar_tab(pillar)
    for i in (3, 4):
        with tabs[i]:
            st.info(NO_MODEL_TEXT)
