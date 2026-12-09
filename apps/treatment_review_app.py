"""Treatment-evidence human review (V8.1 W81-3). Run: streamlit run apps/treatment_review_app.py

A domain reviewer checks each row of the 318-row review package against its cited source and records accept, correct
or reject. The 100 AI-extracted rows come first. Original values are never changed; decisions are appended.
Environment: TREATMENT_REVIEW_DIR (default data/labels/treatment_review, gitignored).
Guide: docs/V8_1_TREATMENT_REVIEW_GUIDE.md.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation.human_review import treatment_review as T  # noqa: E402

REVIEW_DIR = Path(os.environ.get("TREATMENT_REVIEW_DIR", ROOT / "data" / "labels" / "treatment_review"))

st.set_page_config(page_title="Treatment evidence review", page_icon="📑", layout="centered")
st.markdown("""<style>
.stApp {background:#080D17; color:#F4F7FA;}
section[data-testid="stSidebar"] {background:#111A29;}
div.stButton > button, div.stFormSubmitButton > button {background:#28B8A5; color:#080D17; font-weight:600;
  width:100%; min-height:3rem; border:0;}
.tr-card {background:#182438; border-radius:10px; padding:0.8rem 1rem; margin-bottom:0.6rem;}
.tr-muted {color:#A6B2C2; font-size:0.9rem;}
</style>""", unsafe_allow_html=True)


@st.cache_data
def _package() -> pd.DataFrame:
    return T.load_package()


def _field(label, value):
    v = "" if value is None else str(value)
    return f"<b>{label}:</b> {v if v.strip() else '<span class=tr-muted>not recorded</span>'}<br>"


def _card(r: dict):
    doi = str(r.get("lit_doi", "")).strip()
    doi_link = f"<a href='https://doi.org/{doi}' target='_blank'>doi:{doi}</a>" if doi else ""
    st.markdown("<div class='tr-card'>" +
                _field("Row", r["row_id"]) + _field("Evidence kind", r["evidence_kind"]) +
                _field("Package verification status", r["verification_status"]) + "</div>", unsafe_allow_html=True)
    st.markdown("<div class='tr-card'><b>Source</b><br>" +
                _field("Citation", r.get("lit_citation") or r.get("source_id")) + _field("DOI", doi_link) +
                _field("Location in source", r.get("lit_source_location")) +
                _field("Repository file / row", f"{r['source_file']} / {r['source_row']}") + "</div>",
                unsafe_allow_html=True)
    st.markdown("<div class='tr-card'><b>Study and treatment</b><br>" +
                _field("Study identity (independence group)", r.get("independence_group") or r.get("source_id")) +
                _field("Site", r["site"]) + _field("Spill or experiment", r["spill"]) +
                _field("Habitat", r["habitat_class"]) + _field("Technique", r["technique_code"]) +
                _field("Arm", r["arm"]) + _field("Treatment detail", r.get("lit_treatment_detail")) +
                _field("Design", r.get("lit_design")) + _field("Assignment", r.get("lit_assignment")) + "</div>",
                unsafe_allow_html=True)
    st.markdown("<div class='tr-card'><b>Reported values</b><br>" +
                _field("Endpoint", r["endpoint"]) +
                _field("Value (original)", f"{r['value_original']} {r['unit_original']}") +
                _field("Value (harmonised)", f"{r['value_harmonised']} {r['unit_harmonised']}") +
                _field("Treated mean / spread / n", f"{r.get('lit_treated_mean')} / {r.get('lit_treated_spread')} "
                       f"{r.get('lit_treated_spread_type')} / {r.get('lit_n_treated')}") +
                _field("Comparator: untreated oiled control?", r.get("lit_untreated_oiled_control")) +
                _field("Control mean / spread / n", f"{r.get('lit_control_mean')} / {r.get('lit_control_spread')} "
                       f"{r.get('lit_control_spread_type')} / {r.get('lit_n_control')}") +
                _field("Sampling duration (days since treatment)", r.get("lit_time_since_treatment_days")) +
                _field("Reported effect (as extracted)", r.get("lit_reported_effect")) +
                _field("Extracted by / checked by", f"{r.get('lit_extracted_by')} / {r.get('lit_checked_by')}") +
                _field("Notes", r.get("notes")) + "</div>", unsafe_allow_html=True)
    checks = T.automated_checks(r)
    if checks:
        st.warning("Automated checks (software hints, **not** human verification): " + "; ".join(checks))


def review_page(pkg: pd.DataFrame):
    st.title("Treatment evidence review")
    rid = st.session_state.get("tr_reviewer")
    if not rid:
        with st.form("who"):
            r = st.text_input("Reviewer id (letters, digits, - or _)", max_chars=32)
            human = st.checkbox("I will check each row against its cited source myself. Automated or AI checks are not "
                                "recorded as my decisions.")
            if st.form_submit_button("Start or resume"):
                try:
                    if not human:
                        raise T.ReviewError("Tick the declaration to continue.")
                    st.session_state["tr_reviewer"] = T.validate_reviewer_id(r)
                    st.rerun()
                except T.ReviewError as e:
                    st.error(str(e))
        return
    hist = T.load_decisions(REVIEW_DIR, rid)
    pr = T.progress(pkg, hist)
    st.progress(pr["reviewed"] / pr["rows"], text=f"{rid}: {pr['reviewed']} of {pr['rows']} rows "
                f"(AI-extracted {pr['ai_reviewed']} of {pr['ai_rows']})")
    cur = T.current_decisions(hist)
    done = set(cur.row_id) if not cur.empty else set()
    scope = st.radio("Rows", ("AI-extracted first (next unreviewed)", "all rows (next unreviewed)", "pick a row"),
                     horizontal=False)
    if scope == "pick a row":
        row_id = st.selectbox("Row", list(pkg.row_id))
    else:
        pool = pkg if scope.startswith("all") else pkg[pkg.evidence_kind == "ai_extracted"]
        todo = [x for x in pool.row_id if x not in done]
        if not todo:
            st.success("No unreviewed rows in this set.")
            _exports(pkg, hist, rid)
            return
        row_id = todo[0]
    r = pkg.set_index("row_id").loc[row_id].to_dict() | {"row_id": row_id}
    _card(r)
    prev = cur.set_index("row_id").loc[row_id].to_dict() if row_id in done else {}
    if prev:
        st.info(f"Your latest decision: {prev['decision']} ({prev['saved_utc']}). A new save is added to the history.")
    with st.form(f"dec_{row_id}"):
        decision = st.radio("Decision", T.DECISIONS, index=None, horizontal=True)
        source_checked = st.text_input("Where you checked it (document, page, table, figure)")
        reason = st.text_input("Reason (required for correct or reject); for reject, start with one of: " +
                               "; ".join(T.REJECT_REASONS))
        with st.expander("Corrections (only with 'correct')"):
            corr = {k: st.text_input(f"Corrected {k.replace('_', ' ')}", key=f"c_{k}_{row_id}") for k in T.CORRECTABLE}
        if st.form_submit_button("Save decision"):
            try:
                T.save_decision(REVIEW_DIR, {"reviewer_id": rid, "decision": decision or "",
                                             "source_checked": source_checked, "reason": reason,
                                             **{f"corrected_{k}": v for k, v in corr.items()}}, r)
                st.rerun()
            except T.ReviewError as e:
                st.error(str(e))
    _exports(pkg, hist, rid)


def _exports(pkg, hist, rid):
    with st.expander("Download"):
        st.download_button("My decisions (CSV, full history)", hist.to_csv(index=False).encode(),
                           file_name=f"treatment_review_{rid}.csv", mime="text/csv", disabled=hist.empty)
        st.download_button("Package with my decisions beside the original values",
                           T.verified_view(pkg, hist).to_csv(index=False).encode(),
                           file_name=f"treatment_review_view_{rid}.csv", mime="text/csv")


def overview_page(pkg: pd.DataFrame):
    st.title("Review overview")
    st.caption("Counts of the package; human decisions stored on this server. Automated checks are not verification.")
    hist = T.load_decisions(REVIEW_DIR)
    pr = T.progress(pkg, hist)
    c1, c2, c3 = st.columns(3)
    c1.metric("Rows", pr["rows"])
    c2.metric("Rows with a human decision", pr["reviewed"])
    c3.metric("AI-extracted rows reviewed", f"{pr['ai_reviewed']} / {pr['ai_rows']}")
    st.dataframe(pkg.groupby(["evidence_kind", "verification_status"]).size().rename("rows").reset_index(),
                 width="stretch", hide_index=True)
    if not hist.empty:
        st.dataframe(T.current_decisions(hist).groupby(["reviewer_id", "decision"]).size().rename("rows")
                     .reset_index(), width="stretch", hide_index=True)


def main():
    if not T.PACKAGE.exists():
        st.error("The review package is missing: results/v6_3/treatment_audit/human_review_package.csv")
        return
    pkg = _package()
    page = st.sidebar.radio("Page", ("Review rows", "Overview"))
    if st.session_state.get("tr_reviewer"):
        st.sidebar.caption(f"Reviewer {st.session_state['tr_reviewer']}")
        if st.sidebar.button("Switch reviewer"):
            st.session_state.pop("tr_reviewer")
            st.rerun()
    if page == "Review rows":   # an if statement, not a bare expression: Streamlit magic would print its None
        review_page(pkg)
    else:
        overview_page(pkg)


main()
