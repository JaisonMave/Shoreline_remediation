"""V8.2: new views are reachable from the dashboard (multi-site map mode, Model performance tab, assessment ZIP)."""
from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.shoreline_remediation import ui_intl_cases as IC
from src.shoreline_remediation import ui_landing

APP = str(Path(__file__).resolve().parents[1] / "src/shoreline_remediation/dashboard.py")


def test_multisite_is_a_map_mode_with_a_line():
    assert IC.MULTISITE in IC.VIEW_LABELS and IC.MULTISITE in ui_landing.MODE_LINES
    assert "never as low risk" in ui_landing.MULTISITE_LINE


def test_landing_multisite_mode_renders():
    at = AppTest.from_file(APP, default_timeout=180)
    at.query_params["page"] = "landing"
    at.session_state[IC.VIEW] = IC.MULTISITE
    at.run()
    assert not at.exception, at.exception
    assert any(b.key == "ms_import" for b in at.button)


def test_evidence_page_has_model_performance_tab():
    at = AppTest.from_file(APP, default_timeout=180)
    at.query_params["page"] = "evidence"
    at.run()
    assert not at.exception, at.exception
    assert any(t.label == "Model performance" for t in at.tabs)
