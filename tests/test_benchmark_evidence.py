"""Research benchmark evidence (GB-1.0, GV-1.0) in the study-location explorer: source-to-view mapping, labels and units,
missing/malformed artifacts, exports, navigation, and separation from the decision pathway.

Software checks only; the benchmarks themselves are not rerun. Browser checks are recorded in docs/V5_5_UPGRADE_HANDOFF.md.
"""
import csv
import io
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
APP = str(ROOT / "src" / "shoreline_remediation" / "dashboard.py")

from src.shoreline_remediation import benchmark_evidence as B, intl_cases as I, site_view as SV, ui_intl_cases as U  # noqa: E402

GB, GV = B.GRAND_BAY, B.GUADALETE


def _fixture_root(tmp_path: Path) -> Path:
    for d in ("grand_bay_gps", "guadalete_gv"):
        (tmp_path / "results" / d).mkdir(parents=True)
        for name in ("evaluation_record.json", "protocol_freeze.txt", "combined_date_sensitivity.csv"):
            src = ROOT / "results" / d / name
            if src.exists():
                shutil.copy(src, tmp_path / "results" / d / name)
    return tmp_path


def _edit_record(root: Path, d: str, fn) -> None:
    p = root / "results" / d / "evaluation_record.json"
    rec = json.loads(p.read_text(encoding="utf-8"))
    fn(rec)
    p.write_text(json.dumps(rec), encoding="utf-8")


# --- source-to-view mapping ----------------------------------------------------------------------------------------

def test_grand_bay_view_matches_the_stored_record_and_summary():
    v = B.load_view(GB)
    rec = json.loads((ROOT / "results/grand_bay_gps/evaluation_record.json").read_text(encoding="utf-8"))
    by = {r["rule"]: r for r in v["rules"]}
    for r in "ABC":
        assert by[r]["mae_m"] == rec["site_balanced"]["identical_ABC"]["all_sites"][r]["mae"]
        assert by[r]["bias_m"] == rec["site_balanced"]["identical_ABC"]["all_sites"][r]["bias"]
    assert [round(by[r]["mae_m"], 2) for r in "ABC"] == [4.45, 2.42, 3.90]
    counts = {c["Level"]: c["Count"] for c in v["counts"]}
    assert counts["Sites (each weighted equally; spatially correlated in one reserve)"] == 11
    assert counts["Transects used (of cast)"] == "155 of 194"
    assert counts["Comparison pairs: identical A/B/C set"] == 996 and counts["Comparison pairs: two-survey A/B set"] == 100
    assert "site-balanced" in v["primary_label"].lower() and "equal site weight" in v["primary_units"]
    summary = (ROOT / "results/grand_bay_gps/summary.txt").read_text(encoding="utf-8")
    assert "A MAE 4.45 bias -4.09, B MAE 2.42 bias +0.67, C MAE 3.90 bias -2.72" in summary


def test_grand_bay_ranking_is_qualified_by_offset_sensitivity():
    v = B.load_view(GB)
    assert "10 of 11" in v["headline"] and "not a validation" in v["headline"]
    assert "display order only" in v["ranking"] and "indeterminate" in v["ranking"]
    assert any("reporting convention" in u for u in v["uncertainty"])
    assert any("not published" in u.lower() for u in v["uncertainty"])            # RTK line uncertainty is not published


def test_guadalete_view_matches_the_stored_record_and_labels_missing_uncertainty():
    v = B.load_view(GV)
    by = {r["rule"]: r for r in v["rules"]}
    assert set(by) == {"A", "B"}                                  # the pooled summary is A/B only; C is per pair
    assert round(by["A"]["mae_m"], 2) == 0.26 and round(by["B"]["mae_m"], 2) == 6.30
    rows = v["detail_tables"]["Per map interval"]
    assert [r["Pair"] for r in rows] == ["2008 to 2010", "2010 to 2013", "2013 to 2016", "2016 to 2019", "2019 to 2022"]
    assert [r["Change uncertainty"] for r in rows[:4]] == [B.NOT_PUBLISHED] * 4
    assert rows[4]["Change uncertainty"].startswith("at least 5.03 m")
    assert all(r["Closer"] == "A" for r in rows)
    assert "5.86-6.74 m" in v["ranking"] and "at no pair in any assignment" in v["ranking"]
    assert v["ranking"].startswith("Persistence was closer at 5 of 5 pairs.")
    assert "equal pair weight" in v["primary_units"] and "transferred poorly" in v["headline"]
    assert {c["Level"]: c["Count"] for c in v["counts"]}["Intervals with unpublished positional uncertainty"] == 4


