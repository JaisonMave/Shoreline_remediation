"""V7.0-5: one vocabulary for what a displayed line or number is (no Streamlit).

Five categories, never merged on one axis without their labels:

- observed      measured field data (a station, a plot, an imagery-derived observation);
- validated     a registered model inside its validated scope (`applicability.VALIDATED`);
- experimental  a registered experimental model, or any model outside its validated scope (an extrapolation);
- empirical     a fitted baseline or summary curve of observations (e.g. a no-skill constant or a published median curve);
- hypothetical  Scenario Studio arithmetic conditional on user assumptions (`scenario_studio.workspace.HYPOTHETICAL_LABEL`).

`category_of_applicability` maps an applicability status; an abstention has no category because it shows no number.
Scenario Studio exports are not changed: their existing `label` field already names them hypothetical, and
`category_of_export` reads it, so replay digests stay identical.
"""
from __future__ import annotations

from . import applicability as A

OBSERVED, VALIDATED, EXPERIMENTAL, EMPIRICAL, HYPOTHETICAL = "observed", "validated", "experimental", "empirical", "hypothetical"
CATEGORIES = (OBSERVED, VALIDATED, EXPERIMENTAL, EMPIRICAL, HYPOTHETICAL)
LABELS = {
    OBSERVED: "Observed (measured field data)",
    VALIDATED: "Validated model prediction (inside its validated scope)",
    EXPERIMENTAL: "Experimental model estimate or extrapolation (not validated here)",
    EMPIRICAL: "Empirical baseline or summary of observations (not a site forecast)",
    HYPOTHETICAL: "Hypothetical scenario output (conditional on stated assumptions)",
}
_FROM_STATUS = {A.VALIDATED: VALIDATED, A.EXPERIMENTAL: EXPERIMENTAL, A.EXTRAPOLATION: EXPERIMENTAL}


def category_of_applicability(status: str) -> str | None:
    """Category of a model number with this applicability status; None for an abstention (no number is shown)."""
    if status == A.ABSTAIN:
        return None
    try:
        return _FROM_STATUS[status]
    except KeyError:
        raise ValueError(f"unknown applicability status {status!r}") from None


def category_of_export(record: dict) -> str:
    """Category of a Scenario Studio export record: always hypothetical; refuses a record without the hypothetical label."""
    from .scenario_studio import workspace as WS
    if record.get("label") != WS.HYPOTHETICAL_LABEL:
        raise ValueError("record does not carry the Scenario Studio hypothetical label; its category cannot be assumed")
    return HYPOTHETICAL


def label(category: str) -> str:
    return LABELS[category]
