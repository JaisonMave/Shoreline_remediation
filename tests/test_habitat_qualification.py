"""V6.2 habitat qualification gate, HQ-1.0 reference builder and metrics (software tests, not validation)."""
from __future__ import annotations

import dataclasses
import math

import numpy as np
import pandas as pd
import pytest
from shapely.geometry import box

from src.shoreline_remediation import habitat_qualification as hq
from validation import v6_2_habitat_evaluation as ev
from validation import v6_2_habitat_reference as ref

GOOD = {"gtm_share_land": 0.9, "jrc_occ_mean": 40.0, "wc_built": 0.0, "wc_crop": 0.0, "jrc_water_share": 0.3,
        "s2_water_share": 0.3, "water_open_connected_share": 1.0, "water_small_isolated_share": 0.0,
        "jrc_seasonal_share": 0.1, "jrc_new_water_share": 0.0, "marsh_water_contact_px": 5,
        "marsh_s2water_contact_px": 3, "s2_ndvi_marsh_median": 0.5}


def q(**kw):
    return hq.qualify_external({**GOOD, **kw})


# ---------------------------------------------------------------- categories and reasons

def test_clean_marsh_edge_is_qualified_with_supporting_reasons():
    r = q()
    assert r.category == hq.QUALIFIED
    assert {"TM_MAJORITY", "OPEN_TIDAL_WATER", "MARSH_WATER_CONTACT", "VEGETATED"} <= set(r.reasons)


@pytest.mark.parametrize("missing,code", [("gtm_share_land", "MISSING_TIDAL_MARSH_MAP"),
                                          ("wc_built", "MISSING_WORLDCOVER"),
                                          ("jrc_occ_mean", "MISSING_SURFACE_WATER")])
def test_blocking_missing_input_gives_insufficient_data(missing, code):
    r = q(**{missing: float("nan")})
    assert r.category == hq.INSUFFICIENT and code in r.reasons


def test_missing_sentinel2_is_not_blocking_but_withholds_qualified():
    r = q(s2_ndvi_marsh_median=float("nan"), s2_ndvi_land_median=float("nan"))
    assert r.category == hq.PROBABLE and "MISSING_SENTINEL2" in r.reasons


@pytest.mark.parametrize("kw,code", [({"gtm_share_land": 0.05}, "NO_TIDAL_MARSH"),
                                     ({"wc_built": 0.4}, "BUILT_OR_CROP"),
                                     ({"water_small_isolated_share": 0.9}, "ISOLATED_WATER"),
                                     ({"jrc_water_share": 0.0, "s2_water_share": 0.0}, "NO_WATER")])
def test_ruling_out_evidence_gives_non_marsh(kw, code):
    r = q(**kw)
    assert r.category == hq.NON_MARSH and code in r.reasons


@pytest.mark.parametrize("kw,code", [({"gtm_share_land": 0.35}, "TM_PARTIAL"),
                                     ({"wc_built": 0.15}, "SOME_BUILT_OR_CROP"),
                                     ({"marsh_water_contact_px": 0, "marsh_s2water_contact_px": 0},
                                      "NO_MARSH_WATER_CONTACT"),
                                     ({"s2_ndvi_marsh_median": 0.2}, "WEAK_VEGETATION"),
                                     ({"water_open_connected_share": 0.2}, "PARTLY_ISOLATED_WATER")])
def test_uncertain_evidence_gives_probable(kw, code):
    r = q(**kw)
    assert r.category == hq.PROBABLE and code in r.reasons


def test_seasonal_threshold_is_a_cell_majority():
    assert hq.RULES.seasonal_max == 0.5
    assert "SEASONAL_WATER" not in q(jrc_seasonal_share=0.45).reasons
    r = q(jrc_seasonal_share=0.4, jrc_new_water_share=0.1)
    assert "SEASONAL_WATER" in r.reasons and r.category == hq.PROBABLE


def test_every_reason_code_is_documented_and_categories_have_text():
    for code in q().reasons + q(gtm_share_land=float("nan")).reasons:
        assert code in hq.REASONS
    assert set(hq.CATEGORY_TEXT) == {hq.QUALIFIED, hq.PROBABLE, hq.NON_MARSH, hq.INSUFFICIENT}
    assert set(hq.BLOCKING_MISSING) <= set(hq.REASONS) and "MISSING_SENTINEL2" not in hq.BLOCKING_MISSING


