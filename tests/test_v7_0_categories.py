"""V7.0-5: every displayed number has one of five categories; Scenario Studio output is hypothetical and replays identically."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.shoreline_remediation import applicability as A  # noqa: E402
from src.shoreline_remediation import trajectory_categories as TC  # noqa: E402
from src.shoreline_remediation.scenario_studio import editor as ED  # noqa: E402
from src.shoreline_remediation.scenario_studio import quick as Q  # noqa: E402
from src.shoreline_remediation.scenario_studio import workspace as WS  # noqa: E402

TODAY = dt.date(2026, 1, 1)


def test_applicability_maps_to_categories_and_abstention_has_none():
    assert TC.category_of_applicability(A.VALIDATED) == TC.VALIDATED
    assert TC.category_of_applicability(A.EXPERIMENTAL) == TC.EXPERIMENTAL
    assert TC.category_of_applicability(A.EXTRAPOLATION) == TC.EXPERIMENTAL      # never raised to validated
    assert TC.category_of_applicability(A.ABSTAIN) is None
    with pytest.raises(ValueError):
        TC.category_of_applicability("in range")
    assert set(TC.LABELS) == set(TC.CATEGORIES) and len(TC.CATEGORIES) == 5


@pytest.mark.parametrize("lat, lon, habitat", [(29.45, -89.90, "marsh"), (36.5, -6.3, "marsh"), (30.25, -87.70, "beach_fine")])
def test_quick_scenario_is_hypothetical_and_replays_identically(lat, lon, habitat):
    req = Q.QuickRequest(lat, lon, habitat)
    d1, d2 = Q.build(req, today=TODAY), Q.build(req, today=TODAY)
    assert ED.dumps(d1) == ED.dumps(d2)
    r1, r2 = Q.run(d1), Q.run(d2)
    assert Q.lines(req, r1) == Q.lines(req, r2) and Q.lines(req, r1)
    ws = WS.from_dict(json.loads(ED.dumps(d1)))
    rec = WS.export_record(ws, runtime={})
    assert TC.category_of_export(rec) == TC.HYPOTHETICAL
    assert WS.input_identity(ws) == WS.input_identity(WS.from_dict(WS.to_dict(ws)))


def test_unlabelled_record_is_not_assumed_hypothetical():
    with pytest.raises(ValueError):
        TC.category_of_export({"label": "something else"})
