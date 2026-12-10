"""V8.2 WP03/WP04: sectioned research tab, map filters and coordinate lookup (proximity is not applicability)."""
from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

from src.shoreline_remediation import applicability as A
from src.shoreline_remediation import research_layers as RL


def test_filter_blocks_by_status_and_basin():
    d = RL.dominant_status("edge_loss_v1")
    assert len(RL.filter_blocks(d)) == len(d)
    only = RL.filter_blocks(d, [A.ABSTAIN], ["barataria"])
    assert len(only) and set(only.status) == {A.ABSTAIN} and set(only.basin) == {"barataria"}
    assert RL.filter_blocks(d, [], None).empty


def test_locate_inside_block_reports_block_summary():
    d = RL.dominant_status("edge_loss_v1").iloc[0]
    r = RL.locate(float(d.lat), float(d.lon), "edge_loss_v1")
    assert r["mapped"] and r["status"] == d.status and "not this exact point" in r["message"]


def test_locate_far_point_gets_no_status_from_proximity():
    r = RL.locate(30.5, -88.0, "edge_loss_v1")
    assert not r["mapped"] and r["status"] is None and "proximity" in r["message"]
    with pytest.raises(ValueError):
        RL.locate(95, 0, "edge_loss_v1")


def _render():
    from src.shoreline_remediation import ui_research_layers
    ui_research_layers.render_research_layers()


@pytest.mark.parametrize("section", ["map", "categories", "monitoring", "availability", "priorities", "updating"])
def test_every_section_renders(section):
    at = AppTest.from_function(_render, default_timeout=60)
    at.session_state["rl_section"] = section
    at.run()
    assert not at.exception, at.exception


def test_coordinate_lookup_outside_mapped_area_warns():
    at = AppTest.from_function(_render, default_timeout=60).run()
    at.number_input(key="rl_q_lat").set_value(30.5)
    at.number_input(key="rl_q_lon").set_value(-88.0)
    next(b for b in at.button if b.label == "Find").click().run()
    assert not at.exception
    assert any("Not in a mapped" in w.value for w in at.warning)
