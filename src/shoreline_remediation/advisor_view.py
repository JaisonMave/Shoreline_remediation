"""Remediation Advisor view model (V6.2 Session 5). Streamlit-free, read-only presentation helpers.

Reads the DecisionReport that decision_pipeline.run_decision() returned (through ui_pipeline) and the frozen Session 4
treatment-evidence tables (results/v6_2_treatment/). Nothing here recomputes a category, exclusion or order, and nothing is
ranked: options are grouped by the pipeline's assessment category and listed alphabetically inside a group (a display convention).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

from src.shoreline_remediation import ui_decision_board as B, ui_evidence as E, ui_status as S, ui_theme as T

ROOT = Path(__file__).resolve().parent.parent.parent
TREATMENT_DIR = ROOT / "results" / "v6_2_treatment"
MATRIX_CSV = TREATMENT_DIR / "evidence_matrix.csv"
BAY_JIMMY_CSV = TREATMENT_DIR / "bay_jimmy_descriptive_v2.csv"

ELIGIBLE_BANNER = ("Eligible means not ruled out by harm or feasibility screening. It does not show that the option works.")
CATEGORY_NOTE = ("Assessment categories are the decision pipeline's rule-based outputs (screening, harm rules and the cited literature). "
                 "A category such as 'Recommended' is not a measured or validated treatment effect; see the evidence in section 4.")
ORDER_CONVENTION = ("Display order: grouped by assessment category (the decision pipeline's own order); alphabetical within a "
                    "group. This is a display convention, not a ranking.")
BAY_JIMMY_LABEL = "descriptive, one site, not an effect estimate"
NO_OBS = "no observations in the treatment-response table"
HABITAT_KEY_TO_ESI = {"marsh": "10A", "mangrove": "10D"}   # habitat keys of the Assessment page whose run record has no ESI code
ELIGIBLE_CATEGORIES = ("recommended", "conditional", "no_demonstrated_benefit", "insufficient_evidence")


@lru_cache(maxsize=1)
def evidence_matrix() -> pd.DataFrame:
    return pd.read_csv(MATRIX_CSV, dtype=str, keep_default_na=False)


@lru_cache(maxsize=1)
def bay_jimmy_descriptive() -> pd.DataFrame:
    return pd.read_csv(BAY_JIMMY_CSV, keep_default_na=False)


def esi_code(report, rec: dict | None = None, key: str = "") -> str:
    """ESI code used to look up the evidence matrix: the report's own code, else the run record's, else the habitat key's."""
    ch = E.field(report, "characterisation", {}) or {}
    for cand in (ch.get("esi_code"), (rec or {}).get("esi"), HABITAT_KEY_TO_ESI.get(key or "")):
        if cand and str(cand) in set(evidence_matrix()["habitat_esi"]):
            return str(cand)
    return HABITAT_KEY_TO_ESI.get(key or "", "")


def matrix_rows(esi: str) -> dict:
    """{technique_code: matrix row dict} for one habitat code ({} when the habitat has no matrix rows)."""
    m = evidence_matrix()
    return {r["technique_code"]: r for r in m[m["habitat_esi"] == esi].to_dict("records")} if esi else {}


def site_conditions(report, rec: dict, site_row: dict | None = None) -> list:
    """[(label, value, status key, note)] for the Site conditions section. Status keys are ui_status keys: values from a site
    record are 'observed', raster-derived inputs 'satellite', entered or mapped-by-assumption values 'hypothetical'."""
    ch = E.field(report, "characterisation", {}) or {}
    crumb = rec.get("crumb") or {}
    out = []
    habitat = (ch.get("descriptors") or ch.get("habitat_descriptors") or {}).get("name") or crumb.get("shoreline") or rec.get("habitat_label", "")
    from_record = bool(crumb.get("cell"))
    out.append(("Habitat", f"{habitat}" + (f" (ESI {ch['esi_code']})" if ch.get("esi_code") else ""), "observed" if from_record else "hypothetical",
                "From the mapped record of this cell." if from_record else "Chosen by you; no site record is attached."))
    oiling = ch.get("oiling_class")
    if "not an input" in str(crumb.get("oiling") or ""):
        oiling = None           # e.g. mangrove: the run record says oiling is not an input, so a pipeline default is not shown as one
    basis = str(ch.get("oiling_basis") or "")
    if oiling:
        out.append(("Oiling", f"{oiling}", "observed" if "SCAT" in basis else "hypothetical", basis or "Entered by you."))
    else:
        out.append(("Oiling", "not an input for this habitat", "insufficient", ""))
    oil = None if "not an input" in str(crumb.get("oil") or "") else ch.get("oil_category")
    out.append(("Oil category", f"{str(oil).replace('_', ' ').capitalize()}" if oil else "not stated", "hypothetical" if oil else "insufficient",
                str(ch.get("oil_source") or "Chosen by you.")))
    noaa = ch.get("noaa_oil_category") if oil else None
    if noaa:
        out.append(("NOAA oil category", str(noaa), "hypothetical", str(ch.get("noaa_oil_category_basis") or "Assumed mapping.")))
    season = ch.get("season")
    out.append(("Season of cleanup", str(season) if season else "not stated", "hypothetical" if season else "insufficient",
                "Entered by you." if season else "Season-dependent conditions are not checked."))
    tier = str(E.field(report, "scope_tier", "") or "")
    tier_status = {"validated": "validated"}.get(tier, "experimental" if tier else "insufficient")
    out.append(("Scope tier of this tool", T.TIER_TEXT.get(tier, tier or "not stated"), tier_status,
                "Scope tier follows the evidence, not any forecast: an out-of-scope site is never raised to validated."))
    if site_row and site_row.get("fetch_mean_m") is not None:
        out.append(("Exposure and land-cover inputs", "derived from aerial and satellite layers", "satellite",
                    "NAIP/Landsat-derived model inputs; not field measurements."))
    return out