def test_fixed_location_and_date_scope_match_the_committed_artifacts():
    pairs = pd.read_csv(ROOT / "results/grand_bay_gps/pairs.csv")
    assert B.SPECS[GB].date_scope.startswith(f"Surveys {pairs.cutoff.min()} to {pairs.target.max()}")
    assert 30.321685 <= B.SPECS[GB].lat <= 30.387815 and -88.471897 <= B.SPECS[GB].lon <= -88.391891   # SOURCE.md bbox
    pyproj = pytest.importorskip("pyproj")
    for bid, rel, epsg in ((GB, "results/grand_bay_gps/transects.csv", 26916), (GV, "results/guadalete_gv/transects.csv", 25829)):
        t = pd.read_csv(ROOT / rel, usecols=["anchor_x", "anchor_y", "status"])
        t = t[t.status == "USED"]
        lon, lat = pyproj.Transformer.from_crs(epsg, 4326, always_xy=True).transform(t.anchor_x.mean(), t.anchor_y.mean())
        assert abs(lat - B.SPECS[bid].lat) < 1e-3 and abs(lon - B.SPECS[bid].lon) < 1e-3, bid


# --- missing and malformed artifacts -------------------------------------------------------------------------------

def test_missing_record_gives_an_explicit_unavailable_state(tmp_path):
    root = _fixture_root(tmp_path)
    (root / "results/grand_bay_gps/evaluation_record.json").unlink()
    v, why = B.view_or_unavailable(GB, root)
    assert v is None and "evaluation_record.json is missing" in why
    assert B.summary_rows(root)[0]["Evidence"] == "Unavailable"


@pytest.mark.parametrize("d, bid, edit, reason", [
    ("grand_bay_gps", GB, lambda r: r.update(protocol_sha256="0" * 64), "does not match the freeze record"),
    ("grand_bay_gps", GB, lambda r: r.update(protocol="GB-2.0 (x)"), "is not GB-1.0"),
    ("grand_bay_gps", GB, lambda r: r.update(claim_class="validated"), "not descriptive"),
    ("grand_bay_gps", GB, lambda r: r["site_balanced"]["identical_ABC"]["all_sites"]["B"].update(mae=1.0), "not the mean"),
    ("grand_bay_gps", GB, lambda r: r["counts"].update(pairs_identical=5), "pair counts disagree"),
    ("grand_bay_gps", GB, lambda r: r["site_balanced"]["identical_ABC"]["all_sites"]["A"].update(mae=float("nan")), "finite"),
    ("grand_bay_gps", GB, lambda r: r.pop("site_summary"), "site_summary is missing"),
    ("guadalete_gv", GV, lambda r: r["pooled_AB_equal_pair_weight"]["A"].update(mae_m=0.0), "not the equal-weight mean"),
    ("guadalete_gv", GV, lambda r: r.update(n_scored_pairs=4), "pair counts disagree"),
    ("guadalete_gv", GV, lambda r: r["pairs"][0].pop("AB"), "unexpected structure"),
])
def test_malformed_record_is_reported_not_displayed(tmp_path, d, bid, edit, reason):
    root = _fixture_root(tmp_path)
    _edit_record(root, d, edit)
    v, why = B.view_or_unavailable(bid, root)
    assert v is None and reason in why, why


