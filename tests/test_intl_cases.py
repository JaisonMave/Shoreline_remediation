"""International cases: data loading, provenance, admission, independence and the external benchmark (plan Stage 4).

Run from the repository root:  python -m pytest tests/test_intl_cases.py
Software and data-integrity checks. Frames built inside a test are FIXTURES (labelled as such) and are never written to the
data folder. A passing test here is not scientific validation of any model.
"""
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import intl_cases as I, map_sites as M  # noqa: E402
from src.shoreline_remediation.projections import evaluation as E  # noqa: E402
from validation import intl_benchmark as B  # noqa: E402

EXTERNAL = ("INTL-B120-RAMISLAND", "INTL-AMOCO-ILEGRANDE", "INTL-HEBEI-TAEAN", "INTL-FLORIDA-WILDHARBOR")   # Wild Harbor: IV-2


@pytest.fixture(scope="module")
def record():
    return B.evaluate()


# ------------------------------------------------------------------ cases, IDs and coordinates

def test_five_locations_with_distinct_prefixed_ids():
    c = I.load_cases()
    assert list(c.case_id) == [I.LOCAL_CASE, *EXTERNAL]
    for cid in c.case_id:
        I.check_case_id(cid)
        assert M.cell_by_id(cid) is None                     # never collides with a Louisiana cell id


@pytest.mark.parametrize("bad", ["8018_32612", "B120", "", None, "intl-lower"])
def test_case_id_rule_rejects_cell_like_or_unprefixed(bad):
    with pytest.raises(I.CaseDataError):
        I.check_case_id(bad)


def test_bay_jimmy_point_is_the_mapped_cell_and_external_points_are_approximate():
    c = I.load_cases().set_index("case_id")
    cell = M.cell_by_id(M.EXAMPLE_CELL)
    assert (c.at[I.LOCAL_CASE, "lat"], c.at[I.LOCAL_CASE, "lon"]) == (cell["lat"], cell["lon"])
    assert c.at[I.LOCAL_CASE, "point_kind"] == "mapped_cell"
    for cid in EXTERNAL:
        assert c.at[cid, "point_kind"] == "approximate_study_area"
        assert c.at[cid, "location_source"].strip() and c.at[cid, "location_source_url"].startswith("https://")
        assert c.at[cid, "spatial_precision_km"] >= 1
        assert c.at[cid, "mappable"]


@pytest.mark.parametrize("lat,lon,ok", [(41.6, -70.8, True), ("48.8", "-3.5", True), (91, 0, False), (0, 181, False),
                                        (float("nan"), 0, False), (None, 1, False), ("x", 1, False), (math.inf, 0, False)])
def test_coordinate_precision_and_validity(lat, lon, ok):
    assert I.coordinate_ok(lat, lon) is ok


def test_a_coordinate_without_provenance_stays_list_only(tmp_path):
    src = pd.read_csv(I.DATA / "cases.csv", dtype=str, keep_default_na=False)
    src.loc[src.case_id == "INTL-HEBEI-TAEAN", "location_source"] = ""          # FIXTURE: provenance removed
    src.loc[src.case_id == "INTL-AMOCO-ILEGRANDE", "lat"] = "not a number"     # FIXTURE: unusable coordinate
    p = tmp_path / "cases_fixture.csv"
    src.to_csv(p, index=False)
    d = I.load_cases.__wrapped__(str(p)).set_index("case_id")
    assert not d.at["INTL-HEBEI-TAEAN", "mappable"] and not d.at["INTL-AMOCO-ILEGRANDE", "mappable"]
    assert d.at["INTL-B120-RAMISLAND", "mappable"]
    assert len(d) == 5                                                           # still listed


# ------------------------------------------------------------------ observations: provenance, duplicates, units, treatment

