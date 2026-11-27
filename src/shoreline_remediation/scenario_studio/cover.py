"""Scenario Studio Stage S5: cover_temporary_change/1 (endpoint total_vegetation_cover). Pure; no Streamlit.

    reference(t)    = C0                        (held constant: a stated assumption, not a recovery forecast)
    intervention(t) = C0 + D(t)

D is the temporary triangular change of projections.cover.difference, reused unchanged because its semantics match: 0 up to
the effect start s, rising linearly to the peak change P (percentage points) at the peak date p, falling linearly to 0 at the
effect end e, and 0 afterwards, so the intervention arm returns to the reference. Percentage points add: 40 % + 10 points =
50 %, never 44 %. Time is calendar decimal years (recovery_trajectories.decimal_year).

Domain: 0 <= cover <= 100 % at every instant of the horizon. The reference is constant and D is piecewise linear with
breakpoints s, p and e, so the extremes over [start, end] lie at the start, any of s, p, e inside the horizon, or the end. All
of them are checked, not only the output dates; a violation rejects the scenario with the date, value and the largest change
that would fit. Nothing is clipped. No growth, succession or species interaction is modelled.
"""
from __future__ import annotations

import datetime as dt

from src.shoreline_remediation.projections import projection as P
from src.shoreline_remediation.projections.cover import difference
from src.shoreline_remediation.recovery_trajectories import decimal_year

LOW, HIGH = 0.0, 100.0


class DomainError(ArithmeticError):
    """A trajectory leaves the equation's domain; the scenario is rejected with this message."""


def _d(s: str) -> dt.date:
    return dt.date.fromisoformat(s)


def domain_problem(c0: float, peak: float, start: dt.date, end: dt.date, s: dt.date, p: dt.date, e: dt.date) -> str:
    """'' if C0 + D(t) stays within 0-100 % over [start, end], else an actionable message."""
    t = {d: decimal_year(d) for d in (start, end, s, p, e)}
    checks = [start, end] + [d for d in (s, p, e) if start < d < end]
    worst = None
    for d in checks:
        v = c0 + difference(t[d], t[s], t[p], t[e], peak)
        if v < LOW or v > HIGH:
            if worst is None or abs(v - (LOW if v < LOW else HIGH)) > abs(worst[1] - (LOW if worst[1] < LOW else HIGH)):
                worst = (d, v)
    if worst is None:
        return ""
    d, v = worst
    limit = (HIGH - c0) if v > HIGH else (LOW - c0)
    where = "at the peak date" if d == p else f"on {d.isoformat()}"
    return (f"the intervention arm reaches {v:.4g} % {where}; cover must stay within 0-100 % (nothing is clipped). With an "
            f"initial cover of {c0:g} %, a peak change of at most {limit:+g} percentage points fits, or move the peak "
            "outside the horizon.")


def calculate(ws, s, calc_id: str, base_row) -> tuple:
    """Rows for every selected point (reference and, with an intervention, the assumed temporary change)."""
    start, end = _d(s.start_date), _d(s.end_date)
    iv = s.intervention
    extra = ()
    if iv is not None:
        es, ep, ee = _d(iv.start_date), _d(iv.peak_date), _d(iv.end_date)
        extra = tuple(d for d in (es, ep, ee) if start < d < end)
        ts, tp, te = decimal_year(es), decimal_year(ep), decimal_year(ee)
    dates = P.sample_dates(start, end, s.cadence, extra)
    rows = []
    for pid in sorted(s.point_ids):
        c0 = s.initial_conditions[pid]["initial_cover"].value
        peak = iv.parameters[pid]["peak_change"].value if iv is not None else None
        if iv is not None:
            why = domain_problem(c0, peak, start, end, es, ep, ee)
            if why:
                raise DomainError(f"Point '{pid}': {why}")
        for d in dates:
            t = decimal_year(d)
            sample = ("start" if d == start else "end" if d == end else
                      "intervention_start" if iv is not None and d == es else
                      "intervention_peak" if iv is not None and d == ep else
                      "intervention_end" if iv is not None and d == ee else "regular")
            base = base_row(pid, d, t, sample)
            rows.append({**base, "arm": "reference", "value": c0, "difference_from_reference": 0.0 if iv is not None else None,
                         "rate_in_effect": None, "intervention_in_effect": None})
            if iv is not None:
                diff = difference(t, ts, tp, te, peak)
                rows.append({**base, "arm": "intervention", "value": c0 + diff, "difference_from_reference": diff,
                             "rate_in_effect": None, "intervention_in_effect": es < d < ee})
    return tuple(rows)
