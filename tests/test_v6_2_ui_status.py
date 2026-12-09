"""V6.2 Session 5: shared status vocabulary (software tests, not validation)."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.shoreline_remediation import habitat_qualification as hq  # noqa: E402
from src.shoreline_remediation import ui_status as us  # noqa: E402


def test_six_scientific_statuses_and_four_habitat_tiers():
    assert [us.status_label(k) for k in us.STATUS_ORDER] == [
        "Observed", "Satellite-derived", "Validated within scope", "Experimental or extrapolated", "Hypothetical",
        "Insufficient evidence"]
    assert [us.habitat_label(k) for k in us.HABITAT_ORDER] == [
        "Qualified habitat", "Uncertain habitat", "Not applicable habitat", "Habitat information missing"]


def test_scales_are_separate_and_habitat_is_not_confidence():
    assert not set(us.STATUS) & set(us.HABITAT)
    for k in us.HABITAT_ORDER:
        assert us.habitat_pill_html(k).count("Habitat:") == 1
    assert "nothing about forecast accuracy" in us.habitat_meaning("qualified")
    assert all("confidence" not in us.status_label(k).lower() for k in us.STATUS)


def test_every_session2_category_maps_and_unknown_is_missing():
    assert set(us.HQ_CATEGORY_TO_HABITAT) == set(hq.CATEGORIES)
    for bad in (None, "", "qualified", "marsh"):
        assert us.habitat_key(bad) == "missing"


def test_real_inventory_categories_all_map():
    inv = pd.read_csv(ROOT / "data/external/map_points_v6_2/qualified_inventory.csv", usecols=["habitat_category"])
    assert set(inv.habitat_category) <= set(hq.CATEGORIES)
    keys = {us.habitat_key(c) for c in inv.habitat_category}
    assert keys <= set(us.HABITAT) and len(keys) >= 2


def test_unknown_status_key_raises_and_pills_escape_text():
    with pytest.raises(KeyError):
        us.pill_html("probably_fine")
    assert "<script" not in us.pill_html("observed")


def test_legend_rows_cover_both_scales():
    rows = us.legend_rows()
    assert len(rows) == len(us.STATUS) + len(us.HABITAT)
    assert {r["scale"] for r in rows} == {"Scientific status of a value",
                                         "Habitat quality of a point (input check, not forecast confidence)"}
