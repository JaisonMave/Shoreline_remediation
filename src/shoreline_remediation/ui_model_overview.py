"""Models at a glance: the first tab of the Model validation page. Presentation only.

Every number comes from model_scorecard (which reads the result files and model cards); the registry stays the only
source of a model's state. Nothing here promotes a model or recomputes a metric.

Colours (validated for the dark surface with the dataviz palette checker): the model is teal, a second candidate blue,
a third amber; every baseline is the neutral grey, so the reference always reads as the reference. Improvement bars use
teal for "better than the baseline" and amber for "worse", and always carry a +/- label, so colour is never alone.
"""
from __future__ import annotations

from html import escape

import altair as alt
import pandas as pd
import streamlit as st

from . import model_scorecard as S
from . import ui_theme as T

STATE_KEYS = ("mv_glance_model",)

BETTER, WORSE = "#1F9E8D", "#C98F26"
MODEL, OTHER_A, OTHER_B = "#1F9E8D", "#4A7FD8", "#C98F26"
BASELINE = T.NEUTRAL
TEXT = "#F4F7FA"
MUTED = "#A6B2C2"

GROUP_BADGE = {S.GROUP_VALIDATED: T.grade_md("validated", "Validated (within scope)"),
               S.GROUP_EXPERIMENTAL: T.grade_md("experimental", "Experimental"),
               S.GROUP_RESEARCH: ":gray-badge[:material/science: Research model, not registered]",
               S.GROUP_EXTERNAL: ":blue-badge[:material/travel_explore: External check, not a validation]"}


def _series_colours(series: list) -> list:
    """Baseline grey; the first series named Model teal; a second Model series amber; any other series blue. Every bar
    is also named on the axis, so colour is never the only cue."""
    out, n_model = [], 0
    for s in series:
        if s.startswith("Baseline"):
            out.append(BASELINE)
        elif s.startswith("Model"):
            out.append(MODEL if n_model == 0 else OTHER_B)
            n_model += 1
        else:
            out.append(OTHER_A)
    return out


# ---------------------------------------------------------------------------------------------------------------
# Reading guide and headline numbers

def _reading_guide() -> None:
    cols = st.columns(len(S.READING_GUIDE))
    for col, (term, text) in zip(cols, S.READING_GUIDE):
        with col.container(border=True):
            st.markdown(f"**{term}**")
            st.caption(text)


def _headline(skill: pd.DataFrame) -> None:
    recs = [r for r in S.records() if r.get("available")]
    ids = {r["model_id"] for r in recs if r["group"] != S.GROUP_EXTERNAL}
    validated = {r["model_id"] for r in recs if r["group"] == S.GROUP_VALIDATED}
    scored = skill[skill.Group != S.GROUP_EXTERNAL]
    better = int((scored["Improvement (%)"] > 0).sum())
    demonstrated = int((scored["CI low"].notna() & (scored["CI low"] > 0)).sum())
    a, b, c, d = st.columns(4)
    a.metric("Models", len(ids), help="Registered models and cards, plus process_model_v3 (not registered). "
                                                "The MPX-1.0 external check reuses two of them.", border=True)
    b.metric("Validated within scope", len(validated), help="Registry state; both are one-spill, one-region models.",
             border=True)
    c.metric("Beat their baseline", f"{better} of {len(scored)}",
             help="Each model, or each outcome of a model, scored on held-out data against its own baseline.",
             border=True)
    d.metric("Gain proven (90% interval)", f"{demonstrated} of {int(scored['CI low'].notna().sum())}",
             help="Results whose 90% interval of the gain lies wholly above zero, out of the results that report "
                  "such an interval.", border=True)


# ---------------------------------------------------------------------------------------------------------------
# Improvement chart

def pct_label(v: float) -> str:
    """+8.5%; values that would round to 0.0 keep two decimals (e.g. -0.02%) so the sign is never lost."""
    return f"{v:+.2f}%" if abs(v) < 0.05 else f"{v:+.1f}%"