def test_b120_transcription_reproduces_the_report_summary():
    o = I.stake_observations()
    assert o.station_id.nunique() == 41 and len(o) == 41 * 3 * 3
    assert set(o.source_sha256) == {"4236f3b838b02dcde278cd308bed1b45f87d595995b8a2f315936e8f415f97b2"}
    assert set(o.source_file) == {"https://pub-data.diver.orr.noaa.gov/admin-record/6406/"
                                  "B-120_ShorelineInjury%20Report_06_23_08%20Draft%20Final.pdf"}
    assert set(o.unit_original) == {"ft"} and (o.source_location == "Appendix H, Table H-3, report page H-9").all()
    d = o[o.variable == "scarp_edge_distance_to_stake"].pivot_table(index=["station_id", "category_code"], columns="survey",
                                                                    values="value_ft").reset_index()
    d["change"] = d.Oct06 - d.Oct05
    got = d.dropna(subset=["change"]).groupby("category_code").change.agg(["count", "mean", "max", "median"]).round(2)
    # Table H-1 (printed): N 13/9/17, mean 0.25/0.22/0.69, max 0.9/0.97/2.6
    assert got.loc["C"].tolist()[:3] == [13, 0.25, 0.9]
    assert got.loc["TR"].tolist()[:3] == [9, 0.22, 0.97]
    assert got.loc["TU"].tolist()[:3] == [17, 0.69, 2.6]
    assert got.at["TU", "median"] == 0.53                     # documented source inconsistency: Table H-1 prints 0.15
    assert set(o[o.location_code == "LI"].original_site) == {1, 2, 3, 4}
    assert set(o.quality_flag) == {"", "MS: missing stake", "NA: not assessed"}
    assert o.value_original[o.quality_flag != ""].eq("").all()            # flagged cells carry no value


def test_treatment_stays_unknown_and_is_never_untreated():
    o = I.stake_observations()
    assert set(o.treatment_status) == {"unknown"}
    assert I.treatment_status("") == "unknown" and I.treatment_status(None) == "unknown"
    assert I.treatment_status("unknown at stake level: ...") == "unknown"
    assert I.treatment_status("manual removal, December 2010") == "documented"


def _stake_fixture() -> pd.DataFrame:
    """FIXTURE rows in the b120_stakes.csv shape (not real data)."""
    rows = []
    for sid, vals in (("FIX-1", ("0.00", "0.10", "0.30")), ("FIX-2", ("0.00", "0.30", "0.50"))):
        for (lab, a, b), v in zip(((("Oct05", "2005-10-01", "2005-10-31")), ("Apr06", "2006-04-01", "2006-04-30"),
                                   ("Oct06", "2006-10-01", "2006-10-31")), vals):
            rows.append({"station_id": sid, "survey": lab, "survey_window_start": a, "survey_window_end": b,
                         "variable": "scarp_edge_distance_to_stake", "value_original": v, "unit_original": "ft",
                         "treatment": "unknown at stake level", "location_code": "RI", "category_code": "C"})
    return pd.DataFrame(rows)


def test_duplicate_station_date_rows_are_rejected():
    f = _stake_fixture()
    with pytest.raises(I.CaseDataError, match="share"):
        I._derive_stakes(pd.concat([f, f.iloc[[0]]]))


def test_incompatible_units_are_rejected():
    f = _stake_fixture()
    f.loc[0, "unit_original"] = "m"
    with pytest.raises(I.CaseDataError, match="unexpected unit"):
        I._derive_stakes(f)


def test_conversion_is_derived_and_original_kept():
    d = I._derive_stakes(_stake_fixture())
    assert d.value_original.iloc[1] == "0.10" and d.value_m.iloc[1] == pytest.approx(0.1 * 0.3048)


def test_hebei_regional_summary_matches_the_abstract():
    h = I.hebei_regional()
    assert len(h) == 18 * 4 and set(h.unit_original) == {"ng/g dry weight"}
    assert (h.record_class == "reported_group_summary").all() and (h.n_stations == "not reported in Table S1").all()
    t = h[h.analyte_group == "total"].set_index("campaign")
    assert t.at["Dec 2007", "mean"] == 3800 and t.at["Apr 2008", "mean"] == 88.5
    assert round(t.at["Dec 2007", "mean"] / t.at["May 2015", "mean"]) == 54      # abstract: decreased 54 times
    assert round(t.at["Dec 2007", "max"] / t.at["May 2015", "max"]) == 481       # abstract: 481 times
    assert h["min"].isna().sum() == (h.min_flag != "").sum() == 5                 # n.d. minima kept as flags, not zeros


# ------------------------------------------------------------------ admission and independence

def test_every_endpoint_has_measurements_or_a_specific_documented_gap():
    assert I.admission_problems() == []
    e = I.load_endpoints()
    assert set(e.case_id) == set(I.case_ids())
    assert not (e.evidence_status == "passed_endpoint_criteria").any()
    assert set(e[e.case_id == I.LOCAL_CASE].evidence_status) == {"development_site"}