def test_no_probability_score_is_emitted():
    d = q().to_dict()
    assert set(d) == {"habitat_category", "habitat_label", "reason_codes", "sources"}
    assert not any("prob" in k and k != "habitat_category" for k in d)


def test_rules_digest_is_stable_and_sensitive():
    assert hq.Rules().digest() == hq.RULES.digest()
    assert dataclasses.replace(hq.RULES, seasonal_max=0.3).digest() != hq.RULES.digest()


def test_texas_edge_band_and_missing_land_share():
    assert hq.qualify_texas({"prefeature_eligible": True, "land_fraction_2012": 0.5}).category == hq.QUALIFIED
    r = hq.qualify_texas({"prefeature_eligible": True, "land_fraction_2012": 0.95})
    assert r.category == hq.PROBABLE and "EDGE_BAND_OUTSIDE" in r.reasons
    assert hq.qualify_texas({"prefeature_eligible": True}).category == hq.INSUFFICIENT
    assert hq.qualify_texas({"prefeature_eligible": False, "land_fraction_2012": 0.5}).category == hq.NON_MARSH


def test_louisiana_esi():
    assert hq.qualify_louisiana({"esi_main": "10A", "status": "in_scope"}).category == hq.QUALIFIED
    assert hq.qualify_louisiana({"esi_main": "8B", "status": "in_scope"}).category == hq.NON_MARSH
    assert hq.qualify_louisiana({"esi_main": ""}).category == hq.INSUFFICIENT


def test_input_quality_and_applicability_gate():
    row = {"water_1km_t0": 0.5, "water_250m_t0": 0.4, "fetch_mean_m": 900, "pre_rate": -0.2,
           "n_scenes_A": 12, "n_scenes_B": 3}
    iq = hq.input_quality(row, "external")
    assert iq["input_grade"] == "uncertain" and "OTHER_SENSOR" in iq["input_reasons"] and "FEW_SCENES" in iq["input_reasons"]
    assert hq.input_quality({**row, "pre_rate": None}, "external")["input_grade"] == "missing"
    a = hq.applicability(q(), iq)
    assert a["forecast_allowed"] and a["caution"]
    assert not hq.applicability(q(gtm_share_land=0.05), iq)["forecast_allowed"]
    assert not hq.applicability(q(), {"input_grade": "missing"})["forecast_allowed"]


def test_qualify_frame_on_real_evidence_if_present():
    e = hq.load_evidence()
    if e.empty:
        pytest.skip("habitat_evidence.csv not built")
    out = hq.qualify_frame(e, "external")
    assert len(out) == len(e) == 259
    assert out.habitat_category.isin([hq.QUALIFIED, hq.PROBABLE, hq.NON_MARSH, hq.INSUFFICIENT]).all()


# ---------------------------------------------------------------- reference builder

@pytest.mark.parametrize("code,cls", [("E2EM1P", "marsh"), ("E2EM1Pd", "marsh"), ("E2EM1Ph", "other"),
                                      ("E2EM1Px", "other"), ("E2EM1P/E2USN", "marsh"), ("E1UBL", "tidal"),
                                      ("E2USN", "tidal"), ("M2USN", "tidal"), ("PEM1C", "other"), ("", "other")])
def test_nwi_code_map(code, cls):
    assert ref.nwi_class(code) == cls


def test_nwi_label_edge_no_edge_and_not_marsh():
    cell = box(0, 0, 100, 100)
    edge = ref.nwi_label(cell, [("E2EM1P", box(-30, -30, 60, 130)), ("E1UBL", box(60, -30, 130, 130))])
    assert edge["ref_label"] == "REF_EDGE" and edge["ref_contact"] and edge["ref_marsh_share"] == 0.6
    inland = ref.nwi_label(cell, [("E2EM1P", box(-30, -30, 130, 130))])
    assert inland["ref_label"] == "REF_MARSH_NO_EDGE"
    water = ref.nwi_label(cell, [("E1UBL", box(-30, -30, 130, 130))])
    assert water["ref_label"] == "REF_NOT_MARSH" and water["ref_not_marsh_type"] == "tidal_open_or_unvegetated"
    assert ref.nwi_label(cell, [])["ref_not_marsh_type"] == "unmapped"
    far = ref.nwi_label(cell, [("E2EM1P", box(0, 0, 40, 100)), ("E1UBL", box(50, 0, 100, 100))])
    assert not far["ref_contact"] and far["ref_label"] == "REF_MARSH_NO_EDGE"