def improvement_chart(df: pd.DataFrame, label_col: str = "Model", facet: str | None = "Group",
                      facet_order: tuple = S.GROUP_ORDER, sort_by_value: bool = False) -> alt.Chart:
    """Horizontal diverging bars of improvement over the baseline, with 90% intervals where reported."""
    d = df.copy()
    d["Label"] = d["Improvement (%)"].map(pct_label)
    has_ci = "CI low" in d.columns
    if has_ci:
        d["Label x"] = [max(v, h) if v >= 0 else min(v, lo) if pd.notna(lo) else v
                        for v, lo, h in zip(d["Improvement (%)"], d["CI low"].fillna(d["Improvement (%)"]),
                                            d["CI high"].fillna(d["Improvement (%)"]))]
    else:
        d["Label x"] = d["Improvement (%)"]
    d["Align"] = d["Improvement (%)"].map(lambda v: "left" if v >= 0 else "right")
    order = list(dict.fromkeys(d[label_col]))
    lo = min(-10.0, float(d[["Label x", "Improvement (%)"]].min().min()) - 12)
    hi = max(10.0, float(d[["Label x", "Improvement (%)"]].max().max()) + 12)
    x = alt.X("Improvement (%):Q", title="Held-out error compared with the baseline: % better (right) or worse (left)",
              scale=alt.Scale(domain=[lo, hi], nice=False), axis=alt.Axis(grid=True, gridOpacity=0.15, format="+d"))
    sort = alt.EncodingSortField("Improvement (%)", op="max", order="descending") if sort_by_value else order
    y = alt.Y(f"{label_col}:N", sort=sort, title=None, axis=alt.Axis(labelLimit=320, labelFontSize=12))
    tips = [c for c in (label_col, "Group", "Task", "Family", "Improvement (%)", "CI low", "CI high", "Model error",
                        "Baseline error", "MAE", "Reference MAE", "Score", "Unit", "Baseline", "Held-out data", "Test",
                        "Passed all gates") if c in d.columns]
    base = alt.Chart(d)
    bars = base.mark_bar(cornerRadiusEnd=4, height={"band": 0.62}).encode(
        y=y, x=x, color=alt.Color("Direction:N", scale=alt.Scale(domain=["Better than baseline", "Worse than baseline"],
                                                                range=[BETTER, WORSE]),
                                  legend=alt.Legend(orient="top", title=None)), tooltip=tips)
    layers = [bars]
    if has_ci:
        layers.append(base.transform_filter("isValid(datum['CI low'])").mark_rule(color=TEXT, strokeWidth=1.5,
                                                                                   opacity=0.75).encode(
            y=y, x="CI low:Q", x2="CI high:Q", tooltip=tips))
    for align, dx in (("left", 6), ("right", -6)):
        layers.append(base.transform_filter(f"datum.Align == '{align}'").mark_text(
            align=align, dx=dx, color=TEXT, fontSize=12, fontWeight=600).encode(y=y, x="Label x:Q", text="Label:N"))
    zero = base.mark_rule(color=MUTED, strokeWidth=1.5).encode(x=alt.datum(0))
    chart = alt.layer(*layers, zero).properties(height=alt.Step(30), width=620)
    if facet:
        present = [g for g in facet_order if g in set(d[facet])]
        chart = alt.layer(*layers, zero, data=d).properties(height=alt.Step(30), width=620).facet(
            row=alt.Row(f"{facet}:N", sort=present, title=None,
                        header=alt.Header(labelAngle=0, labelAlign="left", labelAnchor="start", labelOrient="top",
                                          labelFontSize=14, labelFontWeight=600, labelColor=TEXT, labelPadding=6)),
            spacing=18).resolve_scale(y="independent")
    return chart.configure_view(stroke=None)


def _improvement_section(skill: pd.DataFrame) -> None:
    st.markdown("#### How much each model beats its simplest baseline on data it never saw")
    if skill.empty:
        st.warning("No scored results could be read.")
        return
    st.altair_chart(improvement_chart(skill), theme="streamlit")
    st.caption("Each bar is (baseline error - model error) / baseline error, on held-out data only. White lines: 90% "
               "interval of that difference where the study reports one; a line that crosses 0 means no demonstrated "
               "gain. Scores differ by model (mean absolute error, integrated Brier score or Winkler score; hover for "
               "the values and units), so compare each bar with 0, not bars with each other. The scenario composer is "
               "not shown: it was tested on bias, not against a baseline error.")
    st.info(S.VALIDATION_NOTE)


