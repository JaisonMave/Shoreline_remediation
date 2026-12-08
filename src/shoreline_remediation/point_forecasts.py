"""Marsh-edge retreat forecasts at one point from two models, side by side (V6.1, owner decision 8 December 2026).

- edge_loss_v1 (validated within its Louisiana scope): site_evidence.site_flags decides scope and the extrapolation
  reasons; site_evidence.predict_edge_loss gives the rate and its 90% interval.
- HT-1.0 revision 2 (development model, NOT READY): models/hier_transfer_v1.json. A Louisiana basin or Texas point uses
  its calibrated site term; any other point uses the prior site term (uncalibrated) with the wider interval.

Both are computed only for a salt-marsh edge point whose four inputs are present and valid; otherwise the result has no
number and says why. Neither result sets a recommendation, and neither is used by run_decision(). Units: m/yr, positive
= edge loss (landward retreat). The no-change reference is 0 m/yr.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

from . import site_evidence as SE

HT_CARD = Path(__file__).resolve().parents[2] / "models" / "hier_transfer_v1.json"
INPUTS = ("water_1km", "water_250m", "fetch_mean_m", "pre_rate")
EL_NAME = "edge_loss_v1"
HT_NAME = "HT-1.0 rev. 2"
EL_VALIDATED = "Validated (within scope)"
EL_EXTRAPOLATION = "Extrapolation (outside the validated scope)"
HT_GRADE = "Development model, not ready"
NO_CHANGE_NOTE = ("No change (0 m/yr) is the reference: in the Texas test edge_loss_v1 did worse than it and HT-1.0 only "
                  "tied with it.")


@lru_cache(maxsize=1)
def ht_card() -> dict:
    return json.loads(HT_CARD.read_text(encoding="utf-8"))


def edge_loss_values(values: dict) -> dict:
    """Map canonical input names to the edge_loss_v1 feature names."""
    return {"water_1km_2010": values.get("water_1km"), "water_250m_2010": values.get("water_250m"),
            "fetch_mean_m": values.get("fetch_mean_m"), "pre_rate": values.get("pre_rate")}


def _num(v) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def input_problems(values: dict) -> list[str]:
    return SE.input_problems(edge_loss_values(values))


def ht_forecast(values: dict, calibration: str | None = None) -> dict:
    """HT-1.0 rev. 2 rate (m/yr) and 90% interval. `calibration` is a site-term key of the card ('louisiana:<basin>',
    'texas') or None for an uncalibrated point. Raises ValueError on missing or invalid inputs."""
    problems = input_problems(values)
    if problems:
        raise ValueError("; ".join(problems))
    c = ht_card()
    term = c["site_terms"].get(calibration) if calibration else None
    a, g = (term["a"], term["gamma"]) if term else (c["mu_a"], 1.0)
    s = c["slopes"]
    core = (s["log_fetch"] * math.log(float(values["fetch_mean_m"]) + c["fetch_offset_m"])
            + s["water_1km"] * float(values["water_1km"]) + s["water_250m"] * float(values["water_250m"])
            + s["trend"] * float(values["pre_rate"]))
    rate = a + g * core
    case = "texas" if calibration == "texas" else ("louisiana" if term else "uncalibrated")
    off = c["interval_offsets"][case]
    how = {"louisiana": "calibrated with this Louisiana basin's own cells (in sample)",
           "texas": "calibrated on Texas 2012-2018 observed rates",
           "uncalibrated": "no local calibration: prior site term from the Louisiana basins"}[case]
    return {"rate": rate, "lo": rate + off["lower"], "hi": rate + off["upper"], "level": c["interval_level"],
            "calibration": case, "calibration_text": how, "gamma": g, "interval_method": off["method"]}


def edge_loss_forecast(values: dict, status: str, marsh: bool, lat=None, lon=None) -> dict:
    """edge_loss_v1 with its scope flags. Returns rate None (with reasons) when no number may be shown."""
    ev = edge_loss_values(values)
    flags = SE.site_flags(ev, status=status, habitat="10A" if marsh else "other", lat=_num(lat), lon=_num(lon))
    out = {"model": EL_NAME, "rate": None, "lo": None, "hi": None, "grade": None,
           "reasons": list(flags.out_of_scope) + list(flags.extrapolation)}
    if not flags.forecastable:
        return out
    p = SE.predict_edge_loss(ev)
    out.update(rate=p["rate"], lo=p["lo"], hi=p["hi"], level=p["level"],
               grade=EL_VALIDATED if flags.validated_scope else EL_EXTRAPOLATION)
    if not flags.validated_scope:
        out["reasons"].append(SE.OUTSIDE_SCOPE_FORECAST_NOTE)
    return out


def why_no_number(point: dict) -> str | None:
    if not point.get("marsh_edge"):
        return (f"No forecast: the habitat here ({point.get('habitat', 'not salt marsh')}) is not the salt-marsh edge both "
                "models represent. Use Scenario Studio for a hypothetical calculation.")
    if not point.get("inputs_valid", True):
        return "No forecast: the inputs at this point failed their quality gate (coverage or land-map agreement)."
    problems = input_problems(point)
    if problems:
        return "No forecast: " + "; ".join(problems) + "."
    return None


def forecast_point(point: dict, calibration: str | None = None) -> dict:
    """Both models at one map point (a row of atlas_points.load_points()). `calibration` is the location's HT site term."""
    blocked = why_no_number(point)
    values = {k: point.get(k) for k in INPUTS}
    if blocked:
        return {"blocked": blocked, "edge_loss": None, "ht": None, "values": values}
    el = edge_loss_forecast(values, point.get("status", "external_point"), True, point.get("lat"), point.get("lon"))
    ht = ht_forecast(values, calibration)
    ht.update(model=HT_NAME, grade=HT_GRADE, reasons=[ht_card()["readiness"]])
    return {"blocked": None, "edge_loss": el, "ht": ht, "values": values}


def forecast_table(points, calibration_of) -> "pd.DataFrame":
    """Both forecasts for many points (for a location table or a download). `calibration_of(location_id)` gives the key."""
    import pandas as pd
    rows = []
    for p in points.to_dict("records"):
        f = forecast_point(p, calibration_of(p["location_id"]))
        el, ht = f["edge_loss"] or {}, f["ht"] or {}
        rows.append({"point_id": p["point_id"], "location_id": p["location_id"], "lat": p["lat"], "lon": p["lon"],
                     "habitat": p["habitat"], **{k: p.get(k) for k in INPUTS},
                     "edge_loss_v1_m_per_yr": el.get("rate"), "edge_loss_v1_lo90": el.get("lo"), "edge_loss_v1_hi90": el.get("hi"),
                     "edge_loss_v1_grade": el.get("grade"), "ht_rev2_m_per_yr": ht.get("rate"), "ht_rev2_lo90": ht.get("lo"),
                     "ht_rev2_hi90": ht.get("hi"), "ht_calibration": ht.get("calibration"),
                     "no_forecast_reason": f["blocked"]})
    return pd.DataFrame(rows)
