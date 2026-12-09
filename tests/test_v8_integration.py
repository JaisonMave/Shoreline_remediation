"""V8.0-7: status labels agree end to end: applicability profile <-> run_decision() rows <-> dashboard grade."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.shoreline_remediation import applicability as A  # noqa: E402
from src.shoreline_remediation import decision_pipeline as dp  # noqa: E402
from src.shoreline_remediation import site_evidence as se  # noqa: E402
from src.shoreline_remediation import ui_evidence as E  # noqa: E402
from src.shoreline_remediation.site_view import EXAMPLE_CELL  # noqa: E402

SITES = se.load_sites()
BJ = SITES[SITES.cell == EXAMPLE_CELL].iloc[0].to_dict()
INPUTS = ("water_1km_2010", "water_250m_2010", "fetch_mean_m", "pre_rate")
CASES = {"bay_jimmy": {}, "texas": {"lat": 29.2958, "lon": -94.9597, "status": "texas_cell"},
         "grand_bay": {"lat": 30.38, "lon": -88.41, "status": "external_point"},
         "guadalete": {"lat": 36.53, "lon": -6.21, "status": "external_point"}}


@pytest.mark.parametrize("name", list(CASES))
def test_engine_rows_profile_and_display_grade_agree(name):
    site = {**BJ, **CASES[name]}
    report = dp.run_decision(site, n_draws=200)
    profile = A.site_profile(habitat_class="salt_marsh", lat=site["lat"], lon=site["lon"],
                             inputs={**{k: site[k] for k in INPUTS}, "oiling_class": site["max_oiling"]},
                             site_confirmed=site.get("status") == "in_scope")   # V8.1: mapped in-scope cell
    rows = [r for r in report.natural_recovery["reference"] if r.get("model_id") in ("edge_loss_v1", "pah_decline_v1")]
    assert {r["model_id"] for r in rows} == {"edge_loss_v1", "pah_decline_v1"}
    for r in rows:
        validated_here = profile[r["model_id"]].status == A.VALIDATED
        assert bool(r.get("outside_validated_scope")) is (not validated_here), (name, r["model_id"])
        assert (E.reference_grade(r) == "validated") is validated_here, (name, r["model_id"])


def test_values_do_not_depend_on_the_scope_label():
    """The owner decision of 8 December 2026: forecast and label; the label never changes the number."""
    a = dp.run_decision(BJ, n_draws=200)
    b = dp.run_decision({**BJ, **CASES["guadalete"]}, n_draws=200)
    key = lambda rep: {r["model_id"]: r["value"] for r in rep.natural_recovery["reference"]
                       if r.get("model_id") in ("edge_loss_v1", "pah_decline_v1")}
    assert key(a) == key(b)
