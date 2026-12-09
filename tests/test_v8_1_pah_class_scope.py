"""V8.1 W81-1 audit: a class-specific PAH half-life is in scope only inside the stations of its own SCAT oiling class.

The all-station DWH box reaches Alabama, but every classed station lies at or west of -88.82; the 31 stations further
east are 'unknown' class. So Grand Bay (30.38, -88.41) is not in scope for a class-specific half-life. Values unchanged.
"""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import applicability as A  # noqa: E402
from src.shoreline_remediation import decision_pipeline as dp  # noqa: E402

GRAND_BAY = (30.38, -88.41)
BAY_JIMMY = (29.45, -89.90)


def _stations():
    d = pd.read_csv(ROOT / "results/pah_decline/station_campaign.csv")
    return d.groupby("station").first()


def test_class_boxes_match_station_data():
    s = _stations()
    for cls, box in A.PAH_CLASS_STATION_BOX.items():
        g = s[s.oil_class == cls]
        assert len(g) > 0
        assert box == pytest.approx((g.lat.min(), g.lat.max(), g.lon.min(), g.lon.max()), abs=1e-6), cls


def test_no_classed_station_east_of_minus_88_82():
    s = _stations()
    east = s[s.lon > -88.82]
    assert len(east) == 31 and set(east.oil_class) == {"unknown"}


@pytest.mark.parametrize("cls", ["heavy", "moderate", "light", "very_light", "none"])
def test_grand_bay_class_half_life_is_extrapolation(cls):
    a = A.assess("pah_decline_v1", habitat_class="salt_marsh", lat=GRAND_BAY[0], lon=GRAND_BAY[1],
                 inputs={"oiling_class": cls})
    assert a.status == A.EXTRAPOLATION and not a.may_be_called_validated
    assert any("SCAT-class stations" in r for r in a.reasons)


def test_bay_jimmy_heavy_stays_validated():
    a = A.assess("pah_decline_v1", habitat_class="salt_marsh", lat=BAY_JIMMY[0], lon=BAY_JIMMY[1],
                 inputs={"oiling_class": "heavy"})
    assert a.status == A.VALIDATED


def test_unknown_class_uses_all_station_box():
    a = A.assess("pah_decline_v1", habitat_class="salt_marsh", lat=GRAND_BAY[0], lon=GRAND_BAY[1],
                 inputs={"oiling_class": "unknown"})
    assert a.status == A.VALIDATED   # pooled fit includes the MS/AL stations


def test_run_decision_grand_bay_heavy_row_labelled_and_value_unchanged():
    site = {"lat": GRAND_BAY[0], "lon": GRAND_BAY[1], "max_oiling": "Heavy"}
    r = dp.run_decision(site, n_draws=200)
    rows = {row["quantity"]: row for row in r.natural_recovery.get("reference", [])}
    pah = rows.get("PAH-sum half-life (heavy)")
    if pah is None:
        pytest.skip("site not routed to the salt-marsh reference rows")
    assert pah["outside_validated_scope"] is True
    assert pah["value"] == pytest.approx(1.61, abs=0.01)   # card value unchanged
    veg = rows["vegetation time to 80% of reference cover"]
    assert not any("SCAT-class" in x for x in veg["scope_reasons"])   # vegetation curve is not a class fit


def test_assumed_oiling_class_is_not_validated():
    """A Louisiana site with no SCAT oiling is run as 'none' (AD-013); its class half-life is not a validated number."""
    r = dp.run_decision({"lat": BAY_JIMMY[0], "lon": BAY_JIMMY[1]}, n_draws=200)
    rows = [x for x in r.natural_recovery.get("reference", []) if x["quantity"].startswith("PAH-sum half-life")]
    assert rows and rows[0]["outside_validated_scope"] is True
    assert dp.PAH_OILING_ASSUMED_REASON in rows[0]["pah_scope_reasons"]


def test_observed_oiling_class_in_scope_stays_validated():
    r = dp.run_decision({"lat": BAY_JIMMY[0], "lon": BAY_JIMMY[1], "max_oiling": "Heavy"}, n_draws=200)
    rows = [x for x in r.natural_recovery.get("reference", []) if x["quantity"] == "PAH-sum half-life (heavy)"]
    assert rows and not rows[0].get("outside_validated_scope")


def test_edge_loss_box_alone_is_not_validated():
    """V8.1 W81-1: a point inside the Louisiana training box is validated only if confirmed as a mapped in-scope cell."""
    inp = {"water_1km_2010": 0.4, "water_250m_2010": 0.5, "fetch_mean_m": 800.0, "pre_rate": 1.2}
    a = A.assess("edge_loss_v1", habitat_class="salt_marsh", lat=BAY_JIMMY[0], lon=BAY_JIMMY[1], inputs=inp)
    assert a.status == A.EXTRAPOLATION and "not confirmed" in a.reasons[0]
    b = A.assess("edge_loss_v1", habitat_class="salt_marsh", lat=BAY_JIMMY[0], lon=BAY_JIMMY[1], inputs=inp,
                 site_confirmed=True)
    assert b.status == A.VALIDATED