# ---------------------------------------------------------------------------------------------------------------
# Models table

_TABLE_CONFIG = {
    "Model": st.column_config.TextColumn("Model", pinned=True, width="medium"),
    "Status": st.column_config.TextColumn("Status", width="small"),
    "Predicts": st.column_config.TextColumn("What it predicts", width="large"),
    "Method": st.column_config.TextColumn("Method", width="large"),
    "Trained on": st.column_config.TextColumn("Data used to train it", width="large"),
    "How it was tested": st.column_config.TextColumn("How it was tested", width="large"),
    "Held-out data": st.column_config.TextColumn("Held-out test data", width="medium"),
    "Error: model vs baseline": st.column_config.TextColumn("Error: model vs baseline", width="large"),
    "Improvement (%)": st.column_config.NumberColumn("Better than baseline", format="%+.1f%%", width="small",
                                                     help="(baseline error - model error) / baseline error"),
    "Improvement, 90% interval": st.column_config.TextColumn("90% interval of the gain", width="small"),
    "90% range coverage": st.column_config.TextColumn("90% range coverage", width="medium",
                                                      help="Share of held-out observations inside the 90% range"),
    "Verdict": st.column_config.TextColumn("Verdict", width="large"),
    "Source": st.column_config.TextColumn("Source file", width="medium"),
}


_GROUP_CHIP = {S.GROUP_VALIDATED: ("Validated (within scope)", "#1F9E8D"), S.GROUP_EXPERIMENTAL: ("Experimental", "#C98F26"),
               S.GROUP_RESEARCH: ("Research, not registered", "#6B7280"), S.GROUP_EXTERNAL: ("External check", "#4A7FD8")}
TABLE_CSS = """<style>
.mv-table{width:100%;table-layout:fixed;border-collapse:separate;border-spacing:0;font-size:0.84rem;line-height:1.38;}
.mv-table td,.mv-table th{overflow-wrap:anywhere;}
.mv-table th{position:sticky;top:0;background:#111A29;color:#A6B2C2;text-align:left;font-weight:600;padding:10px 12px;
 border-bottom:1px solid #2A3A52;font-size:0.78rem;text-transform:uppercase;letter-spacing:0.04em;}
.mv-table td{vertical-align:top;padding:12px;border-bottom:1px solid #1E2B40;color:#F4F7FA;}
.mv-table tr:hover td{background:#132034;}
.mv-table .mv-name{font-weight:600;font-size:0.95rem;margin-bottom:6px;}
.mv-table .mv-chip{display:inline-block;padding:1px 8px;border-radius:999px;font-size:0.72rem;font-weight:600;
 border:1px solid;margin-bottom:4px;}
.mv-table .mv-muted{color:#A6B2C2;font-size:0.8rem;}
.mv-table .mv-gain{display:inline-block;font-weight:700;font-size:0.95rem;padding:1px 8px;border-radius:6px;margin-bottom:4px;}
.mv-wrap{max-height:900px;overflow:auto;border:1px solid #1E2B40;border-radius:12px;}
</style>"""


def _cell(text: str) -> str:
    return escape(str(text))


