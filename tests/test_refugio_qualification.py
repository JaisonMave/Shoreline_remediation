"""Tests for validation/refugio_qualification.py. All rows below are SYNTHETIC fixtures, not Refugio records; they carry
no Analysis_Result column, as the audit never reads one."""
from __future__ import annotations

import pandas as pd
import pytest

from validation import refugio_qualification as R
from validation.evthd_qualification import attrition

PAH = R.PAH_TYPE


def _rows(spec):
    cols = ["Sample_ID", "Station-Site", "Date", "Collection_Matrix", "Lab-Result_Matrix", "Habitat_Type", "Analysis_Type",
            "Analysis", "Analysis_Result_Unit", "Measurement_Basis", "Sample_Upper_Depth", "Sample_Lower_Depth",
            "Detection_Limit", "Total_Organic_Carbon_(pct)"]
    return pd.DataFrame(spec, columns=cols)


def _r(sid, st, day, hab="Salt Marsh", matrix="Sediment", analyte="Pyrene", basis="DRY", unit="ug/Kg", typ=PAH):
    return [sid, st, day, matrix, matrix, hab, typ, analyte, unit, basis, "0", "2", "1.5", "2.0"]


# SYNTHETIC: station A visited 2016-06-01 (two samples, one with two analyte rows) and 2017-06-01; station B once
SYN = _rows([_r("s1", "A", "2016-06-01"), _r("s1", "A", "2016-06-01", analyte="Chrysene"),
             _r("s2", "A", "2016-06-01"), _r("s3", "A", "2017-06-01"),
             _r("s4", "B", "2017-06-01", hab="Sand Beach"),
             _r("s5", "C", "2015-05-25", matrix="Tissue"),
             _r("s6", "D", "2016-06-01", basis="WET"),
             _r("s7", "E", "2016-06-01", typ="Organics")])


def test_one_row_per_sample_and_non_pah_samples_are_ignored():
    t = R.sample_table(SYN)
    assert sorted(t.Sample_ID) == ["s1", "s2", "s3", "s4", "s5", "s6"]
    assert t.set_index("Sample_ID").analytes["s1"] == frozenset({"Pyrene", "Chrysene"})


def test_samples_at_one_visit_count_once():
    t = R.sample_table(SYN)
    s = R.repeat_summary(t[t.station == "A"])
    assert s == {"samples": 3, "stations": 1, "visits": 2, "stations_2plus_visits": 1, "repeat_visits": 1}


def test_habitat_rule_separates_marsh_named_other_and_undefined():
    t = R.sample_table(SYN).assign(habitat=["Salt Marsh", "Salt Marsh", "Salt Marsh", "Sand Beach", "Not Defined", "Beach"])
    assert R.classify(t, "habitat_marsh").tolist() == ["ok", "ok", "ok", "incompatible", "unknown", "incompatible"]


def test_matrix_and_basis_rules():
    t = R.sample_table(SYN).set_index("Sample_ID")
    m = R.classify(t, "matrix")
    assert m["s5"] == "incompatible" and m["s1"] == "ok"
    b = R.classify(t, "basis_units")
    assert b["s6"] == "incompatible" and b["s1"] == "ok"


def test_time_support_window_is_years_since_the_refugio_release():
    t = R.sample_table(SYN).set_index("Sample_ID")
    st = R.classify(t, "time_support", window=(0.969, 3.644))
    assert st["s5"] == "incompatible" and st["s1"] == "ok" and st["s3"] == "ok"   # 6 days vs 1.04 and 2.04 yr


def test_panel_requires_every_dwh_compound():
    t = R.sample_table(SYN).set_index("Sample_ID")
    st = R.classify(t, "panel_58", compounds=["Pyrene", "Chrysene"])
    assert st["s1"] == "ok" and st["s2"] == "incompatible"


def test_empty_eligible_cohort_after_oiling_class_unknown():
    t = R.sample_table(SYN)
    att = attrition(t, [("habitat", R.classify(t, "habitat_marsh"), ""), ("oil", R.classify(t, "oiling_class"), "")],
                    summary=R.repeat_summary, start_note="x")
    last = att.iloc[-1]
    assert last.strict_samples == 0 and last.strict_repeat_visits == 0
    assert last.lenient_samples == 5                                       # only s4 (Sand Beach) removed by these two rules


def test_sample_table_with_no_pah_rows_is_empty():
    assert R.sample_table(SYN[SYN.Analysis_Type != PAH]).empty


def test_outcome_column_is_never_requested():
    assert R.OUTCOME_COLUMN == "Analysis_Result"


@pytest.mark.skipif(not (R.RAW / R.ZIP).exists(), reason="raw Refugio archive not present (gitignored)")
def test_real_archive_verifies_and_the_result_column_is_excluded():
    rows = R.read_rows(R.verified_zip())
    assert R.OUTCOME_COLUMN not in rows.columns and len(rows) == 38077