def test_admission_flags_an_unavailable_record_without_a_request():
    e = I.load_endpoints().copy()
    e.loc[e.endpoint_id == "AC-COVER", "request"] = ""                         # FIXTURE
    assert any("AC-COVER" in p for p in I.admission_problems(endpoints=e))


def test_publication_overlap_is_detected_for_amoco_cadiz():
    cases = pd.read_csv(ROOT / "data" / "marsh_recovery_cases.csv", dtype=str)
    rows = cases[cases.spill.str.contains("Amoco Cadiz")].set_index("case_id")
    assert set(rows.index) == {"B03", "B04"} and set(rows.include) == {"1"}
    w = I.amoco_windows().set_index("window_id")
    assert (w.at["AC-W1", "recovery_low_years"], w.at["AC-W1", "recovery_high_years"]) == (4, 5)     # B03 4-5 yr
    assert (w.at["AC-W2", "recovery_low_years"], w.at["AC-W2", "high_is_open"]) == (4, True)        # B04 4-12+ yr
    ep = I.load_endpoints().set_index("endpoint_id")
    assert ep.at["AC-RECOVERY-TIME", "evidence_status"] == "training_overlap"
    assert ep.at["AC-RECOVERY-TIME", "reason_code"] == "PUBLICATION_OVERLAP"


def test_independence_audit_finds_the_training_rows_and_no_use_of_the_other_cases():
    from validation import intl_independence_audit as A
    hits = pd.DataFrame(A.audit())
    amoco = hits[(hits.case_id == "INTL-AMOCO-ILEGRANDE") & (hits.role == "training_data") & (hits.ambiguity == "")]
    assert set(amoco.file) == {"data/marsh_recovery_cases.csv"}
    wh = hits[(hits.case_id == "INTL-FLORIDA-WILDHARBOR") & hits.role.isin(["training_data", "model_card"]) & (hits.ambiguity == "")]
    assert set(wh.file) == {"data/marsh_recovery_cases.csv"}                    # row A01: recovery time, not retreat
    assert wh.excerpt.str.contains("T/B Florida").all()
    for cid in ("INTL-B120-RAMISLAND", "INTL-HEBEI-TAEAN"):
        used = hits[(hits.case_id == cid) & hits.role.isin(["training_data", "evidence_or_prior", "model_card"]) & (hits.ambiguity == "")]
        assert used.empty, used[["file", "line", "excerpt"]].to_string()
    # V6.1 map points carry the study location id as a tag only (satellite inputs, no case outcome, no model fit)
    tags = hits[hits.file.str.match(r"data/external/map_points_v6_1(_[a-z]+)*/")]     # first build and tidal-marsh rebuild
    assert not tags.empty and set(tags.role) <= {"display_inputs"}


# ------------------------------------------------------------------ benchmark

def test_hand_computed_fixture_benchmark():
    """FIXTURE panel: two stakes at 0, 0.5 and 1.0 yr with increments (0, .1, .3) and (0, .3, .5) m."""
    g = pd.DataFrame({"pid": ["a"] * 3 + ["b"] * 3, "d": ["2000-01-01", "2000-07-02", "2001-01-01"] * 2,
                      "t": [0.0, 0.5, 1.0] * 2, "t0": 0.0, "inc": [0.0, 0.1, 0.3, 0.0, 0.3, 0.5]})
    rows = B.pairs(g, bj_rate=1.0)
    same = [r for r in rows if r["identical_pair"]]
    assert len(same) == 1 and same[0]["cutoff"] == "2000-07-02" and same[0]["target"] == "2001-01-01"
    p = same[0]
    assert p["observed_increment_m"] == pytest.approx(0.2)                # mean .4 - mean .2
    assert p["rates_m_per_yr"]["B1_refit"] == pytest.approx(0.4)          # LS through origin: mean(.1,.3)/0.5
    assert p["errors"]["B1_refit"] == pytest.approx(0.0, abs=1e-9)        # 0.4 x 0.5 = 0.2
    assert p["errors"]["B0"] == pytest.approx(-0.2) and p["errors"]["BJ_rate"] == pytest.approx(0.3)
    assert p["stake_mae_m"]["B0"] == pytest.approx(0.2)                   # stake increments .2 and .2
    assert len([r for r in rows if not r["identical_pair"]]) == 2         # origin pairs: B0 and the transferred rate only
    assert all("B1_refit" not in r["predictions"] for r in rows if not r["identical_pair"])


