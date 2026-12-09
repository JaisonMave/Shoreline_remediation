"""V6 Session 3: treatment-record schema, OR&R 42 contract validators, and the treatment-data readiness record."""
from __future__ import annotations

import importlib.util
import json
from dataclasses import replace
from pathlib import Path

import pytest

from src.shoreline_remediation import treatment_records as TR

ROOT = Path(__file__).resolve().parents[1]
NR = TR.NOT_RECORDED
X0, Y0 = 801800.0, 3261200.0                           # NAIP cell 8018_32612 (holds the Bay Jimmy marker)


def treated(**kw):
    base = dict(record_id="r1", unit_kind="plot", unit_id="p1", site="s", status="treated", source_ref="ref",
                evidence="FIELD_RECORD", technique_code="manual_removal", start_date="2011-05-01",
                end_date="2011-06-30", intensity=NR, equipment=NR, repeat_visits=2, trampling_mitigation="boards")
    return {**base, **kw}


def zone(uid="z1", cls="treated", y=Y0 + 50, x=(X0, X0 + 100), **kw):
    fig = {"treated": 35, "potential": 36, "set_aside": 39, "planting_plot": 40}[cls]
    tool = {"treated": TR.TREATED_UNSPECIFIED, "potential": "", "set_aside": "natural_attenuation",
            "planting_plot": TR.TREATED_UNSPECIFIED}[cls]
    z = TR.Zone(uid, "S3-045", "A", cls, fig, TR.ORR42_FIGURES[fig], tool, "LITERATURE", ((x[0], y), (x[1], y)),
                planting=cls == "planting_plot")
    return replace(z, **kw)


@pytest.mark.parametrize("label", [None, float("nan"), "", "  ", "Unknown", "not recorded", "N/A"])
def test_a_missing_or_unknown_label_is_never_untreated(label):
    assert TR.status_from_label(label) == "treatment_unknown"


@pytest.mark.parametrize("label,status", [("No Treatment", "untreated"), ("set-aside", "untreated"),
                                          ("Manual Treatment", "treated"), ("mechanical_removal", "treated")])
def test_documented_labels_map_to_their_status(label, status):
    assert TR.status_from_label(label) == status


def test_an_unrecognised_label_is_refused_rather_than_guessed():
    with pytest.raises(ValueError, match="map it explicitly"):
        TR.status_from_label("Reference")


def test_a_treated_record_needs_every_detail_but_accepts_not_recorded():
    assert TR.validate_record(treated()) == []
    assert TR.validate_record(treated(start_date=NR, end_date=NR, repeat_visits=NR, trampling_mitigation=NR)) == []
    problems = TR.validate_record(treated(equipment="", technique_code="natural_attenuation", end_date="2011-04-01"))
    assert any("needs equipment" in p for p in problems)
    assert any("technique_code" in p for p in problems)
    assert any("before start_date" in p for p in problems)
    assert TR.validate_record(treated(repeat_visits=0))


def test_untreated_needs_a_documented_basis_and_unknown_needs_a_reason():
    ok = dict(record_id="r2", unit_kind="plot", unit_id="p2", site="s", status="untreated", source_ref="ref",
              evidence="LITERATURE", technique_code="natural_attenuation", untreated_basis="documented_control_plot")
    assert TR.validate_record(ok) == []
    assert any("untreated_basis" in p for p in TR.validate_record({**ok, "untreated_basis": ""}))
    assert TR.validate_record({**ok, "equipment": "shovels"})
    unknown = {**ok, "status": "treatment_unknown", "technique_code": "", "untreated_basis": "",
               "unknown_reason": "no field record"}
    assert TR.validate_record(unknown) == []
    assert any("unknown_reason" in p for p in TR.validate_record({**unknown, "unknown_reason": ""}))
    assert any("never 'untreated'" in p for p in TR.validate_record({**ok, "status": ""}))


def test_zone_validation_enforces_figure_pages_classes_tools_and_method_pages():
    assert TR.validate_zone(zone()) == []
    assert any("page 58" in p for p in TR.validate_zone(zone(page=59)))
    assert any("photographs" in p for p in TR.validate_zone(zone(figure=37, page=64)))
    assert any("Figure(s) (39,)" in p for p in TR.validate_zone(zone(cls="set_aside", figure=35, page=58)))
    assert any("does not fit" in p for p in TR.validate_zone(zone(tool_code="natural_attenuation")))
    assert any("method_page" in p for p in TR.validate_zone(zone(tool_code="mechanical_removal")))
    assert TR.validate_zone(zone(tool_code="mechanical_removal", method_page=60)) == []
    assert TR.validate_zone(TR.zone_from_dict({**zone().__dict__, "figure": "35", "page": "58"})) == []
    assert TR.zone_status(zone(cls="potential")) == "treatment_unknown"
    assert TR.zone_status(zone(cls="set_aside")) == "untreated"


def test_georeferencing_needs_8_to_12_points_and_a_reason_above_100_m():
    assert TR.validate_georef({"figure": 35, "control_points": 8, "rmse_m": 40.0})["accepted"]
    assert not TR.validate_georef({"figure": 35, "control_points": 7, "rmse_m": 40.0})["accepted"]
    assert not TR.validate_georef({"figure": 35, "control_points": 13, "rmse_m": 40.0})["accepted"]
    assert not TR.validate_georef({"figure": 39, "control_points": 10, "rmse_m": 150.0})["accepted"]
    assert TR.validate_georef({"figure": 39, "control_points": 10, "rmse_m": 150.0,
                               "rmse_reason": "map edge distortion; set-asides checked by hand"})["accepted"]


