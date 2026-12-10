"""V8.2 WP10: research monitoring checklist derived from a run_decision() report (no Streamlit, no new calculation).

Every item is traced to the report field that raised it: an abstention, a scope reason, an assumed input, a
forecast endpoint whose observations would allow same-quantity updating, or a missing-information field of the
evidence matrix. Items are research follow-up, NOT operational requirements: no frequencies, deadlines, thresholds
or prescriptions are invented, and the list is in report order (a display convention, not a priority ranking).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

from . import advisor_view as AV

DISCLAIMER = ("Research monitoring considerations, derived from what this assessment could not establish. They are not "
              "operational requirements, have no prescribed frequency or deadline, and are listed in report order, not "
              "ranked.")

# Endpoint -> what a same-quantity observation would be (used only to name the quantity and unit; no protocol implied).
ENDPOINT_OBSERVATIONS = {
    "cumulative_edge_loss": ("marsh-edge position (repeat survey or imagery digitised to the edge)", "m"),
}
ABSTENTION_GAPS = {
    "insufficient_evidence": "treatment-response observations at comparable sites (treated and untreated, same endpoint)",
    "outside_validated_scope": "observations of the forecast endpoint at this site, to check the extrapolation",
    "no_model": "baseline and repeat observations of the endpoint, since no model represents it here",
}


OUTCOME_KINDS = ("no_recommendation",)   # assessment outcomes, not information gaps


@dataclass(frozen=True)
class Item:
    topic: str            # what is missing or uncertain
    observation: str      # what kind of observation would address it (quantity, unit where defined)
    source_field: str     # report field that raised the item
    category: str         # missing_input | applicability | endpoint | uncertainty | evidence_gap


def checklist(report) -> list:
    items, seen = [], set()

    def add(it: Item):
        key = (it.topic, it.category)
        if key not in seen:
            seen.add(key)
            items.append(it)

    char = getattr(report, "characterisation", {}) or {}
    for key in ("oiling_basis", "noaa_oil_category_basis", "oil_source"):
        val = str(char.get(key) or "")
        if "ASSUMED" in val or val in ("default", "assumed"):
            add(Item(f"{key.replace('_', ' ')} is assumed: {val}", "a site record of the measured value with its date "
                     "and source", f"characterisation.{key}", "missing_input"))
    for a in char.get("assumptions") or []:
        add(Item(f"assumed input: {a}", "a measured or recorded value replacing the assumption",
                 "characterisation.assumptions", "missing_input"))
    for r in char.get("scope_reasons") or []:
        add(Item(f"outside validated scope: {r}", "observations of the affected endpoint at this site",
                 "characterisation.scope_reasons", "applicability"))
    for a in getattr(report, "abstentions", []) or []:
        kind = a.get("kind", "") if isinstance(a, dict) else ""
        if kind in OUTCOME_KINDS:
            continue
        text = a.get("text", str(a)) if isinstance(a, dict) else str(a)
        add(Item(text, ABSTENTION_GAPS.get(kind, "observations that would address this gap"), f"abstentions[{kind}]",
                 "evidence_gap" if kind == "insufficient_evidence" else "applicability"))
    plots = getattr(report, "plots", {}) or {}
    for name, (quantity, unit) in ENDPOINT_OBSERVATIONS.items():
        p = plots.get(name)
        if isinstance(p, dict) and p.get("series"):
            add(Item(f"forecast endpoint '{name}' ({p.get('unit', unit)}) has an interval that new observations could "
                     "narrow", f"{quantity}, in {p.get('unit', unit)}, same spatial support and stated measurement "
                     "error (enables same-quantity updating)", f"plots.{name}", "uncertainty"))
    natural, eligible, excluded = AV.option_groups(report)
    codes = [n for _, _, its in eligible for n, _ in its] + [n for n, _ in (excluded[2] if excluded else [])]
    for m in AV.monitoring_items(natural, report, codes, AV.esi_code(report)) or []:
        add(Item(str(m), "as stated in the evidence record", "evidence_matrix.missing_information", "evidence_gap"))
    tier = str(getattr(report, "scope_tier", "") or "")
    if tier and tier != "validated":
        add(Item(f"scope tier is '{tier}'", "independent observations at this site before any number is relied on",
                 "scope_tier", "applicability"))
    return items


def as_rows(report) -> list:
    return [asdict(i) for i in checklist(report)]
