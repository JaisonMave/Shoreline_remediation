"""V6 Session 7: three outcomes side by side in the Scenario Studio quick view.

Draws a scenario_studio.bundle.Bundle: one synchronized panel per endpoint (shoreline retreat, total vegetation cover, soil
contaminant concentration) on a shared time axis, a status per panel, the synchronized checkpoint table, the consolidated
assumption-provenance and Evidence Assessment screening ledger, and the outcomes downloads. Each endpoint keeps its own status:
one endpoint that is missing an input, not applicable, out of its domain or invalid never hides or changes another.
No experimental V6 ML/GP or process_model_v3 model is used, and nothing here reaches run_decision().
"""
from __future__ import annotations

import datetime as dt

import altair as alt
import pandas as pd
import streamlit as st

from src.shoreline_remediation.scenario_studio import bundle as BD, equations as EQ, retreat as RT, screening as SC

HEADER = "Three outcomes side by side"
CELL_LABELS = {"calculated": "Calculated", "missing_inputs": "Missing inputs", "domain_error": "Outside the equation's domain",
               "calculation_error": "Calculation error", "endpoint_not_implemented": "Endpoint not implemented",
               "not_applicable": "Not applicable here", "not_configured": "Not configured", "invalid_input": "Invalid input",
               "ambiguous": "Ambiguous (several scenarios)"}
CELL_ICONS = {"calculated": ":material/check_circle:", "not_applicable": ":material/block:",
              "not_configured": ":material/remove_circle_outline:"}
REF_COLOUR, ITV_COLOUR = "#4E9BE8", "#1F8F80"
DOWNLOADS = {"outcomes.html": ("Three outcomes (HTML)", ":material/view_column:", "text/html"),
             "outcomes.csv": ("Three outcomes (CSV)", ":material/table_view:", "text/csv"),
             "outcomes.json": ("Three outcomes and ledger (JSON)", ":material/receipt_long:", "application/json")}


def _cell_text(c) -> str:
    return CELL_LABELS.get(c.status, c.status.replace("_", " "))


def _fmt(v, unit: str = "") -> str:
    return "-" if v is None else f"{v:.3f}" + (f" {unit}" if unit else "")


def _domain(b, pid: str, arm_id: str) -> list | None:
    dates = [r["date"] for e in BD.ENDPOINTS for c in [b.cell(pid, arm_id, e)] if c is not None and c.calculated
             for r in c.rows]
    if not dates:
        return None
    lo, hi = dt.date.fromisoformat(min(dates)), dt.date.fromisoformat(max(dates))
    return [alt.DateTime(year=lo.year, month=lo.month, date=lo.day), alt.DateTime(year=hi.year, month=hi.month, date=hi.day)]


def _chart(c, domain, height: int = 220):
    rows = [{"date": r["date"], "seq": i, "Series": "Reference" if r["arm"] == RT.REFERENCE_ARM else "Intervention",
             "value": r["value"]} for i, r in enumerate(c.rows)]
    f = pd.DataFrame(rows)
    f["date"] = pd.to_datetime(f["date"])
    names = [n for n in ("Reference", "Intervention") if n in set(f["Series"])]
    colour = alt.Color("Series:N", scale=alt.Scale(domain=names, range=[REF_COLOUR if n == "Reference" else ITV_COLOUR
                                                                         for n in names]),
                       legend=alt.Legend(title=None, orient="bottom"))
    return alt.Chart(f).mark_line(strokeWidth=2.2).encode(
        x=alt.X("date:T", title=None, scale=alt.Scale(domain=domain)),
        y=alt.Y("value:Q", title=c.unit or None, scale=alt.Scale(zero=False)),
        order=alt.Order("seq:Q"), color=colour,
        strokeDash=alt.StrokeDash("Series:N", legend=None, scale=alt.Scale(
            domain=names, range=[[6, 3] if n == "Reference" else [1, 0] for n in names])),
        tooltip=[alt.Tooltip("date:T", title="Date"), alt.Tooltip("Series:N"),
                 alt.Tooltip("value:Q", title=f"Value ({c.unit})", format=".3f")]).properties(height=height)


def _panel(b, c, domain) -> None:
    with st.container(border=True):
        st.markdown(f"**{BD.TITLES[c.endpoint]}**")
        if c.quantity:
            st.caption(c.quantity)
        icon = CELL_ICONS.get(c.status, ":material/warning:")
        if not c.calculated:
            reason = " ".join(c.reasons) or BD.CELL_STATUSES.get(c.status, "")
            st.caption(f"{icon} **{_cell_text(c)}.** {reason[:600]}")
            return
        end = c.end()
        diff_unit = BD.DIFF_UNITS.get(c.endpoint, c.unit)
        st.caption(f"{icon} Calculated ({EQ.EQUATION_LABELS.get(c.equation, c.equation)}). At end ({end['date']}): "
                   f"reference {_fmt(end['reference'], c.unit)}"
                   + (f"; intervention {_fmt(end['intervention'], c.unit)}; difference "
                      f"{'+' if (end['difference'] or 0) > 0 else ''}{_fmt(end['difference'], diff_unit)}"
                      if end["intervention"] is not None else "") + ".")
        st.altair_chart(_chart(c, domain), theme="streamlit", width="stretch")


