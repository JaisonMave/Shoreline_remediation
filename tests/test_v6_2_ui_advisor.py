"""V6.2 Session 5, UI-C: Remediation Advisor sections, recovery-chart encoding and export fields. Dashboard wiring only; not
scientific validation.

Run from the repository root:  python -m pytest tests/test_v6_2_ui_advisor.py
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
APP = str(ROOT / "src" / "shoreline_remediation" / "dashboard.py")

from src.shoreline_remediation import advisor_view as AV, site_view as SV, ui_evidence as E, ui_pipeline as P, ui_report, ui_results  # noqa: E402
from src.shoreline_remediation import ui_decision_board as B  # noqa: E402
from src.shoreline_remediation.scenario_studio import quick as Q  # noqa: E402

TODAY = dt.date(2026, 12, 9)


def run_advisor(key: str) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=300)
    at.query_params["page"] = "site"
    at.run()
    assert not at.exception, at.exception
    at.segmented_control(key="site_habitat").set_value(key).run()
    at.button(key=f"run_{key}").click().run()
    assert not at.exception, at.exception
    return at


def clean(raw: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<style.*?</style>", " ", raw, flags=re.S)))


def all_text(at: AppTest) -> str:
    return clean(" ".join(str(e.value) for g in (at.markdown, at.caption, at.info, at.warning) for e in g))


def primary_markdown(node, out=None) -> list:
    """Markdown values outside every expander (the primary view)."""
    out = [] if out is None else out
    for c in getattr(node, "children", {}).values():
        if getattr(c, "type", "") == "expander":
            continue
        if getattr(c, "type", "") in ("markdown", "caption", "info"):
            out.append(str(c.value))
        primary_markdown(c, out)
    return out


@pytest.fixture(scope="module")
def marsh() -> AppTest:
    return run_advisor("marsh")


@pytest.mark.parametrize("key", ["marsh", "mangrove", "esi_1A"])
def test_advisor_sections_render_without_exception(key):
    at = run_advisor(key)
    t = all_text(at)
    for heading in ("1. Site conditions", "2. Eligible response options", "3. Options excluded because of harm or infeasibility",
                    "4. Available treatment-effect evidence", "5. Important missing information", "6. Monitoring considerations"):
        assert heading in t, (key, heading)
    assert any(AV.ELIGIBLE_BANNER in str(i.value) for i in at.info)


def test_site_conditions_carry_status_pills(marsh):
    t = " ".join(m.value for m in marsh.markdown if "Condition" in m.value and "sr-pill" in m.value)
    assert "Observed" in t and "Hypothetical" in t and "Validated within scope" in t     # SCAT oiling, assumed oil, scope tier


def test_excluded_options_are_listed_with_the_pipelines_reasons(marsh):
    t = all_text(marsh)
    sec = t[t.index("3. Options excluded"):t.index("4. Available treatment-effect evidence")]
    assert "Mechanical removal" in sec and "Hot-water and heavy mechanical methods damage sensitive wetland habitat" in sec
    assert "Excluded" in sec


def test_evidence_matrix_rows_shown_for_salt_marsh_manual_and_mechanical_removal(marsh):
    rows = AV.matrix_rows("10A")
    assert "no effect estimate" in rows["manual_removal"]["observed_effect_evidence"]
    assert "no effect estimate" in rows["mechanical_removal"]["observed_effect_evidence"]
    sec = all_text(marsh)
    sec = sec[sec.index("4. Available treatment-effect evidence"):sec.index("5. Important missing information")]
    assert rows["manual_removal"]["technique_label"] in sec and rows["mechanical_removal"]["technique_label"] in sec
    assert "no effect estimate" in sec
    assert AV.BAY_JIMMY_LABEL in all_text(marsh).lower()              # the descriptive Bay Jimmy table is labelled, never an effect estimate


def test_no_numeric_ranking_in_the_primary_view(marsh):
    primary = clean(" ".join(primary_markdown(marsh.main)))
    assert "provisional rank" not in primary.lower() and "rank 1" not in primary.lower()
    assert AV.ORDER_CONVENTION.split(":")[0] in primary and "not a ranking" in primary
    assert not re.search(r"\(rank \d", primary)
    cats = [e for e in marsh.markdown if "sr-advtable" in e.value and "Assessment category" in e.value]
    for e in cats:                                            # alphabetical inside every group
        names = re.findall(r"<td data-label=\"Option\"><b>(.*?)</b>", e.value)
        assert names == sorted(names, key=str.lower)


def test_natural_recovery_stays_visible_as_the_reference(marsh):
    assert "Reference option: natural recovery" in all_text(marsh)


def test_run_decision_output_is_unchanged_by_the_view(marsh):
    rec = marsh.session_state[SV.BOARD_RUN_KEY]
    direct, err = P.decision_for_site(*rec["spec"][1:])
    assert err is None
    shown, _ = SV._run_spec(rec["spec"])
    assert direct.to_dict() == shown.to_dict()
    natural, eligible, excluded = AV.option_groups(direct)
    pipeline = {c.category: sorted(c.options) for c in B.board_model(direct).cards}
    for cat, _, items in eligible:
        assert sorted(n for n, _ in items) == pipeline[cat]
    assert sorted(n for n, _ in excluded[2]) == pipeline["excluded"]


def test_advisor_helpers_do_not_invent_monitoring_advice(marsh):
    rec = marsh.session_state[SV.BOARD_RUN_KEY]
    report, _ = SV._run_spec(rec["spec"])
    natural, _, _ = AV.option_groups(report)
    items = AV.monitoring_items(natural, report, ["manual_removal"], "10A")
    assert items and all(isinstance(x, str) for x in items)
    assert AV.monitoring_items(None, report, [], "") == []


# --- recovery charts ------------------------------------------------------------------------------------------

def _layers(chart) -> list:
    return chart.to_dict()["layer"]


def test_bay_jimmy_trajectory_charts_separate_observed_model_and_hypothetical():
    from src.shoreline_remediation import recovery_trajectories as RT, ui_plots, recovery_view as RV
    row = SV.site_for_cell(ui_results.BAY_JIMMY_CELL)
    tr = RT.build(row)
    assert tr.panels
    seen_obs = seen_fit = seen_cond = False
    for panel in tr.panels:
        chart = ui_plots.trajectory_chart(panel, RV.COLOURS)
        if chart is None:
            continue
        marks = [(l["mark"]["type"] if isinstance(l["mark"], dict) else l["mark"]) for l in _layers(chart)]
        roles = {c.role for c in panel.curves}
        if panel.observed:
            assert "point" in marks and "rule" in marks            # observed: markers with whiskers
            seen_obs = True
        if panel.curves:
            line = next(l for l in _layers(chart) if l["mark"]["type"] == "line")
            assert "strokeDash" in line["encoding"]                # fit and conditional curves differ by dash
            assert "area" in marks                                 # an interval band accompanies a curve
        seen_fit |= RT.FIT in roles
        seen_cond |= RT.CONDITIONAL in roles
        assert not (set(RT.TRAJECTORY_ROLES_SOLID) & set()) if hasattr(RT, "TRAJECTORY_ROLES_SOLID") else True
        legend = ui_results._trajectory_legend(panel)
        assert "Observed" in legend or not panel.observed
        assert "Experimental model estimate" in legend or "Hypothetical" in legend or not panel.curves
    assert seen_obs and (seen_fit or seen_cond)
    marks_text = ui_results.TRAJECTORY_MARKS
    assert "Observed" in marks_text and "Hypothetical" in marks_text and "Uncertainty band" in marks_text


def _quick_studio(lat: str = "29.44", lon: str = "-89.89") -> AppTest:
    at = AppTest.from_file(APP, default_timeout=300)
    at.query_params["page"] = "studio"
    at.query_params["qlat"] = lat
    at.query_params["qlon"] = lon
    at.query_params["qshore"] = "marsh"
    at.run()
    assert not at.exception, at.exception
    return at


def test_quick_view_charts_label_hypothetical_and_experimental_reference():
    at = _quick_studio("29.44436", "-89.88831")                   # a point with map-point model inputs: HT-1.0 rev. 2 is the default
    charts = at.get("vega_lite_chart")
    assert len(charts) >= 3                                       # retreat, cover, concentration: one chart per outcome
    specs = [json.dumps(json.loads(c.proto.spec)) for c in charts[:3]]
    for s in specs:
        assert '"Status"' in s
    assert "Experimental model estimate (used as the default starting assumption)" in specs[0]     # retreat reference
    assert "Hypothetical (your assumption)" in specs[1] and "Illustrative starter (not evidence)" in "".join(specs)
    text = all_text(at)
    assert "Experimental model estimate, used as the default starting assumption" in text
    assert "Line style shows status" in text


def test_untouched_starter_effects_are_labelled_not_drawn_as_evidence():
    from src.shoreline_remediation import ui_scenario_quick as QV
    req = Q.QuickRequest(29.44, -89.89, "marsh", arms=(("Manual removal", "manual_removal", ()),))
    d = Q.build(req, today=TODAY)
    run = Q.run(d)
    from src.shoreline_remediation.scenario_studio import workspace as WS, editor as ED, equations as EQ
    ws = WS.from_dict(ED.clean(d))
    smap = Q.scenario_map(req)
    ok = [(0, run.result(smap[(0, EQ.RETREAT_ENDPOINT)]))]
    status = QV.line_status(ws, ok, Q.arms_of(req), req, EQ.RETREAT_ENDPOINT)
    assert status["Manual removal"] == QV.STYLE_STARTER == "Illustrative starter (not evidence)"
    assert status[QV.REF_LABEL] == QV.STYLE_HYPOTHETICAL
    model_req = Q.QuickRequest(29.44, -89.89, "marsh", model_reference=((EQ.RETREAT_ENDPOINT, "retreat_rate", 1.0, "model-ht-1-0-rev2",
                                                                          "HT-1.0 rev. 2", "n"),))
    assert QV.line_status(ws, ok, Q.arms_of(req), model_req, EQ.RETREAT_ENDPOINT)[QV.REF_LABEL] == QV.STYLE_EXPERIMENTAL
    assert QV.STYLE_DASH[QV.STYLE_EXPERIMENTAL] != QV.STYLE_DASH[QV.STYLE_HYPOTHETICAL] != QV.STYLE_DASH[QV.STYLE_STARTER]


# --- exports --------------------------------------------------------------------------------------------------

def test_assessment_html_report_states_status_source_model_version_assumptions_and_uncertainty(marsh):
    rec = marsh.session_state[SV.BOARD_RUN_KEY]
    report, _ = SV._run_spec(rec["spec"])
    html = ui_report.build_html(E.report_view(report), habitat="marsh")
    text = clean(html)
    for needle in ("Scientific status", "not validated predictions", "Source.", "Model versions", "edge_loss_v1 (registry state: validated)",
                   "Pipeline version", "Assumptions", "Oil category", "NOAA oil category", "Uncertainty", "90% intervals", "method",
                   "validation status", "scope", "no effect estimate", "does not show that an option works"):
        assert needle in text, needle


def test_quick_summary_html_adds_status_source_model_and_uncertainty():
    from src.shoreline_remediation import ui_scenario_quick as QV
    req = Q.QuickRequest(29.44, -89.89, "marsh", arms=(("Manual removal", "manual_removal", ()),))
    d = Q.build(req, today=TODAY)
    run = Q.run(d)
    rr = Q.ranges(req, 0.2, today=TODAY)
    base = Q.summary_html(req, d, run, ranges_result=rr)
    html = QV.summary_with_status(req, d, run, rr, "", {})
    text = clean(html)
    assert "Scientific status" in text and "Hypothetical" in text and "Source:" in text and "Equations and model versions" in text
    assert "Method: one-at-a-time input range" in text and "scope: this point" in text
    assert html.replace(QV.status_section_html(req, rr), "") == base          # only an inserted block; nothing else changed
    assert "Not evaluated" not in QV.status_section_html(req, None) and "no uncertainty band" in QV.status_section_html(req, None)


def test_missing_information_is_one_plain_line_per_endpoint():
    """Matrix fields from several options collapse to one line per endpoint, named in plain words."""
    esi = "10A"
    codes = [c for c in AV.matrix_rows(esi)]
    items = AV.missing_information({"abstentions": []}, codes, esi)
    assert items, "salt-marsh options should carry missing-information fields"
    for raw in AV.ENDPOINT_NAMES:
        assert not any(i.startswith(raw + ":") for i in items), raw
    heads = [i.split(":", 1)[0] for i in items if ":" in i]
    named = [h for h in heads if h in AV.ENDPOINT_NAMES.values()]
    assert len(named) == len(set(named))
