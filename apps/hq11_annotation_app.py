"""HQ-1.1 habitat annotation app (V8.1 W81-2). Run: streamlit run apps/hq11_annotation_app.py

Reviewers label the frozen HQ-1.1 evaluation chips blind (no location, model output or other reviewer's label is shown).
A coordinator compares two reviewers (Cohen's kappa before adjudication) and a third person adjudicates disagreements.
Environment:
  HQ11_LABEL_DIR          where labels are stored (default data/labels/hq11, gitignored)
  HQ11_COORDINATOR_KEY    if set, the coordinator page can read stored labels after this key is entered; if unset,
                          the coordinator page works only on CSV files the coordinator uploads
Guide: docs/V8_1_ANNOTATION_REVIEWER_GUIDE.md. Annotation definitions: docs/V6_3_HQ_1_1_ANNOTATION_GUIDE.md (frozen).
"""
from __future__ import annotations

import hmac
import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation.human_review import hq11 as H  # noqa: E402

LABEL_DIR = Path(os.environ.get("HQ11_LABEL_DIR", ROOT / "data" / "labels" / "hq11"))

st.set_page_config(page_title="HQ-1.1 habitat annotation", page_icon="🌾", layout="centered")
st.markdown("""<style>
.stApp {background:#080D17; color:#F4F7FA;}
section[data-testid="stSidebar"] {background:#111A29;}
div.stButton > button, div.stFormSubmitButton > button {background:#28B8A5; color:#080D17; font-weight:600;
  width:100%; min-height:3rem; border:0;}
.hq-note {color:#A6B2C2; font-size:0.9rem;}
</style>""", unsafe_allow_html=True)


def _sample_ok() -> list:
    if not (H.SAMPLE_DIR / "chips_manifest.csv").exists() or not H.FREEZE.exists():
        return ["the frozen sample is not present (data/external/hq11_sample/)"]
    return H.verify_sample()


def reviewer_page():
    st.title("HQ-1.1 habitat annotation")
    st.markdown("<p class='hq-note'>Label the 100 m cell outlined in yellow. You see no place name, model output or "
                "other reviewer's label. Definitions: annotation guide (frozen).</p>", unsafe_allow_html=True)
    rid = st.session_state.get("reviewer_id")
    if not rid:
        with st.form("register"):
            st.subheader("Reviewer")
            r = st.text_input("Reviewer id (letters, digits, - or _)", max_chars=32)
            role = st.text_input("Name or role")
            exp = st.radio("Coastal-wetland field experience?", ("yes", "no"), horizontal=True, index=None)
            human = st.checkbox("I am a person entering my own judgement. No label I enter is AI-generated.")
            if st.form_submit_button("Start or resume labelling"):
                try:
                    H.register_reviewer(LABEL_DIR, r, role, exp or "", human)
                    st.session_state["reviewer_id"] = H.validate_reviewer_id(r)
                    st.rerun()
                except H.AnnotationError as e:
                    st.error(str(e))
        return
    chips = H.evaluation_chips()
    order = H.presentation_order(list(chips.chip_id), rid)
    hist = H.load_history(LABEL_DIR, rid)
    cur = H.current_labels(hist)
    done = set(cur.chip_id)
    st.progress(len(done) / len(order), text=f"{rid}: {len(done)} of {len(order)} chips labelled")
    pending = [c for c in order if c not in done]
    mode = st.radio("Show", ("next unlabelled chip", "review a labelled chip"), horizontal=True)
    if mode == "review a labelled chip":
        if not done:
            st.info("No labels saved yet.")
            return
        chip_id = st.selectbox("Chip", [c for c in order if c in done])
    else:
        if not pending:
            st.success("All chips are labelled. Download your labels below and send the file to the coordinator.")
            _export(rid, hist)
            return
        chip_id = pending[0]
    row = chips.set_index("chip_id").loc[chip_id]
    prev = cur.set_index("chip_id").loc[chip_id].to_dict() if chip_id in done else {}
    st.image(row.path, caption=f"{chip_id} · {row.image_source} · {row.image_date} · chip {int(float(row.chip_m))} m, "
             "cell 100 m (yellow)", width="stretch")

    def idx(opts, key):
        return opts.index(prev[key]) if prev.get(key) in opts else None

    with st.form(f"label_{chip_id}"):
        primary = st.radio("Primary label", H.PRIMARY, index=idx(H.PRIMARY, "primary_label"),
                           format_func=lambda k: f"{k} — {H.PRIMARY_HELP[k]}")
        vals = {}
        for k, opts in H.SECONDARY.items():
            vals[k] = st.radio(k.replace("_", " ").capitalize(), opts, index=idx(opts, k), horizontal=True)
        note = st.text_area("Note (optional)", value=prev.get("note", ""), max_chars=1000)
        if st.form_submit_button("Save label"):
            try:
                H.save_label(LABEL_DIR, {"reviewer_id": rid, "chip_id": chip_id, "primary_label": primary or "",
                                         **{k: v or "" for k, v in vals.items()}, "image_source": row.image_source,
                                         "image_date": row.image_date, "note": note})
                st.rerun()
            except H.AnnotationError as e:
                st.error(str(e))
    _export(rid, hist)