def test_ram_island_benchmark_matches_the_hand_computation(record):
    e = record["endpoints"]["B120-RETREAT-B1-REFIT"]
    assert e["n_forecast_pairs"] == 1 and e["n_stakes"] == 9
    p = e["pairs"][0]
    apr, octo = 0.5 / 9 * 0.3048, 2.8 / 9 * 0.3048                          # Table H-3: C stakes sum 0.50 ft and 2.80 ft
    lead_cut, lead = 181 / 365.25, 184 / 365.25
    assert p["observed_increment_m"] == pytest.approx(octo - apr)
    assert p["rates_m_per_yr"]["B1_refit"] == pytest.approx(apr / lead_cut, rel=1e-6)
    assert p["errors"]["B1_refit"] == pytest.approx(apr / lead_cut * lead - (octo - apr), rel=1e-6)
    assert "cannot pass" in e["verdict"]
    bj = record["endpoints"]["B120-RETREAT-BJRATE"]
    assert bj["pairs"][0]["rates_m_per_yr"]["BJ_rate"] == pytest.approx(E.rates_at(E.untreated_plots(), "2016-10-05")["B1"][0])
    assert not bj["beats_persistence_on_identical_pairs"]
    assert [x["n_stakes"] for x in record["attrition"]] == [41, 37, 9, 9]
    reasons = pd.DataFrame(record["exclusions"]).reason.value_counts().to_dict()
    assert reasons == {"TREATMENT_DISTURBED": 28, "LOCATION_DIFFERENT_MARSH": 4}


def test_unscored_endpoints_abstain_with_the_missing_record(record):
    for eid in ("HS-PAH-STATION", "AC-COVER", "AC-RECOVERY-TIME", "B120-TRAMPLING-CONTRAST", "HS-PAH-REGIONAL"):
        e = record["endpoints"][eid]
        assert e["n_forecast_pairs"] == 0 and e["missing"] and e["verdict"].startswith("not scored")
    assert record["frozen_settings"]["acceptance_criteria"].startswith("none agreed")
    assert "data/external/intl_cases/b120_stakes.csv" in record["data_sha256"]
    assert record["source_pdf"]["sha256"] == ["4236f3b838b02dcde278cd308bed1b45f87d595995b8a2f315936e8f415f97b2"]
    assert record["source_pdf"]["url"][0].startswith("https://pub-data.diver.orr.noaa.gov/admin-record/6406/")


def test_registry_states_are_unchanged_by_the_external_work():
    import json
    reg = json.loads((ROOT / "models" / "registry.json").read_text(encoding="utf-8"))
    states = {m["model_id"]: m["declared_state"] for m in reg["models"]}
    assert states == {"edge_loss_v1": "validated", "composer_natural_recovery_v1": "experimental", "veg_recovery_v1": "experimental",
                      "pah_decline_v1": "validated", "mangrove_damage_v1": "experimental",
                      "beach_sand_persistence_v1": "experimental"}


def test_export_rows_carry_status_provenance_and_benchmark_version(record):
    rows = I.export_rows("INTL-B120-RAMISLAND", record)
    by = {r["endpoint_id"]: r for r in rows}
    assert set(by) == {"B120-RETREAT-B1-REFIT", "B120-RETREAT-BJRATE", "B120-TRAMPLING-CONTRAST", "B120-VEG-STEMS",
                       "B120-RETREAT-PROXY"}
    assert by["B120-RETREAT-PROXY"]["benchmark_version"] == "IV-2.0" and by["B120-RETREAT-PROXY"]["scored_pairs"] == 4
    r = by["B120-RETREAT-B1-REFIT"]
    assert r["benchmark_version"] == "IV-1" and r["scored_pairs"] == 1 and "B1_refit" in r["scores"]
    assert r["evidence_status_text"].startswith("Evaluated as an exploratory transfer")
    assert "GNIS" in r["location_source"] and r["point_kind"].startswith("Approximate study-area point")
    assert by["B120-VEG-STEMS"]["scored_pairs"] == 0
    with pytest.raises(I.CaseDataError):
        I.export_rows("8018_32612", record)
