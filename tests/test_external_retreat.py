"""Protocol IV-2: external marsh-edge retreat benchmark (validation/external_retreat_benchmark.py).

Run from the repository root:  python -m pytest tests/test_external_retreat.py
Checks the scientific logic: sign and units, cutoff leakage, identical comparison sets, exclusions, the frozen Bay Jimmy rate
and the protocol freeze. Frames built inside a test are FIXTURES (synthetic, labelled) and are never written to data/. Passing
tests are software checks, not validation of any model.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from validation import external_retreat_benchmark as X  # noqa: E402


@pytest.fixture(scope="module")
def record():
    return X.evaluate()


def _fixture_frame(values: dict, dates: list) -> pd.DataFrame:
    """FIXTURE: per-transect cumulative retreat (m) at the given ISO dates; origin = first date with a value."""
    rows = []
    for pid, vals in values.items():
        pts = [(d, v) for d, v in zip(dates, vals) if v is not None]
        o = pts[0][0]
        rows += [{"pid": pid, "d": d, "t": X.years_between(o, d), "t0": 0.0, "inc": v, "origin": o} for d, v in pts]
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ units and sign

def test_offshore_baseline_sign_rule():
    # Distance is negative (offshore baseline); moving landward makes it more negative = positive retreat.
    assert X.retreat_from_distance([-50.0, -53.0, -49.5], -50.0).tolist() == [0.0, 3.0, -0.5]


def test_sign_rule_reproduces_the_publishers_net_shoreline_movement():
    """Independent check: end-to-end retreat equals -NSM (USGS DSAS, negative = erosion) for every salt-marsh transect."""
    d = X.load_intersects()
    nsm = pd.read_csv(X.DATA / "site_transect_rates.csv", dtype={"transect_id": str}).set_index("transect_id").NSM_m
    mem = X.membership(d)
    ids = set(mem.transect_id[mem.salt_marsh])
    s = d[d.transect_id.isin(ids)].sort_values("date").groupby("transect_id")
    retreat = -(s.distance_m_original.last() - s.distance_m_original.first())
    assert len(retreat) == len(ids) > 100
    assert float((retreat + nsm.reindex(retreat.index)).abs().max()) < 0.011       # NSM is published to 2 decimals


def test_an_onshore_baseline_stops_the_run():
    d = X.load_intersects().copy()
    d.loc[d.index[0], "distance_m_original"] = 5.0                                  # FIXTURE: positive distance
    site, tid = d.iloc[0].site, d.iloc[0].transect_id
    with pytest.raises(ValueError, match="onshore baseline"):
        X.site_frame(d, site, {tid})


def test_dates_and_elapsed_time():
    assert X.iso("07/01/1845") == "1845-07-01" and X.iso("3/17/2009") == "2009-03-17"
    assert X.years_between("1994-10-01", "2009-03-17") == pytest.approx(5281 / 365.25)
    assert X.spill_relation("1994-10-01", "2009-03-17", "1969-09-16") == "post_spill"
    assert X.spill_relation("1994-10-01", "2009-03-17", "2003-04-27") == "spans_spill"
    assert X.spill_relation("1982-07-01", "1994-10-01", "2003-04-27") == "pre_spill"


# ------------------------------------------------------------------ leakage, identical sets, exclusions

def test_local_rate_uses_no_information_after_the_cutoff():
    dates = ["2000-07-01", "2002-07-01", "2004-07-01", "2006-07-01"]
    f = _fixture_frame({"a": [0.0, 1.0, 2.0, 3.0], "b": [0.0, 1.0, 2.0, 3.0]}, dates)
    r1 = X.local_rate(f, "2004-07-01")
    g = f.copy()
    g.loc[g.d == "2006-07-01", "inc"] = 999.0                                       # only the future changes
    assert X.local_rate(g, "2004-07-01") == pytest.approx(r1)
    assert r1 == pytest.approx(2.0 / X.years_between("2000-07-01", "2004-07-01"), rel=1e-3)
    assert X.local_rate(f, "2000-07-01") is None                                    # one dated position only


def test_identical_set_scores_all_three_rules_on_the_same_units_and_two_survey_set_lacks_c():
    surveys = pd.DataFrame({"uncy_m": [1.0] * 3, "year_only": [False] * 3, "datum": ["HWL (proxy)"] * 3},
                           index=["2000-07-01", "2003-07-01", "2006-07-01"])
    # a: surveyed at all three dates; b: first surveyed at the 2003 cutoff (two-survey case for 2003 -> 2006)
    f = _fixture_frame({"a": [0.0, 3.0, 6.0], "b": [None, 0.0, 1.5]}, list(surveys.index))
    X.SITES["FIXTURE"] = ("fixture", "fixture spill", "1999-01-01", "fixture")
    try:
        rows = X.site_pairs(f, "FIXTURE", bj_rate=2.0, surveys=surveys)
    finally:
        del X.SITES["FIXTURE"]
    ident = [r for r in rows if r["set"] == "identical"]
    two = [r for r in rows if r["set"] == "two_survey"]
    assert [(r["cutoff"], r["target"], r["n_units"]) for r in ident] == [("2003-07-01", "2006-07-01", 1)]
    assert set(ident[0]["predictions"]) == {"A", "B", "C"}
    lead = X.years_between("2003-07-01", "2006-07-01")
    assert ident[0]["observed_m"] == pytest.approx(3.0)
    assert ident[0]["errors"]["A"] == pytest.approx(-3.0)
    assert ident[0]["errors"]["B"] == pytest.approx(2.0 * lead - 3.0)
    assert ident[0]["rates_m_per_yr"]["C"] == pytest.approx(3.0 / X.years_between("2000-07-01", "2003-07-01"), rel=1e-3)
    assert {(r["cutoff"], r["target"]) for r in two} == {("2000-07-01", "2003-07-01"), ("2000-07-01", "2006-07-01"),
                                                         ("2003-07-01", "2006-07-01")}
    assert all("C" not in r["predictions"] for r in two)
    assert [r["n_units"] for r in two if r["cutoff"] == "2003-07-01"] == [1]       # only b, whose origin is the cutoff


def test_leads_outside_the_frozen_range_are_not_scored():
    dates = ["1900-07-01", "1900-08-01", "1960-07-01"]                              # 0.08 yr and 60 yr leads
    surveys = pd.DataFrame({"uncy_m": [1.0] * 3, "year_only": [False] * 3, "datum": ["HWL (proxy)"] * 3}, index=dates)
    f = _fixture_frame({"a": [0.0, 0.1, 5.0]}, dates)
    X.SITES["FIXTURE"] = ("fixture", "s", "1800-01-01", "fixture")
    try:
        assert X.site_pairs(f, "FIXTURE", 2.0, surveys) == []
    finally:
        del X.SITES["FIXTURE"]


def test_salt_marsh_membership_inside_tolerance_and_outside():
    square = [{"rings": [[[0, 0], [100, 0], [100, 100], [0, 100], [0, 0]]]}]        # FIXTURE polygon (m)
    assert X.marsh_distance(50, 50, square) == 0.0
    assert X.marsh_distance(115, 50, square) == pytest.approx(15.0)                  # within the 20 m tolerance
    far = X.marsh_distance(150, 50, square)
    assert far == pytest.approx(50.0) and far > X.MARSH_TOL_M                         # HABITAT_INELIGIBLE
    holed = [{"rings": [[[0, 0], [100, 0], [100, 100], [0, 100], [0, 0]], [[40, 40], [60, 40], [60, 60], [40, 60], [40, 40]]]}]
    assert X.marsh_distance(50, 50, holed) == pytest.approx(10.0)                    # a hole is not marsh


def test_duplicate_transect_dates_stop_the_load(tmp_path, monkeypatch):
    d = pd.read_csv(X.DATA / "site_intersects.csv", dtype=str)
    dup = pd.concat([d, d.iloc[[0]]])                                                # FIXTURE: one duplicated row
    (tmp_path / "site_intersects.csv").write_text(dup.to_csv(index=False), encoding="utf-8")
    monkeypatch.setattr(X, "DATA", tmp_path)
    with pytest.raises(ValueError, match="DUPLICATE"):
        X.load_intersects()


# ------------------------------------------------------------------ frozen rate, protocol and the recorded results

def test_frozen_bay_jimmy_rate_is_checked(monkeypatch):
    assert X.bay_jimmy_rate() == pytest.approx(X.FROZEN_BJ_RATE, abs=1e-9)
    monkeypatch.setattr(X, "FROZEN_BJ_RATE", 2.0)
    with pytest.raises(RuntimeError, match="differs from the frozen"):
        X.bay_jimmy_rate()


def test_protocol_sections_1_to_8_are_unchanged_since_the_freeze():
    frozen = (ROOT / "results/intl_validation_iv2/protocol_IV-2.0_frozen.md").read_bytes()
    rec = (ROOT / "results/intl_validation_iv2/protocol_freeze.txt").read_text(encoding="utf-8")
    assert hashlib.sha256(frozen).hexdigest() in rec
    live = (ROOT / "docs/EXTERNAL_RETREAT_PROTOCOL.md").read_text(encoding="utf-8")
    assert live.replace("\r\n", "\n").startswith(frozen.decode("utf-8").replace("\r\n", "\n").rstrip("\n"))


def test_wild_harbor_headline_matches_a_hand_calculation(record):
    wh = [r for r in record["pairs"] if r["site"] == "WILD_HARBOR"]
    assert len(wh) == 1
    p = wh[0]
    assert (p["cutoff"], p["target"], p["set"], p["spill_relation"], p["n_units"]) == ("1994-10-01", "2009-03-17", "identical",
                                                                                      "post_spill", 2)
    lead = 5281 / 365.25
    assert p["predictions"]["B"] == pytest.approx(X.FROZEN_BJ_RATE * lead)
    assert p["errors"]["B"] == pytest.approx(X.FROZEN_BJ_RATE * lead - p["observed_m"])
    assert p["errors"]["A"] == pytest.approx(-p["observed_m"])
    assert "BEYOND_PRET1_LEADS" in p["flags"]
    g = record["groups"]["WILD_HARBOR|post_spill"]["identical_ABC"]["scores"]
    assert g["B"]["mae"] > g["A"]["mae"] + 2 * 5.1                                   # B worse beyond precision


def test_record_is_descriptive_and_counts_are_separate(record):
    assert record["operational_tolerance"].startswith("pending")
    assert set(record["counts"]) == {"spills", "sites", "units", "forecast_intervals"}
    assert record["counts"]["spills"] == 2 and record["counts"]["sites"] == 4
    for p in record["pairs"]:
        for k, v in p["errors"].items():
            assert v == pytest.approx(p["predictions"][k] - p["observed_m"])         # prediction minus observation
    assert "pass" not in json.dumps(record["groups"]).lower()


# ------------------------------------------------------------------ Addendum B.5 reporting (session IV-2.1)

def test_versus_persistence_reports_error_change_reversal_shift_and_combined_uncertainty():
    v = X.versus_persistence({"A": 0.0, "B": 10.0, "C": 1.0}, observed=4.0, u_cutoff=3.0, u_target=4.0)
    assert v["B"]["abs_error_change_m"] == pytest.approx(6.0 - 4.0)            # |10-4| - |0-4|: B further from the mapped change
    assert v["C"]["abs_error_change_m"] == pytest.approx(3.0 - 4.0)            # C closer, by 1 m
    assert v["B"]["reversal_shift_m"] == pytest.approx(abs(4.0 - 5.0))         # ranking flips if the truth were below 5 m
    assert v["C"]["reversal_shift_m"] == pytest.approx(abs(4.0 - 0.5))
    assert v["B"]["change_uncertainty_indep_m"] == pytest.approx(5.0)          # sqrt(3^2 + 4^2), independent errors assumed
    assert "A" not in v


def test_interval_table_has_one_row_per_interval_with_signed_and_absolute_errors(record):
    t = X.interval_table(record["pairs"])
    assert len(t) == sum(p["set"] == "identical" for p in record["pairs"]) == 5
    wh = next(r for r in t if r["site"] == "WILD_HARBOR")
    assert (wh["cutoff"], wh["target"], wh["n_transects"]) == ("1994-10-01", "2009-03-17", 2)
    assert wh["B_forecast_m"] == pytest.approx(31.71, abs=0.01) and wh["observed_m"] == pytest.approx(7.48, abs=0.01)
    assert wh["B_abs_error_change_vs_A_m"] == pytest.approx(24.23 - 7.48, abs=0.02)
    assert wh["C_abs_error_change_vs_A_m"] == pytest.approx(-0.23, abs=0.01)   # local fit 0.23 m closer than persistence
    assert (wh["C_surveys_used"], wh["C_first_survey"]) == (5, "1845-07-01") and wh["C_history_years"] == pytest.approx(149.2)
    for r in t:                                                                 # abs error = |signed error| for every rule
        for k in "ABC":
            assert r[f"{k}_abs_error_m"] == pytest.approx(abs(r[f"{k}_error_m"]))


def test_iv2_scores_are_unchanged_by_the_added_reporting(record):
    by = {(p["site"], p["spill_relation"]): p for p in record["pairs"] if p["set"] == "identical"}
    assert by[("WILD_HARBOR", "post_spill")]["errors"]["B"] == pytest.approx(24.23, abs=0.01)
    assert by[("RAM_ISLAND", "spans_spill")]["errors"]["B"] == pytest.approx(38.76, abs=0.01)
    assert by[("LONG_ISLAND", "pre_spill")]["errors"]["C"] == pytest.approx(-9.41, abs=0.01)


# ------------------------------------------------------------------ IV-2.1 qualification (Addendum B)

from validation import external_retreat_qualification as Q  # noqa: E402


def test_year_only_dates_span_the_calendar_year_and_exact_dates_do_not():
    assert Q.date_bounds("1982-07-01", True) == ("1982-01-01", "1982-12-31")
    assert Q.date_bounds("2009-03-17", False) == ("2009-03-17", "2009-03-17")


def test_lead_bounds_use_survey_dates_not_publication_years():
    lo, hi = Q.lead_bounds(("2009-03-17", "2009-03-17"), ("2013-11-16", "2013-12-31"))   # 2009 HWL -> CMGP lidar labelled 2013
    assert lo == pytest.approx(4.668, abs=1e-3) and hi == pytest.approx(4.791, abs=1e-3)
    assert Q.lead_status(lo, hi) == "LEAD_OUTSIDE_1_4"
    lo, hi = Q.lead_bounds(("2014-01-01", "2014-12-27"), ("2018-05-09", "2018-09-05"))   # 2014 -> 2018 straddles 4 years
    assert Q.lead_status(lo, hi) == "LEAD_UNRESOLVED"
    assert Q.lead_status(1.0, 4.0) == "OK" and Q.lead_status(0.5, 0.9) == "LEAD_OUTSIDE_1_4"


def test_feature_coverage_and_transect_rules():
    assert Q.feature_status("HWL_PROXY", "MHW_ELEVATION") == "FEATURE_CHANGE"
    assert Q.feature_status("HWL_PROXY", "HWL_PROXY") == "OK"
    assert Q.coverage_status(True, False, None) == "NOT_COVERED"
    assert Q.coverage_status(True, True, 0) == "NO_SHARED_TRANSECTS"
    assert Q.coverage_status(True, True, None) == "OK_PENDING_EXTRACTION"
    assert Q.transect_status("DSAS v4.3 (2013 update)", "DSAS v5.0 (2018 update)") == "TRANSECT_MISMATCH_REINTERSECT"
    ok_row = {"E1_lead": "OK", "E2_feature": "OK", "E3_coverage": "OK_PENDING_EXTRACTION",
              "E4_transects": "TRANSECT_MISMATCH_REINTERSECT"}
    assert Q.qualify(ok_row) == (True, [])                                   # remediable / pending statuses do not exclude
    assert Q.qualify({**ok_row, "E2_feature": "FEATURE_CHANGE"}) == (False, ["FEATURE_CHANGE"])


def test_no_matched_1_to_4_year_interval_qualifies_at_the_four_marshes():
    rec = Q.evaluate()
    assert rec["n_eligible"] == 0 and rec["eligible_sites"] == []
    c = rec["candidates"]
    assert {r["site"] for r in c} == set(Q.SITES)
    for r in c:                                                              # every post-2009 option fails on lead and feature
        if r["cutoff_edition"].startswith("2009-03-17"):
            assert "LEAD_OUTSIDE_1_4" in r["exclusions"] and "FEATURE_CHANGE" in r["exclusions"]
        if "2018" in r["target_edition"]:
            assert "NOT_COVERED" in r["exclusions"]                          # the 2018 lidar shoreline reaches none of them
    li = next(r for r in c if r["site"] == "LONG_ISLAND" and r["cutoff_edition"].startswith("1978"))
    assert li["shared_transects"] == 0 and li["E1_lead"] == "LEAD_UNRESOLVED"


def test_qualification_reads_no_shoreline_distance():
    src = (ROOT / "validation" / "external_retreat_qualification.py").read_text(encoding="utf-8")
    assert "distance_m_original" not in src and 'usecols=["site", "transect_id", "shoreline_date_original"]' in src


def test_addendum_b_is_unchanged_since_its_freeze():
    frozen = (ROOT / "results/intl_validation_iv2_1/addendum_B_freeze.txt").read_text(encoding="utf-8").split("SHA-256: ")[1].split()[0]
    block = Q.addendum_b_text((ROOT / "docs/EXTERNAL_RETREAT_PROTOCOL.md").read_text(encoding="utf-8"))
    assert block.startswith("## Addendum B (") and block.rstrip().endswith("have no documented oiling.")
    assert hashlib.sha256(block.encode("utf-8")).hexdigest() == frozen
