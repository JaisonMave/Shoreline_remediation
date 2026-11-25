"""Tests for validation/evthd_qualification.py. All frames below are SYNTHETIC fixtures, not EVTHD records."""
from __future__ import annotations

import hashlib

import pandas as pd
import pytest

from validation import evthd_qualification as Q


def _samples(rows):
    cols = ["Sin", "FundingSource", "SampleType", "QCERROR", "matrix", "SubMatrix", "DateCollected", "location", "LAT",
            "LONG", "Project", "invest", "comment"]
    return pd.DataFrame(rows, columns=cols).astype(str).replace("nan", None)


# SYNTHETIC: station S1 visited twice (two aliquots on the first day), station S2 once, one sample without coordinates
SYN = _samples([
    ["1", "EVOSTC", "ENV", "GOOD", "SEDIMENT", None, "01-Jun-90", "AAA", "60.10001", "-147.20001", "p", "", ""],
    ["2", "EVOSTC", "ENV", "GOOD", "SEDIMENT", None, "01-Jun-90", "AAA", "60.10002", "-147.20002", "p", "", ""],
    ["3", "EVOSTC", "ENV", "GOOD", "SEDIMENT", None, "15-Jul-91", "AAA", "60.1", "-147.2", "p", "", ""],
    ["4", "EVOSTC", "ENV", "BIAS", "SEDIMENT", None, "15-Jul-91", "BBB", "60.3", "-147.4", "p", "", ""],
    ["5", "EVOSTC", "EXP", "GOOD", "TISSUE", None, "15-Jul-91", "CCC", None, None, "p", "", ""],
])


def test_aliquots_at_one_visit_count_once():
    s = Q.repeat_summary(SYN.iloc[:3])
    assert s == {"samples": 3, "stations": 1, "visits": 2, "stations_2plus_visits": 1, "repeat_visits": 1}


def test_same_date_duplicate_sins_do_not_create_a_repeat_visit():
    dup = SYN.iloc[[0, 1]]
    assert Q.repeat_summary(dup)["repeat_visits"] == 0 and Q.visits(dup).n_samples.tolist() == [2]


def test_missing_coordinates_make_the_station_unresolvable():
    assert Q.station_key(SYN).tolist()[-1] == ""
    assert Q.classify(SYN, "station").tolist() == ["ok"] * 4 + ["unknown"]


def test_exclusion_join_removes_non_evos_and_samples_without_pah():
    sample = SYN.copy()
    sample.loc[2, "FundingSource"] = "NOAA"
    kept, c = Q.exclude_non_evos(sample, pah_sins={"1", "2", "3", "4", "9"}, non_evos={"4", "9"})
    assert kept.Sin.tolist() == ["1", "2"]
    assert c == {"no_pah_record": 1, "non_evos": 2, "non_evos_sins_listed": 2, "non_evos_sins_in_sample": 1,
                 "non_evos_sins_in_pah": 2}


def test_unknown_is_carried_but_incompatible_is_removed():
    st = Q.classify(SYN, "qc")
    assert st.tolist() == ["ok", "ok", "ok", "incompatible", "ok"]
    blank = SYN.assign(QCERROR=[None, "GOOD", "GOOD", "GOOD", "GOOD"])
    assert Q.classify(blank, "qc").iloc[0] == "unknown"
    att = Q.attrition(blank, [("qc", Q.classify(blank, "qc"), "")])
    last = att.iloc[-1]
    assert last.lenient_samples == 5 and last.strict_samples == 4 and last.unknown_flagged == 1


def test_fields_absent_from_the_files_are_unknown_for_every_sample():
    for rule in ("soil_depth_interval", "oiling_class", "censoring", "toc_covariate"):
        assert set(Q.classify(SYN, rule)) == {"unknown"}