def test_unreadable_json_and_missing_freeze_record(tmp_path):
    root = _fixture_root(tmp_path)
    (root / "results/guadalete_gv/evaluation_record.json").write_text("{not json", encoding="utf-8")
    assert "could not be read" in B.view_or_unavailable(GV, root)[1]
    (root / "results/grand_bay_gps/protocol_freeze.txt").unlink()
    assert "protocol_freeze.txt is missing" in B.view_or_unavailable(GB, root)[1]


def test_missing_uncertainty_is_never_shown_as_zero(tmp_path):
    root = _fixture_root(tmp_path)
    _edit_record(root, "guadalete_gv", lambda r: [p["AB"].pop("uncertainty") for p in r["pairs"]])
    rows = B.load_view(GV, root)["detail_tables"]["Per map interval"]
    assert {r["Change uncertainty"] for r in rows} == {B.NOT_PUBLISHED}


def test_missing_date_sensitivity_keeps_the_year_only_limitation(tmp_path):
    root = _fixture_root(tmp_path)
    (root / "results/guadalete_gv/combined_date_sensitivity.csv").unlink()
    v = B.load_view(GV, root)
    assert "Date-sensitivity table unavailable" in v["ranking"] and any("year-only" in u for u in v["uncertainty"])


# --- exports -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("bid", [GB, GV])
def test_exports_hold_derived_summaries_with_provenance_and_reuse_terms(bid):
    v = B.load_view(bid)
    p = B.export_payload(v)
    text = json.dumps(p)
    assert p["model_status_changed"] is False and "no forecast eligibility" in p["status"]
    assert p["provenance"]["protocol_sha256"] == v["protocol_sha256"] and p["provenance"]["reuse"]
    assert p["not_supported"] and p["supported"] and p["uncertainty"]
    assert not re.search(r"anchor_x|anchor_y|offset_landward|landward_d[xy]|transect_id|Northing|Easting|wkb", text, re.I)
    rows = list(csv.DictReader(io.StringIO(B.export_csv(v))))
    assert [r["rule"] for r in rows] == [r["name"] for r in v["rules"]]
    assert all(r["units"] == v["primary_units"] and r["reuse"] and r["status"] == v["status"] for r in rows)
    assert set(p["provenance"]["artifacts"]) <= {str(Path(x).as_posix()) for x in p["provenance"]["artifacts"]}
    assert all(a.startswith("results/") and not a.startswith("data/raw") for a in p["provenance"]["artifacts"])


# --- separation from the decision pathway --------------------------------------------------------------------------

def test_benchmark_locations_are_not_cases_and_offer_no_screening():
    for bid in B.location_ids():
        assert I.case(bid) is None and bid not in I.case_ids()
        assert U.screening_request(bid) is None and U.is_benchmark(bid)
    src = (ROOT / "src/shoreline_remediation/benchmark_evidence.py").read_text(encoding="utf-8")
    assert not re.search(r"^\s*(from|import)\s.*(decision_pipeline|ui_pipeline|site_view|registry|streamlit)", src, re.M)


def test_case_registry_still_matches_the_iv1_record_that_pins_it():
    """Benchmark locations are kept out of data/external/intl_cases/, whose files the IV-1 evaluation record hashes."""
    import hashlib
    rec = json.loads((ROOT / "results/intl_validation/evaluation_record.json").read_text(encoding="utf-8"))
    for rel in ("data/external/intl_cases/cases.csv", "data/external/intl_cases/endpoints.csv"):
        assert hashlib.sha256((ROOT / rel).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == rec["data_sha256"][rel], rel


@pytest.mark.skipif(shutil.which("git") is None or not (ROOT / ".git").exists(), reason="needs a Git checkout")
def test_frozen_benchmark_outputs_and_protocols_are_not_modified():
    paths = ["results/grand_bay_gps", "results/guadalete_gv", "docs/GRAND_BAY_GPS_PROTOCOL.md",
             "docs/GUADALETE_GV_1_0_PROTOCOL.md"]
    r = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", *paths], capture_output=True, text=True, check=True)
    assert r.stdout.strip() == "", r.stdout


# --- dashboard navigation and controls -----------------------------------------------------------------------------

def world_app() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=300)
    at.run()
    assert not at.exception, at.exception
    assert not at.exception, at.exception
    return at


