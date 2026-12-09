"""V7.5-4: updating keeps the original forecast, narrows correctly, keeps the status, and refuses unrelated quantities."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.shoreline_remediation import assimilation as S  # noqa: E402

F = S.Forecast("edge loss rate", "m/yr", 1.0, 1.0 - 1.645, 1.0 + 1.645, 0.90, "extrapolation", "edge_loss_v1")   # sd 1


def obs(v, sd=1.0, q="edge loss rate", u="m/yr", src="field transect 2027"):
    return S.Observation(q, u, v, sd, src)


def test_precision_weighted_update_and_original_preserved():
    u = S.update(F, [obs(3.0)])
    assert u.original == F and u.original.value == 1.0                      # unchanged
    assert u.value == pytest.approx(2.0, rel=1e-3)                          # equal precision -> midpoint
    assert (u.hi - u.lo) == pytest.approx((F.hi - F.lo) / math.sqrt(2), rel=1e-3)
    assert u.status == "extrapolation"                                      # never upgraded by data
    assert S.NORMAL_ASSUMPTION in u.assumptions


def test_more_observations_narrow_further():
    assert S.update(F, [obs(3.0), obs(3.0)]).hi - S.update(F, [obs(3.0), obs(3.0)]).lo < S.update(F, [obs(3.0)]).hi - S.update(F, [obs(3.0)]).lo


@pytest.mark.parametrize("o, msg", [
    (obs(0.2, q="water fraction trend", u="1/yr"), "no validated observation operator"),
    (obs(1.0, u="cm/yr"), "no validated observation operator"),
    (obs(1.0, sd=0.0), "positive error"),
    (obs(float("nan")), "finite value"),
    (obs(1.0, src=""), "provenance"),
])
def test_refusals(o, msg):
    with pytest.raises(S.UpdateRefused, match=msg):
        S.update(F, [o])


def test_no_observations_or_no_interval_refused():
    with pytest.raises(S.UpdateRefused, match="original forecast stands"):
        S.update(F, [])
    with pytest.raises(S.UpdateRefused, match="interval"):
        S.update(S.Forecast("edge loss rate", "m/yr", 1.0, 1.0, 1.0, 0.9, "validated_in_scope"), [obs(1.0)])
