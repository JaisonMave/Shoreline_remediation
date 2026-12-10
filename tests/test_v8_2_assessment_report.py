"""V8.2 WP16: the assessment report bundle only reformats the DecisionReport (no competing calculation).

Run:  python -m pytest -q -p no:cacheprovider tests/test_v8_2_assessment_report.py
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import assessment_report as AR  # noqa: E402
from src.shoreline_remediation import decision_pipeline as dp  # noqa: E402
from src.shoreline_remediation import site_evidence as se  # noqa: E402
from src.shoreline_remediation.data_model import Scenario  # noqa: E402

CELL = "8018_32612"


def _run(inputs, **kw):
    req = {"inputs": inputs, **kw}
    return req, dp.run_decision(inputs, **kw)


@pytest.fixture(scope="module")
def cases():
    cell = se.load_sites().query("cell == @CELL").iloc[0].to_dict()
    out = {"bay_jimmy": _run(cell)}
    out["rocky"] = _run(Scenario(shoreline_type="bedrock", oil_category="heavy", oil_coverage=80.0, penetration_depth_cm=2.0))
    out["mangrove"] = _run(Scenario(shoreline_type="mangrove", oil_category="medium", oil_coverage=60.0), habitat="mangrove")
    out["unsupported"] = _run(Scenario(shoreline_type="kelp", oil_category="medium", oil_coverage=60.0))
    out["out_of_scope"] = _run(Scenario(shoreline_type="sand_beach"), contaminant="chemical spill")
    return out


@pytest.fixture(scope="module")
def bundles(cases):
    return {k: AR.build_bundle(req, rep) for k, (req, rep) in cases.items()}


def test_sections_present_and_ordered(bundles):
    for b in bundles.values():
        keys = [k for k in b if k != "bundle_version"]
        assert keys == list(AR.SECTIONS)
        assert [s for s in re.findall(r"<section id='(\w+)'", AR.to_html(b))] == list(AR.SECTIONS)


def test_supported_values_equal_the_report(cases, bundles):
    for key in ("bay_jimmy", "mangrove"):
        rep = cases[key][1].to_dict()
        b = bundles[key]
        assert b["trajectories"]["available"]
        assert b["trajectories"]["paired_differences"] == rep["plots"]["paired_differences"]
        assert b["trajectories"]["natural_recovery_reference"] == rep["natural_recovery"]["reference"]
        series = (rep["plots"]["cumulative_edge_loss"] or {}).get("series") or []
        got = (b["trajectories"]["cumulative_edge_loss"] or {}).get("series", []) if series else []
        assert got == series
        rows = {r["option"]: r for r in b["intervention_screening"]["rows"]}
        for o in rep["options"]:
            for c in ("recommendation_category", "recommendation_class", "benefit_lower_bound", "rule_verdict", "do_no_harm", "model_state"):
                assert rows[o["option"]][c] == o[c]
        assert b["executive_assessment"]["headline"] == rep["headline"]
        assert b["executive_assessment"]["recommendation_summary"] == rep["recommendation_summary"]


def test_csv_numbers_equal_the_report(cases, bundles):
    rep = cases["bay_jimmy"][1].to_dict()
    tables = AR.to_csv_tables(bundles["bay_jimmy"])
    rows = list(csv.DictReader(io.StringIO(tables["trajectories.csv"])))
    series = [r for r in rows if r["kind"] == "cumulative_edge_loss_m"]
    src = rep["plots"]["cumulative_edge_loss"]["series"]
    assert len(series) == len(src) > 0
    for r, s in zip(series, src):
        assert float(r["median"]) == s["median"] and float(r["lo90"]) == s["lo90"] and r["option"] == s["option"]
    screen = list(csv.DictReader(io.StringIO(tables["intervention_screening.csv"])))
    assert [r["option"] for r in screen] == [o["option"] for o in rep["options"]]


def test_in_scope_extrapolation_is_flagged_not_validated(cases, bundles):
    rep = cases["mangrove"][1].to_dict()
    assert any(r.get("outside_validated_scope") for r in rep["natural_recovery"]["reference"])
    assert "Extrapolation" in AR.to_html(bundles["mangrove"])
    assert bundles["mangrove"]["executive_assessment"]["scope_tier"] == rep["scope_tier"]


@pytest.mark.parametrize("key", ["unsupported", "out_of_scope"])
def test_abstaining_cases_have_text_and_no_numbers(key, cases, bundles):
    b = bundles[key]
    assert b["executive_assessment"]["abstained"] and b["executive_assessment"]["abstention_text"]
    assert b["intervention_screening"]["rows"] == [] and b["intervention_screening"]["abstained"]
    t = b["trajectories"]
    assert not t["available"] and t["abstention_text"] and t["paired_differences"] == [] and not t["cumulative_edge_loss"]
    assert all(r.get("value") is None for r in t["natural_recovery_reference"])
    assert b["uncertainty"]["intervals"] == [] and b["uncertainty"]["abstention_text"]
    html = AR.to_html(b)
    assert "Abstention." in html
    tables = AR.to_csv_tables(b)
    assert len(tables["trajectories.csv"].strip().splitlines()) == 1     # header only
    assert len(tables["intervention_screening.csv"].strip().splitlines()) == 1


def test_rocky_has_no_forecast_numbers(bundles):
    b = bundles["rocky"]
    assert not b["trajectories"]["available"] and b["trajectories"]["abstention_text"]
    assert b["uncertainty"]["intervals"] == []
    assert b["intervention_screening"]["rows"]          # screening exists: rules and literature only
    assert all(r["model_state"] is None or r["model_state"] != "validated" for r in b["intervention_screening"]["rows"])


def test_html_self_contained_and_escaped(cases):
    req, rep = cases["bay_jimmy"]
    b = AR.build_bundle(req, rep)
    html = AR.to_html(b, title="<script>alert(1)</script> & co")
    assert "<script" not in html.lower().replace("&lt;script", "")
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; co" in html
    assert not re.findall(r"(?:src|href)\s*=\s*['\"]https?://", html) and "url(http" not in html and "@import" not in html
    assert "<link" not in html and "<img" not in html
    # user text inside the request is escaped too
    b2 = AR.build_bundle({"inputs": {"label": "<img src=x onerror=1>"}}, rep)
    b2["site_and_spill"]["label"] = "<img src=x onerror=1>"
    assert "<img src=x" not in AR.to_html(b2)


def test_json_round_trip_and_zip(bundles):
    for b in bundles.values():
        assert json.loads(AR.to_json(b)) == b
    z = zipfile.ZipFile(io.BytesIO(AR.to_zip(bundles["bay_jimmy"])))
    assert {"report.html", "report.json", "trajectories.csv", "intervention_screening.csv"} <= set(z.namelist())
    assert json.loads(z.read("report.json")) == bundles["bay_jimmy"]
    assert AR.to_zip(bundles["bay_jimmy"]) == AR.to_zip(bundles["bay_jimmy"])


def test_digest_stable_across_runs(cases):
    req, rep = cases["bay_jimmy"]
    req2, rep2 = _run(req["inputs"])
    b1, b2 = AR.build_bundle(req, rep), AR.build_bundle(req2, rep2)
    assert b1["reproducibility"]["request_sha256"] == b2["reproducibility"]["request_sha256"]
    assert b1["trajectories"] == b2["trajectories"] and b1["intervention_screening"] == b2["intervention_screening"]
    other = AR.build_bundle({**req, "seed": 1}, rep)
    assert other["reproducibility"]["request_sha256"] != b1["reproducibility"]["request_sha256"]


def test_does_not_recompute(monkeypatch, cases):
    def boom(*a, **k):
        raise AssertionError("build_bundle must not call the decision engine")
    monkeypatch.setattr(dp, "run_decision", boom)
    req, rep = cases["bay_jimmy"]
    assert AR.build_bundle(req, rep)["executive_assessment"]["headline"] == rep.headline