def table_html(t: pd.DataFrame) -> str:
    """The models table as a wrapped HTML table (all text escaped)."""
    rows = []
    for _, r in t.iterrows():
        label, colour = _GROUP_CHIP.get(r["Status"], (r["Status"], MUTED))
        gain = r["Improvement (%)"]
        if pd.isna(gain):
            gain_html = ""
        else:
            gcol = BETTER if gain > 0 else WORSE
            gain_html = (f'<span class="mv-gain" style="background:{gcol}26;color:{TEXT};border:1px solid {gcol}">'
                         f'{escape(pct_label(gain))} vs baseline</span><br>')
        ci = (f'<div class="mv-muted">90% interval of the gain: {_cell(r["Improvement, 90% interval"])}</div>'
              if r["Improvement, 90% interval"] else "")
        cov = f'<div class="mv-muted">90% range coverage: {_cell(r["90% range coverage"])}</div>'
        rows.append(
            "<tr>"
            f'<td><div class="mv-name">{_cell(r["Model"])}</div>'
            f'<span class="mv-chip" style="color:{colour};border-color:{colour}">{_cell(label)}</span></td>'
            f'<td>{_cell(r["Predicts"])}<div class="mv-muted" style="margin-top:6px">'
            f'{_cell(r["Method"])}</div></td>'
            f'<td>{_cell(r["Trained on"])}</td>'
            f'<td>{_cell(r["How it was tested"])}<div class="mv-muted" style="margin-top:6px">'
            f'Held-out data: {_cell(r["Held-out data"])}</div></td>'
            f'<td>{gain_html}<div>{_cell(r["Error: model vs baseline"])}</div>{ci}{cov}</td>'
            f'<td>{_cell(r["Verdict"])}<div class="mv-muted" style="margin-top:6px">'
            f'Source: {_cell(r["Source"])}</div></td>'
            "</tr>")
    head = ("<tr><th>Model</th><th>What it predicts and how</th><th>Data used to train it</th><th>How it was tested</th>"
            "<th>Held-out result</th><th>Verdict</th></tr>")
    cols = "".join(f'<col style="width:{w}%">' for w in (14, 18, 16, 17, 17, 18))
    return (TABLE_CSS + '<div class="mv-wrap"><table class="mv-table"><colgroup>' + cols + "</colgroup><thead>" + head
            + "</thead><tbody>"
            + "".join(rows) + "</tbody></table></div>")


def _table_section() -> None:
    st.markdown("#### Models table")
    t = S.table()
    if t.empty:
        st.warning("The models table could not be built.")
        return
    st.markdown(table_html(t), unsafe_allow_html=True)
    st.caption("One row per model, or per outcome where a model was scored on several, so no outcome is hidden. Status "
               "comes from models/registry.json only. Scroll inside the table to see every row.")
    with st.expander("Sortable table with every column"):
        st.dataframe(t, hide_index=True, column_config=_TABLE_CONFIG, width="stretch")
    st.download_button("Download the models table (CSV)", t.to_csv(index=False).encode("utf-8"),
                       file_name="models_table.csv", mime="text/csv", key="mv_glance_download")
    missing = S.unavailable()
    if missing:
        st.warning("Not shown because a source file could not be read: " +
                   "; ".join(f"{m['reason']}" for m in missing))


# ---------------------------------------------------------------------------------------------------------------
# One model in detail