def conditions_html(rows: list) -> str:
    from html import escape
    cells = "".join(f'<tr><td data-label="Condition"><b>{escape(l)}</b></td><td data-label="Value">{escape(v)}</td>'
                    f'<td data-label="Status">{S.pill_html(k)}</td><td data-label="Note">{escape(n)}</td></tr>' for l, v, k, n in rows)
    return (f'<table class="sr-advtable"><thead><tr><th>Condition</th><th>Value</th><th>Status</th><th>Note</th></tr></thead>'
            f"<tbody>{cells}</tbody></table>")


def option_groups(report) -> tuple:
    """(natural card or None, eligible groups, excluded group). A group is (category, label, [(option name, row)]), options sorted
    alphabetically by plain name. Categories and membership are the pipeline's."""
    m = B.board_model(report)
    natural, eligible, excluded = None, [], None
    for card in m.cards:
        items = sorted(((n, card.rows.get(n)) for n in card.options), key=lambda x: E.plain_name(x[0]).lower())
        if card.is_natural:
            natural = (card, items)
        elif card.category == "excluded":
            excluded = (card.category, card.label, items)
        elif items:
            eligible.append((card.category, card.label, items))
    return natural, eligible, excluded


def evidence_for(codes, esi: str) -> list:
    """Matrix rows (in the given order) for option codes present in the matrix of this habitat."""
    rows = matrix_rows(esi)
    return [rows[c] for c in codes if c in rows]


ENDPOINT_NAMES = {
    "cumulative_shoreline_retreat": "Shoreline retreat",
    "vegetation_cover_total": "Vegetation cover",
    "stem_density": "Stem density",
    "sediment_pah": "Sediment PAH",
}


def missing_information(report, codes, esi: str) -> list:
    """Missing-information statements: the report's own abstentions, then the evidence-matrix fields of the
    options grouped by endpoint (one line per endpoint, duplicates removed, endpoint names in plain words)."""
    out = [str(E.field(a, "text", a)) for a in E.field(report, "abstentions", []) or []]
    by_endpoint: dict = {}
    other: list = []
    for r in evidence_for(codes, esi):
        for part in str(r["missing_information"]).split(" | "):
            part = part.strip()
            if not part:
                continue
            key, sep, text = part.partition(": ")
            if sep and key in ENDPOINT_NAMES:
                texts = by_endpoint.setdefault(key, [])
                if text not in texts:
                    texts.append(text)
            elif part not in other and part not in out:
                other.append(part)
    for key, texts in by_endpoint.items():
        out.append(f"{ENDPOINT_NAMES[key]}: " + "; ".join(texts))
    return out + other


def monitoring_items(natural, report, codes, esi: str) -> list:
    """Monitoring considerations from pipeline outputs where present, otherwise the evidence-matrix missing-information fields."""
    items = []
    if natural is not None and natural[0].monitoring:
        items.append(str(natural[0].monitoring))
    if not items:
        items = [f"To support a comparison, the evidence table lists as missing: {x}" for x in
                 dict.fromkeys(str(r["missing_information"]).split(" | ")[0] for r in evidence_for(codes, esi)) if x]
    return items[:6]


# ---------------------------------------------------------------------------------------------------------------------
# V8.2 WP07: one row per option with potential harm, prerequisite, evidence strength and availability of a quantitative effect.
# Read-only over the evidence matrix and the pipeline's own prerequisite table; nothing is classified or ranked here.
RESPONSE_STAGE_LIMITATION = ("The option catalogue does not record whether a method belongs to immediate response, cleanup, "
                             "restoration or monitoring, so no such grouping is shown and none is inferred.")
PROFILE_NOTE = ("Per-option summary read from the evidence matrix and the pipeline's prerequisite table. 'Quantitative effect' says "
                "whether the matrix holds a method-passed treatment-effect comparison; it is not a statement that the option works. "
                + RESPONSE_STAGE_LIMITATION)


def quantitative_effect_text(methods_passed: str) -> str:
    """Plain statement of whether the matrix has a quantitative treatment-effect comparison for an option."""
    mp = str(methods_passed or "").strip()
    if not mp or mp == "none":
        return "None: no treatment-effect comparison passed a method"
    if "M2" in mp:
        return "Comparison passed a method (see evidence table, not an effect claim): " + mp
    return "Descriptive only, no effect estimate: " + mp


def prerequisites() -> dict:
    """{option code: method it presupposes} from decision_pipeline's own table (empty if the table is not exposed)."""
    from src.shoreline_remediation import decision_pipeline as DP
    return dict(getattr(DP, "_PREREQUISITE", {}) or {})


def option_profile_rows(codes, esi: str, category_by_code: dict | None = None) -> list:
    """[{Option, Assessment category, Potential harm, Prerequisite, Evidence strength, Quantitative effect, Evidence sources}] for the
    option codes present in the matrix of this habitat, in the given order."""
    pre = prerequisites()
    out = []
    for r in evidence_for(codes, esi):
        code = r["technique_code"]
        out.append({
            "Option": r["technique_label"],
            "Assessment category": (category_by_code or {}).get(code, "not stated"),
            "Potential harm": r["potential_harm"] or "not stated",
            "Prerequisite": ("presupposes " + E.plain_name(pre[code])) if code in pre else "none recorded",
            "Evidence strength": f"{r['counted_independent_studies_max']} counted independent stud(ies) at most; "
                                 f"{r['studies_if_ai_verified_max']} if AI-extracted rows were verified",
            "Quantitative effect": quantitative_effect_text(r["methods_passed"]),
            "Habitat applicability": r["applicability_limitations"] or "not stated",
        })
    return out
