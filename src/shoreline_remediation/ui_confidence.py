"""Evidence & Confidence (V6.2 Session 5, Task F): one area for the model, evidence and treatment records. Presentation only.

Order: plain-language findings first (read from the model registry, the Session 3 regional benchmark and the Session 4
treatment feasibility record), then the detail on demand (Models at a glance, validation detail, evidence records, treatment
matrix). No composite confidence score is computed or shown, and nothing here changes a model state.
Page ids "evidence" and "models" both open this page (ui_nav groups them); "legacy" is linked from here.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

import pandas as pd
import streamlit as st

from . import registry
from . import ui_components as C
from . import ui_evidence_explorer, ui_models, ui_research_layers
from . import ui_status as ST

ROOT = Path(__file__).resolve().parents[2]
BENCHMARKS = ROOT / "results" / "v6_2_regional" / "benchmarks" / "summary.csv"
TREATMENT_SUMMARY = ROOT / "results" / "v6_2_treatment" / "feasibility_summary.json"
TREATMENT_MATRIX = ROOT / "results" / "v6_2_treatment" / "evidence_matrix.csv"

MODELS_TAB = "Models and validation"
RECORDS_TAB = "Evidence records and citations"
LAYERS_TAB = "Research layers"
PERFORMANCE_TAB = "Model performance"
DISPLAY_ORDER_NOTE = "Display order is a convention (validated first, then alphabetical by title), not a ranking."
LEGACY_LABEL = "Research and historical comparisons"
MATRIX_COLUMNS = ["habitat_label", "technique_label", "feasibility_screening", "observed_effect_evidence",
                  "counted_independent_studies_max", "applicability_limitations", "missing_information"]
MATRIX_HEADINGS = {"habitat_label": "Habitat", "technique_label": "Technique", "feasibility_screening": "Screening (rule-based)",
                   "observed_effect_evidence": "Observed effect evidence", "counted_independent_studies_max": "Independent studies",
                   "applicability_limitations": "Limitations", "missing_information": "Still missing"}
REGIONAL_NOTE = ("These regional comparisons were made after the data were opened, so they are descriptive checks and not new "
                 "validations. Lower error is better; 'no change' predicts 0 m/yr everywhere.")


def _first_sentence(text: str, limit: int = 260) -> str:
    text = " ".join(str(text or "").split())
    cut = text.find(". ")
    text = text[:cut + 1] if 0 < cut < limit else text
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + " ..."


def model_findings() -> list[dict]:
    """One entry per registered model, in display order: validated first, then alphabetical by title. Text comes from the
    registry (governance_table); the state is the registry state and is never changed here."""
    rows = []
    for m in registry.governance_table():
        rows.append(dict(model_id=m["model_id"], title=m["title"], state=m["state"],
                         status_key="validated" if m["state"] == "validated" else "experimental",
                         predicts=_first_sentence(m["intended_use"]),
                         scope=" ".join(x for x in (str(m["habitat_scope"] or "").strip(), str(m["geographic_scope"] or "").strip()) if x),
                         baseline=_first_sentence(m["baseline"], 300), limitation=_first_sentence(m["limitations"], 300)))
    return sorted(rows, key=lambda r: (r["state"] != "validated", r["title"].lower()))


def regional_findings() -> list[str]:
    """Sentences from results/v6_2_regional/benchmarks/summary.csv: edge_loss_v1 against no change on the same held-out units.
    Returns an empty list when the file cannot be read (the page then says the comparison is unavailable)."""
    try:
        df = pd.read_csv(BENCHMARKS)
    except (OSError, ValueError):
        return []
    names = {"LA_P2_heldout_basins": "Louisiana, whole basins held out", "TX_TXY3_2018": "Texas coast, 2012-2018",
             "GB1_MPX_units": "Grand Bay (Mississippi), 11 units"}
    out = []
    for ds, label in names.items():
        sub = df[df.dataset == ds].set_index("predictor")
        if not {"B0", "edge_loss_v1"} <= set(sub.index):
            continue
        b0, m = sub.loc["B0"], sub.loc["edge_loss_v1"]
        verdict = "lower than" if m.MAE < b0.MAE else "higher than"
        out.append(f"{label}: the marsh-edge model's average error is {m.MAE:.2f} m/yr, {verdict} {b0.MAE:.2f} m/yr for assuming "
                   f"no change ({int(m.n_units):,} units).")
    return out


def treatment_facts() -> dict | None:
    """Counts from results/v6_2_treatment (feasibility_summary.json and evidence_matrix.csv); None when unreadable."""
    try:
        s = json.loads(TREATMENT_SUMMARY.read_text(encoding="utf-8"))
        m = pd.read_csv(TREATMENT_MATRIX)
        return dict(rows=int(s["table_rows"]), cells=int(s["n_cells"]), max_studies=int(s["max_independent_studies_any_cell"]),
                    m3_cells=int(s["m3_cells"]), techniques=int(m.technique_code.nunique()), habitats=int(m.habitat_esi.nunique()),
                    matrix_rows=len(m), analysis_run=bool(s["exploratory_analysis_run"]))
    except (OSError, ValueError, KeyError):
        return None


def treatment_matrix() -> pd.DataFrame:
    """The evidence matrix as stored (read-only). Sorted by habitat then technique name, which is a display convention."""
    m = pd.read_csv(TREATMENT_MATRIX)
    return m[MATRIX_COLUMNS].rename(columns=MATRIX_HEADINGS).sort_values(["Habitat", "Technique"]).reset_index(drop=True)


def _model_line(f: dict) -> None:
    st.markdown(f"**{f['title']}** {ST.pill_html(f['status_key'])}", unsafe_allow_html=True)
    st.markdown(f"What it predicts: {f['predicts']}  \nWhere: {f['scope'] or 'not stated'}  \n"
                f"Against the simplest baseline: {f['baseline'] or 'not stated in the registry'}")


def _findings_section() -> None:
    C.section_header("What the evidence supports", kicker="Plain-language summary",
                     description="Read from the model registry and the result files in this repository. Status is validated only "
                                 "inside the stated scope; every other model is experimental.")
    try:
        found = model_findings()
    except Exception as exc:   # noqa: BLE001 - say the registry is unreadable instead of showing an empty summary
        st.error(f"The model registry could not be read ({type(exc).__name__}: {exc}). No model summary is shown.")
        return
    validated = [f for f in found if f["state"] == "validated"]
    other = [f for f in found if f["state"] != "validated"]
    for f in validated:
        with st.container(border=True):
            _model_line(f)
    with st.expander(f"Experimental models ({len(other)})"):
        st.caption("Research estimates. None has passed its validation gates, so none is an operational forecast. " + DISPLAY_ORDER_NOTE)
        for f in other:
            _model_line(f)
            st.divider()
    regional = regional_findings()
    st.markdown("**Outside Louisiana, the marsh-edge model is an extrapolation**")
    if regional:
        st.markdown("\n".join(f"- {line}" for line in regional))
        st.caption(REGIONAL_NOTE)
    else:
        st.info("The regional benchmark file could not be read, so no regional comparison is shown.")


def _treatment_section() -> None:
    C.section_header("Treatment evidence", kicker="Session 4 review",
                     description="Whether published field studies can show what a cleanup or restoration treatment achieves.")
    t = treatment_facts()
    if t is None:
        st.info("The treatment evidence files could not be read, so no counts are shown.")
        return
    st.warning(f"No treatment-effect estimate is supported. Across {t['cells']} habitat, technique and outcome combinations, "
               f"no more than {t['max_studies']} independent study supports any one of them, and {t['m3_cells']} meet the "
               f"threshold of five set in advance. No analysis was run.")
    st.markdown(f"The review covers {t['rows']:,} treatment-response records and {t['techniques']} techniques. "
                f"Where a technique is shown, it records screening and the missing information, not benefit. Untreated is not "
                f"the same as treatment unknown.")
    with st.expander("Evidence matrix (read-only, not ranked)"):
        st.caption("Technique by habitat. Rows are sorted by habitat and technique name; the order does not mean one option is better.")
        st.dataframe(treatment_matrix(), hide_index=True, width="stretch")


def render_confidence(page: str = "evidence", on_navigate: Callable[[str], None] | None = None) -> None:
    """Draw the page. `page` ("evidence" or "models") only chooses which detail tab is open first."""
    C.section_header("Evidence & Confidence", kicker="How much to trust each result", anchor="evidence",
                     description="What each model predicts, where it is validated and how it compares with the simplest baseline, "
                                 "first in plain language and then in detail. There is no single confidence score.")
    _findings_section()
    st.divider()
    _treatment_section()
    st.divider()
    C.section_header("Go deeper", kicker="On demand")
    tabs = st.tabs([MODELS_TAB, PERFORMANCE_TAB, RECORDS_TAB, LAYERS_TAB],
                   default=MODELS_TAB if page == "models" else RECORDS_TAB)
    with tabs[0]:
        ui_models.render_models(embedded=True)
    with tabs[1]:
        from src.shoreline_remediation.ui_model_performance import render_model_performance
        render_model_performance()             # V8.2 WP13: metrics read from committed artifacts, with their sources
    with tabs[2]:
        ui_evidence_explorer.render_evidence(embedded=True)
    with tabs[3]:
        ui_research_layers.render_research_layers()
    st.divider()
    st.markdown(f"**{LEGACY_LABEL}**")
    st.caption("The earlier rule-based scenario screening and illustrative process model, kept for comparison. It does not drive "
               "any recommendation.")
    if on_navigate is not None:
        st.button(LEGACY_LABEL, key="ec_open_legacy", on_click=on_navigate, args=("legacy",), icon=":material/history:")