def detail_chart(r: dict, width: int | None = None) -> alt.Chart:
    """Per-model breakdown. Each bar is labelled with its series name on the axis (baseline grey, model teal), one
    panel per group; coverage results are drawn as dots against the 0.80-0.97 gate band."""
    d = r["detail"].copy()
    series = list(dict.fromkeys(d["Series"]))
    groups = list(dict.fromkeys(d["Group"]))
    coverage = r.get("detail_kind") == "coverage"
    own_scale = r.get("detail_kind") == "own_scale"  # outcomes in different units: one x scale per panel
    d["Text"] = d["Value"].map(lambda v: f"{v:.3f}" if coverage else (f"{v:.4f}" if abs(v) < 0.1 else f"{v:.3f}"))
    domain = [0.6, 1.04] if coverage else [0, float(d["Value"].max()) * 1.2]
    if width is None:  # fit the plot and its axis labels inside the card's right-hand column (~540 px)
        longest = max(len(str(v)) for v in (d["Group"] if coverage else d["Series"]))
        width = int(max(220, min(400, 500 - 6.6 * longest)))
    scale = alt.Scale(zero=True, nice=True) if own_scale else alt.Scale(domain=domain, nice=False, zero=not coverage)
    x = alt.X("Value:Q", title=r["detail_unit"], scale=scale,
              axis=alt.Axis(grid=True, gridOpacity=0.15))
    colour = alt.Color("Series:N", scale=alt.Scale(domain=series, range=_series_colours(series)), legend=None)
    tips = ["Group", "Series", alt.Tooltip("Value:Q", format=".4f")]
    if coverage:
        y = alt.Y("Group:N", sort=groups, title=None, axis=alt.Axis(labelLimit=240, labelFontSize=12))
        band = alt.Chart(pd.DataFrame({"a": [0.80], "b": [0.97]})).mark_rect(color=BETTER, opacity=0.14).encode(
            x=alt.X("a:Q", scale=alt.Scale(domain=domain, nice=False, zero=False)), x2="b:Q")
        line = alt.Chart(pd.DataFrame({"v": [0.90]})).mark_rule(color=MUTED, strokeDash=[5, 4]).encode(x="v:Q")
        dots = alt.Chart(d).mark_circle(size=110, opacity=1, stroke="#080D17", strokeWidth=2).encode(
            y=y, x=x, color=alt.condition("datum.Value < 0.8 || datum.Value > 0.97", alt.value(WORSE), alt.value(BETTER)),
            tooltip=tips)
        text = alt.Chart(d).mark_text(align="left", dx=9, color=TEXT, fontSize=11).encode(y=y, x="Value:Q", text="Text:N")
        return alt.layer(band, line, dots, text).properties(height=alt.Step(22), width=width).configure_view(stroke=None)
    y = alt.Y("Series:N", sort=series, title=None, axis=alt.Axis(labelLimit=230, labelFontSize=12))
    bars = alt.Chart().mark_bar(cornerRadiusEnd=4, height={"band": 0.7}).encode(y=y, x=x, color=colour, tooltip=tips)
    text = alt.Chart().mark_text(align="left", dx=5, color=TEXT, fontSize=11).encode(y=y, x="Value:Q", text="Text:N")
    layered = alt.layer(bars, text, data=d).properties(height=alt.Step(26), width=width)
    if len(groups) == 1:
        return layered.properties(title=alt.TitleParams(groups[0], anchor="start", fontSize=13, color=TEXT)
                                  ).configure_view(stroke=None)
    return layered.facet(row=alt.Row("Group:N", sort=groups, title=None, header=alt.Header(
        labelAngle=0, labelAlign="left", labelAnchor="start", labelOrient="top", labelFontSize=13,
        labelFontWeight=600, labelColor=TEXT, labelPadding=4)), spacing=10).resolve_scale(
        y="independent", x="independent" if own_scale else "shared").configure_view(stroke=None)


def _fmt(v: float) -> str:
    return f"{v:.4f}" if abs(v) < 0.1 else f"{v:.3f}"


def _verdict_box(r: dict) -> None:
    text = f"**Verdict.** {r['verdict']}"
    if r["group"] == S.GROUP_VALIDATED:
        st.success(text)
    elif r["group"] == S.GROUP_EXTERNAL:
        st.info(text)
    elif r.get("improvement_pct") is not None and r["improvement_pct"] > 0:
        st.warning(text)
    else:
        st.error(text)