def test_units_classification_keeps_unknown_distinct_from_wet_basis():
    units = pd.Series({"1": "", "2": "ng/g", "3": "ng/g wet", "4": "ng/L", "5": "conflict"})
    assert Q.classify(SYN, "units", units=units).tolist() == ["unknown", "unknown", "incompatible", "incompatible", "unknown"]


def test_time_support_window_uses_years_since_the_evos_grounding():
    st = Q.classify(SYN, "time_support", window=(0.969, 3.644))
    assert st.tolist() == ["ok", "ok", "ok", "ok", "ok"]          # 1.19 and 2.31 yr after 24 Mar 1989
    late = SYN.assign(DateCollected="01-Jun-08")
    assert set(Q.classify(late, "time_support", window=(0.969, 3.644))) == {"incompatible"}


def test_empty_eligible_cohort_gives_zero_counts_not_an_error():
    att = Q.attrition(SYN, [("oiling", Q.classify(SYN, "oiling_class"), ""), ("matrix", Q.classify(SYN, "matrix"), "")])
    last = att.iloc[-1]
    assert last.strict_samples == 0 and last.strict_stations == 0 and last.strict_repeat_visits == 0
    assert last.lenient_samples == 4


def test_marsh_habitat_only_from_text_and_otherwise_unknown():
    s = SYN.assign(invest=["Death Marsh W", "", "", "", ""])
    assert Q.classify(s, "habitat_marsh").tolist() == ["ok", "unknown", "unknown", "unknown", "unknown"]


def test_unit_by_sin_flags_conflicting_units():
    pah = pd.DataFrame({"Sin": ["1", "1", "2", "2", "3"], "Units": ["ng/g", "ng/g", "ng/g", "ng/g wet", None]})
    assert Q.unit_by_sin(pah).to_dict() == {"1": "ng/g", "2": "conflict", "3": ""}


def test_panel_crosswalk_reports_absent_dwh_compounds():
    header = ["Sin", "Units", "Naph", "MENAP1", "C4FLUOR", "PHENANTH", "NaphD8"]
    p = Q.panel_crosswalk(header, ["Naphthalene", "Phenanthrene", "Retene"])
    st = dict(zip(p.evthd_column + "|" + p.dwh_compound, p.status))
    assert st["Naph|Naphthalene"] == "name_match" and st["MENAP1|isomer_excluded"] == "isomer_excluded"
    assert st["C4FLUOR|"] == "no_dwh_counterpart" and st["|Retene"] == "absent_in_evthd"
    assert "NaphD8" not in set(p.evthd_column)                    # surrogate recoveries are not analytes


def test_verified_bytes_falls_back_to_the_committed_blob(tmp_path, monkeypatch):
    good = b"a,b\n1,2\n"                                          # SYNTHETIC
    monkeypatch.setattr(Q, "DATA", tmp_path)
    monkeypatch.setattr(Q, "ROOT", tmp_path.parent)
    (tmp_path / "x.csv").write_bytes(good.replace(b"\n", b"\r\n"))
    man = {"x.csv": (len(good), hashlib.sha256(good).hexdigest())}
    b, rep = Q.verified_bytes("x.csv", man, git_blob=lambda rel: good)
    assert b == good and rep == "git HEAD blob"
    with pytest.raises(RuntimeError):
        Q.verified_bytes("x.csv", man, git_blob=lambda rel: b"other")


@pytest.mark.skipif(not (Q.DATA / "SOURCE.md").exists(), reason="EVTHD files absent")
def test_real_files_verify_against_the_manifest():
    man = Q.manifest()
    assert len(man) == 7
    for n in man:
        Q.verified_bytes(n, man)


def test_dwh_requirements_trace_the_frozen_model():
    r = Q.dwh_requirements()
    assert len(r["compounds"]) == 58 and r["time_support_years"][0] < 1.0 < 3.5 < r["time_support_years"][1]
    assert r["frozen_parameters_available"]["pooled"] == pytest.approx(0.1470)
