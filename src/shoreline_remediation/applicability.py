"""Unified applicability interface (V6.3 WP 6.3-7).

One pure function, `assess()`, says for a registered model and a query context whether a number may be shown and how it
must be labelled. It does not compute any forecast and does not change any model. It encodes, in one place, rules that
were spread across `decision_pipeline`, `site_evidence` and the registry:

* Missing or invalid essential inputs, an unsupported habitat, or a mismatched analyte / matrix / depth / basis
  -> ``abstain`` (no number).
* Inputs present and habitat supported but outside the validated geography, horizon or input quality
  -> ``extrapolation`` (owner decision, 8 December 2026: compute and label, never grade validated).
* Inside every documented scope dimension -> ``validated_in_scope`` only if the registry state is validated; otherwise
  ``experimental_in_scope``.

Geographic boxes are derived from the models' own training or validation data (sources named beside each box and
checked by tests/test_v6_3_applicability.py). A box is a bounding rectangle, so "inside the box" is necessary, not
sufficient, for being in scope; callers with finer information (e.g. site status) should pass it as `extra_reasons`.

Treatment effects: `treatment_effect_availability()` reads the frozen V6.2 feasibility matrix and reports whether any
treatment-effect estimate is supported for a habitat x technique. Eligibility is never effectiveness.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

VALIDATED = "validated_in_scope"
EXPERIMENTAL = "experimental_in_scope"
EXTRAPOLATION = "extrapolation"
ABSTAIN = "abstain"
STATUSES = (VALIDATED, EXPERIMENTAL, EXTRAPOLATION, ABSTAIN)

STATUS_LABELS = {
    VALIDATED: "Validated prediction (within its validated scope)",
    EXPERIMENTAL: "Experimental estimate (within the data it was built on; not validated)",
    EXTRAPOLATION: "Extrapolation outside the validated scope (not a validated prediction)",
    ABSTAIN: "No number: the model does not apply here",
}

# Bounding boxes (lat_min, lat_max, lon_min, lon_max).
# edge_loss_v1: models/p5_edge_loss_v1.json "training_box" (12,696 Louisiana NAIP cells).
EDGE_LOSS_BOX = (29.04757, 30.32032, -91.14198, -89.37836)
# pah_decline_v1: the 200 DWH soil-PAH stations, results/pah_decline/station_campaign.csv (LA to AL).
PAH_DWH_STATION_BOX = {"lat_min": 28.99776, "lat_max": 30.387585, "lon_min": -91.1118, "lon_max": -87.45789}
# V8.1 audit (W81-1): each class-specific PAH half-life was fitted only on the stations of that SCAT oiling class, and
# every classed station lies at or west of -88.82 (Louisiana plus one Mississippi station). The 31 stations east of it
# (MS, AL, FL) have no SCAT class within 100 m ("unknown") and inform only the pooled fit. So the all-station box above is
# necessary for a class-specific half-life but not sufficient: the site must also lie in the box of its own class.
# Source: results/pah_decline/station_campaign.csv (oil_class per station); checked by tests/test_v8_1_pah_class_scope.py.
PAH_CLASS_STATION_BOX = {
    "heavy": (29.00473, 29.891505, -90.65747, -88.827775),        # 38 stations
    "moderate": (29.06454, 29.95502, -91.10447, -88.82439),       # 26 stations
    "light": (28.99776, 30.14276, -91.1118, -88.82361),           # 24 stations
    "very_light": (29.00787, 29.98057, -91.04939, -88.83343),     # 10 stations
    "none": (29.09355, 29.95869, -90.88777, -88.830245),          # 46 stations
}
# SCAT max_oiling names and model class keys -> class key (anything else uses the pooled fit and the all-station box).
PAH_CLASS_KEY = {"heavy": "heavy", "moderate": "moderate", "light": "light", "very_light": "very_light",
                 "very light": "very_light", "none": "none", "noo": "none"}


def pah_class_scope_reasons(oiling_class, lat, lon) -> list:
    """Out-of-scope reasons for a class-specific PAH half-life at (lat, lon): empty if the class is pooled/unknown or
    the site lies inside the box of the stations of that class."""
    key = PAH_CLASS_KEY.get(str(oiling_class).strip().lower()) if oiling_class is not None else None
    if key is None or lat is None or lon is None or _missing(lat) or _missing(lon):
        return []
    box = PAH_CLASS_STATION_BOX[key]
    if _in_box(box, float(lat), float(lon)):
        return []
    return [f"the '{key}' PAH half-life was fitted only on '{key}' SCAT-class stations (lat {box[0]:.2f} to {box[1]:.2f}, "
            f"lon {box[2]:.2f} to {box[3]:.2f}); no station of that class lies at this site's position, so the class "
            "half-life is an extrapolation here"]
# beach_sand_persistence_v1: 3,007 DWH SCAT segments, data/external/scat_dwh_mobile/beach_series.csv (MS, AL, FL).
BEACH_SCAT_BOX = (29.5874, 30.5217, -89.5287, -84.179)


def _pah_box() -> tuple:
    b = PAH_DWH_STATION_BOX
    return (b["lat_min"], b["lat_max"], b["lon_min"], b["lon_max"])


@dataclass(frozen=True)
class ModelScope:
    model_id: str
    habitats: tuple                 # habitat classes the model represents
    required_inputs: tuple          # essential inputs; any missing -> abstain
    box: tuple | None               # geographic bounding box of training/validation data, or None (no box)
    geography_text: str
    # (min, max) years covered by the fitting data, or None for a rate model with no horizon. Sources: pah_decline_v1 t of
    # station campaigns 0.969-3.644 y (station_campaign.csv); veg_recovery_v1 "extrapolation_beyond_t" 7.5 y with t from
    # 0.5 y (card); composer 2-8 y (run_decision refuses others); mangrove years 1-5 (card); beach 90-730 days (card).
    horizon_years: tuple | None
    analyte: str | None = None      # chemistry models: required analyte definition
    matrix: str | None = None
    depth_cm: tuple | None = None   # (top, bottom) of the depth interval the model represents
    basis: str | None = None        # e.g. "dry weight"
    region_tags: tuple = ()         # explicit site tags accepted as in-geography where no box exists
    # V8.1 audit (W81-1): validated scope is a set of mapped units, not the box around them. When set, a site inside the
    # box is in scope only if the caller confirms it is one of those units (`site_confirmed=True`); otherwise the box is
    # treated as necessary but not sufficient and the status is capped at extrapolation.
    confirmation_text: str | None = None


SCOPES = {
    "edge_loss_v1": ModelScope("edge_loss_v1", ("salt_marsh",),
                               ("water_1km_2010", "water_250m_2010", "fetch_mean_m", "pre_rate"), EDGE_LOSS_BOX,
                               "Louisiana basins Terrebonne, Barataria and Breton (training box)", None,
                               confirmation_text="one of the 12,696 in-scope mapped NAIP cells with its own 2010 inputs"),
    "pah_decline_v1": ModelScope("pah_decline_v1", ("salt_marsh",), ("oiling_class",), _pah_box(),
                                 "Deepwater Horizon soil-PAH station area (LA to AL)", (0.969, 3.644),
                                 analyte="PAH sum", matrix="soil", depth_cm=(0, 2)),
    "veg_recovery_v1": ModelScope("veg_recovery_v1", ("salt_marsh",), (), _pah_box(),
                                  "Deepwater Horizon northern Gulf marsh studies (approximated by the DWH PAH station "
                                  "area)", (0.5, 7.5)),
    "composer_natural_recovery_v1": ModelScope("composer_natural_recovery_v1", ("salt_marsh",),
                                               ("water_1km_2010", "water_250m_2010", "fetch_mean_m", "pre_rate"),
                                               EDGE_LOSS_BOX, "Louisiana basins (training box)", (2, 8),
                                               confirmation_text="one of the in-scope mapped NAIP cells with its own "
                                                                 "2010 inputs"),
    "mangrove_damage_v1": ModelScope("mangrove_damage_v1", ("mangrove",), ("year_since_spill",), None,
                                     "Bahia Las Minas, Panama (1986 spill) only", (1, 5),
                                     region_tags=("bahia_las_minas",)),
    "beach_sand_persistence_v1": ModelScope("beach_sand_persistence_v1", ("sand_beach",), ("first_oiling_group",),
                                            BEACH_SCAT_BOX, "DWH SCAT sand beaches (MS, AL, FL)", (0.25, 2.0)),
    "hier_transfer_v1": ModelScope("hier_transfer_v1", ("salt_marsh",),
                                   ("water_1km_2010", "water_250m_2010", "fetch_mean_m", "pre_rate"), EDGE_LOSS_BOX,
                                   "Fitted on three Louisiana basins; calibrated in Texas only", None,
                                   region_tags=("texas_txy",)),
}

POOR_INPUT_GRADES = {"poor", "low", "d", "unverified", "derived_unchecked"}


@dataclass
class Applicability:
    model_id: str
    registry_state: str
    status: str
    label: str
    reasons: list = field(default_factory=list)          # why the status is not the best one
    abstain_reasons: list = field(default_factory=list)  # non-empty only when status is ABSTAIN

    @property
    def shows_number(self) -> bool:
        return self.status != ABSTAIN

    @property
    def may_be_called_validated(self) -> bool:
        return self.status == VALIDATED


def _missing(v) -> bool:
    if v is None:
        return True
    if isinstance(v, float) and not math.isfinite(v):
        return True
    return isinstance(v, str) and not v.strip()


def _in_box(box: tuple, lat, lon) -> bool:
    return box[0] <= lat <= box[1] and box[2] <= lon <= box[3]


@lru_cache(maxsize=None)
def _registry_state(model_id: str) -> str:
    from . import registry
    try:
        return str(registry.get(model_id).state)
    except KeyError:
        pass
    try:
        return str(registry.card_only(model_id).state)   # card-only models are always experimental
    except KeyError:
        return "unregistered"


def assess(model_id: str, *, habitat_class: str | None, lat: float | None = None, lon: float | None = None,
           horizon_years: float | None = None, inputs: dict | None = None, input_grade: str | None = None,
           analyte: str | None = None, matrix: str | None = None, depth_cm: tuple | None = None,
           basis: str | None = None, region_tag: str | None = None, extra_reasons: list | None = None,
           registry_state: str | None = None, site_confirmed: bool = False) -> Applicability:
    """Applicability of `model_id` to one query. Pure apart from reading the registry state (pass `registry_state` to
    avoid that). `extra_reasons` are caller-known out-of-scope reasons (e.g. site status); they cap the status at
    extrapolation but never cause abstention. `site_confirmed` says the site is one of the model's own mapped in-scope
    units (needed where the scope sets `confirmation_text`)."""
    if model_id not in SCOPES:
        raise KeyError(f"no applicability scope for {model_id}; known: {sorted(SCOPES)}")
    sc = SCOPES[model_id]
    state = registry_state if registry_state is not None else _registry_state(model_id)
    inputs = inputs or {}
    abstain, outside = [], list(extra_reasons or [])

    if not habitat_class or habitat_class in ("unknown", "uncertain"):
        abstain.append("habitat not established; the model needs a confirmed habitat")
    elif habitat_class not in sc.habitats:
        abstain.append(f"habitat '{habitat_class}' is not represented by {model_id} (models: {', '.join(sc.habitats)})")
    miss = [k for k in sc.required_inputs if _missing(inputs.get(k))]
    if miss:
        abstain.append("missing or invalid essential input(s): " + ", ".join(miss))
    if sc.analyte is not None:
        if analyte is not None and analyte.strip().lower() != sc.analyte.lower():
            abstain.append(f"analyte '{analyte}' differs from the model's '{sc.analyte}' (PAH and TPH are not "
                           "interchangeable)")
        if matrix is not None and matrix.strip().lower() != sc.matrix:
            abstain.append(f"matrix '{matrix}' differs from the model's '{sc.matrix}'")
        if depth_cm is not None and sc.depth_cm is not None:
            top, bottom = depth_cm
            if top < sc.depth_cm[0] or bottom > sc.depth_cm[1]:
                abstain.append(f"depth {top}-{bottom} cm lies outside the modelled {sc.depth_cm[0]}-{sc.depth_cm[1]} cm")
        if basis is not None and sc.basis is not None and basis.strip().lower() != sc.basis:
            abstain.append(f"concentration basis '{basis}' differs from '{sc.basis}'")

    if not abstain:
        if sc.box is not None:
            if lat is None or lon is None or _missing(lat) or _missing(lon):
                outside.append(f"no coordinates: cannot confirm the site is within {sc.geography_text}")
            elif not _in_box(sc.box, float(lat), float(lon)) and region_tag not in sc.region_tags:
                outside.append(f"site lies outside {sc.geography_text}")
            elif model_id == "pah_decline_v1":
                outside.extend(pah_class_scope_reasons(inputs.get("oiling_class"), lat, lon))
            elif sc.confirmation_text and not site_confirmed:
                outside.append(f"inside the {sc.geography_text}, but not confirmed as {sc.confirmation_text}; the box "
                               "alone does not establish the validated scope")
        elif region_tag not in sc.region_tags:
            outside.append(f"the model covers {sc.geography_text}; any other site is an extrapolation")
        if horizon_years is not None and sc.horizon_years is not None:
            lo, hi = sc.horizon_years
            if not lo <= float(horizon_years) <= hi:
                outside.append(f"horizon {horizon_years:g} years lies outside the fitted {lo}-{hi} years")
        if input_grade is not None and input_grade.strip().lower() in POOR_INPUT_GRADES:
            outside.append(f"input quality '{input_grade}' is below the quality of the data the model was built on")

    if abstain:
        status, reasons = ABSTAIN, []
    elif outside:
        status, reasons = EXTRAPOLATION, outside
    elif state == "validated":
        status, reasons = VALIDATED, []
    else:
        status, reasons = EXPERIMENTAL, [f"registry state is '{state}'"]
    return Applicability(model_id, state, status, STATUS_LABELS[status], reasons, abstain)


# ---------------------------------------------------------------------------------------------------------------
# Treatment effects (frozen V6.2 feasibility protocol, docs/V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md)

FEASIBILITY_MATRIX = ROOT / "results/v6_2_treatment/feasibility_matrix_v2.csv"


@lru_cache(maxsize=1)
def _feasibility():
    import pandas as pd
    return pd.read_csv(FEASIBILITY_MATRIX, low_memory=False)


def treatment_effect_availability(technique: str, habitat_keyword: str = "marsh") -> dict:
    """What the frozen M1-M5 gates allow for a technique in habitats whose label contains `habitat_keyword`.

    Returns {'estimate_supported': bool, 'best_method': 'M1'..'M5' or None, 'cells': n, 'max_independent_studies': n,
    'statement': str}. 'estimate_supported' is True only if some cell meets M2 or better (an effect estimate with
    uncertainty). M1 alone is descriptive."""
    m = _feasibility()
    tech = m.technique.astype(str).str.lower()
    hab = m.habitat.astype(str).str.lower()
    sel = m[tech.str.contains(technique.lower(), regex=False) & hab.str.contains(habitat_keyword.lower(), regex=False)]
    if sel.empty:
        return {"estimate_supported": False, "best_method": None, "cells": 0, "max_independent_studies": 0,
                "statement": f"No treatment-response records for '{technique}' in {habitat_keyword} habitats; "
                             "no effect can be stated. Natural recovery remains the reference."}

    def _true(col):
        return sel[col].astype(str).str.lower().isin(["true", "1", "yes", "met"]).any()

    best = None
    for k in ("m5", "m4", "m3", "m2", "m1"):
        if k in sel and _true(k):
            best = k.upper()
            break
    supported = best in ("M2", "M3", "M4", "M5")
    nmax = int(sel.independent_studies.max())
    if supported:
        statement = (f"An effect estimate is supported under {best} for some cells; see the V6.5 analysis. Association "
                     "in observational data is not a validated causal prediction.")
    elif best == "M1":
        statement = ("Descriptive paired comparison only (M1: one independent study); no transferable effect estimate. "
                     "Natural recovery remains the reference.")
    else:
        statement = ("No treatment-effect estimate is supported by the frozen feasibility gates (M1-M5 not met). "
                     "Natural recovery remains the reference.")
    return {"estimate_supported": supported, "best_method": best, "cells": int(len(sel)),
            "max_independent_studies": nmax, "statement": statement}


def site_profile(*, habitat_class: str | None, lat: float | None = None, lon: float | None = None,
                 inputs: dict | None = None, region_tag: str | None = None, horizon_years: float | None = None,
                 input_grade: str | None = None, registry_states: dict | None = None,
                 site_confirmed: bool = False) -> dict:
    """Applicability of every scoped model at one site: {model_id: Applicability}. Models that do not represent the
    habitat appear with status ABSTAIN, so a caller can show "no number, and why" for each endpoint."""
    states = registry_states or {}
    return {mid: assess(mid, habitat_class=habitat_class, lat=lat, lon=lon, inputs=inputs, region_tag=region_tag,
                        horizon_years=horizon_years, input_grade=input_grade, registry_state=states.get(mid),
                        site_confirmed=site_confirmed)
            for mid in SCOPES}


def profile_summary(profile: dict) -> dict:
    """Counts by status plus the models that may be called validated here (usually none)."""
    out = {s: sorted(m for m, a in profile.items() if a.status == s) for s in STATUSES}
    out["any_number"] = any(a.shows_number for a in profile.values())
    return out
