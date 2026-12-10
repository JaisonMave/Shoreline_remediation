"""V7.5-4: sequential updating of a forecast with new observations of the same quantity (no Streamlit).

Justified only where the observation measures the forecast quantity directly, in the same unit, with a stated
observation error. A different quantity (for example a satellite water-fraction trend for an edge-loss rate in m/yr)
needs an observation operator that has not been validated, so it is refused, not converted.

Method: conjugate normal update (precision-weighted mean). The forecast's interval is read as a normal distribution,
sigma = (hi - lo) / (2 z), with z from its stated level; this normality is an ASSUMPTION and is recorded in the result.
The original forecast is returned unchanged next to the update; the update never changes the model's validation
status, and an update of an extrapolation remains an extrapolation.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from statistics import NormalDist

NORMAL_ASSUMPTION = ("Forecast interval read as a normal distribution (ASSUMED) to weight it against the observations; "
                     "a precision-weighted update, not a recalibrated model.")


class UpdateRefused(ValueError):
    """The observations cannot update this forecast. The message says why."""


@dataclass(frozen=True)
class Forecast:
    quantity: str
    unit: str
    value: float
    lo: float
    hi: float
    level: float          # e.g. 0.90
    status: str           # applicability status of the original forecast (kept as is)
    model_id: str = ""
    # V8.2 WP10: optional declared support. When a field is declared here, every observation must match it.
    support: str | None = None        # spatial support, e.g. "site", "cell_2km", "basin"
    period: tuple | None = None       # (first, last) ISO dates (YYYY or YYYY-MM-DD) the forecast value applies to
    matrix: str | None = None         # e.g. "marsh soil", "sediment" (contaminant forecasts)
    depth_cm: tuple | None = None     # (top, bottom) sampling depth interval in cm


@dataclass(frozen=True)
class Observation:
    quantity: str
    unit: str
    value: float
    sd: float             # observation error, same unit, > 0
    source: str           # provenance (dataset, station, date)
    support: str | None = None
    date: str | None = None           # ISO date (YYYY or YYYY-MM-DD) of the measurement
    matrix: str | None = None
    depth_cm: tuple | None = None


@dataclass(frozen=True)
class Update:
    original: Forecast
    observations: tuple
    value: float
    lo: float
    hi: float
    level: float
    status: str
    method: str = "conjugate normal (precision-weighted)"
    assumptions: tuple = field(default=(NORMAL_ASSUMPTION,))
    label: str = "Updated estimate (forecast combined with observations); the original forecast is kept beside it."
    experimental: str = "EXPERIMENTAL: observation updating is not a validated model output and changes no model status."


def _z(level: float) -> float:
    if not 0 < level < 1:
        raise UpdateRefused(f"interval level must be between 0 and 1, got {level}")
    return NormalDist().inv_cdf(0.5 + level / 2)


def compatibility(forecast: Forecast, o: Observation) -> list:
    """Reasons why `o` cannot update `forecast` (empty when compatible). Checks quantity, unit, value/error and
    provenance always; spatial support, date, matrix and depth whenever the forecast declares them."""
    why = []
    if o.quantity != forecast.quantity or o.unit != forecast.unit:
        why.append(f"observation '{o.quantity}' [{o.unit}] is not the forecast quantity '{forecast.quantity}' "
                   f"[{forecast.unit}]; no validated observation operator links them")
    if not (math.isfinite(o.value) and math.isfinite(o.sd) and o.sd > 0):
        why.append(f"observation from {o.source or 'unknown source'} needs a finite value and a positive error")
    if not o.source:
        why.append("every observation needs its provenance (source)")
    if forecast.support is not None and o.support != forecast.support:
        why.append(f"spatial support differs: observation '{o.support or 'not stated'}', forecast '{forecast.support}'")
    if forecast.period is not None:
        first, last = (str(x) for x in forecast.period)
        if not o.date:
            why.append("observation date not stated; the forecast applies to a stated period")
        elif not (first[:len(o.date)] <= str(o.date) <= last + "~"):
            why.append(f"observation date {o.date} is outside the forecast period {first} to {last}")
    if forecast.matrix is not None and (o.matrix or "").strip().lower() != forecast.matrix.strip().lower():
        why.append(f"matrix differs: observation '{o.matrix or 'not stated'}', forecast '{forecast.matrix}'")
    if forecast.depth_cm is not None:
        if o.depth_cm is None:
            why.append("sampling depth not stated; the forecast applies to a stated depth interval")
        elif not (forecast.depth_cm[0] <= o.depth_cm[0] and o.depth_cm[1] <= forecast.depth_cm[1]):
            why.append(f"sampling depth {o.depth_cm} cm is outside the forecast depth {forecast.depth_cm} cm")
    return why


def update(forecast: Forecast, observations: list) -> Update:
    """Combine `forecast` with same-quantity observations. Raises UpdateRefused instead of guessing."""
    if not observations:
        raise UpdateRefused("no observations: nothing to update; the original forecast stands")
    if not (forecast.lo < forecast.value < forecast.hi) or not all(map(math.isfinite, (forecast.lo, forecast.hi, forecast.value))):
        raise UpdateRefused("the forecast has no finite interval around its value, so it cannot be weighted")
    for o in observations:
        why = compatibility(forecast, o)
        if why:
            raise UpdateRefused("; ".join(why))
    z = _z(forecast.level)
    sd0 = (forecast.hi - forecast.lo) / (2 * z)
    prec = 1 / sd0 ** 2 + sum(1 / o.sd ** 2 for o in observations)
    mean = (forecast.value / sd0 ** 2 + sum(o.value / o.sd ** 2 for o in observations)) / prec
    sd = math.sqrt(1 / prec)
    return Update(forecast, tuple(observations), mean, mean - z * sd, mean + z * sd, forecast.level, forecast.status)