def _model_card(r: dict) -> None:
    with st.container(border=True):
        st.markdown(GROUP_BADGE.get(r["group"], r["group"]) + f"  \n#### {r['label']}")
        if r["metric"] == "bias":
            a, b = st.columns(2)
            a.metric("Heavy-cell bias", f"{r['bias']:+.3f} {r['unit']}", border=True)
            b.metric("Allowed range", f"+/-{r['bias_limit']:.2f} {r['unit']}", border=True)
        else:
            name = S.METRIC_TEXT[r["metric"]][0]
            a, b, c, d = st.columns(4)
            a.metric("Model error", _fmt(r["model_score"]), help=f"{name}, {r['unit']}. Lower is better.", border=True)
            b.metric("Baseline error", _fmt(r["baseline_score"]), help=f"Baseline: {r['baseline_name']}. {name}, "
                     f"{r['unit']}.", border=True)
            ci = r.get("improvement_ci90")
            c.metric("Better than baseline", pct_label(r["improvement_pct"]),
                     delta=None if ci is None else f"90%: {ci[0]:+.1f}% to {ci[1]:+.1f}%", delta_color="off",
                     delta_arrow="off", border=True)
            d.metric("90% range coverage", "not scored" if r["coverage90"] is None else f"{r['coverage90']:.2f}",
                     help=r["coverage_note"] or "No interval was scored for this result. The target is 0.90.",
                     border=True)
            st.caption(f"{name}: {S.METRIC_TEXT[r['metric']][1]} Unit: {r['unit']}. Baseline: {r['baseline_name']}."
                       + (f" Coverage: {r['coverage_note']}." if r["coverage_note"] else ""))
        left, right = st.columns([5, 6], gap="large")
        with left:
            st.markdown(f"**What it predicts.** {r['predicts']}")
            st.markdown(f"**Method.** {r['method']}")
            st.markdown(f"**Data used to train it.** {r['trained_on']}")
            st.markdown(f"**How it was tested.** {r['tested_by']} Held-out data: {r['n_test']}.")
        with right:
            if r.get("detail") is not None and not r["detail"].empty:
                st.altair_chart(detail_chart(r), theme="streamlit")
                st.caption(r.get("detail_caption", ""))
            else:
                st.caption("No per-group breakdown is stored for this result.")
        _verdict_box(r)
        st.caption(f"Registry state: {r['state']}. Source: {r['source']}.")


def _detail_section() -> None:
    st.markdown("#### Model by model")
    recs = [r for r in S.records() if r.get("available")]
    labels = [r["label"] for r in recs]
    if st.session_state.get("mv_glance_model") not in labels:
        st.session_state.pop("mv_glance_model", None)
    pick = st.selectbox("Choose a model", labels, key="mv_glance_model", index=0,
                        format_func=lambda s: f"{s}  ({next(r['group'] for r in recs if r['label'] == s)})")
    _model_card(next(r for r in recs if r["label"] == pick))


# ---------------------------------------------------------------------------------------------------------------
# Machine-learning benchmark

def _benchmark_section() -> None:
    st.markdown("#### V6 machine-learning and Gaussian-process benchmarks")
    b = S.benchmark_frame()
    if b.empty:
        st.warning("The V6 benchmark leaderboards could not be read.")
        return
    b = b.sort_values(["Task", "Improvement (%)"], ascending=[True, False]).reset_index(drop=True)
    b["Direction"] = b["Improvement (%)"].map(lambda v: "Better than baseline" if v > 0 else "Worse than baseline")
    b["Group"] = b["Task"]
    st.altair_chart(improvement_chart(b, facet="Task", facet_order=tuple(dict.fromkeys(b["Task"])), sort_by_value=True),
                    theme="streamlit")
    passed = b[b["Passed all gates"]]
    refs = int(b["Model"].isin(list(S.BENCHMARK_BASELINE_NAMES.values()) + ["P_v3c_burial_calibrated"]).sum())
    st.caption(f"{len(b) - refs} candidate models plus {refs} reference rows (no-predictor or no-change baselines and "
               f"process_model_v3) on two tasks, each scored with whole basins or whole stations held out; every tuned "
               f"setting was chosen inside the training folds. The 0 line is the existing model's form refitted inside "
               f"each training fold (edge_loss_v1's regression; the empirical first-order PAH decline curve). "
               f"{'No model passed every pre-specified gate' if passed.empty else 'Passed every gate: ' + ', '.join(passed.Model)}"
               " (point gain, bias, interval score and per-group coverage), so none was promoted. The later V6.1 "
               "class-centred boosting model is the experimental card 'Soil PAH: monotone boosting' above. Sources: "
               "results/ml_benchmarks/edge_loss_leaderboard.csv and pah_hybrid_leaderboard.csv.")


def render_overview() -> None:
    st.markdown("Every model worked on so far: what it predicts, the data it was trained on, how it was tested, and how "
                "its error on held-out data compares with the simplest baseline. Numbers are read from the result "
                "files and model cards in this repository.")
    _reading_guide()
    skill = S.skill_frame()
    _headline(skill)
    st.divider()
    _improvement_section(skill)
    st.divider()
    _table_section()
    st.divider()
    _detail_section()
    st.divider()
    _benchmark_section()