def status_table(b) -> pd.DataFrame:
    names = {BD._pid(p): BD._name(p) for p in b.points}
    return pd.DataFrame([{"Point": names.get(pid, pid), "Arm": a.label,
                          **{BD.TITLES[e]: _cell_text(b.cell(pid, a.arm_id, e)) for e in BD.ENDPOINTS}}
                         for pid in b.point_ids for a in b.arms])


def checkpoint_table(b, pid: str, arm_id: str) -> pd.DataFrame:
    rows = []
    for r in BD.checkpoint_rows(b):
        if r["point_id"] != pid or r["arm_id"] != arm_id or not r["date"]:
            continue
        out = {"Date": r["date"]}
        for e in BD.ENDPOINTS:
            v = r["values"][e] or {}
            s = BD.SHORT[e].capitalize()
            out[f"{s} reference"] = v.get("reference")
            out[f"{s} intervention"] = v.get("intervention")
            out[f"{s} difference"] = v.get("difference")
        rows.append(out)
    return pd.DataFrame(rows)


def ledger_table(b) -> pd.DataFrame:
    arms = {a.arm_id: a.label for a in b.arms}
    return pd.DataFrame([{"Outcome": BD.TITLES.get(x["endpoint"], x["endpoint"]), "Arm": arms.get(x["arm_id"], x["arm_id"]),
                          "Scenario": x["scenario_id"], "Point": x["point_id"] or "-", "Role": x["role"],
                          "Parameter": x["parameter"], "Value": "" if x["value"] is None else str(x["value"]),
                          "Unit": x["unit"], "Provenance": x["badge_label"], "Source": x["source_ref"] or "-",
                          "Missing reason": x["missing_reason"] or "-"} for x in b.ledger])


def render(b, *, prefix: str, files: dict | None = None, stem: str = "outcomes") -> None:
    """Draw one bundle. `files`: {outcomes.*: text} for the download buttons (None: no downloads here)."""
    st.markdown(f'<div class="sr-sec">{HEADER}</div>', unsafe_allow_html=True)
    st.caption(BD.INDEPENDENCE_NOTE + " " + BD.COUPLING_NOTE)
    if b.global_problems:
        st.error("Nothing can be calculated until the shared part of the workspace is valid: "
                 + "; ".join(f"{p}: {m}" for p, m in b.global_problems[:6]), icon=":material/error:")
    if not b.cells:
        st.caption("No point has a scenario of these endpoints yet.")
        return
    st.dataframe(status_table(b), hide_index=True, width="stretch", alt="Status of every outcome for every point and arm")
    pids = list(b.point_ids)
    arms = {a.arm_id: a for a in b.arms}
    c1, c2 = st.columns(2)
    pid = pids[0] if len(pids) == 1 else c1.selectbox(
        "Point shown in the three outcomes", pids, key=f"{prefix}_pt",
        format_func=lambda p: next((BD._name(x) for x in b.points if BD._pid(x) == p), p))
    arm_id = list(arms)[0] if len(arms) == 1 else c2.selectbox(
        "Intervention arm shown in the three outcomes", list(arms), key=f"{prefix}_arm", format_func=lambda a: arms[a].label)
    if pid not in pids or arm_id not in arms:
        return
    arm = arms[arm_id]
    hz = b.horizon
    st.caption(f"{arm.label} · " + (f"shared horizon {hz['start_date']} to {hz['end_date']}" if hz["shared"]
                                    else hz["note"]) + " · charts share one time axis.")
    domain = _domain(b, pid, arm_id)
    cols = st.columns(3)
    for col, e in zip(cols, BD.ENDPOINTS):
        with col:
            _panel(b, b.cell(pid, arm_id, e), domain)
    ck = checkpoint_table(b, pid, arm_id)
    if not ck.empty:
        st.dataframe(ck, hide_index=True, width="stretch", alt="Synchronized checkpoints of the three outcomes",
                     column_config={c: st.column_config.NumberColumn(format="%.3f") for c in ck.columns if c != "Date"})
        st.caption(BD.CHECKPOINT_RULE)
    with st.expander("Assumption provenance and screening ledger (all three outcomes)", icon=":material/receipt_long:",
                     key=f"{prefix}_exp_ledger", on_change="rerun"):
        for a in b.arms:
            if a.screening is None:
                continue
            st.markdown(f"**{a.label}** · Evidence Assessment screening: {a.screening['state_label']}. "
                        f"{a.screening['message']}")
        st.caption(SC.CAVEAT)
        lt = ledger_table(b)
        if not lt.empty:
            st.dataframe(lt, hide_index=True, width="stretch", alt="Every input behind the three outcomes with its provenance")
        for n in b.notes:
            st.caption(n)
    if files:
        with st.container(horizontal=True):
            for name, text in files.items():
                label, icon, mime = DOWNLOADS[name]
                st.download_button(label, text, file_name=f"{stem}__{name}", mime=mime, key=f"{prefix}_dl|{name}",
                                   icon=icon, on_click="ignore")
        st.caption("These files replay and verify with `python -m src.shoreline_remediation.scenario_studio run --input "
                   "<workspace JSON> --output <new folder> --reference <these files>`.")