def test_split_is_deterministic_with_guard_points():
    pts = pd.DataFrame({"point_id": [f"p{i}" for i in range(60)], "location_id": "L",
                        "ix": np.repeat(np.arange(0, 120, 20), 10), "iy": np.tile(np.arange(0, 100, 10), 6)})
    a, b = ref.make_split(pts), ref.make_split(pts)
    pd.testing.assert_frame_equal(a, b)
    assert set(a.set) <= {"development", "evaluation", "guard"} and (a.set == "development").any()
    assert a.groupby("block").set.apply(lambda s: s.isin(["evaluation", "guard"]).all() or (s == "development").all()).all()


def test_split_file_matches_frozen_rule_if_present():
    path = ref.EVAL_DIR / "split.csv"
    if not path.exists():
        pytest.skip("split.csv not built")
    pts = pd.read_csv(ref.POINTS, dtype={"point_id": str, "location_id": str, "cell_id": str})
    pd.testing.assert_frame_equal(ref.make_split(pts).reset_index(drop=True),
                                  pd.read_csv(path, dtype={"point_id": str, "location_id": str}))


def test_freezes_refuse_when_missing_or_changed(tmp_path, monkeypatch):
    monkeypatch.setattr(ref, "ROOT", tmp_path)
    monkeypatch.setattr(ref, "RULES_FREEZE", tmp_path / "rules_freeze.txt")
    with pytest.raises(SystemExit):
        ref.verify_rules_freeze()
    (tmp_path / "x.md").write_text("a\n")
    (tmp_path / "rules_freeze.txt").write_text("file x.md " + "0" * 64 + "\n")
    with pytest.raises(SystemExit):
        ref.verify_rules_freeze()
    monkeypatch.setattr(ref, "FREEZE", tmp_path / "missing.txt")
    with pytest.raises(SystemExit):
        ref.verify_protocol_freeze()


def test_protocol_freeze_verifies_if_present():
    if not ref.FREEZE.exists():
        pytest.skip("protocol not frozen")
    assert ref.verify_protocol_freeze().startswith("b29288ea")


# ---------------------------------------------------------------- metrics

def test_wilson_interval_known_values():
    lo, hi = ev.wilson(8, 10)
    assert lo == pytest.approx(0.4902, abs=1e-3) and hi == pytest.approx(0.9433, abs=1e-3)
    assert all(math.isnan(x) for x in ev.wilson(0, 0))
    assert ev.wilson(10, 10)[1] == 1.0


def _toy(n_blocks=10, per=3, edge_every=4):
    rows = []
    for b in range(n_blocks):
        for i in range(per):
            k = b * per + i
            rows.append({"point_id": str(k), "location_id": "L", "block": f"b{b}", "P0": True,
                         "P1": k % 2 == 0, "ref_label": "REF_NOT_MARSH" if k % edge_every == 0 else "REF_EDGE",
                         "ref_not_marsh_type": "unmapped"})
    return pd.DataFrame(rows)


def test_block_bootstrap_is_seeded():
    d = _toy()
    a = ev.block_bootstrap(d, lambda s: ev._prec(s, "P1"), n_boot=200)
    b = ev.block_bootstrap(d, lambda s: ev._prec(s, "P1"), n_boot=200)
    assert a == b and a["dropped"] == 0 and a["ci"][0] <= a["ci"][1]


def test_verdict_rules():
    d = _toy(n_blocks=12, per=3, edge_every=1000)          # all REF_EDGE except point 0
    m = ev.summarise(d, "P0")
    assert ev.verdict(m, {"precision": 0.9}) == "target met against the NWI-derived reference"
    assert ev.verdict(m, None) == "consistent with the target, not demonstrated"
    assert ev.verdict(m, {"precision": 0.5}) == "consistent with the target, not demonstrated"
    few = ev.summarise(d.iloc[:12], "P0")
    assert ev.verdict(few, {"precision": 1.0}) == "too few to judge"
    bad = ev.summarise(_toy(n_blocks=12, per=3, edge_every=2), "P0")
    assert ev.verdict(bad, {"precision": 1.0}) == "not met"


def test_louisiana_section9_sample_is_seeded_in_scope_10a():
    from validation import v6_2_louisiana_nwi_sample as las
    a, b = las.sample(), las.sample()
    assert len(a) == ref.LA_N and a.index.equals(b.index)
    assert (a.status == "in_scope").all() and a.esi_main.astype(str).str.upper().str.startswith("10A").all()
