"""V8.2 WP02: guided-assessment steps read the run request and the pipeline report; nothing is filled in."""
from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

from src.shoreline_remediation import guided_assessment as GA
from src.shoreline_remediation import site_view as SV
from src.shoreline_remediation import ui_pipeline as P


@pytest.fixture(scope="module")
def bay_jimmy():
    from src.shoreline_remediation.site_evidence import load_sites
    s = load_sites()
    site = {**s[s.cell == SV.EXAMPLE_CELL].iloc[0].to_dict(), "source": "edge cell"}
    req = SV.marsh_run_request(site, SV.ScenarioValues("light", "light", None, None, None))
    report, err = SV._run_spec(req["spec"])
    assert err is None
    return req, report


def test_before_a_run_inputs_are_shown_and_outputs_pending(bay_jimmy):
    req, _ = bay_jimmy
    steps = GA.progress(req, None, None)
    assert [s.name for s in steps] == list(GA.STEP_NAMES)
    assert steps[0].provenance == "observed" and "mapped cell record" in steps[0].detail
    assert steps[2].state == GA.DONE and steps[2].provenance == "observed" and "SCAT survey record" in steps[2].detail
    assert all(s.state == GA.PENDING for s in steps[3:])


def test_after_a_run_counts_come_from_the_pipeline(bay_jimmy):
    req, report = bay_jimmy
    steps = GA.progress(req, req, report)
    assert all(s.state == GA.DONE for s in steps), steps
    assert "not ruled out" in steps[3].detail and "Eligible is not effective" in steps[3].detail
    assert "not operational" in steps[6].detail
    assert GA.summary(steps) == "7 of 7 steps complete"


def test_changed_inputs_mark_outputs_stale(bay_jimmy):
    req, report = bay_jimmy
    rec = {**req, "spec": ("site", (), "heavy", None)}
    steps = GA.progress(req, rec, report)
    assert all(s.state == GA.ATTENTION and "run again" in s.detail for s in steps[3:])


def test_missing_oiling_is_attention_not_filled(bay_jimmy):
    req, _ = bay_jimmy
    from src.shoreline_remediation.site_evidence import load_sites
    s = load_sites()
    row = s[s.cell == SV.EXAMPLE_CELL].iloc[0].to_dict()
    row["max_oiling"] = None
    rep, err = P.decision_for_site(P.site_items(row), "light", None)
    assert err is None
    steps = GA.input_steps(req, rep)
    assert steps[2].state == GA.ATTENTION and steps[2].provenance == "insufficient"
    assert "nothing is filled in" in steps[2].detail


def test_other_habitat_report_is_not_used(bay_jimmy):
    req, report = bay_jimmy
    steps = GA.progress(req, {**req, "habitat": "mangrove"}, report)
    assert all(s.state == GA.PENDING for s in steps[3:])


def test_mangrove_oil_is_not_applicable():
    req = SV.mangrove_run_request()
    steps = GA.input_steps(req)
    assert steps[2].state == GA.NA


def test_advisor_page_shows_the_steps():
    from pathlib import Path
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/shoreline_remediation/dashboard.py"), default_timeout=300)
    at.query_params["page"] = "site"
    at.run()
    assert not at.exception, at.exception
    assert any(e.label.startswith("Assessment steps:") for e in at.expander)
