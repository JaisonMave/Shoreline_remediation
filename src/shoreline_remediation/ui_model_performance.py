"""Model performance transparency page (V8.2 WP13). Presentation only.

Every number comes from model_performance (which reads committed artifacts and records the source path); the registry
stays the only source of status. Baselines are shown beside models only inside one comparable group (same predicted
quantity, metric, unit and held-out set). Nothing here promotes a model or recomputes a metric.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from . import model_performance as P

KEY_MODEL = "mp_model"
KEY_SHOW_SUB = "mp_subgroups"
STATE_KEYS = (KEY_MODEL, KEY_SHOW_SUB)

STATUS_NOTE = {
    "validated": "Validated by the registry: within the stated scope only (never a forecast guarantee elsewhere).",
    "experimental": "Experimental: it runs, but the registry does not call it validated. Do not read its numbers as validation.",
}


def _label(e: dict) -> str:
    return f"{e['title']}  [{e['status']}]"


def _metric_frame(ms: list, with_sub: bool) -> pd.DataFrame:
    rows = []
    for m in ms:
        if m["subgroup"] and not with_sub:
            continue
        rows.append({"Evaluation set": m["evaluation_set"], "Subgroup": m["subgroup"] or "all held-out",
                     "Metric": m["metric"], "Role": m["role"].replace("_", " "), "Series": m["label"],
                     "Value": P.fmt(m["value"], 4), "Unit": m["unit"],
                     "Independent units": (f"{m['n_independent']} {m['n_independent_kind']}" if m["n_independent"] is not None
                                           else P.NOT_REPORTED),
                     "Rows": P.fmt(m["n_rows"], 0) if m["n_rows"] is not None else P.NOT_REPORTED,
                     "Design": m["design"], "Source": m["source"]})
    return pd.DataFrame(rows)


def _header(e: dict) -> None:
    st.subheader(e["title"])
    st.markdown(f"**Status (registry):** `{e['status']}`. {STATUS_NOTE.get(e['status'].split(' ')[0], '')}")
    st.caption(f"Status source: {e['status_source']}. Evidence grade: {e['evidence_grade']}")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Purpose**")
        st.write(e["purpose"] or P.NOT_REPORTED)
        st.markdown("**Applicability**")
        st.write(f"Habitat: {e['habitat_scope'] or P.NOT_REPORTED}")
        st.write(f"Geography: {e['geographic_scope'] or P.NOT_REPORTED}")
    with c2:
        st.markdown("**Training geography and data**")
        st.write(e["training_data"] or P.NOT_REPORTED)
        st.markdown("**Evaluation geography and data**")
        st.write(e["validation_data"] or P.NOT_REPORTED)
        st.markdown("**Design**")
        st.write(e["design"] or P.NOT_REPORTED)


def _metrics(e: dict) -> None:
    st.markdown("### Reported metrics")
    if not e["metrics"]:
        st.info("No numeric metrics for this model were read from the committed artifacts in this view. "
                "Nothing is estimated in their place.")
    else:
        with_sub = st.toggle("Include subgroup rows (basin, oiling class)", value=True, key=KEY_SHOW_SUB)
        df = _metric_frame(e["metrics"], with_sub)
        st.dataframe(df, hide_index=True, use_container_width=True)
        st.caption("Each value is read from the file in the Source column; rows are never recomputed. Series with "
                   "different units, quantities or evaluation sets are not comparable and appear in separate groups below.")
    if e["not_reported"]:
        st.caption("Not reported in the artifacts read here: " + ", ".join(e["not_reported"]) + ".")
    st.markdown("**Baseline (registry text):** " + (e["baseline_text"] or P.NOT_REPORTED))
    st.markdown("**Interval method:** " + (e["interval_method"] or P.NOT_REPORTED))
    st.markdown("**Interval status:** " + (e["interval_status"] or P.NOT_REPORTED))


def _comparisons(e: dict) -> None:
    st.markdown("### Model against baseline (same quantity, metric, unit and held-out set only)")
    groups = P.comparable_groups(e["metrics"])
    shown = 0
    for g in groups:
        series = [m for m in g["metrics"] if m["role"] in ("model", "baseline") and not m["subgroup"]]
        if {m["role"] for m in series} != {"model", "baseline"}:
            continue
        shown += 1
        with st.expander(f"{g['metric']}, {g['quantity']} ({g['unit']}); {g['evaluation_set']}"):
            st.dataframe(pd.DataFrame([{"Series": m["label"], g["metric"]: m["value"], "Unit": m["unit"], "Source": m["source"]}
                                       for m in series]), hide_index=True, use_container_width=True)
            if g["metric"] == "MAE":
                st.caption("Lower is better. A smaller error than the baseline is necessary, not sufficient, for validation.")
    if not shown:
        st.caption("No model-against-baseline pair is available for this model in the artifacts read.")
    st.caption("Comparisons across different models appear in the cross-model view only when they share one group.")


def _alternatives(e: dict) -> None:
    st.markdown("### Failed or not-adopted alternatives")
    alts = e["failed_alternatives"]
    if alts:
        st.dataframe(pd.DataFrame([{"Alternative": a["name"], "Family": a["family"], "MAE": a["value"], "Unit": a["unit"],
                                    "Evaluation set": a["evaluation_set"], "Gate result": a["gate_result"],
                                    "Reason": a["gate_reason"] or P.NOT_REPORTED, "Source": a["source"]} for a in alts]),
                     hide_index=True, use_container_width=True)
    for r in e["related_not_adopted"]:
        st.markdown(f"**{r['title']}** (`{r['model_id']}`, {r['state']}): {r['evidence_grade']}")
        st.dataframe(pd.DataFrame([{"Gate": g["gate_id"], "Passed": g["passed"], "Rule": g["description"],
                                    "Source": g["source"]} for g in r["gates"]]), hide_index=True, use_container_width=True)
    if not alts and not e["related_not_adopted"]:
        st.caption("No alternatives are recorded for this model in the committed artifacts.")


def _gates_limits(e: dict) -> None:
    st.markdown("### Gates, selection and limitations")
    if e["gates"]:
        st.dataframe(pd.DataFrame([{"Gate": g["gate_id"], "Passed": g["passed"], "Rule": g["description"],
                                    "Blocks promotion": g.get("blocks_promotion"), "Source": g["source"]} for g in e["gates"]]),
                     hide_index=True, use_container_width=True)
    st.markdown("**Why this model is kept (or not promoted)**")
    st.write(e["selection"]["text"])
    if e["selection"]["docs"]:
        st.caption("Documents: " + "; ".join(e["selection"]["docs"]))
    st.markdown("**Limitations**")
    st.write(e["limitations"] or P.NOT_REPORTED)


def _cross_model() -> None:
    st.markdown("### Cross-model view")
    groups = [g for g in P.comparable_groups() if len(g["models"]) > 1 and g["metric"] == "MAE"]
    if not groups:
        st.caption("No held-out set is shared by more than one model.")
        return
    for g in groups:
        with st.expander(f"MAE, {g['quantity']} ({g['unit']}); {g['evaluation_set']}"):
            st.dataframe(pd.DataFrame([{"Model": m["model_id"], "Series": m["label"], "Role": m["role"], "MAE": m["value"],
                                        "Source": m["source"]} for m in g["metrics"] if not m["subgroup"]]),
                         hide_index=True, use_container_width=True)


def render_model_performance() -> None:
    st.markdown("Purpose, geography, independent sample counts, design, baselines, available error and interval metrics, "
                "failed alternatives and limitations for each model, read from committed result files. Values not held in "
                "an artifact are shown as not reported, never estimated.")
    try:
        es = P.entries()
    except (FileNotFoundError, KeyError, ValueError) as exc:     # a committed artifact is missing or changed shape
        st.warning(f"Model performance cannot be shown because a result file is missing or unreadable ({exc}). Nothing "
                   "is estimated in its place.", icon=":material/report:")
        return
    ids = [e["model_id"] for e in es]
    labels = {e["model_id"]: _label(e) for e in es}
    chosen = st.selectbox("Model", ids, format_func=lambda i: labels[i], key=KEY_MODEL)
    e = P.entry(chosen)
    _header(e)
    st.divider()
    _metrics(e)
    st.divider()
    _comparisons(e)
    st.divider()
    _alternatives(e)
    st.divider()
    _gates_limits(e)
    st.divider()
    _cross_model()
