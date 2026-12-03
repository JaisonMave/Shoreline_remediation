"""V5.5 upgrade Stage 5: stakeholder-journey gaps not covered elsewhere.

- The downloaded assessment report carries its scope limits, version provenance and outcome, and its limits do not
  contradict the models the report itself uses.
- Moving between the Bay Jimmy assessment and the research-benchmark explorer leaves no stale or replaced results.

Software checks only. Real-browser evidence is recorded in docs/V5_5_UPGRADE_HANDOFF.md.
"""
import re
import sys
from html import escape
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
APP = str(ROOT / "src" / "shoreline_remediation" / "dashboard.py")

from src.shoreline_remediation import benchmark_evidence as B, site_view as SV, ui_intl_cases as U  # noqa: E402
from src.shoreline_remediation import ui_evidence as E, ui_report, ui_theme as T  # noqa: E402


@pytest.fixture(scope="module")
def bay_jimmy_report():
    from src.shoreline_remediation.decision_pipeline import run_decision
    from src.shoreline_remediation.site_evidence import load_sites
    s = load_sites()
    row = s[s.cell == "8018_32612"].iloc[0].to_dict()
    return run_decision({k: v for k, v in row.items() if v == v}, habitat="salt_marsh", oil="light", season=None, n_draws=500)


def test_report_carries_scope_limits_provenance_and_outcome(bay_jimmy_report):
    html = ui_report.build_html(E.report_view(bay_jimmy_report), title="Bay Jimmy", habitat="marsh")
    assert "<h2>Scope and limits</h2>" in html and "Decision outcome:" in html
    for limit in T.SCOPE_LIMITS["marsh"]:
        assert escape(limit) in html, limit
    assert re.search(r"pipeline_version: [^,<]+", html)          # version provenance block


def test_marsh_limits_do_not_deny_the_soil_model_the_report_uses(bay_jimmy_report):
    from src.shoreline_remediation.ui_results import models_used
    used = models_used(bay_jimmy_report)                       # the same helper the Assessment page uses
    limits = " ".join(T.SCOPE_LIMITS["marsh"])
    assert "pah_decline_v1" in used
    assert "no soil or sediment chemistry model" not in limits.lower()
    assert "pah_decline_v1" in limits and "within Deepwater Horizon only" in limits and "no treatment variable" in limits


def _app() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=300)
    at.run()
    assert not at.exception, at.exception
    return at


def test_benchmark_round_trip_keeps_the_bay_jimmy_assessment_unchanged():
    at = _app()
    at.button(key="home_use_bay_jimmy").click().run()
    at.button(key="home_run").click().run()
    assert not at.exception, at.exception
    before = at.session_state[SV.BOARD_RUN_KEY]
    before_spec = repr(before.get("spec")) if isinstance(before, dict) else repr(before)
    at.segmented_control(key="page").set_value("landing").run()
    at.segmented_control(key=U.VIEW).set_value(U.WORLD).run()
    for bid in B.location_ids():
        at.selectbox(key=U.CASE).set_value(bid).run()
        assert not at.exception, at.exception
        assert not any(k and str(k).startswith("intl_screen_") for k in (b.key for b in at.button))
    at.button(key="intl_back").click().run()
    assert not at.exception, at.exception
    after = at.session_state[SV.BOARD_RUN_KEY]
    assert (repr(after.get("spec")) if isinstance(after, dict) else repr(after)) == before_spec   # not replaced or dropped
    assert not (after.get("crumb") or {}).get("intl_case")                                        # no benchmark leaked in


def test_studio_mode_round_trip_keeps_the_bay_jimmy_assessment_unchanged():
    """V6 Session 1: Scenario Studio is now a mode of the same page; visiting it must not touch the stored assessment run."""
    at = _app()
    at.button(key="home_use_bay_jimmy").click().run()
    at.button(key="home_run").click().run()
    assert not at.exception, at.exception
    assert at.session_state["page"] == "site"
    before = repr(at.session_state[SV.BOARD_RUN_KEY])
    at.segmented_control(key="page").set_value("landing").run()
    at.segmented_control(key=U.VIEW).set_value(U.STUDIO).run()
    assert not at.exception, at.exception
    at.segmented_control(key=U.VIEW).set_value(U.LOUISIANA).run()
    assert not at.exception, at.exception
    assert repr(at.session_state[SV.BOARD_RUN_KEY]) == before
    at.button(key="home_run").click().run()                         # the cell selection survived: Run lands on site again
    assert not at.exception, at.exception
    assert at.session_state["page"] == "site" and repr(at.session_state[SV.BOARD_RUN_KEY]) == before
