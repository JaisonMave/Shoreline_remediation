"""V6.3 WP 6.3-1: fix of defect F1 (docs/V6_2_BASELINE_AUDIT.md).

The `pah_decline_v1` half-life row of `run_decision()` was graded validated and "in range" for any salt-marsh run,
including generic scenarios with no location and sites far from the Deepwater Horizon stations. Since V6.3 the row is
labelled an extrapolation outside the validated scope unless the site lies within the area of the 200 DWH soil-PAH
stations. The numerical value is unchanged (owner decision, 8 December 2026: forecast, label, do not decline).
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import decision_pipeline as dp  # noqa: E402
from src.shoreline_remediation import site_evidence as se  # noqa: E402
from src.shoreline_remediation import ui_evidence as E  # noqa: E402
from src.shoreline_remediation.data_model import Scenario  # noqa: E402
from src.shoreline_remediation.model_interface import SCOPE_IN_RANGE, SCOPE_OUTSIDE  # noqa: E402
from src.shoreline_remediation.site_view import EXAMPLE_CELL  # noqa: E402

N = 200
SITES = se.load_sites()


def pah_row(report) -> dict:
    rows = [x for x in report.natural_recovery["reference"] if x["quantity"].startswith("PAH-sum half-life")]
    assert len(rows) == 1
    return rows[0]


def generic():
    return dp.run_decision(Scenario(shoreline_type="salt_marsh", wave_exposure="moderate", oil_category="medium"),
                           habitat="salt_marsh", oiling_class="heavy", n_draws=N)


def test_station_box_matches_frozen_station_table():
    st = pd.read_csv(ROOT / "results/pah_decline/station_campaign.csv")
    b = dp.PAH_DWH_STATION_BOX
    assert abs(st.lat.min() - b["lat_min"]) < 1e-6 and abs(st.lat.max() - b["lat_max"]) < 1e-6
    assert abs(st.lon.min() - b["lon_min"]) < 1e-6 and abs(st.lon.max() - b["lon_max"]) < 1e-6
    assert st.station.nunique() == 200


def test_generic_scenario_pah_row_is_extrapolation_not_validated():
    r = generic()
    row = pah_row(r)
    assert row["outside_validated_scope"] is True
    assert row["scope"] == SCOPE_OUTSIDE
    assert row["evidence_state"].startswith("experimental")
    assert any("no location" in x for x in row["scope_reasons"])
    # the grade a user sees is never "validated"
    assert E.field(row, "outside_validated_scope")


def test_generic_scenario_value_unchanged():
    row = pah_row(generic())
    cls = dp.registry.get("pah_decline_v1").card["half_life_years_by_class"]
    key = row["quantity"].split("(")[1].rstrip(")")
    assert row["value"] == cls[key]["half_life"]


def test_louisiana_dwh_cell_keeps_validated_in_range():
    site = SITES[SITES.cell == EXAMPLE_CELL].iloc[0].to_dict()
    row = pah_row(dp.run_decision(site, n_draws=N))
    assert "outside_validated_scope" not in row
    assert row["scope"] == SCOPE_IN_RANGE
    assert row["state"] == "validated"


def test_texas_site_is_extrapolation():
    site = SITES[SITES.cell == EXAMPLE_CELL].iloc[0].to_dict()
    site.update(lat=29.2958, lon=-94.9597)   # Galveston Bay, outside the DWH station area
    row = pah_row(dp.run_decision(site, n_draws=N))
    assert row["outside_validated_scope"] is True
    assert any("outside the area" in x for x in row["pah_scope_reasons"])


def test_site_without_coordinates_is_extrapolation():
    site = SITES[SITES.cell == EXAMPLE_CELL].iloc[0].to_dict()
    site.update(lat=None, lon=None)
    row = pah_row(dp.run_decision(site, n_draws=N))
    assert row["outside_validated_scope"] is True


def veg_row(report) -> dict:
    return [x for x in report.natural_recovery["reference"] if x["quantity"].startswith("vegetation time")][0]


def test_vegetation_row_scope_follows_dwh_context():
    """F1b: the one-spill vegetation curve is not 'in range' outside DWH context; it stays experimental, value unchanged."""
    site = SITES[SITES.cell == EXAMPLE_CELL].iloc[0].to_dict()
    inside = veg_row(dp.run_decision(site, n_draws=N))
    outside = veg_row(generic())
    assert inside["scope"] == SCOPE_IN_RANGE and "outside_validated_scope" not in inside
    assert outside["scope"] == SCOPE_OUTSIDE and outside["outside_validated_scope"] is True
    assert inside["state"] == outside["state"] == "experimental"
    assert inside["value"] == outside["value"]


def test_mangrove_rows_are_outside_scope_with_values_unchanged():
    """F1c: the one-spill mangrove model is never 'in range' at a platform site."""
    r = dp.run_decision(Scenario(shoreline_type="mangrove", wave_exposure="moderate", oil_category="medium"),
                        habitat="mangrove", oiling_class="heavy", n_draws=N)
    rows = [x for x in r.natural_recovery["reference"] if x.get("model_id") == "mangrove_damage_v1"]
    assert rows and all(x["outside_validated_scope"] and x["scope"] == SCOPE_OUTSIDE for x in rows)
    assert all("extrapolation" in x["extrapolation_note"] for x in rows)     # the board shows this note as its warning
    model = dp.registry.get("mangrove_damage_v1")
    first = model.card["outcomes"]["root_documented_dead_share"]["effect_by_year"]
    assert rows[0]["value"] == next(e["effect"] for e in first if e["year_since_spill"] == 1)


def beach_rows(report) -> list:
    return [x for x in report.natural_recovery["reference"] if x.get("model_id") == "beach_sand_persistence_v1"]


def test_beach_reference_scope_follows_scat_area_with_values_unchanged():
    """F1d: the SCAT persistence curves describe MS/AL/FL sand beaches only."""
    def run(inputs):
        return beach_rows(dp.run_decision(inputs, habitat="3A", oiling_class="light", n_draws=N))
    alabama = run({"lat": 30.25, "lon": -87.70, "esi_main": "3A"})
    texas = run({"lat": 29.30, "lon": -94.80, "esi_main": "3A"})
    generic = run(Scenario(shoreline_type="sandy_beach", wave_exposure="moderate", oil_category="medium"))
    assert alabama and texas and generic
    assert alabama[0]["scope"] == SCOPE_IN_RANGE and not alabama[0].get("outside_validated_scope")
    for rows in (texas, generic):
        assert rows[0]["scope"] == SCOPE_OUTSIDE and rows[0]["outside_validated_scope"] is True
        assert rows[0]["value"] == alabama[0]["value"] and "extrapolation" in rows[0]["extrapolation_note"]
