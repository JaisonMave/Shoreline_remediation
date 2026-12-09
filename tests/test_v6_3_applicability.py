"""V6.3 WP 6.3-7: unified applicability interface (src/shoreline_remediation/applicability.py)."""
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import applicability as A  # noqa: E402

EDGE_INPUTS = {"water_1km_2010": 0.4, "water_250m_2010": 0.5, "fetch_mean_m": 800.0, "pre_rate": 1.2}
BAY_JIMMY = (29.44, -89.89)
GALVESTON = (29.2958, -94.9597)


# --- boxes come from the models' own data ------------------------------------------------------------------------

def test_edge_loss_box_matches_card():
    box = json.loads((ROOT / "models/p5_edge_loss_v1.json").read_text(encoding="utf-8"))["training_box"]
    assert A.EDGE_LOSS_BOX == (box["lat_min"], box["lat_max"], box["lon_min"], box["lon_max"])


def test_pah_box_and_horizon_match_station_table():
    st = pd.read_csv(ROOT / "results/pah_decline/station_campaign.csv")
    b = A.PAH_DWH_STATION_BOX
    assert (b["lat_min"], b["lat_max"]) == pytest.approx((st.lat.min(), st.lat.max()))
    assert (b["lon_min"], b["lon_max"]) == pytest.approx((st.lon.min(), st.lon.max()))
    lo, hi = A.SCOPES["pah_decline_v1"].horizon_years
    assert lo == pytest.approx(st.t.min(), abs=1e-3) and hi == pytest.approx(st.t.max(), abs=1e-3)


def test_beach_box_matches_scat_segments():
    b = pd.read_csv(ROOT / "data/external/scat_dwh_mobile/beach_series.csv", usecols=["lat", "lon"])
    assert A.BEACH_SCAT_BOX == pytest.approx((b.lat.min(), b.lat.max(), b.lon.min(), b.lon.max()))


def test_decision_pipeline_uses_the_same_pah_box():
    from src.shoreline_remediation import decision_pipeline as dp
    assert dp.PAH_DWH_STATION_BOX is A.PAH_DWH_STATION_BOX


def test_every_scope_is_a_registered_model():
    from src.shoreline_remediation import registry
    for mid in A.SCOPES:
        try:
            m = registry.get(mid)
        except KeyError:
            m = registry.card_only(mid)
        assert m.model_id == mid
    assert A._registry_state("hier_transfer_v1") == "experimental"


# --- statuses ------------------------------------------------------------------------------------------------------

def test_validated_in_scope_only_for_validated_model_inside_every_dimension():
    a = A.assess("edge_loss_v1", habitat_class="salt_marsh", lat=BAY_JIMMY[0], lon=BAY_JIMMY[1], inputs=EDGE_INPUTS,
                 site_confirmed=True)   # V8.1: the box alone is not enough; the site must be a mapped in-scope cell
    assert a.status == A.VALIDATED and a.may_be_called_validated and a.reasons == []


def test_experimental_model_never_validated_even_in_scope():
    a = A.assess("veg_recovery_v1", habitat_class="salt_marsh", lat=BAY_JIMMY[0], lon=BAY_JIMMY[1], horizon_years=3)
    assert a.status == A.EXPERIMENTAL and not a.may_be_called_validated


def test_texas_is_extrapolation_with_reason():
    a = A.assess("edge_loss_v1", habitat_class="salt_marsh", lat=GALVESTON[0], lon=GALVESTON[1], inputs=EDGE_INPUTS)
    assert a.status == A.EXTRAPOLATION and a.shows_number and not a.may_be_called_validated
    assert any("outside" in r for r in a.reasons)


def test_no_coordinates_is_extrapolation():
    a = A.assess("pah_decline_v1", habitat_class="salt_marsh", inputs={"oiling_class": "heavy"})
    assert a.status == A.EXTRAPOLATION
    assert any("no coordinates" in r for r in a.reasons)