def _text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info] + \
            [w.value for w in at.warning]
    return "\n".join(str(p) for p in parts)


def test_grand_bay_panel_shows_finding_metrics_limits_and_downloads():
    at = world_app()
    at.selectbox(key=U.CASE).set_value(GB).run()
    assert not at.exception, at.exception
    assert [m.value for m in at.metric] == ["4.45 m", "2.42 m", "3.90 m"]
    assert [m.label for m in at.metric] == [B.RULE_NAMES[r] for r in "ABC"]
    text = _text(at)
    assert "Main finding" in [getattr(i, "title", None) or "" for i in at.info] or "not a validation" in text
    for phrase in ("Research evidence only", "What it does not support", "equal site weight", "10 of 11"):
        assert phrase in text, phrase
    keys = {b.key for b in at.button}
    assert not any(k and k.startswith("intl_screen_") for k in keys)                         # no screening run offered
    assert SV.BOARD_RUN_KEY not in at.session_state                                         # nothing was run
    assert {e.proto.label for e in at.get("download_button")} - {"Download this table (CSV)"} == \
        {"Download evidence summary JSON", "Download comparison CSV"}            # V6.1: minus the map forecast table


def test_guadalete_panel_and_return_to_louisiana_keeps_the_cell():
    at = world_app()
    at.selectbox(key=U.CASE).set_value(GV).run()
    assert not at.exception, at.exception
    assert [m.value for m in at.metric] == ["0.26 m", "6.30 m"]
    text = _text(at)
    assert "transferred poorly" in text and "CC BY 4.0" in text
    table = next(d.value for d in at.dataframe if "Change uncertainty" in d.value.columns)
    assert list(table["Change uncertainty"])[:4] == [B.NOT_PUBLISHED] * 4                 # shown as text, never 0
    at.button(key="intl_back").click().run()
    assert not at.exception, at.exception
    assert at.segmented_control(key=U.VIEW).value == U.LOUISIANA


def test_unavailable_artifact_renders_a_clear_state_in_the_app(tmp_path, monkeypatch):
    root = _fixture_root(tmp_path)
    (root / "results/grand_bay_gps/evaluation_record.json").unlink()
    monkeypatch.setattr(B, "ROOT", root)
    at = world_app()
    at.selectbox(key=U.CASE).set_value(GB).run()
    assert not at.exception, at.exception
    assert not at.metric and any("could not be used" in w.value for w in at.warning)
    assert not any(e.proto.label.startswith("Download evidence") for e in at.get("download_button"))


def test_map_pick_selects_a_benchmark_location(monkeypatch):
    monkeypatch.setattr(st, "session_state", {})
    assert U.handle_map_pick(GV) and st.session_state[U.CASE] == GV
    assert set(U.map_frame().case_id) >= {GB, GV}
    assert U.view_for(GB, "region")["zoom"] == B.SPECS[GB].regional_zoom


# --- Stage 5 wording corrections -----------------------------------------------------------------------------------

def test_grand_bay_wording_does_not_claim_statistical_independence():
    v = B.load_view(GB)
    assert v["independence"].startswith("Metrics weight each site equally; repeated transects and intervals are not "
                                        "counted as independent site replications.")
    text = json.dumps(B.export_payload(v)).lower()
    assert "independent unit" not in text and "sites are the unit" not in text


def test_map_points_claim_no_numerical_accuracy_or_extent():
    assert B.KIND == "Approximate study-area location, not a sampling station"
    for bid in B.location_ids():
        loc = B.export_payload(B.load_view(bid))["location"]
        assert "±" not in json.dumps(loc, ensure_ascii=False) and "precision" not in json.dumps(loc)
        assert not hasattr(B.SPECS[bid], "precision_km")
    frame = U.map_frame()
    assert (frame[frame.case_id.isin(B.location_ids())].radius_m == 0).all()   # no accuracy circle is drawn


