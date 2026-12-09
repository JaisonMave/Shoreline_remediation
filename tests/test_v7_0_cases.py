"""V7.0 WP2/WP7: demonstration-case matrix. Unsupported cases abstain; nothing outside scope is called validated.

Each case is checked through the applicability interface (all scoped models) and, where a habitat is given, through
the authoritative run_decision() scope tier.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import applicability as A  # noqa: E402
from src.shoreline_remediation import decision_pipeline as dp  # noqa: E402
from src.shoreline_remediation import site_evidence as se  # noqa: E402
from src.shoreline_remediation.data_model import Scenario  # noqa: E402
from src.shoreline_remediation.site_view import EXAMPLE_CELL  # noqa: E402

EDGE = {"water_1km_2010": 0.4, "water_250m_2010": 0.5, "fetch_mean_m": 800.0, "pre_rate": 1.2,
        "oiling_class": "heavy", "year_since_spill": 2, "first_oiling_group": "surface_mod_heavy"}
SITES = se.load_sites()
BJ = SITES[SITES.cell == EXAMPLE_CELL].iloc[0]

# name: (habitat_class, lat, lon, expected validated set, expected abstain-all?)
CASES = {
    "bay_jimmy_cell": ("salt_marsh", BJ.lat, BJ.lon, {"edge_loss_v1", "pah_decline_v1"}, False),
    "texas_galveston": ("salt_marsh", 29.2958, -94.9597, set(), False),
    # V8.1 W81-1: inside the all-station DWH PAH box, but no heavy-class station lies east of -88.82: extrapolation
    "grand_bay": ("salt_marsh", 30.38, -88.41, set(), False),
    "guadalete_spain": ("salt_marsh", 36.53, -6.21, set(), False),
    "rocky_shore": ("rocky", 44.0, -68.0, set(), True),
    "sand_beach_alabama": ("sand_beach", 30.25, -87.70, set(), False),
    "mangrove_florida": ("mangrove", 25.30, -80.90, set(), False),
    "uncertain_habitat": ("uncertain", 29.5, -90.0, set(), True),
    "arbitrary_point_no_habitat": (None, 10.0, 10.0, set(), True),
}


@pytest.mark.parametrize("name", list(CASES))
def test_case_profile(name):
    hab, lat, lon, validated, abstain_all = CASES[name]
    # V8.1: only the Bay Jimmy case is one of the mapped in-scope cells; elsewhere the box alone is not enough
    prof = A.site_profile(habitat_class=hab, lat=lat, lon=lon, inputs=EDGE, horizon_years=2,
                          site_confirmed=(name == "bay_jimmy_cell"))
    s = A.profile_summary(prof)
    assert set(s[A.VALIDATED]) == validated, (name, s)
    assert s["any_number"] is (not abstain_all), (name, s)
    # never validated for a model whose registry state is not validated
    for mid, a in prof.items():
        if a.status == A.VALIDATED:
            assert a.registry_state == "validated"


def test_habitat_routing():
    sand = A.profile_summary(A.site_profile(habitat_class="sand_beach", lat=30.25, lon=-87.70, inputs=EDGE,
                                            horizon_years=1))
    assert sand[A.EXPERIMENTAL] == ["beach_sand_persistence_v1"]
    mang = A.profile_summary(A.site_profile(habitat_class="mangrove", lat=25.3, lon=-80.9, inputs=EDGE))
    assert mang[A.EXTRAPOLATION] == ["mangrove_damage_v1"]
    assert "edge_loss_v1" in mang[A.ABSTAIN]


@pytest.mark.parametrize("habitat,tier", [("exposed_rocky", "unsupported_habitat"), ("unknown_habitat", "unsupported_habitat"),
                                          ("mangrove", "experimental"), ("salt_marsh", "experimental")])
def test_engine_tiers_for_generic_cases(habitat, tier):
    st = habitat if habitat in ("salt_marsh", "mangrove") else "salt_marsh"
    r = dp.run_decision(Scenario(shoreline_type=st, wave_exposure="moderate", oil_category="medium"), habitat=habitat,
                        oiling_class="heavy", n_draws=200)
    assert r.scope_tier == tier
    for row in r.natural_recovery.get("reference", []):
        if row.get("value") is not None and row.get("state") == "validated":
            assert row.get("outside_validated_scope"), row["quantity"]   # generic runs are never validated numbers


def test_missing_essential_inputs_abstain_not_fill():
    a = A.assess("edge_loss_v1", habitat_class="salt_marsh", lat=BJ.lat, lon=BJ.lon, inputs={"pre_rate": 1.0})
    assert a.status == A.ABSTAIN and "fetch_mean_m" in a.abstain_reasons[0]


def test_site_without_oiling_states_the_assumption_instead_of_citing_scat():
    """V7.0-2: a site record with no SCAT oiling is not silently treated as observed 'no oil'."""
    r = dp.run_decision({"lat": 29.45, "lon": -89.90}, n_draws=200)
    assert r.characterisation["oiling_basis"] == dp.OILING_NOT_GIVEN
    assert dp.OILING_NOT_GIVEN in r.characterisation["assumptions"]
    real = dp.run_decision({"lat": 29.45, "lon": -89.90, "max_oiling": "Heavy"}, n_draws=200)
    assert real.characterisation["oiling_basis"] == "site max_oiling (SCAT)"
