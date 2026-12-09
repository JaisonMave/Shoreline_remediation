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


@dataclass(frozen=True)
class Observation:
    quantity: str
    unit: str
    value: float
    sd: float             # observation error, same unit, > 0
    source: str           # provenance (dataset, station, date)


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


def _z(level: float) -> float:
    if not 0 < level < 1:
        raise UpdateRefused(f"interval level must be between 0 and 1, got {level}")
    return NormalDist().inv_cdf(0.5 + level / 2)


def update(forecast: Forecast, observations: list) -> Update:
    """Combine `forecast` with same-quantity observations. Raises UpdateRefused instead of guessing."""
    if not observations:
        raise UpdateRefused("no observations: nothing to update; the original forecast stands")
    if not (forecast.lo < forecast.value < forecast.hi) or not all(map(math.isfinite, (forecast.lo, forecast.hi, forecast.value))):
        raise UpdateRefused("the forecast has no finite interval around its value, so it cannot be weighted")
    for o in observations:
        if o.quantity != forecast.quantity or o.unit != forecast.unit:
            raise UpdateRefused(f"observation '{o.quantity}' [{o.unit}] is not the forecast quantity '{forecast.quantity}' "
                                f"[{forecast.unit}]; no validated observation operator links them")
        if not (math.isfinite(o.value) and math.isfinite(o.sd) and o.sd > 0):
            raise UpdateRefused(f"observation from {o.source or 'unknown source'} needs a finite value and a positive error")
        if not o.source:
            raise UpdateRefused("every observation needs its provenance (source)")
    z = _z(forecast.level)
    sd0 = (forecast.hi - forecast.lo) / (2 * z)
    prec = 1 / sd0 ** 2 + sum(1 / o.sd ** 2 for o in observations)
    mean = (forecast.value / sd0 ** 2 + sum(o.value / o.sd ** 2 for o in observations)) / prec
    sd = math.sqrt(1 / prec)
    return Update(forecast, tuple(observations), mean, mean - z * sd, mean + z * sd, forecast.level, forecast.status)