# --- Stage 5 browser-found fixes -----------------------------------------------------------------------------------

def test_undefined_rules_read_not_defined_never_none_or_zero():
    rows = B.load_view(GB)["detail_tables"]["Sensitivity of the site-balanced summary"]
    shown = U.detail_frame(rows)
    two = shown[shown.Summary == "Two-survey set, all sites"].iloc[0]
    assert two["C MAE (m)"] == U.NOT_DEFINED and two["C bias (m)"] == U.NOT_DEFINED
    assert "None" not in shown.astype(str).values and two["A MAE (m)"] == 3.91
    assert rows[2]["C MAE (m)"] is None                                   # the export keeps a machine-readable null


def test_close_markers_get_distinct_label_placements():
    f = U.map_frame().set_index("case_id")
    for a, b in (("LOCAL-BAYJIMMY", GB), ("INTL-B120-RAMISLAND", "INTL-FLORIDA-WILDHARBOR")):
        assert (f.at[a, "label_offset"], f.at[a, "label_anchor"]) != (f.at[b, "label_offset"], f.at[b, "label_anchor"]), (a, b)
    assert set(f.label_anchor) <= {"middle", "start", "end"} and set(f.label_baseline) <= {"bottom", "center"}


def test_detail_tables_serialise_to_arrow_without_fallback():
    """Mixed float/text columns make Streamlit log an Arrow traceback (seen in the Stage 5 server log)."""
    import pyarrow as pa
    for bid in B.location_ids():
        for rows in B.load_view(bid)["detail_tables"].values():
            pa.Table.from_pandas(U.detail_frame(rows))


# --- review fixes: rankings are computed, ties are preserved ---------------------------------------------------------

def test_guadalete_ranking_is_computed_with_ties_and_rate_wins(tmp_path):
    root = _fixture_root(tmp_path)

    def edit(r):
        a, b = r["pairs"][0]["AB"], r["pairs"][1]["AB"]
        b["abs_errors_m"]["B"] = b["abs_errors_m"]["A"]                 # an exact tie
        a["abs_errors_m"]["B"] = a["abs_errors_m"]["A"] / 2             # the rate closer
        r["pooled_AB_equal_pair_weight"]["B"]["mae_m"] = sum(p["AB"]["abs_errors_m"]["B"] for p in r["pairs"]) / len(r["pairs"])
    _edit_record(root, "guadalete_gv", edit)
    v = B.load_view(GV, root)
    assert v["ranking"].startswith("Persistence was closer at 3 of 5 pairs, the Bay Jimmy rate at 1, with 1 tied.")
    assert [r["Closer"] for r in v["detail_tables"]["Per map interval"]][:2] == ["B", "tie"]
    assert "closer at every pair" not in v["ranking"]


def test_nonzero_date_sensitivity_is_reported_as_a_range(tmp_path):
    root = _fixture_root(tmp_path)
    f = root / "results/guadalete_gv/combined_date_sensitivity.csv"
    lines = f.read_text(encoding="utf-8").splitlines()
    lines[1] = lines[1].rsplit(",", 1)[0] + ",2"
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    v = B.load_view(GV, root)
    assert "at 0-2 of 5 pairs depending on the assignment" in v["ranking"] and "no pair in any assignment" not in v["ranking"]


def test_grand_bay_tied_lowest_mae_is_reported_as_a_tie(tmp_path):
    root = _fixture_root(tmp_path)

    def edit(r):
        for site in r["site_summary"].values():
            site["identical_ABC"]["scores"]["C"]["mae"] = site["identical_ABC"]["scores"]["B"]["mae"]
        r["site_balanced"]["identical_ABC"]["all_sites"]["C"]["mae"] = r["site_balanced"]["identical_ABC"]["all_sites"]["B"]["mae"]
    _edit_record(root, "grand_bay_gps", edit)
    assert B.load_view(GB, root)["ranking"].startswith("Lowest site-balanced MAE tied: B.")
