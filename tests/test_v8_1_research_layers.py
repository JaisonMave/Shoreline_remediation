"""V8.1 W81-8: research-layers data and tab (no predictions, nothing treatment- or coupling-related wired)."""
from __future__ import annotations

import hashlib
import inspect
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.shoreline_remediation import applicability as A
from src.shoreline_remediation import research_layers as RL
from src.shoreline_remediation import ui_research_layers as UI

ROOT = Path(__file__).resolve().parents[1]


def test_layer_checksums_match():
    for line in (RL.LAYERS / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256((RL.LAYERS / name).read_bytes()).hexdigest() == digest, name


def test_block_counts_add_up_to_cells_and_match_v8_1_audit():
    b, s = RL.blocks(), RL.summary()
    assert b.n_cells.sum() == s["n_cells"] == 45404
    for m in RL.MODELS:
        assert sum(b[f"{m}__{st}"].sum() for st in A.STATUSES) == s["n_cells"]
    assert s["applicability_counts"]["pah_decline_v1"][A.VALIDATED] == 31501      # V8.1 audit A1
    assert s["applicability_counts"]["edge_loss_v1"][A.VALIDATED] == 12696        # the fitted cells, unchanged


def test_dominant_status_breaks_ties_towards_caution():
    d = RL.dominant_status("pah_decline_v1")
    assert set(d.status) <= set(A.STATUSES) and (d.share > 0).all() and (d.share <= 1).all()
    with pytest.raises(ValueError):
        RL.dominant_status("ht_1_0")


def test_priorities_are_a_count_order_and_reject_unknown_actions():
    p = RL.priority_blocks("acquire_inputs", top=10)
    assert list(p.cells_needing_action) == sorted(p.cells_needing_action, reverse=True)
    with pytest.raises(ValueError):
        RL.priority_blocks("treat_now")


def test_tide_layer_is_descriptive_and_covers_the_monitoring_scenes():
    tide = RL.scene_tide()
    assert len(tide) == 1154 and tide.water_level_m_mllw.notna().sum() >= 1150
    mb = RL.monitoring_by_block()
    assert len(mb) == 6 and mb.station_name.notna().all()
    assert "not used to update" in inspect.getsource(UI._monitoring)


def test_no_treatment_or_coupling_layer_is_wired():
    src = inspect.getsource(RL) + inspect.getsource(UI)
    for forbidden in ("treatment_effect", "rank_treatments", "coupled_forecast", "run_decision", "literature_effects"):
        assert forbidden not in src
    assert "treatment ranking" in RL.DISCONNECTED


def _render():
    from src.shoreline_remediation import ui_research_layers
    ui_research_layers.render_research_layers()


def _app(section="updating"):
    at = AppTest.from_function(_render, default_timeout=60)
    at.session_state["rl_section"] = section          # V8.2 WP03: the tab shows one sub-section at a time
    return at.run()


def test_tab_renders_and_update_refuses_without_source():
    at = _app()
    assert not at.exception, at.exception
    at.button[0].click().run()                         # form submit with an empty source
    assert any("Not updated" in e.value and "provenance" in e.value for e in at.error)


def test_update_with_source_keeps_applicability():
    at = _app()
    at.text_input(key="rl_o_src").set_value("RTK survey, 2026-06")      # form values are sent with the submit
    at.button[0].click().run()
    assert not at.error
    assert any("Applicability unchanged" in s.value for s in at.success)
