"""Scenario Studio Stage S4: evidence adapters and deliberate adoption (no Streamlit).

Expected values are read here directly from the frozen artifacts with the csv module, not through the adapter. Failure cases
use copies in a temporary directory; the committed artifacts are never modified (checked by digest). These are software
tests; adopting a value never validates it.
"""
from __future__ import annotations

import copy
import csv
import dataclasses
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.shoreline_remediation import benchmark_evidence as B
from src.shoreline_remediation.scenario_studio import editor as ED, evidence as EV, retreat as RT, workspace as WS

ROOT = Path(__file__).resolve().parents[1]
GB_DIR = ROOT / "results" / "grand_bay_gps"
GB = "gb-retreat-temporary-change"
REC = "gb1-rate:BHM:2015-06-11:2016-11-07"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


FROZEN = {p.name: sha(p) for p in sorted(GB_DIR.iterdir()) if p.is_file()}


@pytest.fixture(scope="module")
def gb():
    s = EV.grand_bay()
    assert s.status == "available", s.reason
    return s


def pairs():
    with open(GB_DIR / "pairs.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def on_site(d: dict, evset, pid="gb-pt-north", site="BHM"):
    """Place a demo point on a BHM transect anchor, so on-site rate records become direct."""
    a = evset.coordinates(site)[0]
    ED.adopt_coordinates(d, pid, a, EV.assess_coordinates(a, d["location"]))
    return a


def comp_for(d, evset, cid=REC, sid=GB, pid="gb-pt-north"):
    c = evset.candidate(cid)
    return c, EV.assess_rate(c, evset, d["location"], ED.scenario(d, sid), ED.point(d, pid))


# ---- candidate mapping against the committed artifacts ----------------------------------------------------------------

def test_every_identical_set_local_rate_is_one_candidate_and_nothing_else_is(gb):
    rows = [r for r in pairs() if r["set"] == "identical" and r["C_rate_m_per_yr"]]
    rates = gb.rates()
    assert len(rates) == len(rows) == 996
    assert {c.candidate_id for c in rates} == {f"gb1-rate:{r['site']}:{r['cutoff']}:{r['target']}" for r in rows}
    by_id = {c.candidate_id: c for c in rates}
    for r in rows:
        c = by_id[f"gb1-rate:{r['site']}:{r['cutoff']}:{r['target']}"]
        assert c.value == float(r["C_rate_m_per_yr"]) and c.n_units == int(r["n_units"])
        assert c.unit == "m/yr" and c.sign.startswith("positive = landward") and c.parameter == "retreat_rate"
    # No candidate comes from another column (rule B, errors, observed displacement).
    other = {float(r[k]) for r in pairs() for k in ("B_rate_m_per_yr", "A_error_m", "B_error_m", "C_error_m", "observed_m")
             if r[k]}
    assert not any(c.value in other and c.value not in {float(r["C_rate_m_per_yr"]) for r in rows} for c in rates)
    assert not any(r["set"] == "two_survey" and f"gb1-rate:{r['site']}:{r['cutoff']}:{r['target']}" in by_id
                   for r in pairs())


def test_records_keep_site_cutoff_target_and_are_not_flattened(gb):
    bhm = [c for c in gb.rates("BHM") if c.cutoff == "2015-06-11"]
    assert len(bhm) == 9 and len({c.target for c in bhm}) == 9
    assert len({c.value for c in bhm}) > 1                          # different transect sets give different rates
    c = gb.candidate(REC)
    assert (c.site, c.cutoff, c.target, c.history_start, c.available_from) == ("BHM", "2015-06-11", "2016-11-07",
                                                                               "2015-02-24", "2016-11-07")
    assert c.surveys_used == 2 and c.history_years == 0.293 and c.value == 1.319758
    assert c.source_artifact == "results/grand_bay_gps/pairs.csv" and c.source_sha256 == FROZEN["pairs.csv"]
    assert c.hash_policy == "raw-bytes" and "10.5066/P9W8TNQM" in c.reuse


def test_anchor_coordinates_are_converted_correctly(gb):
    anchors = gb.coordinates()
    assert len(anchors) == 155 and all(c.transect_id for c in anchors)
    lat = sum(c.lat for c in anchors) / len(anchors)
    lon = sum(c.lon for c in anchors) / len(anchors)
    spec = B.spec(EV.GB_ID)                                         # the catalogue centroid was computed independently
    assert abs(lat - spec.lat) < 5e-4 and abs(lon - spec.lon) < 5e-4
    pyproj = pytest.importorskip("pyproj")
    tr = pyproj.Transformer.from_crs("EPSG:26916", "EPSG:4269", always_xy=True)
    with open(GB_DIR / "transects.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["status"] == "USED":
                lo, la = tr.transform(float(r["anchor_x"]), float(r["anchor_y"]))
                c = gb.candidate(f"gb1-anchor:{r['transect_id']}")
                assert EV.distance_m(la, lo, c.lat, c.lon) < 0.05


def test_context_items_are_never_adoptable(gb):
    titles = " ".join(c.title for c in gb.context)
    assert "Rule B" in titles and "MAE" in titles and "Two-survey" in titles
    assert all(not c.adoptable and c.reason for c in gb.context if c.title != "What GB-1.0 supports")


# ---- missing and malformed artifacts (controlled copies) ---------------------------------------------------------------

def copy_root(tmp_path: Path) -> Path:
    dst = tmp_path / "root" / "results" / "grand_bay_gps"
    shutil.copytree(GB_DIR, dst)
    return tmp_path / "root"


@pytest.mark.parametrize("damage,expect", [
    (lambda d: (d / "pairs.csv").unlink(), "pairs.csv is missing"),
    (lambda d: (d / "pairs.csv").write_text("site,set\nBHM,identical\n", encoding="utf-8"), "lacks required column"),
    (lambda d: (d / "pairs.csv").write_text("\n".join((d / "pairs.csv").read_text(encoding="utf-8").splitlines()[:-5])
                                             + "\n", encoding="utf-8"), "the record says"),
    (lambda d: (d / "transects.csv").write_text((d / "transects.csv").read_text(encoding="utf-8").replace(",USED", ",DROPPED", 1),
                                                encoding="utf-8"), "used transects"),
    (lambda d: (d / "evaluation_record.json").write_text("{not json", encoding="utf-8"), "record failed its checks"),
    (lambda d: (d / "pairs.csv").write_text((d / "pairs.csv").read_text(encoding="utf-8").replace("1.319758", "abc", 1),
                                            encoding="utf-8"), "not a number"),
])
def test_bad_artifacts_give_an_ordinary_unavailable_state(tmp_path, damage, expect):
    root = copy_root(tmp_path)
    damage(root / "results" / "grand_bay_gps")
    s = EV.grand_bay(root)
    assert s.status == "unavailable" and expect in s.reason and s.candidates == ()
    assert "do not need it" in s.reason
    assert {p.name: sha(p) for p in sorted(GB_DIR.iterdir()) if p.is_file()} == FROZEN      # committed files untouched


# ---- compatibility ------------------------------------------------------------------------------------------------------

def test_off_site_points_need_an_explicit_transfer_and_on_site_points_do_not(gb):
    d = ED.grand_bay_demo()
    c, comp = comp_for(d, gb)
    assert comp.status == "transfer_required" and comp.transfer_codes == ("spatial_offsite",)
    on_site(d, gb)
    assert comp_for(d, gb)[1].status == "direct"


def test_temporal_habitat_and_location_mismatches_are_transfer_codes(gb):
    d = ED.grand_bay_demo()
    on_site(d, gb)
    ED.set_scenario_field(d, GB, "start_date", "2016-01-01")           # before the record's target survey
    ED.set_habitat(d, "gb-pt-north", "mangrove")
    codes = comp_for(d, gb)[1].transfer_codes
    assert set(codes) == {"temporal_before_availability", "habitat_mismatch"}
    custom = ED.blank("Elsewhere", 30.36, -88.42, token="x")
    pid = ED.add_point(custom, "A", 30.36, -88.42, "salt_marsh")
    comp = EV.assess_rate(gb.candidate(REC), gb, custom["location"], ED.scenario(custom, "sc-1"), ED.point(custom, pid))
    assert "different_location" in comp.transfer_codes


@pytest.mark.parametrize("change,code", [({"unit": "m"}, "unit"), ({"sign": "positive = seaward"}, "sign"),
                                         ({"endpoint": "total_vegetation_cover"}, "endpoint"),
                                         ({"cutoff": ""}, "metadata"), ({"adoptable": False}, "not_adoptable")])
def test_hard_incompatibilities_block_adoption(gb, change, code):
    d = ED.grand_bay_demo()
    bad = dataclasses.replace(gb.candidate(REC), **change)
    comp = EV.assess_rate(bad, gb, d["location"], ED.scenario(d, GB), ED.point(d, "gb-pt-north"))
    assert comp.status == "incompatible" and code in comp.transfer_codes
    before = copy.deepcopy(d)
    with pytest.raises(ED.AdoptionError):
        ED.adopt_rate(d, GB, "gb-pt-north", bad, comp, accept_transfer=True)
    assert d == before


def test_a_planned_endpoint_scenario_cannot_receive_a_retreat_rate(gb):
    d = ED.grand_bay_demo()
    s = copy.deepcopy(ED.scenario(d, GB))
    s["endpoint"] = "total_vegetation_cover"
    comp = EV.assess_rate(gb.candidate(REC), gb, d["location"], s, ED.point(d, "gb-pt-north"))
    assert comp.status == "incompatible" and "endpoint" in comp.transfer_codes


# ---- adoption -----------------------------------------------------------------------------------------------------------

def inputs(d) -> dict:
    return {(s["scenario_id"], role, pid, k): json.dumps(i, sort_keys=True) for s in d["scenarios"]
            for role, block in ED._blocks(s) for pid, params in block.items() for k, i in params.items()}


def test_transfer_needs_acceptance_and_nothing_changes_when_refused(gb):
    d = ED.grand_bay_demo()
    c, comp = comp_for(d, gb)
    before = copy.deepcopy(d)
    with pytest.raises(ED.AdoptionError, match="explicit transfer"):
        ED.adopt_rate(d, GB, "gb-pt-north", c, comp)
    assert d == before
    ED.adopt_rate(d, GB, "gb-pt-north", c, comp, accept_transfer=True)
    inp = ED.get_input(d, GB, "reference", "gb-pt-north", "retreat_rate")
    assert inp["adoption"]["transfer"] == ["spatial_offsite"] and "Explicit transfer assumption" in inp["note"]
    ws, problems = ED.check(d)
    assert problems == [] and ws.scenario(GB).reference["gb-pt-north"]["retreat_rate"].adoption.transfer == ("spatial_offsite",)


def test_rate_adoption_changes_exactly_one_input_and_records_attribution(gb):
    d = ED.grand_bay_demo()
    ED.add_scenario(d, "Variant", copy_from=GB)
    on_site(d, gb)
    before, coords = inputs(d), copy.deepcopy(d["points"])
    c, comp = comp_for(d, gb)
    pv = ED.preview_rate(d, GB, "gb-pt-north", c, comp)
    assert pv["current"]["value"] == 1.0 and "1.319758" in pv["change"] and "Nothing else changes" in pv["change"]
    ED.adopt_rate(d, GB, "gb-pt-north", c, comp)
    after = inputs(d)
    changed = [k for k in after if after[k] != before[k]]
    assert changed == [(GB, "reference", "gb-pt-north", "retreat_rate")] and d["points"] == coords
    inp = ED.get_input(d, GB, "reference", "gb-pt-north", "retreat_rate")
    assert (inp["value"], inp["origin"], inp["source_ref"], inp["as_of"]) == (1.319758, "evidence_adopted",
                                                                                 EV.GB_REF_RATES, "2015-06-11")
    a = inp["adoption"]
    assert (a["candidate_id"], a["status"], a["source_sha256"], a["transfer"]) == (REC, "as_adopted", FROZEN["pairs.csv"], [])
    assert any(r["ref_id"] == EV.GB_REF_RATES for r in d["evidence_refs"])


def test_coordinate_adoption_is_separate_and_never_makes_a_station(gb):
    d = ED.grand_bay_demo()
    before = inputs(d)
    a = on_site(d, gb)
    p = ED.point(d, "gb-pt-north")
    assert (p["lat"], p["lon"], p["designation"], p["transect_id"]) == (a.lat, a.lon, "study_context", a.transect_id)
    assert p["coordinate_provenance"]["method"] == "evidence_adopted" and not p["station_id"]
    assert inputs(d) == before                                    # no input changed, no initial offset inferred
    custom = ED.blank("Elsewhere", 30.36, -88.42, token="x")
    pid = ED.add_point(custom, "A", 30.36, -88.42, "salt_marsh")
    with pytest.raises(ED.AdoptionError):
        ED.adopt_coordinates(custom, pid, a, EV.assess_coordinates(a, custom["location"]))


def test_editing_an_adopted_value_makes_it_a_user_assumption_with_context(gb):
    d = ED.grand_bay_demo()
    on_site(d, gb)
    c, comp = comp_for(d, gb)
    ED.adopt_rate(d, GB, "gb-pt-north", c, comp)
    ED.set_input(d, GB, "reference", "gb-pt-north", "retreat_rate", value=1.5)
    inp = ED.get_input(d, GB, "reference", "gb-pt-north", "retreat_rate")
    assert (inp["origin"], inp["adoption"]["status"], inp["source_ref"]) == ("user_assumption", "user_modified",
                                                                             EV.GB_REF_RATES)
    assert "Edited after adoption" in inp["note"] and ED.check(d)[1] == []
    ED.set_input(d, GB, "reference", "gb-pt-north", "retreat_rate", origin="evidence_adopted")   # refused: value edited
    assert ED.get_input(d, GB, "reference", "gb-pt-north", "retreat_rate")["origin"] == "user_assumption"
    raw = json.loads(ED.dumps(d))                                  # and the contract rejects a relabelled edited value
    target = raw["scenarios"][0]["reference"]["parameters"]["gb-pt-north"]["retreat_rate"]
    target.update(origin="evidence_adopted")
    target["adoption"]["status"] = "as_adopted"
    with pytest.raises(WS.WorkspaceError, match="user_modified"):
        WS.from_dict(raw)


def test_moving_an_adopted_point_returns_it_to_a_user_placed_hypothetical_point(gb):
    d = ED.grand_bay_demo()
    on_site(d, gb)
    ED.move_point(d, "gb-pt-north", 30.37, -88.41)
    p = ED.point(d, "gb-pt-north")
    prov = p["coordinate_provenance"]
    assert (p["designation"], p["transect_id"], prov["method"], prov["adoption"]["status"]) == (
        "hypothetical", "", "user_placed", "user_modified")
    assert ED.check(d)[1] == []


# ---- export, import, replay and source changes -------------------------------------------------------------------------

def adopted_demo(gb) -> dict:
    d = ED.grand_bay_demo()
    on_site(d, gb)
    c, comp = comp_for(d, gb)
    ED.adopt_rate(d, GB, "gb-pt-north", c, comp)
    return d


def test_export_import_replay_keeps_adopted_values_and_attribution(gb):
    d = adopted_demo(gb)
    text = ED.dumps(d)
    again = ED.import_text(text)
    ws1, ws2 = ED.check(d)[0], ED.check(again)[0]
    assert WS.input_identity(ws1) == WS.input_identity(ws2)
    run1, run2 = RT.run(ws1), RT.run(ws2)
    assert RT.run_csv_text(run1) == RT.run_csv_text(run2)
    assert RT.compare_record(json.dumps(RT.result_record(run1, runtime={})), run2)["status"] == "matches"
    end = [r for r in run2.result(GB).rows if r["point_id"] == "gb-pt-north" and r["date"] == "2036-01-01"]
    assert end[0]["value"] == pytest.approx(13.19758)            # 1.319758 m/yr x 10 years from 0 m
    assert run2.result(GB).inputs["gb-pt-north"]["reference"]["retreat_rate"]["origin"] == "evidence_adopted"
    assert {i["status"] for i in ED.reverify(again)} == {"matches"}


def test_adopted_values_still_calculate_when_the_source_is_unavailable(gb, tmp_path):
    d = adopted_demo(gb)
    checks = ED.reverify(d, root=tmp_path)                        # an empty root: the source is not there
    assert {c["status"] for c in checks} == {"unavailable"} and "still used" in checks[0]["detail"]
    ws, problems = ED.check(d)
    assert problems == [] and RT.run(ws).statuses == {GB: "calculated"}


def test_a_changed_source_is_reported_and_never_applied(gb, tmp_path):
    d = adopted_demo(gb)
    root = copy_root(tmp_path)
    p = root / "results" / "grand_bay_gps" / "pairs.csv"
    p.write_bytes(p.read_bytes() + b"\n")                         # same rows, different digest
    checks = {c["candidate_id"]: c for c in ED.reverify(d, root=root)}
    assert checks[REC]["status"] == "source_changed" and "unchanged" in checks[REC]["detail"]
    assert ED.get_input(d, GB, "reference", "gb-pt-north", "retreat_rate")["value"] == 1.319758


# ---- other locations, no evidence, and boundaries -----------------------------------------------------------------------

@pytest.mark.parametrize("study", ["BENCH-GUADALETE-GV1", "INTL-HEBEI-TAEAN", "INTL-B120-RAMISLAND"])
def test_other_study_locations_are_context_only_and_still_calculate(study):
    d = ED.study_workspace(study, token="t", today=__import__("datetime").date(2026, 1, 1))
    assert d["location"]["origin"] == "existing_study" and d["location"]["context"]["kind"] == "study_area_centroid"
    assert d["points"] == [] and d["evidence_refs"] == []
    evset = EV.for_location(d["location"])
    assert evset.status == "context_only" and evset.candidates == () and evset.context
    if study == "BENCH-GUADALETE-GV1":
        assert "not a physical retreat rate" in evset.reason
    pid = ED.add_point(d, "A", d["location"]["context"]["lat"], d["location"]["context"]["lon"], "salt_marsh")
    ED.set_input(d, "sc-1", "initial", pid, "initial_cumulative_retreat", value=0.0)
    ED.set_input(d, "sc-1", "reference", pid, "retreat_rate", value=0.5)
    ws, problems = ED.check(d)
    assert problems == [] and RT.run(ws).statuses == {"sc-1": "calculated"}
    assert ED.point(d, pid)["designation"] == "hypothetical"


def test_custom_location_has_no_adapter_and_calculates_without_evidence():
    d = ED.blank("Custom", 10.0, 20.0, token="c")
    evset = EV.for_location(d["location"])
    assert evset.status == "none" and "none is needed" in evset.reason
    assert ED.reverify(d) == []


def test_adoption_path_loads_no_assessment_screening_or_streamlit():
    code = ("import sys; import src.shoreline_remediation; before = set(sys.modules); "
            "from src.shoreline_remediation.scenario_studio import editor as ED, evidence as EV, retreat as RT; "
            "d = ED.grand_bay_demo(); e = EV.grand_bay(); a = e.coordinates('BHM')[0]; "
            "ED.adopt_coordinates(d, 'gb-pt-north', a, EV.assess_coordinates(a, d['location'])); "
            "c = e.candidate('gb1-rate:BHM:2015-06-11:2016-11-07'); "
            "ED.adopt_rate(d, 'gb-retreat-temporary-change', 'gb-pt-north', c, EV.assess_rate(c, e, d['location'], "
            "ED.scenario(d, 'gb-retreat-temporary-change'), ED.point(d, 'gb-pt-north'))); RT.run(ED.check(d)[0]); "
            "added = set(sys.modules) - before; "
            "print(sorted(m for m in added if m.split('.')[-1] in ('decision_pipeline', 'decision_framework', "
            "'scenario_runner', 'dashboard', 'site_view', 'assessment_screening', 'inventory') "
            "or m.startswith('streamlit') or m.split('.')[-1].startswith('ui_')))")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "[]"
# ---- V6 S3: Bay Jimmy plot-group evidence ----------------------------------------------------------------------------

import datetime as _dt  # noqa: E402

BJ_SOURCES = (EV.BJ_EROSION, EV.BJ_VEG, EV.BJ_TPAH, EV.GB_RECORD)
BJ_FROZEN = {r: sha(ROOT / r) for r in BJ_SOURCES}
UNTREATED_ANCHOR = "bj-plot-edge:3_L"                               # plot 3 is an untreated, heavily oiled plot


@pytest.fixture(scope="module")
def bj():
    s = EV.bay_jimmy()
    assert s.status == "available", s.reason
    return s


def bj_ws(bj, *, name="A", anchor=UNTREATED_ANCHOR, start="2016-10-10"):
    d = ED.study_workspace(EV.BJ_ID, token="t", today=_dt.date(2026, 1, 1))
    pid = ED.add_point(d, name, 29.44, -89.89, "salt_marsh")
    if anchor:
        a = bj.candidate(anchor)
        ED.adopt_coordinates(d, pid, a, EV.assess_coordinates(a, d["location"]))
    ED.set_scenario_field(d, "sc-1", "start_date", start)
    ED.set_scenario_field(d, "sc-1", "end_date", "2026-10-10")
    return d, pid


def assess(bj, d, cid, role, param, sid="sc-1", pid="pt-1"):
    c = bj.candidate(cid)
    return c, EV.assess_value(c, bj, d["location"], ED.scenario(d, sid), ED.point(d, pid), role, param)


def chem_scenario(d, *, analyte="tPAH (43-45)", depth=(0.0, 10.0), unit="cm", basis="dry", start="2012-10-01"):
    from src.shoreline_remediation.scenario_studio import equations as EQ
    sid = ED.add_scenario(d, "chem", endpoint=EQ.CONC_ENDPOINT)
    for f, v in (("analyte", analyte), ("matrix", "marsh soil"), ("depth_top", depth[0]), ("depth_bottom", depth[1]),
                 ("depth_unit", unit), ("mass_basis", basis), ("decay", "none")):
        ED.set_metadata(d, sid, f, v)
    ED.set_scenario_field(d, sid, "start_date", start)
    return sid


def test_bay_jimmy_records_reproduce_the_independent_loaders_and_rule_b(bj):
    from src.shoreline_remediation import recovery_trajectories as T
    from src.shoreline_remediation.projections import catalogue as PC
    gid = {g.loader_key: g.group_id for g in PC.SITES[EV.BJ_SITE].plot_groups.values()}
    pos = T.field_positions()
    pos = pos[pos.t0.abs() < 1e-9]
    for c in bj.records("rate"):
        q = pos[(pos.key == next(k for k, v in gid.items() if v == c.site)) & (pos.date <= c.cutoff)]
        assert c.value == pytest.approx((q.t * q.inc).sum() / (q.t ** 2).sum(), abs=1e-12), c.candidate_id
        assert c.n_units == q.pid.nunique() and c.surveys_used == q.date.nunique()
    final = max(bj.records("rate", EV.BJ_UNTREATED), key=lambda c: c.cutoff)
    record = json.loads((ROOT / EV.GB_RECORD).read_text(encoding="utf-8"))
    assert final.value == pytest.approx(record["bay_jimmy_rate_m_per_yr"], abs=1e-9)
    assert {c.site for c in bj.records("rate")} == {"untreated_heavy", "manual_removal_heavy", "unoiled_reference"}
    assert all(not c.adoptable and c.fills == () for c in bj.records("rate", "manual_removal_heavy"))
    assert not bj.records("position", "mechanical_removal_heavy")                  # no 2010 origin: never invented
    veg = T.vegetation_plots().groupby(["key", "Year"]).cover.mean()
    for c in bj.records("cover"):
        key = next(k for k, v in gid.items() if v == c.site)
        assert c.value == pytest.approx(veg[(key, int(c.candidate_id.rsplit(":", 1)[1]))], abs=1e-12)
    with open(ROOT / EV.BJ_TPAH, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["study"] == "main" and r["metric"] == "tPAH (mg/kg)" and r["mean"]]
    name = {g.group_id: g.zengel2015_name for g in PC.SITES[EV.BJ_SITE].plot_groups.values()}
    for c in bj.records("concentration"):
        r = next(r for r in rows if r["treatment"] == name[c.site] and r["year"] == c.candidate_id.rsplit(":", 1)[1])
        assert (c.value, c.se, c.n_units) == (float(r["mean"]), float(r["se"]), int(r["n"]))
        assert (c.depth, c.mass_basis, c.unit) == ("0-10 cm cores", "not recorded", "mg/kg")
    assert len(bj.records("coordinates")) == 50 and sum(map(len, bj.site_anchors.values())) == 50
    assert any("equal to the GB-1.0 frozen rule-B rate" in x.text for x in bj.context)
    assert {r: sha(ROOT / r) for r in BJ_SOURCES} == BJ_FROZEN                      # read only


def test_bay_jimmy_rate_and_position_adopt_directly_and_round_trip(bj):
    d, pid = bj_ws(bj)
    c, comp = assess(bj, d, "bj-rate:untreated_heavy:2016-10-05", "reference", "retreat_rate")
    assert comp.status == "direct"
    ED.adopt_value(d, "sc-1", "reference", pid, "retreat_rate", c, comp)
    p, pcomp = assess(bj, d, "bj-position:untreated_heavy:2016-10-05", "initial", "initial_cumulative_retreat")
    assert pcomp.status == "direct"
    ED.adopt_value(d, "sc-1", "initial", pid, "initial_cumulative_retreat", p, pcomp)
    inp = ED.get_input(d, "sc-1", "reference", pid, "retreat_rate")
    assert (inp["origin"], inp["value"], inp["unit"], inp["as_of"]) == ("evidence_adopted", c.value, "m/yr", "2016-10-05")
    assert inp["adoption"]["adapter"] == EV.BJ_ADAPTER and inp["adoption"]["transfer"] == []
    refs = {r["ref_id"]: r for r in d["evidence_refs"]}
    assert refs[inp["source_ref"]]["kind"] == "projection_evidence"
    assert ED.point(d, pid)["designation"] == "study_context"
    ws, problems = ED.check(d)
    assert problems == [] and RT.run(ws).statuses == {"sc-1": "calculated"}
    back = ED.import_text(ED.dumps(d))
    assert WS.input_identity(ED.check(back)[0]) == WS.input_identity(ws)
    assert {i["status"] for i in ED.reverify(back)} == {"matches"}


def test_a_point_identified_with_the_naip_edge_cell_or_an_observed_station_is_blocked(bj):
    d, _ = bj_ws(bj, anchor=None)
    p2 = ED.add_point(d, f"NAIP cell {EV.BJ_NAIP_CELL}", 29.4443, -89.8883, "salt_marsh")
    for cid, role, param in (("bj-rate:untreated_heavy:2016-10-05", "reference", "retreat_rate"),
                             ("bj-position:untreated_heavy:2016-10-05", "initial", "initial_cumulative_retreat")):
        _c, comp = assess(bj, d, cid, role, param, pid=p2)
        assert comp.status == "incompatible" and "spatial_support" in comp.transfer_codes
        with pytest.raises(ED.AdoptionError):
            ED.adopt_value(d, "sc-1", role, p2, param, _c, comp, accept_transfer=True)
    station = dict(ED.point(d, p2), name="S", designation="observed_station", station_id="LA-001")
    c = bj.candidate("bj-rate:untreated_heavy:2016-10-05")
    comp = EV.assess_value(c, bj, d["location"], ED.scenario(d, "sc-1"), station, "reference", "retreat_rate")
    assert [code for code, _ in comp.issues] == ["spatial_support"]


@pytest.mark.parametrize("analyte,depth,unit,codes", [
    ("58-PAH", (0.0, 2.0), "cm", {"analyte", "depth"}),                            # DIVER chemistry
    ("16 PAH", (0.0, 10.0), "cm", {"analyte"}),
    ("PAH", (0.0, 10.0), "cm", {"analyte"}),                                        # compound count not stated
    ("tPAH (43-45)", (0.0, 5.0), "cm", {"depth"}),
    ("tPAH (43-45)", (0.0, 0.1), "m", set()),                                       # same depth in metres
])
def test_tpah_records_need_matching_analyte_and_depth_and_never_have_a_verified_basis(bj, analyte, depth, unit, codes):
    d, pid = bj_ws(bj)
    sid = chem_scenario(d, analyte=analyte, depth=depth, unit=unit)
    c, comp = assess(bj, d, "bj-tpah:untreated_heavy:2012", "initial", "initial_concentration", sid=sid)
    if codes:
        assert comp.status == "incompatible" and set(comp.transfer_codes) == codes
        return
    assert comp.status == "transfer_required" and comp.transfer_codes == ("basis_unverified",)
    with pytest.raises(ED.AdoptionError):
        ED.adopt_value(d, sid, "initial", pid, "initial_concentration", c, comp)
    ED.adopt_value(d, sid, "initial", pid, "initial_concentration", c, comp, accept_transfer=True)
    inp = ED.get_input(d, sid, "initial", pid, "initial_concentration")
    assert inp["adoption"]["transfer"] == ["basis_unverified"] and inp["value"] == 112.0
    assert ED.check(d)[1] == []


def test_other_plot_groups_and_dates_need_an_explicit_transfer(bj):
    from src.shoreline_remediation.scenario_studio import equations as EQ
    d, pid = bj_ws(bj)
    _c, comp = assess(bj, d, "bj-rate:unoiled_reference:2016-10-05", "reference", "retreat_rate")
    assert set(comp.transfer_codes) == {"group_condition", "spatial_offsite"}        # reference plots, not plot 3
    _c, comp = assess(bj, d, "bj-position:untreated_heavy:2013-09-08", "initial", "initial_cumulative_retreat")
    assert comp.transfer_codes == ("observation_date_differs",)
    _c, comp = assess(bj, d, "bj-rate:manual_removal_heavy:2016-10-05", "reference", "retreat_rate")
    assert comp.status == "incompatible" and comp.transfer_codes[0] == "not_adoptable"
    ED.set_scenario_field(d, "sc-1", "start_date", "2016-01-01")
    _c, comp = assess(bj, d, "bj-rate:untreated_heavy:2016-10-05", "reference", "retreat_rate")
    assert comp.transfer_codes == ("temporal_before_availability",)
    ED.set_equation(d, "sc-1", EQ.RETREAT_DECAY_EQUATION)
    c, comp = assess(bj, d, "bj-rate:unoiled_reference:2015-09-30", "reference", "background_rate")
    assert comp.transfer_codes == ()                                               # condition mode: any plot transect
    assert EV.fill_targets(c, ED.scenario(d, "sc-1")) == [("reference", "background_rate", "condition")]
    _c, comp = assess(bj, d, "bj-rate:untreated_heavy:2015-09-30", "reference", "background_rate")
    assert comp.status == "incompatible" and "parameter" in comp.transfer_codes


def test_bay_jimmy_reverify_reports_unavailable_and_changed_sources(bj, tmp_path):
    d, pid = bj_ws(bj)
    sid = chem_scenario(d, analyte="tPAH (43-45)")
    c, comp = assess(bj, d, "bj-tpah:untreated_heavy:2012", "initial", "initial_concentration", sid=sid)
    ED.adopt_value(d, sid, "initial", pid, "initial_concentration", c, comp, accept_transfer=True)
    assert EV.bay_jimmy(tmp_path).status == "unavailable"
    assert {i["status"] for i in ED.reverify(d, root=tmp_path)} == {"unavailable"}
    for r in BJ_SOURCES:
        (tmp_path / r).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / r, tmp_path / r)
    p = tmp_path / EV.BJ_TPAH
    p.write_bytes(p.read_bytes() + b"# appended\n")
    checks = {i["candidate_id"]: i for i in ED.reverify(d, root=tmp_path)}
    assert checks["bj-tpah:untreated_heavy:2012"]["status"] == "source_changed"
    assert checks[UNTREATED_ANCHOR]["status"] == "matches"                         # the erosion workbook is unchanged
    assert ED.get_input(d, sid, "initial", pid, "initial_concentration")["value"] == 112.0
    ED.set_input(d, sid, "reference", pid, "background", value=0.0)
    ws, problems = ED.check(d)
    assert problems == [] and RT.run(ws).statuses[sid] == "calculated"


def test_bay_jimmy_adoption_loads_no_assessment_screening_or_streamlit():
    code = ("import sys, datetime; import src.shoreline_remediation; before = set(sys.modules); "
            "from src.shoreline_remediation.scenario_studio import editor as ED, evidence as EV, retreat as RT; "
            "d = ED.study_workspace('LOCAL-BAYJIMMY', token='t', today=datetime.date(2026, 1, 1)); "
            "pid = ED.add_point(d, 'A', 29.44, -89.89, 'salt_marsh'); e = EV.bay_jimmy(); "
            "a = e.candidate('bj-plot-edge:3_L'); ED.adopt_coordinates(d, pid, a, EV.assess_coordinates(a, d['location'])); "
            "ED.set_scenario_field(d, 'sc-1', 'start_date', '2016-10-10'); "
            "ED.set_scenario_field(d, 'sc-1', 'end_date', '2026-10-10'); "
            "c = e.candidate('bj-rate:untreated_heavy:2016-10-05'); "
            "ED.adopt_value(d, 'sc-1', 'reference', pid, 'retreat_rate', c, EV.assess_value(c, e, d['location'], "
            "ED.scenario(d, 'sc-1'), ED.point(d, pid), 'reference', 'retreat_rate')); ED.reverify(d); "
            "added = set(sys.modules) - before; "
            "print(sorted(m for m in added if m.split('.')[-1] in ('decision_pipeline', 'decision_framework', "
            "'scenario_runner', 'dashboard', 'site_view', 'assessment_screening', 'inventory') "
            "or m.startswith('streamlit') or m.split('.')[-1].startswith('ui_')))")
    out = subprocess.run([sys.executable, "-W", "ignore", "-c", code], cwd=ROOT, capture_output=True, text=True,
                         timeout=180)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "[]"
