"""V6 Session 2: provenance badges and the identical-starter disclosure (no Streamlit).

Every input value shown by Scenario Studio gets one badge saying where it came from. The badge is derived from the input's saved
origin, its value and (for the quick view's starters) its note; nothing here changes an input or an identity. The page draws the
badges as pills (ui_components.origin_badge_html) and the HTML report prints the same labels.

The identical-starter check finds scenarios whose intervention effects are all still the untouched illustrative starter and
whose calculation inputs are otherwise the same: their curves coincide whatever technique name they carry, because no efficacy
is ever inferred from a name.
"""
from __future__ import annotations

import json
from collections import Counter

STARTER_PREFIX = "Starter assumption"            # quick.STARTER_NOTE starts with this
BADGES = {
    "observed": ("Observed", "Observed at this station, from its source record."),
    "derived": ("Derived", "Derived from cited observations."),
    "evidence_adopted": ("Adopted from cited evidence",
                         "Adopted from a cited evidence record; at this point it is still an assumption, never a local "
                         "observation."),
    "starter": ("Illustrative starter",
                "A round illustrative starter value: not measured, not derived from any site and the same for every "
                "technique. Replace it with your own assumption."),
    "user_assumption": ("User assumption", "Your assumed value: not a measurement or a demonstrated treatment effect."),
    "demonstration": ("Demonstration value", "A synthetic demonstration value, not real data."),
    "unavailable": ("Unavailable", "Not entered: a missing value is never treated as zero."),
}
ORDER = tuple(BADGES)
ORIGIN_BADGE = {"observed": "observed", "derived": "derived", "evidence_adopted": "evidence_adopted",
                "user_assumption": "user_assumption", "demonstration_fixture": "demonstration"}
IDENTICAL_STARTER = ("Selected techniques currently share the same illustrative starter assumption; curves coincide until you "
                     "enter technique-specific assumed effects. The platform does not infer numerical efficacy from a "
                     "technique name.")


def badge(value, origin: str | None, note: str | None = "") -> str:
    """Badge key of one input."""
    if value is None:
        return "unavailable"
    if origin == "user_assumption" and str(note or "").startswith(STARTER_PREFIX):
        return "starter"
    return ORIGIN_BADGE.get(origin or "", "user_assumption")


def badge_of(inp) -> str:
    """Badge key of an input given as a draft dict or a workspace.Input."""
    if isinstance(inp, dict):
        return badge(inp.get("value"), inp.get("origin"), inp.get("note"))
    return badge(inp.value, inp.origin, getattr(inp, "note", ""))


def label(key: str) -> str:
    return BADGES[key][0]


def explanation(key: str) -> str:
    return BADGES[key][1]


def summary(keys) -> list:
    """[(badge key, count)] in ORDER, for a trajectory or a table built from several inputs."""
    c = Counter(keys)
    return [(k, c[k]) for k in ORDER if c[k]]


def summary_text(keys) -> str:
    """'Inputs: 3 illustrative starter, 1 user assumption' for captions and the report."""
    parts = [f"{n} {label(k).lower()}" for k, n in summary(keys)]
    return "Inputs: " + ", ".join(parts) if parts else "Inputs: none"


def scenario_badges(s: dict, point_id: str | None = None) -> list:
    """Badge keys of every input of one draft scenario (optionally one point)."""
    out = []
    blocks = [s.get("initial_conditions") or {}, (s.get("reference") or {}).get("parameters") or {}]
    if s.get("intervention"):
        blocks.append(s["intervention"].get("parameters") or {})
    for block in blocks:
        for pid, params in block.items():
            if point_id is None or pid == point_id:
                out += [badge_of(inp) for inp in params.values()]
    return out


def workspace_scenario_badges(s, point_id: str | None = None) -> list:
    """Badge keys of every input of one validated workspace.Scenario (optionally one point)."""
    blocks = [s.initial_conditions, s.reference] + ([s.intervention.parameters] if s.intervention else [])
    return [badge_of(i) for b in blocks for pid, params in b.items() if point_id is None or pid == point_id
            for i in params.values()]


def _values(block: dict) -> dict:
    return {pid: {k: inp.get("value") for k, inp in params.items()} for pid, params in (block or {}).items()}


def _untouched_starter(s: dict) -> bool:
    iv = s.get("intervention")
    if not iv:
        return False
    inputs = [inp for params in (iv.get("parameters") or {}).values() for inp in params.values()]
    return bool(inputs) and all(badge_of(inp) == "starter" for inp in inputs)


def _calculation_key(s: dict) -> str:
    iv = s["intervention"]
    return json.dumps({"endpoint": s.get("endpoint"), "equation": s.get("equation"),
                       "point_ids": sorted(s.get("point_ids") or []), "start_date": s.get("start_date"),
                       "end_date": s.get("end_date"), "metadata": s.get("endpoint_metadata") or {},
                       "initial": _values(s.get("initial_conditions")),
                       "reference": _values((s.get("reference") or {}).get("parameters")),
                       "intervention": {"start_date": iv.get("start_date"), "peak_date": iv.get("peak_date") or "",
                                        "end_date": iv.get("end_date") or "", "parameters": _values(iv.get("parameters"))}},
                      sort_keys=True, default=str)


def coinciding_starter_groups(draft: dict) -> list:
    """Groups (lists of scenario IDs, two or more) of scenarios whose intervention effects are all untouched starters and
    whose calculation inputs are otherwise identical, so their intervention curves coincide."""
    groups: dict = {}
    for s in draft.get("scenarios") or []:
        if _untouched_starter(s):
            groups.setdefault(_calculation_key(s), []).append(s["scenario_id"])
    return [g for g in groups.values() if len(g) >= 2]
