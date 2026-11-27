"""Scenario Studio Stage S5: concentration_first_order/1 (endpoint soil_contaminant_concentration). Pure; no Streamlit.

With initial concentration C0, background B (0 <= B <= C0), start t0 and k = ln 2 / half-life (k = 0 under the explicit
'no decay' option; a zero half-life is never used to mean 'no decay'):

    excess E(t)      = (C0 - B) * exp(-k (t - t0))
    reference(t)     = B + E(t)
    intervention(t)  = B + E(t)                  for t before the event date d
                     = B + (1 - f) * E(t)        from d on   (f = reduction_fraction of the excess above background)

so after the event the same decay law continues from the reduced excess. f = 0 reproduces the reference exactly (the value is
computed from the excess, not as B + (reference - B)); f = 1 gives exactly B from d on.

Event-date convention: two intervention rows are written on d, in this order: 'intervention_pre' (the state just before the
event, equal to the reference) and 'intervention_post' (just after it). Charts draw the jump as a vertical step between them and
nothing interpolates it into a gradual decline. The reference has one row on d.

Time is calendar decimal years. This models a concentration only, in the stated unit, analyte, matrix, depth and mass basis: it
is not degradation, contaminant destruction, mass removal or ecological recovery, and no dry/wet or analyte conversion is done.
projections.pah is not reused: it removes a percentage of the total concentration and assumes a zero background.

Numerics: a half-life so short that k is not finite is a calculation error; an excess that underflows to 0 is reported in a
note (the value then equals the background exactly).
"""
from __future__ import annotations

import datetime as dt
import math

from src.shoreline_remediation.projections import projection as P
from src.shoreline_remediation.recovery_trajectories import decimal_year


class CalculationError(ArithmeticError):
    pass


def excess(e0: float, k: float, dt_years: float) -> float:
    if dt_years == 0 or k == 0:
        return e0
    return e0 * math.exp(-k * dt_years)


def calculate(ws, s, calc_id: str, base_row) -> tuple:
    md = s.metadata or {}
    start, end = dt.date.fromisoformat(s.start_date), dt.date.fromisoformat(s.end_date)
    t0 = decimal_year(start)
    iv = s.intervention
    event = dt.date.fromisoformat(iv.start_date) if iv is not None else None
    extra = (event,) if event is not None and start < event < end else ()
    dates = P.sample_dates(start, end, s.cadence, extra)
    rows, notes = [], []
    for pid in sorted(s.point_ids):
        c0 = s.initial_conditions[pid]["initial_concentration"].value
        b = s.reference[pid]["background"].value
        if md.get("decay") == "first_order_half_life":
            h = s.reference[pid]["half_life"].value
            k = math.log(2) / h
            if not math.isfinite(k):
                raise CalculationError(f"Point '{pid}': a half-life of {h:g} years gives a non-finite decay constant. Use a "
                                       "longer half-life.")
        else:
            k = 0.0
        e0 = c0 - b
        f = iv.parameters[pid]["reduction_fraction"].value if iv is not None else None
        underflow = False
        for d in dates:
            t = decimal_year(d)
            e = excess(e0, k, t - t0)
            underflow = underflow or (e == 0.0 and e0 > 0.0)
            sample = "start" if d == start else "end" if d == end else "intervention_event" if d == event else "regular"
            base = base_row(pid, d, t, sample)
            rows.append({**base, "arm": "reference", "value": b + e, "difference_from_reference": 0.0 if iv is not None else None,
                         "rate_in_effect": None, "intervention_in_effect": None})
            if iv is None:
                continue
            if d < event:
                rows.append({**base, "arm": "intervention", "value": b + e, "difference_from_reference": 0.0,
                             "rate_in_effect": None, "intervention_in_effect": False})
            else:
                if d == event:
                    rows.append({**base, "sample": "intervention_pre", "arm": "intervention", "value": b + e,
                                 "difference_from_reference": 0.0, "rate_in_effect": None, "intervention_in_effect": False})
                post = (1.0 - f) * e
                rows.append({**base, "sample": "intervention_post" if d == event else base["sample"], "arm": "intervention",
                             "value": b + post, "difference_from_reference": (post - e) + 0.0, "rate_in_effect": None,
                             "intervention_in_effect": True})
        if underflow:
            notes.append(f"Point '{pid}': the excess above background fell below the floating-point range and is reported as "
                         "exactly the background.")
    return tuple(rows), tuple(notes)