@pytest.mark.parametrize("habitat", ["rocky", "mangrove", "sand_beach", None, "unknown", "uncertain"])
def test_unsupported_or_unknown_habitat_abstains(habitat):
    a = A.assess("edge_loss_v1", habitat_class=habitat, lat=BAY_JIMMY[0], lon=BAY_JIMMY[1], inputs=EDGE_INPUTS)
    assert a.status == A.ABSTAIN and not a.shows_number and a.abstain_reasons


def test_missing_and_invalid_inputs_abstain():
    bad = dict(EDGE_INPUTS, fetch_mean_m=float("nan"))
    a = A.assess("edge_loss_v1", habitat_class="salt_marsh", lat=BAY_JIMMY[0], lon=BAY_JIMMY[1], inputs=bad)
    assert a.status == A.ABSTAIN and "fetch_mean_m" in a.abstain_reasons[0]
    a = A.assess("edge_loss_v1", habitat_class="salt_marsh", lat=BAY_JIMMY[0], lon=BAY_JIMMY[1], inputs={})
    assert a.status == A.ABSTAIN


@pytest.mark.parametrize("kw", [{"analyte": "TPH"}, {"matrix": "water"}, {"depth_cm": (0, 10)}])
def test_chemistry_definition_mismatch_abstains(kw):
    a = A.assess("pah_decline_v1", habitat_class="salt_marsh", lat=BAY_JIMMY[0], lon=BAY_JIMMY[1],
                 inputs={"oiling_class": "heavy"}, **kw)
    assert a.status == A.ABSTAIN


def test_chemistry_matching_definition_is_validated():
    a = A.assess("pah_decline_v1", habitat_class="salt_marsh", lat=BAY_JIMMY[0], lon=BAY_JIMMY[1],
                 inputs={"oiling_class": "heavy"}, analyte="PAH sum", matrix="soil", depth_cm=(0, 2), horizon_years=2)
    assert a.status == A.VALIDATED


def test_horizon_outside_fitted_range_is_extrapolation():
    a = A.assess("pah_decline_v1", habitat_class="salt_marsh", lat=BAY_JIMMY[0], lon=BAY_JIMMY[1],
                 inputs={"oiling_class": "heavy"}, horizon_years=10)
    assert a.status == A.EXTRAPOLATION and any("horizon" in r for r in a.reasons)


def test_poor_input_quality_caps_at_extrapolation():
    a = A.assess("edge_loss_v1", habitat_class="salt_marsh", lat=BAY_JIMMY[0], lon=BAY_JIMMY[1], inputs=EDGE_INPUTS,
                 input_grade="poor")
    assert a.status == A.EXTRAPOLATION


def test_extra_reasons_cap_but_do_not_abstain():
    a = A.assess("edge_loss_v1", habitat_class="salt_marsh", lat=BAY_JIMMY[0], lon=BAY_JIMMY[1], inputs=EDGE_INPUTS,
                 extra_reasons=["cell was not a marsh edge in 2010"])
    assert a.status == A.EXTRAPOLATION and a.shows_number


def test_mangrove_only_at_its_spill():
    a = A.assess("mangrove_damage_v1", habitat_class="mangrove", inputs={"year_since_spill": 3})
    assert a.status == A.EXTRAPOLATION
    b = A.assess("mangrove_damage_v1", habitat_class="mangrove", inputs={"year_since_spill": 3},
                 region_tag="bahia_las_minas", horizon_years=3)
    assert b.status == A.EXPERIMENTAL


def test_unknown_model_raises():
    with pytest.raises(KeyError):
        A.assess("no_such_model", habitat_class="salt_marsh")


# --- treatment effects under the frozen feasibility gates ------------------------------------------------------------

@pytest.mark.parametrize("tech", ["manual_removal", "mechanical_removal", "planting", "vegetation_cutting"])
def test_no_marsh_treatment_effect_estimate_supported(tech):
    r = A.treatment_effect_availability(tech, "marsh")
    assert r["estimate_supported"] is False
    assert "Natural recovery remains the reference" in r["statement"]


def test_unknown_technique_reports_no_records():
    r = A.treatment_effect_availability("in_situ_burning", "mangrove")
    assert r["cells"] == 0 and r["estimate_supported"] is False