def test_cell_join_majority_conflict_tie_and_untouched_cells():
    t, s = zone("t"), zone("s", "set_aside", x=(X0, X0 + 30), y=Y0 + 30)
    j = {c.cell_id: c for c in TR.join_cells([t, s], ["8018_32612", "8018_32613", "8020_32612"])}
    assert (j["8018_32612"].majority_class, j["8018_32612"].status, j["8018_32612"].conflict) == ("treated", "treated",
                                                                                                    True)
    assert j["8018_32612"].lengths == pytest.approx({"treated": 100.0, "set_aside": 30.0})
    assert j["8018_32613"].lengths == pytest.approx({"treated": 100.0})    # exactly 50 m away: inside the buffer
    assert (j["8020_32612"].status, j["8020_32612"].lengths) == ("treatment_unknown", {})
    tie = TR.join_cells([t, zone("s", "set_aside")], ["8018_32612"])[0]
    assert (tie.majority_class, tie.status, tie.conflict) == ("", "treatment_unknown", True)
    far = TR.join_cells([zone(y=Y0 + 151)], ["8018_32612"])[0]
    assert far.status == "treatment_unknown"


def test_planting_overlays_never_outvote_the_treatment_shoreline():
    big_planting = zone("p", "planting_plot", x=(X0 - 40, X0 + 140))
    j = TR.join_cells([big_planting, zone("s", "set_aside", x=(X0, X0 + 20))], ["8018_32612"])[0]
    assert (j.majority_class, j.status) == ("set_aside", "untreated")
    assert j.lengths["planting_plot"] > j.lengths["set_aside"]


def test_join_refuses_invalid_zones():
    with pytest.raises(ValueError, match="invalid zones"):
        TR.join_cells([zone(figure=37, page=64)], ["8018_32612"])


def test_qa_passes_at_18_of_20_and_fails_at_17():
    def sheet(good):
        return {g: {f"c{i}": i < good for i in range(TR.QA_SAMPLE)} for g in ("treated", "set_aside")}
    assert TR.qa_result(sheet(18))["passed"]
    assert not TR.qa_result(sheet(17))["passed"]
    assert not TR.qa_result({"treated": {"c1": True}, "set_aside": {}})["passed"]
    joins = TR.join_cells([zone()], [f"{8018}_{32610 + i}" for i in range(4)])
    assert TR.qa_sample(joins) == TR.qa_sample(joins)                      # fixed seed


def test_overlap_audit_counts_segments_cells_and_stations_within_the_buffer():
    a = TR.overlap_audit([zone(), zone("s", "set_aside", y=Y0 + 400)],
                         scat_segments={"near": ((X0, Y0 + 90), (X0 + 50, Y0 + 90)),
                                        "far": ((X0, Y0 + 200), (X0 + 50, Y0 + 200))},
                         naip_cells=["8018_32612", "8018_32613", "8018_32614"],
                         diver_stations={"d1": (X0 + 10, Y0 + 20), "d2": (X0 + 10, Y0 + 360)})
    t = a["treated"]
    assert (t["scat_segments"], t["naip_cells"], t["diver_stations"]) == (["near"], ["8018_32612", "8018_32613"],
                                                                           ["d1"])
    assert (a["set_aside"]["diver_stations"], a["set_aside"]["scat_segments"]) == (["d2"], [])
    assert "potential" not in a


def _readiness():
    spec = importlib.util.spec_from_file_location("treatment_data_readiness",
                                                  ROOT / "validation" / "treatment_data_readiness.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_readiness_record_regenerates_byte_for_byte_and_keeps_the_gates():
    R = _readiness()
    rec = R.build(absent=R.V6_ABSENT)           # the frozen V6 record predates the 9 Dec 2026 OR&R 42 PDF download
    out = ROOT / "results" / "ml_benchmarks"
    assert (out / "treatment_data_readiness.json").read_text(encoding="utf-8") == R.json_text(rec)
    assert (out / "treatment_data_readiness.csv").read_text(encoding="utf-8") == R.csv_text(rec)
    assert rec["gates"] == {"CWV-1.0": "NO-GO", "EVTHD": "closed", "Refugio": "closed", "OR&R 42": "not_ingested"}
    assert not [r for r in rec["rows"] if r["readiness"] not in ("descriptive_only", "not_observed_since_origin",
                                                                  "not_ingested", "closed", "no_go")]
    bj = {(r["technique_code"], r["endpoint"]): r for r in rec["rows"] if r["site"] == R.BJ_SITE}
    assert bj[("natural_attenuation", "cumulative_shoreline_retreat")]["n_units"] == 9
    assert bj[("mechanical_removal", "cumulative_shoreline_retreat")]["readiness"] == "not_observed_since_origin"
    assert all(TR.validate_record(r) == [] for r in rec["treatment_records"])
    assert json.loads(R.json_text(rec))["treatment_record_schema"] == TR.SCHEMA_VERSION


def test_readiness_v2_record_regenerates_and_orr42_stays_not_ingested():
    R = _readiness()
    rec = R.build()
    out = ROOT / "results" / "v6_2_treatment"
    assert (out / "treatment_data_readiness_v2.json").read_text(encoding="utf-8") == R.json_text(rec)
    assert (out / "treatment_data_readiness_v2.csv").read_text(encoding="utf-8") == R.csv_text(rec)
    assert rec["orr42"]["present"]["pdf"] is True and rec["orr42"]["status"] == "not_ingested"
    assert rec["gates"]["OR&R 42"] == "not_ingested" and rec["gates"]["CWV-1.0"] == "NO-GO"
