"""Scenario Studio Stage S8.2: recovery-shaped equations. Pure; no Streamlit.

retreat_decaying_excess/1 (endpoint cumulative_shoreline_retreat, m)
    rate(t)         = b + E exp(-k tau),        tau = t - t0, k = ln 2 / h
    reference(t)    = R0 + b tau + (E / k) (1 - exp(-k tau))
    intervention(t) = reference(t) + d * overlap(t),   overlap(t) = max(0, min(t, e) - max(s, t0))

cover_logistic_recovery/1 (endpoint total_vegetation_cover, %)
    u(t)            = ln(C0 / (K - C0)) + r tau [+ d * overlap(t) for the intervention]
    cover(t)        = K / (1 + exp(-u(t)))      (evaluated as K (1 + tanh(u / 2)) / 2, which cannot overflow)

The logistic dC/dt = r C (1 - C / K) is linear in its log-odds u, so a rate that changes while the intervention acts is solved
exactly by adding d times the time spent in effect. Cover stays strictly between 0 and K, so no clipping is ever needed. The
initial cover must be below the target; otherwise the scenario is rejected with an actionable message (status domain_error),
never reinterpreted.

Both are assumed curve shapes on user-stated parameters. They are not fitted to any site and are not validated recovery models.
"""
from __future__ import annotations

import datetime as dt
import math

from src.shoreline_remediation.projections import projection as P
from src.shoreline_remediation.recovery_trajectories import decimal_year
from src.shoreline_remediation.scenario_studio.cover import DomainError


def _d(s: str) -> dt.date:
    return dt.date.fromisoformat(s)


def overlap(t: float, t0: float, s: float, e: float) -> float:
    """Years the intervention has been in effect by time t (0 before s, e - max(s, t0) after e)."""
    return max(0.0, min(t, e) - max(s, t0))


def decaying_retreat(tau: float, r0: float, b: float, excess: float, half_life: float) -> float:
    if tau <= 0:
        return r0
    k = math.log(2.0) / half_life
    return r0 + b * tau + (excess / k) * (-math.expm1(-k * tau))


def logistic_cover(u: float, target: float) -> float:
    return target * 0.5 * (1.0 + math.tanh(u / 2.0))


def _grid(s):
    start, end = _d(s.start_date), _d(s.end_date)
    iv = s.intervention
    extra, ts = (), None
    if iv is not None:
        es, ee = _d(iv.start_date), _d(iv.end_date)
        extra = tuple(d for d in (es, ee) if start < d < end)
        ts = (es, ee, decimal_year(es), decimal_year(ee))
    return start, end, P.sample_dates(start, end, s.cadence, extra), ts


def _sample(d, start, end, ts) -> str:
    return ("start" if d == start else "end" if d == end else
            "intervention_start" if ts and d == ts[0] else "intervention_end" if ts and d == ts[1] else "regular")


def calculate_retreat(ws, s, calc_id: str, base_row) -> tuple:
    """Rows of retreat_decaying_excess/1 for every selected point."""
    start, end, dates, ts = _grid(s)
    t0 = decimal_year(start)
    iv = s.intervention
    rows = []
    for pid in sorted(s.point_ids):
        r0 = s.initial_conditions[pid]["initial_cumulative_retreat"].value
        ref_in = s.reference[pid]
        b, excess, h = ref_in["background_rate"].value, ref_in["excess_rate"].value, ref_in["excess_half_life"].value
        delta = iv.parameters[pid]["rate_change"].value if iv is not None else None
        for d in dates:
            t = decimal_year(d)
            tau = t - t0
            base = base_row(pid, d, t, _sample(d, start, end, ts))
            ref = decaying_retreat(tau, r0, b, excess, h)
            rate = None if d == start else b + excess * math.exp(-math.log(2.0) / h * tau)
            rows.append({**base, "arm": "reference", "value": ref, "difference_from_reference": 0.0 if iv else None,
                         "rate_in_effect": rate, "intervention_in_effect": None})
            if iv is not None:
                gained = 0.0 if d == start else delta * overlap(t, t0, ts[2], ts[3]) + 0.0
                on = d != start and ts[0] < d <= ts[1]
                rows.append({**base, "arm": "intervention", "value": ref + gained, "difference_from_reference": gained,
                             "rate_in_effect": None if rate is None else rate + (delta if on else 0.0),
                             "intervention_in_effect": on})
    return tuple(rows)


def calculate_cover(ws, s, calc_id: str, base_row) -> tuple:
    """Rows of cover_logistic_recovery/1 for every selected point."""
    start, end, dates, ts = _grid(s)
    t0 = decimal_year(start)
    iv = s.intervention
    rows = []
    for pid in sorted(s.point_ids):
        c0 = s.initial_conditions[pid]["initial_cover"].value
        k, r = s.reference[pid]["target_cover"].value, s.reference[pid]["recovery_rate"].value
        if not (0 < c0 < k):
            raise DomainError(f"Point '{pid}': the initial cover {c0:g} % must be above 0 and below the target cover "
                              f"{k:g} % for a recovery towards the target. Lower the initial cover or raise the target "
                              "(a cover that does not recover needs the constant-reference equation).")
        delta = iv.parameters[pid]["recovery_rate_change"].value if iv is not None else None
        u0 = math.log(c0 / (k - c0))
        for d in dates:
            t = decimal_year(d)
            tau = 0.0 if d == start else t - t0
            base = base_row(pid, d, t, _sample(d, start, end, ts))
            ref = logistic_cover(u0 + r * tau, k)
            rows.append({**base, "arm": "reference", "value": ref, "difference_from_reference": 0.0 if iv else None,
                         "rate_in_effect": None if d == start else r, "intervention_in_effect": None})
            if iv is not None:
                extra = 0.0 if d == start else delta * overlap(t, t0, ts[2], ts[3])
                value = logistic_cover(u0 + r * tau + extra, k)
                on = d != start and ts[0] < d <= ts[1]
                rows.append({**base, "arm": "intervention", "value": value, "difference_from_reference": value - ref + 0.0,
                             "rate_in_effect": None if d == start else r + (delta if on else 0.0),
                             "intervention_in_effect": on})
    return tuple(rows)
