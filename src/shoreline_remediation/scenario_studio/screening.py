"""V6 Session 2: read-only Evidence Assessment screening annotations for an explicitly mapped technique (no Streamlit).

An intervention in a workspace may carry an optional `technique_code`, chosen explicitly by the user (never inferred from the
intervention's name). This module turns that code and the scenario's point habitats into exclusion and harm annotations taken
from the Evidence Assessment's habitat-level screening.

Scenario Studio does not import the Evidence Assessment (its calculations stay independent of the screening). The screening is
read from technique_screening.json, a deterministic catalogue written by scripts/build_technique_screening.py, which runs
decision_pipeline.run_decision() read-only over every habitat-level input combination the Assessment pages offer (oil category,
oiling class and, for beaches and rocky shores, wave exposure; site-default season). The catalogue records the pipeline version
and the knowledge-table checksums it was built from.

Rules:
- Annotations never change a value, an input identity (input_sha256, scenario_input_sha256, point_input_sha256) or a
  calculation_id. They are recorded in the report and the run manifest only.
- The wording is never permissive. "Not excluded" is not a recommendation or an efficacy claim; an unmapped intervention or
  a habitat without an Assessment entry is "not screened" (unknown, not absent).
- Scenario Studio does not know the user's oil, oiling or exposure, so the annotation reports how many habitat-level
  combinations exclude or flag the technique and, where one input explains it, under which conditions.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from src.shoreline_remediation import integrity as IG

CATALOGUE_PATH = Path(__file__).resolve().with_name("technique_screening.json")
CATALOGUE_VERSION = "shoreline-technique-screening/1"
RECORD_VERSION = "shoreline-scenario-screening/1"
HASH_POLICY = IG.PORTABLE_TEXT_V1
NOT_MAPPED = ("Not screened: no technique is mapped to this intervention, so no Evidence Assessment exclusion or harm warning "
              "can be shown. An assumed intervention here has not passed operational screening and may be excluded there.")
CAVEAT = ("Read-only, habitat-level screening from the Evidence Assessment (oil category, oiling class and, for beaches and "
          "rocky shores, wave exposure; site-default season). It never changes a value, an identity or a recommendation here, "
          "and an assumed effect in a scenario does not make an excluded technique admissible. Not excluded is not a "
          "recommendation, an efficacy claim or site-specific screening.")
STATE_LABELS = {"excluded": "Excluded", "excluded_some": "Excluded under some conditions", "harm_flagged": "Harm warning",
                "not_screened": "Not screened", "not_excluded": "Not excluded (not a recommendation)"}
SEVERITY = ("excluded", "excluded_some", "harm_flagged", "not_screened", "not_excluded")
DIMENSION_LABELS = {"oil_category": "oil category", "oiling_class": "oiling class", "wave_exposure": "wave exposure"}
VALUE_LABELS = {"Very_Light": "very light", "NOO": "no oil observed", "very_high": "very high"}


class ScreeningError(ValueError):
    pass


@lru_cache(maxsize=1)
def _load() -> tuple:
    raw = CATALOGUE_PATH.read_bytes()
    cat = json.loads(raw.decode("utf-8"))
    if cat.get("catalogue_version") != CATALOGUE_VERSION:
        raise ScreeningError(f"{CATALOGUE_PATH.name} is not a {CATALOGUE_VERSION} catalogue")
    return cat, IG.sha256_bytes(raw, HASH_POLICY, name=CATALOGUE_PATH.name)


def catalogue() -> dict:
    return _load()[0]


def catalogue_sha256() -> str:
    return _load()[1]


def technique_codes() -> tuple:
    """Evidence Assessment option codes that can be mapped (natural recovery is the reference, not a technique)."""
    return tuple(catalogue()["techniques"])


def technique_label(code: str) -> str:
    return catalogue()["techniques"].get(code, code)


def habitat_esi(habitat: str) -> str:
    from src.shoreline_remediation import habitat as H
    return H.normalise(habitat)


def _habitat_label(esi: str) -> str:
    h = catalogue()["habitats"].get(esi)
    if h:
        return h["label"]
    from src.shoreline_remediation import habitat as H
    row = H.table().get(esi)
    return row.name if row else "unrecognised habitat"


def _value(v: str) -> str:
    return VALUE_LABELS.get(v, str(v).replace("_", " ").lower())


def _condition(dims: list, combos: list, hits: set) -> str:
    """' when <one input> is <values>' if a single input explains exactly which combinations are hit, else ''."""
    if not dims or not hits or len(hits) == len(combos):
        return ""
    for d, name in enumerate(dims):
        values = {combos[i][d] for i in hits}
        if {i for i, c in enumerate(combos) if c[d] in values} == hits:
            order = [v for v in dict.fromkeys(c[d] for c in combos) if v in values]
            return f" (when the {DIMENSION_LABELS.get(name, name)} is {' or '.join(_value(v) for v in order)})"
    return " (the conditions combine several inputs; see the Evidence Assessment)"


def habitat_annotation(code: str, esi: str) -> dict:
    """Screening of one technique on one shoreline type (ESI code)."""
    label = _habitat_label(esi)
    where = f"{label} (ESI {esi})" if esi != "unknown" else "this habitat"
    h = catalogue()["habitats"].get(esi)
    if h is None or code not in h["techniques"]:
        return {"esi": esi, "habitat_label": label, "state": "not_screened", "state_label": STATE_LABELS["not_screened"],
                "combinations": 0, "excluded": 0, "harm_flagged": 0, "harm_removed": 0, "excluded_when": "",
                "message": (f"Not screened for {where}: the Evidence Assessment has no habitat-level entry for this shoreline "
                            "type, so exclusions and harm warnings are unknown, not absent."),
                "reasons": [], "advisory_notes": []}
    t = h["techniques"][code]
    status, combos, dims = t["status"], h["combinations"], h["dimensions"]
    n, e, f = len(status), t["excluded"], t["harm_flagged"]
    ex = {i for i, c in enumerate(status) if c == "E"}
    fl = {i for i, c in enumerate(status) if c == "F"}
    if n and e == n:
        state = "excluded"
        msg = (f"Excluded by the Evidence Assessment for {where} in all {n} habitat-level input combination"
               f"{'s' if n != 1 else ''} it offers. The assumed effect in this scenario is hypothetical arithmetic and does "
               "not make this technique admissible.")
    elif e:
        state = "excluded_some"
        msg = (f"Excluded by the Evidence Assessment for {where} in {e} of {n} habitat-level input combinations"
               f"{_condition(dims, combos, ex)}. This page does not know your oil, oiling or exposure: check the Evidence "
               "Assessment before treating this technique as usable."
               + (f" Harm warning in {f} further combination{'s' if f != 1 else ''}{_condition(dims, combos, fl)}."
                  if f else ""))
    elif f:
        state = "harm_flagged"
        msg = (f"Harm warning for {where}: not excluded, but the Evidence Assessment's do-no-harm step flags this technique "
               f"in {f} of {n} habitat-level input combinations{_condition(dims, combos, fl)}.")
    else:
        state = "not_excluded"
        msg = (f"Not excluded and not harm-flagged by the Evidence Assessment for {where} in any of its {n} habitat-level "
               "input combinations. This is not a recommendation, an efficacy claim or site-specific screening.")
    return {"esi": esi, "habitat_label": label, "state": state, "state_label": STATE_LABELS[state], "combinations": n,
            "excluded": e, "harm_flagged": f, "harm_removed": t["harm_removed"], "excluded_when": _condition(dims, combos, ex),
            "message": msg, "reasons": [dict(r) for r in t["reasons"]], "advisory_notes": list(t["advisory_notes"])}


def annotate_intervention(technique_code: str, habitats) -> dict:
    """Annotation of one intervention from its technique code and the habitats of the scenario's points."""
    if not technique_code:
        return {"technique_code": "", "technique_label": "", "state": "not_mapped",
                "state_label": STATE_LABELS["not_screened"], "message": NOT_MAPPED, "habitats": []}
    if technique_code not in technique_codes():
        raise ScreeningError(f"unknown technique code {technique_code!r}")
    esis = list(dict.fromkeys(habitat_esi(h) for h in habitats))
    per = [habitat_annotation(technique_code, esi) for esi in esis]
    state = min((p["state"] for p in per), key=SEVERITY.index) if per else "not_screened"
    name = technique_label(technique_code)
    if not per:
        message = f"{name}: not screened, because this scenario has no point."
    elif len(per) == 1:
        message = f"{name}: {per[0]['message']}"
    else:
        message = (f"{name}: {STATE_LABELS[state]} on at least one of this scenario's {len(per)} shoreline types. "
                   + " ".join(p["message"] for p in per))
    return {"technique_code": technique_code, "technique_label": name, "state": state, "state_label": STATE_LABELS[state],
            "message": message, "habitats": per}


def annotate(ws, s) -> dict | None:
    """Annotation of one validated scenario's intervention, or None when it has no intervention."""
    iv = s.intervention
    if iv is None:
        return None
    habitats = [ws.point(pid).habitat for pid in sorted(s.point_ids) if ws.point(pid) is not None]
    return {"scenario_id": s.scenario_id, "intervention_id": iv.intervention_id,
            **annotate_intervention(iv.technique_code, habitats)}


def annotations(ws) -> list:
    return [a for a in (annotate(ws, s) for s in sorted(ws.scenarios, key=lambda s: s.scenario_id)) if a is not None]


def record(ws) -> dict:
    """The manifest block: catalogue provenance and every scenario's annotation. Outside every input identity."""
    cat = catalogue()
    return {"record_version": RECORD_VERSION, "catalogue": CATALOGUE_PATH.name, "catalogue_version": cat["catalogue_version"],
            "catalogue_sha256": catalogue_sha256(), "hash_policy": HASH_POLICY, "pipeline_version": cat["pipeline_version"],
            "knowledge_checksums": dict(cat["knowledge_checksums"]), "caveat": CAVEAT, "annotations": annotations(ws)}