def _export(rid: str, hist: pd.DataFrame):
    with st.expander("Save or restore your labels"):
        st.download_button("Download my labels (CSV, full history)", H.to_csv_bytes(hist),
                           file_name=f"hq11_labels_{rid}.csv", mime="text/csv", disabled=hist.empty)
        up = st.file_uploader("Restore my earlier export", type="csv", key="restore")
        if up is not None and st.button("Restore"):
            try:
                st.success(f"{H.import_history(LABEL_DIR, rid, up.getvalue())} rows restored.")
            except H.AnnotationError as e:
                st.error(str(e))


def coordinator_page():
    st.title("Compare and adjudicate")
    st.markdown("<p class='hq-note'>Cohen's kappa on the primary label is computed before adjudication. Adjudication "
                "is done by a third person and never changes a raw label.</p>", unsafe_allow_html=True)
    key = os.environ.get("HQ11_COORDINATOR_KEY", "")
    source = "upload"
    if key:
        entered = st.text_input("Coordinator key", type="password")
        if entered and hmac.compare_digest(entered, key):
            source = "stored"
    if source == "stored":
        hist, adj, reviewers = H.load_all(LABEL_DIR)
    else:
        st.caption("Upload the label exports of the reviewers (one CSV per reviewer).")
        files = st.file_uploader("Reviewer exports", type="csv", accept_multiple_files=True)
        hist = pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False) for f in files], ignore_index=True) \
            if files else pd.DataFrame(columns=H.LABEL_COLUMNS)
        adj, reviewers = pd.DataFrame(columns=H.ADJ_COLUMNS), pd.DataFrame(columns=H.REVIEWER_COLUMNS)
    cur = H.current_labels(hist)
    ids = sorted(cur.reviewer_id.unique()) if not cur.empty else []
    if len(ids) < 2:
        st.info("Two reviewers' labels are needed.")
        return
    c1, c2 = st.columns(2)
    a = c1.selectbox("Reviewer A", ids, index=0)
    b = c2.selectbox("Reviewer B", [i for i in ids if i != a])
    ag = H.compare(cur, a, b)
    m1, m2, m3 = st.columns(3)
    m1.metric("Chips labelled by both", ag.n_common)
    m2.metric("Observed agreement", "—" if ag.observed is None else f"{ag.observed:.3f}")
    m3.metric("Cohen's kappa", "—" if ag.kappa is None else f"{ag.kappa:.3f}")
    st.caption("HQ-1.1 gate G6 needs kappa >= 0.60, otherwise the evaluation is reported as inconclusive.")
    if not ag.confusion.empty:
        st.dataframe(ag.confusion, width="stretch")
    st.subheader(f"Disagreements ({len(ag.disagreements)})")
    if not ag.disagreements.empty:
        adj_id = st.text_input("Adjudicator id (a third person)")
        chips = H.evaluation_chips().set_index("chip_id")
        chip = st.selectbox("Chip", list(ag.disagreements.chip_id))
        r = ag.disagreements.set_index("chip_id").loc[chip]
        st.image(chips.loc[chip, "path"], caption=f"{chip}: A says {r.label_a}, B says {r.label_b}", width="stretch")
        with st.form("adj"):
            lab = st.radio("Adjudicated label", H.PRIMARY, index=None)
            note = st.text_input("Reason")
            if st.form_submit_button("Save adjudication"):
                try:
                    H.save_adjudication(LABEL_DIR, adj_id, ag, chip, lab or "", note)
                    st.success("Saved.")
                except H.AnnotationError as e:
                    st.error(str(e))
    ref = H.reference_labels(cur, ag, adj if source == "stored" else H.load_all(LABEL_DIR)[1])
    st.download_button("Download reference labels (agreement + adjudication)", H.to_csv_bytes(ref),
                       file_name="hq11_reference_labels.csv", mime="text/csv")
    st.download_button("Download all raw labels (history kept)", H.to_csv_bytes(hist),
                       file_name="hq11_raw_labels.csv", mime="text/csv")
    if source == "stored" and not reviewers.empty:
        with st.expander("Reviewers"):
            st.dataframe(reviewers, width="stretch")


def main():
    bad = _sample_ok()
    if bad:
        st.error("The frozen HQ-1.1 sample is missing or changed, so labelling is disabled: " + "; ".join(bad))
        return
    page = st.sidebar.radio("Page", ("Label chips", "Compare and adjudicate"))
    if st.session_state.get("reviewer_id"):
        st.sidebar.caption(f"Signed in as {st.session_state['reviewer_id']}")
        if st.sidebar.button("Switch reviewer"):
            st.session_state.pop("reviewer_id")
            st.rerun()
    if page == "Label chips":   # an if statement, not a bare expression: Streamlit magic would print its None
        reviewer_page()
    else:
        coordinator_page()


main()
