"""Tests for validation/guadalete_qualification.py. Survey lists below are SYNTHETIC unless marked as the real archive."""
from __future__ import annotations

import hashlib

import pytest

from validation import guadalete_qualification as Q


def _s(year, source="poly", feature="edge"):
    return {"year": year, "source": source, "feature": feature}


def test_year_only_leads_follow_the_iv21_rule():
    p = Q.candidate_pairs([_s(2004), _s(2008), _s(2010), _s(2013)]).set_index(["cutoff_year", "target_year"])
    assert p.loc[(2008, 2010)].lead_status == "OK" and p.loc[(2008, 2010)].lead_min_years == pytest.approx(1.002, abs=1e-3)
    assert p.loc[(2010, 2013)].lead_status == "OK" and p.loc[(2010, 2013)].lead_max_years == pytest.approx(3.997, abs=1e-3)
    assert p.loc[(2004, 2008)].lead_status == "LEAD_UNRESOLVED"          # 3.0 to 4.999 years
    assert p.loc[(2004, 2013)].lead_status == "LEAD_OUTSIDE_1_4"
    assert p.candidate.sum() == 2


def test_consecutive_years_one_apart_are_unresolved_not_eligible():
    p = Q.candidate_pairs([_s(2015), _s(2016)])
    assert p.lead_status.tolist() == ["LEAD_UNRESOLVED"]                  # 0.003 to 1.997 years


def test_source_or_feature_mix_blocks_an_otherwise_valid_pair():
    p = Q.candidate_pairs([_s(2016, source="DSAS lines"), _s(2019)])
    assert not p.candidate.iloc[0] and p.reasons.iloc[0] == "FEATURE_OR_SOURCE_MIX"


def test_empty_and_single_survey_lists_give_no_pairs():
    assert Q.candidate_pairs([]).empty and Q.candidate_pairs([_s(2010)]).empty


def test_verify_rejects_changed_bytes(tmp_path):
    f = tmp_path / "x.bin"
    f.write_bytes(b"abc")
    Q.verify(f, 3, hashlib.sha256(b"abc").hexdigest())
    with pytest.raises(RuntimeError):
        Q.verify(f, 3, hashlib.sha256(b"abd").hexdigest())


@pytest.mark.skipif(not all((Q.RAW / n).exists() for n in Q.FILES), reason="raw Guadalete files not present (gitignored)")
def test_real_archive_gives_five_candidate_pairs_and_none_from_dsas():
    r = Q.evaluate()
    assert r["habitat_years"] == [1956, 1978, 1990, 2004, 2008, 2010, 2013, 2016, 2019, 2022]
    assert r["pair_counts"]["habitat_candidates"] == 5 and r["pair_counts"]["dsas_candidates"] == 0
    assert r["decision"] == "PENDING_SPECIFIC_CHECK"
