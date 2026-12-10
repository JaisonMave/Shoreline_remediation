"""V8.2 WP10: observation-updating compatibility (support, date, matrix, depth) and the research monitoring checklist."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.shoreline_remediation import assimilation as AS  # noqa: E402
from src.shoreline_remediation import decision_pipeline as dp  # noqa: E402
from src.shoreline_remediation import monitoring_checklist as MC  # noqa: E402
from src.shoreline_remediation import site_evidence as se  # noqa: E402
from src.shoreline_remediation.data_model import Scenario  # noqa: E402

Q, U = "soil PAH sum", "mg/kg"


def _fc(**kw):
    return AS.Forecast(Q, U, 10.0, 6.0, 14.0, 0.9, "experimental_in_scope", support="site", period=("2020", "2025-12-31"),
                       matrix="marsh soil", depth_cm=(0, 10), **kw)


def _obs(**kw):
    base = dict(quantity=Q, unit=U, value=8.0, sd=1.0, source="core survey 2023", support="site", date="2023-06-01",
                matrix="Marsh soil", depth_cm=(0, 5))
    base.update(kw)
    return AS.Observation(**base)


def test_compatible_observation_updates_and_keeps_original():
    u = AS.update(_fc(), [_obs()])
    assert u.original.value == 10.0 and 8.0 < u.value < 10.0 and u.status == "experimental_in_scope"
    assert "EXPERIMENTAL" in u.experimental


@pytest.mark.parametrize("kw,needle", [(dict(support="cell_2km"), "spatial support"), (dict(date=None), "date not stated"),
                                       (dict(date="2019-05-01"), "outside the forecast period"),
                                       (dict(date="2026-01-02"), "outside the forecast period"),
                                       (dict(matrix="sediment"), "matrix differs"), (dict(depth_cm=None), "depth not stated"),
                                       (dict(depth_cm=(0, 30)), "outside the forecast depth"), (dict(unit="ug/g"), "not the forecast quantity")])
def test_incompatible_observation_is_refused(kw, needle):
    with pytest.raises(AS.UpdateRefused, match=needle):
        AS.update(_fc(), [_obs(**kw)])


def test_undeclared_support_keeps_v8_1_behaviour():
    fc = AS.Forecast("marsh-edge retreat rate", "m/yr", 1.0, 0.2, 1.8, 0.9, "validated_in_scope")
    ob = AS.Observation("marsh-edge retreat rate", "m/yr", 1.4, 0.3, "RTK 2026")
    assert AS.compatibility(fc, ob) == []


@pytest.fixture(scope="module")
def reports():
    sites = se.load_sites()
    marsh = dp.run_decision(sites[sites.cell == "8018_32612"].iloc[0].to_dict())
    mangrove = dp.run_decision(Scenario(shoreline_type="mangrove", oil_category="medium", oil_coverage=60.0), habitat="mangrove")
    return marsh, mangrove


def test_checklist_items_are_traced_and_not_operational(reports):
    for rep in reports:
        rows = MC.as_rows(rep)
        assert rows and all(r["source_field"] and r["category"] in
                            {"missing_input", "applicability", "endpoint", "uncertainty", "evidence_gap"} for r in rows)
        assert not any(k in r for r in rows for k in ("priority", "rank", "deadline", "frequency"))
    assert "not operational requirements" in MC.DISCLAIMER


def test_checklist_reflects_scope(reports):
    marsh, mangrove = reports
    assert any(r["source_field"] == "plots.cumulative_edge_loss" for r in MC.as_rows(marsh))
    mg = MC.as_rows(mangrove)
    assert any(r["category"] == "applicability" and "mangrove" in r["topic"] for r in mg)
    assert not any("No intervention is recommended" in r["topic"] for r in mg)      # outcomes are not gaps
