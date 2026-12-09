"""V6.2 Session 4 Task C: treatment-response/1 schema, validators and the built evidence table.
Software tests only; they do not validate any treatment effect."""
from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

from src.shoreline_remediation import treatment_records as TR
from src.shoreline_remediation import treatment_response as TRS

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "v6_2_treatment"
SHA = "a" * 64


def _load_builder():
    spec = importlib.util.spec_from_file_location("build_tr", ROOT / "scripts" / "build_treatment_response_v6_2.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def built():
    b = _load_builder()
    rows, n_nd, excluded = b.build("v2")
    return b, rows, n_nd, excluded


@pytest.fixture(scope="module")
def built_v1():
    b = _load_builder()
    return b.build("v1")[0]


def row(**kw):
    base = dict(row_id="r1", source_id="s", source_file="f.csv", source_sheet="csv", source_row="2", source_sha256=SHA,
                evidence_kind="primary_measurement", verification_status="source_file_parsed", spill="sp", site="si", habitat="h",
                unit_kind="plot", unit_id="p1", arm="treated", treatment_status="treated", technique_code="manual_removal",
                treatment_record_id="bj:x", comparator_group_id="c1", assignment="not_reported", oiling_initial="Heavy",
                oiling_initial_basis="assigned_by_source", endpoint="vegetation_cover_total", endpoint_detail="cover",
                matrix="vegetation", survey_label="2011", phase="not_reported", value_original="22", unit_original="%",
                value_harmonised="22", unit_harmonised="%", harmonisation_rule="identity_canonical_unit:%", statistic="mean",
                dispersion_type="se", dispersion_value="4", n_replicates="5", independence_group="g")
    base.update(kw)
    return TRS.finalize(base)


def test_valid_row_and_schema_link():
    assert TRS.validate_row(row()) == []
    assert TRS.SCHEMA_VERSION == "treatment-response/1" and TRS.LINKED_SCHEMA == TR.SCHEMA_VERSION
    assert TRS.STATUSES is TR.STATUSES


def test_untreated_needs_basis_and_unknown_is_not_untreated():
    r = row(arm="untreated_control", treatment_status="untreated", technique_code="", untreated_basis="")
    assert any("untreated_basis" in p for p in TRS.validate_row(r))
    ok = row(arm="untreated_control", treatment_status="untreated", technique_code="", untreated_basis="documented_control_plot")
    assert TRS.validate_row(ok) == []
    bad = row(arm="untreated_control", treatment_status="treatment_unknown", technique_code="")
    assert any("never untreated" in p for p in TRS.validate_row(bad))
    assert TRS.status_for_label("") == "treatment_unknown" and TRS.status_for_label(None) == "treatment_unknown"


def test_technique_code_only_from_catalogue():
    assert any("catalogue" in p for p in TRS.validate_row(row(technique_code="magic_removal")))
    r = row(technique_code="", missing_flags="technique_code:not_in_catalogue", technique_label_original="nutrient addition")
    assert TRS.validate_row(r) == []
    blank = row(technique_code="")
    blank["missing_flags"] = ""                                                              # blank without a flag
    assert any("technique_code" in p for p in TRS.validate_row(blank))


def test_missing_requires_explicit_flag():
    r = row(dispersion_type="se", dispersion_value="")
    r["missing_flags"] = ""
    assert any("dispersion_value" in p for p in TRS.validate_row(r))
    assert "dispersion_value:not_reported" in TRS.flags(TRS.finalize({**r, "missing_flags": ""}))


def test_enums_dates_and_numbers():
    assert any("arm" in p for p in TRS.validate_row(row(arm="control")))
    assert any("evidence_kind" in p for p in TRS.validate_row(row(evidence_kind="expert")))
    assert any("date" in p for p in TRS.validate_row(row(date="2011-13-40")))
    assert any("value_original" in p for p in TRS.validate_row(row(value_original="abc")))
    assert any("endpoint" in p for p in TRS.validate_row(row(endpoint="cover")))
    assert any("depth" in p for p in TRS.validate_row(row(depth_cm_top="10", depth_cm_bottom="2")))


def test_pah_never_harmonised():
    pah = row(endpoint="sediment_pah", matrix="marsh_surface_soil", unit_original="mg/kg", unit_harmonised="mg/kg",
              value_harmonised="220", pah_sum_definition="tPAH 43-45", analytical_basis="not recorded", dispersion_type="not_reported",
              dispersion_value="")
    assert any("PAH" in p for p in TRS.validate_row(pah))
    ok = row(endpoint="sediment_pah", matrix="marsh_surface_soil", unit_original="mg/kg", value_harmonised="", unit_harmonised="",
             harmonisation_rule="not_harmonised:PAH sums differ", pah_sum_definition="tPAH 43-45", analytical_basis="",
             dispersion_type="not_reported", dispersion_value="")
    assert TRS.validate_row(ok) == []
    no_def = row(endpoint="sediment_pah", matrix="marsh_surface_soil", unit_original="mg/kg", value_harmonised="", unit_harmonised="",
                 harmonisation_rule="not_harmonised:x", pah_sum_definition="", analytical_basis="x", dispersion_type="not_reported",
                 dispersion_value="")
    no_def["missing_flags"] = ""
    assert any("pah_sum_definition" in p for p in TRS.validate_row(no_def))


def test_harmonised_needs_canonical_unit_and_identity():
    assert any("unit_original" in p for p in TRS.validate_row(row(unit_original="fraction", unit_harmonised="%")))
    assert any("equal" in p for p in TRS.validate_row(row(value_harmonised="23")))
    assert any("no canonical" in p for p in TRS.validate_row(row(endpoint="other:foo_bar")))
    assert any("ai_extracted" in p for p in TRS.validate_row(row(evidence_kind="ai_extracted", verification_status="ai_extracted_unverified")))


def test_table_unique_row_id_and_duplicate_physical_observation():
    a, b = row(), row()
    out = TRS.validate_table([a, b])
    assert any("duplicate row_id" in p for p in out) and any("duplicate physical observation" in p for p in out)
    c = row(row_id="r2", unit_id="p2")
    assert TRS.validate_table([a, c]) == []
    assert any("overlap_row_ids" in p for p in TRS.validate_table([row(row_id="r3", unit_id="p3", overlap_row_ids="nope")]))
    tampered = dict(c, physical_key="x")
    assert any("physical_key" in p for p in TRS.validate_table([tampered]))


def test_dictionary_covers_every_column():
    d = TRS.dictionary_rows()
    assert [r["field"] for r in d] == list(TRS.COLUMNS) and len(set(TRS.COLUMNS)) == len(TRS.COLUMNS)
    assert all(r["description"] and r["missing_value_rule"] for r in d)
    required = {"row_id", "source_id", "source_file", "source_sheet", "source_row", "source_sha256", "evidence_kind",
                "verification_status", "spill", "site", "habitat", "unit_kind", "unit_id", "arm", "treatment_status",
                "technique_code", "comparator_group_id", "oiling_initial", "endpoint", "endpoint_detail", "matrix", "pah_sum_definition",
                "analytical_basis", "value_original", "unit_original", "value_harmonised", "unit_harmonised", "harmonisation_rule",
                "statistic", "dispersion_type", "dispersion_value", "n_replicates", "repeated_measure_id", "independence_group", "notes"}
    assert required <= set(TRS.COLUMNS)


# ---------------------------------------------------------------- the built table
def test_build_validates_and_matches_files(built):
    b, rows, _, _ = built
    assert TRS.validate_table(rows) == []
    assert len(rows) > 1000
    on_disk = list(csv.DictReader(open(OUT / "treatment_response_v2.csv", encoding="utf-8")))
    assert on_disk == [{k: str(v) for k, v in r.items()} for r in rows]               # committed output equals a fresh build
    assert TRS.validate_table(on_disk) == []
    man = json.load(open(OUT / "treatment_response_v2_manifest.json"))
    assert man["n_rows"] == len(rows) and man["schema_version"] == TRS.SCHEMA_VERSION and man["table_version"] == "v2"


def test_v1_session4_record_is_unchanged_and_reproducible(built_v1, built):
    on_disk = list(csv.DictReader(open(OUT / "treatment_response_v1.csv", encoding="utf-8")))
    assert on_disk == [{k: str(v) for k, v in r.items()} for r in built_v1] and len(on_disk) == 1404
    man = json.load(open(OUT / "treatment_response_manifest.json"))
    assert man["n_rows"] == 1404 and man["output"].endswith("treatment_response_v1.csv")
    assert not any(r["source_id"] == "zengel2021_griidc_planting" for r in built_v1)
    assert all(r["verification_status"] != TRS.OWNER_BLANKET_VERIFICATION for r in built_v1)
    v2 = {r["row_id"]: r for r in built[1]}
    assert all(r["row_id"] in v2 for r in built_v1)                                    # v2 keeps every v1 row id
    same = [r for r in built_v1 if not r["row_id"].startswith("LIT:")]
    assert all({**v2[r["row_id"]]} == {k: str(x) for k, x in r.items()} for r in same)   # non-literature v1 rows unchanged


def test_original_values_round_trip(built):
    _, rows, _, _ = built
    ero = pd.read_excel(ROOT / "data/external/zengel2022/zengel2022_griidc_erosion.xlsx", sheet_name="GIS field erosion points")
    got = {r["source_row"]: r for r in rows if r["source_sheet"] == "GIS field erosion points" and r["evidence_kind"] == "primary_measurement"}
    assert len(got) == len(ero)
    for i, v in enumerate(ero.DIST_TRANSECT):
        assert float(got[str(i + 2)]["value_original"]) == float(v)
        assert got[str(i + 2)]["unit_original"] == "m" and got[str(i + 2)]["value_harmonised"] == ""
    lit = pd.read_csv(ROOT / "data/knowledge/literature_effects.csv")
    for r in [x for x in rows if x["row_id"].startswith("LIT:")][:40]:
        src = lit.iloc[int(r["source_row"]) - 2]
        col = "treated_mean" if r["row_id"].endswith(":treated") else "control_mean"
        assert float(r["value_original"]) == float(src[col]) and r["unit_original"] == str(src.unit)
    s1 = pd.read_csv(ROOT / "data/external/zengel2015/zengel2015_group_means.csv")
    for r in [x for x in rows if x["source_sheet"] == "csv"]:
        s = s1.iloc[int(r["source_row"]) - 2]
        assert float(r["value_original"]) == float(s["mean"]) and float(r["dispersion_value"]) == float(s.se) and int(r["n_replicates"]) == int(s.n)


def test_missing_never_coded_untreated(built):
    _, rows, _, _ = built
    for r in rows:
        if r["arm"] == "treatment_unknown":
            assert r["treatment_status"] == "treatment_unknown" and r["untreated_basis"] == ""
        if r["treatment_status"] == "untreated":
            assert r["untreated_basis"] in TR.UNTREATED_BASES
    unknown = [r for r in rows if r["arm"] == "treatment_unknown"]
    assert unknown and all(r["row_id"].startswith("LIT:") for r in unknown)           # comparator not stated as untreated
    assert all(r["technique_code"] in ("",) + tuple(TR.treated_codes()) for r in rows)
    assert all(r["treatment_status"] != "untreated" or r["technique_code"] == "" for r in rows)


def test_evidence_kinds_and_literature_not_verified(built):
    _, rows, _, _ = built
    lit = [r for r in rows if r["row_id"].startswith("LIT:")]
    assert lit and all(r["evidence_kind"] == "ai_extracted" and r["value_harmonised"] == "" for r in lit)
    assert all(r["verification_status"] != "source_file_parsed" for r in lit)
    # v2: kept as ai_extracted, now carrying the owner's blanket attestation (not a row-level check, not an expert review)
    assert all(r["verification_status"] == TRS.OWNER_BLANKET_VERIFICATION for r in lit)
    assert all("not an expert review" in r["notes"] for r in lit)
    assert {r["evidence_kind"] for r in rows} <= set(TRS.EVIDENCE_KINDS)
    assert not any(r["evidence_kind"] == "illustrative_assumption" for r in rows)


def test_no_closed_tracks_among_sources(built):
    _, rows, _, _ = built
    files = {r["source_file"] for r in rows}
    assert files == {"data/external/zengel2022/zengel2022_griidc_erosion.xlsx", "data/external/zengel2022_meta/dataset_compiled_for_GRIIDC.xlsx",
                     "data/external/zengel2015/zengel2015_group_means.csv", "data/knowledge/literature_effects.csv",
                     "data/external/zengel2021/zengel2021_planting_analysis.xlsx"}
    man = json.load(open(OUT / "treatment_response_v2_manifest.json"))
    for k in man["inputs_sha256"]:
        low = k.lower()
        assert not any(t in low for t in ("evthd", "refugio", "cwv", "evos", "dwh_treatment"))


def test_pah_sums_not_merged(built):
    _, rows, _, _ = built
    pah = [r for r in rows if r["endpoint"] == "sediment_pah" or "pah" in r["endpoint"]]
    assert pah
    assert all(r["value_harmonised"] == "" and r["harmonisation_rule"].startswith("not_harmonised:") for r in pah)
    soil = [r for r in pah if r["endpoint"] == "sediment_pah"]
    s15 = [r for r in soil if r["source_id"] == "zengel2015_S1_table"]
    assert s15 and all(float(r["depth_cm_top"]) == 0.0 and float(r["depth_cm_bottom"]) == 10.0 and "43-45" in r["pah_sum_definition"] for r in s15)
    s21 = [r for r in soil if r["source_id"] == "zengel2021_griidc_planting"]
    assert len(s21) == 60 and all(r["unit_original"] == "mg/kg" and r["depth_cm_top"] == "" and r["analytical_basis"] == "" for r in s21)
    assert all("depth_cm_top:not_reported" in TRS.flags(r) and "analytical_basis:not_reported" in TRS.flags(r) for r in s21)
    assert all("alkylated homologues" in r["pah_sum_definition"] and "43-45" not in r["pah_sum_definition"] for r in s21)
    assert any(r["matrix"] == "water_column" and r["pah_sum_definition"] == "PAH50" for r in pah)


def test_zengel_overlap_is_recorded_not_duplicated(built):
    _, rows, _, _ = built
    bj = [r for r in rows if r["independence_group"] == "bay_jimmy_plots"]
    assert {r["source_id"] for r in bj} == {"zengel2022_griidc_erosion", "zengel2022_meta_veg_ZengelB", "zengel2015_S1_table",
                                            "zengel2021_griidc_planting"}
    keys = [r["physical_key"] for r in bj]
    assert len(keys) == len(set(keys))
    by_id = {r["row_id"]: r for r in rows}
    linked = [r for r in bj if r["overlap_row_ids"] and r["source_id"] == "zengel2015_S1_table"]
    assert linked
    for r in linked:
        plots = [by_id[i] for i in r["overlap_row_ids"].split(";")]
        assert r["source_id"] == "zengel2015_S1_table" and len(plots) == int(r["n_replicates"])
        assert all(p["unit_kind"] == "plot" and p["endpoint"] == r["endpoint"] and p["survey_label"] == r["survey_label"].split(" ")[0] for p in plots)


def test_harmonised_only_identity_canonical(built):
    _, rows, _, _ = built
    for r in rows:
        if r["value_harmonised"]:
            assert r["value_harmonised"] == r["value_original"] and r["unit_harmonised"] == r["unit_original"]
            assert r["endpoint"] in TRS.CANONICAL_UNITS


def test_treatment_records_untouched():
    assert TR.SCHEMA_VERSION == "treatment-records/1" and TR.STATUSES == ("untreated", "treated", "treatment_unknown")


# ---------------------------------------------------------------- v2: Zengel 2021 and the verification sidecar
def test_zengel2021_rows_match_the_source_file_and_link_duplicates(built):
    _, rows, _, _ = built
    z = [r for r in rows if r["source_id"] == "zengel2021_griidc_planting"]
    d = pd.read_excel(ROOT / "data/external/zengel2021/zengel2021_planting_analysis.xlsx", sheet_name="planting analysis dataset")
    assert len(z) == len(d) * 7 == 420 and {r["independence_group"] for r in z} == {"bay_jimmy_plots"}
    assert all(r["evidence_kind"] == "primary_measurement" and r["verification_status"] == "source_file_parsed" for r in z)
    by_row = {}
    for r in z:
        by_row.setdefault(int(r["source_row"]) - 2, []).append(r)
    cols = {"other:surface_oil_cover_pct": "Oil Cover (%)", "sediment_pah": "tpah (mg/kg)", "vegetation_cover_total": "Total Cover (%)",
            "other:spartina_cover_pct": "Spartina Cover (%)", "other:juncus_cover_pct": "Juncus Cover (%)",
            "other:paspalum_cover_pct": "Paspalum Cover (%)", "other:vegetation_height_cm": "Veg Height (cm)"}
    for i, rs in by_row.items():
        assert len(rs) == 7
        for r in rs:
            assert float(r["value_original"]) == float(d.loc[i, cols[r["endpoint"]]]) and r["survey_label"].startswith(str(d.loc[i, "Year"]))
    by_id = {r["row_id"]: r for r in rows}
    dup = [r for r in z if r["overlap_row_ids"]]
    assert len(dup) == 135 and len(z) - len(dup) == 285
    for r in dup:
        o = by_id[r["overlap_row_ids"]]
        assert o["source_id"] == "zengel2022_meta_veg_ZengelB" and o["unit_id"] == r["unit_id"] and o["endpoint"] == r["endpoint"]
        assert float(o["value_original"]) == float(r["value_original"]) and o["arm"] == r["arm"]
        assert o["survey_label"] == r["survey_label"].split(" ")[0]
    assert {r["endpoint"] for r in dup} == {"vegetation_cover_total", "other:spartina_cover_pct", "other:vegetation_height_cm"}


def test_zengel2021_treatments_agree_with_the_erosion_workbook_plot_types(built):
    b, rows, _, _ = built
    types = b.plot_types()
    d = pd.read_excel(ROOT / "data/external/zengel2021/zengel2021_planting_analysis.xlsx", sheet_name="planting analysis dataset")
    lab = {str(sid).split("(")[-1].rstrip(")") if "(" in str(sid) else str(sid): t for sid, t in zip(d.SiteID, d.Treatment)}
    for pid, t in lab.items():
        assert b.Z21_TREATMENT[t] == types[pid]
    z = [r for r in rows if r["source_id"] == "zengel2021_griidc_planting"]
    assert {r["arm"] for r in z if r["unit_id"] in ("24", "25")} == {"unoiled_reference"}
    assert {r["arm"] for r in z if r["unit_id"] in ("3", "8")} == {"untreated_control"}
    assert {r["technique_code"] for r in z if r["unit_id"] in ("6A", "1-2")} == {"planting (after mechanical cleanup)", "mechanical_removal"}
    # a conflicting treatment label stops the build
    with pytest.raises(ValueError, match="conflicts"):
        bad = dict(types, **{"3": "REFERENCE"})
        b.zengel2021_rows(bad, dict(b.bay_jimmy_rows.zb_lookup))


def test_literature_verification_sidecar_is_a_blanket_attestation_not_expert_review(built):
    _, rows, _, _ = built
    side = list(csv.DictReader(open(OUT / "literature_verification.csv", encoding="utf-8")))
    lit = pd.read_csv(ROOT / "data/knowledge/literature_effects.csv")
    assert len(side) == len(lit) == 144 and [r["effect_id"] for r in side] == list(lit.effect_id)
    assert {r["new_status"] for r in side} == {TRS.OWNER_BLANKET_VERIFICATION} == {"owner_verified_blanket_2026-12-09"}
    assert {r["reviewer"] for r in side} == {"project owner"} and {r["evidence_kind"] for r in side} == {"ai_extracted"}
    assert all("not a recorded row-by-row source check" in r["scope_note"] and "not an expert review" in r["scope_note"] for r in side)
    in_table = {r["effect_id"] for r in side if r["in_treatment_response_v2"] == "yes"}
    assert in_table == {r["row_id"].split(":")[1] for r in rows if r["row_id"].startswith("LIT:")} and len(in_table) == 50
    assert all(r["reason_not_in_table"] for r in side if r["in_treatment_response_v2"] == "no")
    assert {r["previous_table_verification_status"] for r in side if r["row_id"].split(":")[1] in in_table} <= \
        {"ai_extracted_owner_attested", "abstract_only_unverified"}
    # the source CSV was not edited in place: its own status/checked_by columns are echoed unchanged
    assert [r["previous_csv_status"] for r in side] == list(lit.status.astype(str))
