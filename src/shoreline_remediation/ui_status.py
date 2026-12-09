"""V6.2 Session 5: one shared vocabulary for scientific status and habitat quality (no Streamlit import).

Two separate scales that must never be merged:

- SCIENTIFIC STATUS of a number or curve: what kind of value it is (observed, satellite-derived, a validated model output
  within scope, an experimental or extrapolated model output, a user hypothetical, or no number because evidence is
  insufficient).
- HABITAT QUALITY of a mapped point (the Session 2 HQ-1.0 gate): whether the point is confirmed to be the habitat a model
  represents. Habitat quality is about the INPUT, not about how good any forecast is.

Pages render these as small labelled pills (`pill_html`) so the same words and colours appear everywhere. Nothing here
changes a value, a model status or a recommendation; it only names what the caller already knows.
"""
from __future__ import annotations

import html

# key -> (label, plain-language meaning, colour). Colours come from the CLAUDE.md palette plus two muted accents.
STATUS = {
    "observed": ("Observed", "Measured in the field at this place and time, from a cited source record.", "#B6D9CF"),
    "satellite": ("Satellite-derived", "Computed from satellite or aerial imagery (for example WorldCover, Landsat, NAIP); "
                  "an input, not a field measurement.", "#4E9BE8"),
    "validated": ("Validated within scope", "Output of a model that passed independent held-out validation, used inside the "
                  "scope it was validated for.", "#28B8A5"),
    "experimental": ("Experimental or extrapolated", "Research estimate: the model is not validated, failed a readiness gate, "
                     "or is used outside its validated scope. Not an operational forecast.", "#E0A458"),
    "hypothetical": ("Hypothetical", "Calculated from assumptions you entered or accepted; not a prediction and not "
                     "evidence of treatment effect.", "#A78BFA"),
    "insufficient": ("Insufficient evidence", "No number is shown: inputs are missing or invalid, the habitat is not "
                     "represented, or no study supports an estimate.", "#A6B2C2"),
}
STATUS_ORDER = tuple(STATUS)

HABITAT = {
    "qualified": ("Qualified habitat", "Session 2 habitat gate: evidence agrees this is a marsh edge of the kind the "
                  "models represent. This says nothing about forecast accuracy.", "#28B8A5"),
    "uncertain": ("Uncertain habitat", "Session 2 habitat gate: partial or conflicting evidence (probable marsh edge). "
                  "Treat any forecast here with extra caution.", "#E0A458"),
    "not_applicable": ("Not applicable habitat", "Session 2 habitat gate: evidence points to a non-marsh shoreline. Marsh "
                       "models do not apply.", "#E07A7A"),
    "missing": ("Habitat information missing", "Not enough input data to judge the habitat.", "#A6B2C2"),
}
HABITAT_ORDER = tuple(HABITAT)

# Session 2 qualification categories (src/shoreline_remediation/habitat_qualification.py) -> habitat-quality key.
HQ_CATEGORY_TO_HABITAT = {
    "qualified_marsh_edge": "qualified",
    "probable_marsh_edge": "uncertain",
    "non_marsh_shoreline": "not_applicable",
    "insufficient_data": "missing",
}


def status_label(key: str) -> str:
    return STATUS[key][0]


def status_meaning(key: str) -> str:
    return STATUS[key][1]


def habitat_label(key: str) -> str:
    return HABITAT[key][0]


def habitat_meaning(key: str) -> str:
    return HABITAT[key][1]


def habitat_key(hq_category: str | None) -> str:
    """Habitat-quality key for a Session 2 category; unknown or missing categories are 'missing', never 'qualified'."""
    return HQ_CATEGORY_TO_HABITAT.get(str(hq_category or "").strip(), "missing")


def _pill(text: str, colour: str, title: str, kind: str) -> str:
    return (f'<span class="sr-pill sr-pill-{kind}" title="{html.escape(title, quote=True)}" '
            f'style="display:inline-block;padding:2px 10px;border-radius:999px;border:1px solid {colour};'
            f'color:{colour};font-size:0.78rem;line-height:1.5;white-space:nowrap;">{html.escape(text)}</span>')


def pill_html(key: str) -> str:
    """Pill for a scientific-status key. Raises KeyError for an unknown key (no silent default)."""
    label, meaning, colour = STATUS[key]
    return _pill(label, colour, meaning, "status")


def habitat_pill_html(key: str) -> str:
    """Pill for a habitat-quality key, prefixed so it cannot be read as model confidence."""
    label, meaning, colour = HABITAT[key]
    return _pill(f"Habitat: {label.replace(' habitat', '').lower()}" if key != "missing" else "Habitat: information missing",
                 colour, meaning, "habitat")


def legend_rows() -> list[dict]:
    """Rows for a combined legend: both scales, clearly separated."""
    return ([dict(scale="Scientific status of a value", key=k, label=v[0], meaning=v[1]) for k, v in STATUS.items()]
            + [dict(scale="Habitat quality of a point (input check, not forecast confidence)", key=k, label=v[0],
                    meaning=v[1]) for k, v in HABITAT.items()])
