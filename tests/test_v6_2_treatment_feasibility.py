"""V6.2 Session 4 Task D: feasibility rules (counting, M1-M5 thresholds), the pre-specified meta-analysis function and the
reproducibility of the stored outputs. SYNTHETIC FIXTURES below are fixtures for logic tests only; they are not data and carry
no scientific meaning. Software tests only; they do not validate any treatment effect."""
from __future__ import annotations

import filecmp
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.shoreline_remediation import treatment_response as TRS

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "v6_2_treatment"


def _load():
    spec = importlib.util.spec_from_file_location("feas", ROOT / "scripts" / "v6_2_treatment_feasibility.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


F = _load()


def mk(group="g1", site="s1", arm="treated", tech="manual_removal", unit="u1", date="2012-01-01", value=10.0, endpoint="vegetation_cover_total",
       kind="primary_measurement", cgid=None, oiling="Heavy", phase="not_reported", detail="cover", unit_kind="plot", statistic="value",
       disp="not_reported", dval="", n="", source="zengel2022_meta_veg_ZengelB", verif="source_file_parsed", pah_def="", basis="", label="",
       habitat="salt marsh fixture"):
    r = {c: "" for c in TRS.COLUMNS}
    r.update(row_id=f"{group}|{arm}|{tech}|{unit}|{date}|{detail}|{endpoint}|{kind}|{pah_def}|{label}", evidence_kind=kind,
             verification_status=verif, source_id=source, independence_group=group, site=site, habitat=habitat, arm=arm,
             technique_code=(tech if arm == "treated" else ""), unit_kind=unit_kind, unit_id=unit, date=date, survey_label=label,
             comparator_group_id=cgid or f"c_{group}", oiling_initial=oiling, endpoint=endpoint, endpoint_detail=detail,
             unit_original="%", value_original=str(value), statistic=statistic, dispersion_type=disp, dispersion_value=dval,
             n_replicates=n, phase=phase, assignment="non_random_class", pah_sum_definition=pah_def, analytical_basis=basis,
             matrix="marsh_surface_soil" if endpoint == "sediment_pah" else "vegetation")
    return r


def study_rows(group, n_units=4, dates=("2012-01-01", "2013-01-01"), **kw):
    rows = []
    for d in dates:
        for i in range(n_units):
            rows.append(mk(group=group, site=f"site_{group}", arm="treated", unit=f"t{i}", date=d, value=20 + i, **kw))
            rows.append(mk(group=group, site=f"site_{group}", arm="untreated_control", unit=f"c{i}", date=d, value=10 + i, **kw))
    return rows


def cells_for(rows):
    return F.enumerate_cells(pd.DataFrame(rows))


def the_cell(cells, ctype="untreated_control"):
    c = cells[(cells["comparator_type"] == ctype) & (cells["technique"] == "manual_removal")]
    assert len(c) == 1
    return c.iloc[0]


# --- protocol integrity ---------------------------------------------------------------------------------------------
def test_protocol_digest_matches_freeze_record():
    assert F.check_protocol_digest() == (OUT / "feasibility_protocol_freeze.txt").read_text().split()[0]


def test_thresholds_are_the_frozen_values():
    assert (F.M3_MIN_STUDIES, F.M4_MIN_SITES, F.M4_MIN_UNITS_PER_ARM, F.M1_MIN_STUDIES_EFFECT) == (5, 3, 3, 2)
    text = (ROOT / "docs" / "V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md").read_text()
    assert "**at least 5 independent studies**" in text.lower() and "**at least 3 independent sites**" in text.lower()


# --- counting rules -------------------------------------------------------------------------------------------------
def test_ai_extracted_and_illustrative_never_count_strict():
    df = pd.DataFrame([mk(kind="ai_extracted", statistic="mean", disp="sd", dval="1", n="5", unit_kind="plot_group", source="lit:x",
                          verif="ai_extracted_owner_attested"),
                       mk(kind="illustrative_assumption", statistic="mean", disp="sd", dval="1", n="5", unit_kind="plot_group", source="s"),
                       mk(kind="primary_measurement")])
    strict = F.counts_under_protocol(df, include_ai=False).tolist()
    assert strict == [False, False, True]
    # what-if: a complete ai_extracted row would count; illustrative never
    assert F.counts_under_protocol(df, include_ai=True).tolist() == [True, False, True]


def test_ai_extracted_counts_once_owner_verified_and_complete():
    """Frozen protocol section 1: an ai_extracted row can count once verified by a human. v2: the owner's blanket attestation."""
    blanket = TRS.OWNER_BLANKET_VERIFICATION
    ai = dict(kind="ai_extracted", statistic="mean", disp="sd", dval="1", n="5", unit_kind="plot_group", source="lit:x")
    verified = mk(verif=blanket, **ai)
    incomplete = dict(mk(verif=blanket, **ai), dispersion_type="not_reported", dispersion_value="", row_id="i")
    unverified = dict(mk(verif="ai_extracted_owner_attested", **ai), row_id="u")
    abstract = dict(mk(verif="abstract_only_unverified", **ai), row_id="a")
    ill = dict(mk(kind="illustrative_assumption", verif=blanket, statistic="mean", disp="sd", dval="1", n="5", unit_kind="plot_group",
                  source="s"), row_id="ill")
    df = pd.DataFrame([verified, incomplete, unverified, abstract, ill])
    assert F.counts_under_protocol(df, include_ai=False).tolist() == [True, False, False, False, False]
    assert TRS.HUMAN_VERIFIED_STATUSES == (blanket,) and blanket == "owner_verified_blanket_2026-12-09"
    # verified Bay Jimmy AI rows join the Bay Jimmy group in the strict mode too (same plots never counted twice)
    bj = pd.DataFrame([mk(site="Bay Jimmy, Louisiana", group="lit:doi", verif=blanket, **ai)])
    assert F.effective_group(bj, False).iloc[0] == F.BAY_JIMMY_GROUP


def test_duplicate_report_of_a_plot_row_never_counts():
    a = mk(kind="primary_measurement", source="zengel2021_griidc_planting")
    dup = dict(a, row_id="dup", overlap_row_ids="x")
    s1 = mk(kind="literature_summary", statistic="mean", disp="se", dval="2", n="5", unit_kind="plot_group", source="zengel2015_S1_table",
            verif="transcribed_in_repo_unverified")
    s1 = dict(s1, overlap_row_ids="x")                                      # a group summary linked to plot rows still counts
    assert F.counts_under_protocol(pd.DataFrame([a, dup, s1])).tolist() == [True, False, True]
    assert "zengel2021_griidc_planting" in F.PRIMARY_STUDY_SOURCES


def test_literature_summary_needs_mean_dispersion_n_and_primary_source():
    ok = mk(kind="literature_summary", statistic="mean", disp="se", dval="2", n="5", unit_kind="plot_group", source="zengel2015_S1_table",
            verif="transcribed_in_repo_unverified")
    no_disp = dict(ok, dispersion_type="not_reported", dispersion_value="", row_id="b")
    no_n = dict(ok, n_replicates="", row_id="c")
    review = dict(ok, source_id="cite:some review", row_id="d")
    assert F.counts_under_protocol(pd.DataFrame([ok, no_disp, no_n, review])).tolist() == [True, False, False, False]


def test_derived_value_counts_only_when_parsed_from_primary_source():
    a = mk(kind="derived_value")
    b = dict(mk(kind="derived_value", verif="transcribed_in_repo_unverified"), row_id="x")
    assert F.counts_under_protocol(pd.DataFrame([a, b])).tolist() == [True, False]


def test_one_study_per_independence_group_and_same_plots_count_once():
    rows = study_rows("same") + study_rows("same", detail="cover")  # duplicate group rows, same plots
    c = the_cell(cells_for(rows))
    assert c["independent_studies"] == 1 and c["sites"] == 1


def test_ai_bay_jimmy_rows_are_merged_into_bay_jimmy_group_in_whatif():
    df = pd.DataFrame([mk(kind="ai_extracted", site="Bay Jimmy, Louisiana", group="lit:doi", statistic="mean", disp="sd", dval="1", n="5",
                          unit_kind="plot_group", source="lit:x")])
    assert F.effective_group(df, True).iloc[0] == F.BAY_JIMMY_GROUP
    assert F.effective_group(df, False).iloc[0] == "lit:doi"


def test_pah_definitions_matrices_and_bases_are_never_pooled():
    rows = []
    for g, (d, b) in {"a": ("16 PAH", "dry weight"), "b": ("43 PAH", "dry weight"), "c": ("16 PAH", "TOC normalised")}.items():
        rows += study_rows(g, endpoint="sediment_pah", pah_def=d, basis=b, detail="tPAH")
    c = cells_for(rows)
    c = c[(c["comparator_type"] == "untreated_control")]
    assert len(c) == 3 and (c["independent_studies"] == 1).all()
    assert c["studies_upper_bound_ignoring_endpoint_detail"].max() == 1


def test_different_endpoint_details_and_comparator_types_are_separate_cells():
    rows = study_rows("g", detail="d1") + study_rows("g", detail="d2")
    rows += [mk(group="g", arm="unoiled_reference", unit="r1", date="2012-01-01", detail="d1", cgid="ref")]
    c = cells_for(rows)
    assert set(c["endpoint_detail"]) == {"d1", "d2"} and set(c["comparator_type"]) == {"untreated_control", "unoiled_reference"}


def test_uncatalogued_technique_gets_explicit_label():
    assert F.technique_label("fixture_code_not_in_catalogue", "").startswith("not_in_catalogue:")
    assert F.technique_label("", "") == "technique_not_reported"
    assert F.technique_label("manual_removal", "") == "manual_removal"


# --- M1-M5 thresholds on synthetic fixtures ---------------------------------------------------------------------------
def test_m3_needs_five_studies_each_meeting_m2():
    for n_studies, expect in ((4, "fail"), (5, "pass")):
        rows = [r for i in range(n_studies) for r in study_rows(f"g{i}")]
        c = the_cell(cells_for(rows))
        assert c["independent_studies"] == n_studies and c["n_studies_meeting_m2"] == n_studies
        assert c["m3"] == expect
        if expect == "fail":
            assert "needs 1 more independent studies" in c["shortfall_m3"]


def test_m3_is_not_met_by_retreat_which_is_not_ratio_scale():
    rows = [r for i in range(6) for r in study_rows(f"g{i}", endpoint="cumulative_shoreline_retreat", detail="retreat")]
    c = the_cell(cells_for(rows))
    assert c["m2"] == "fail" and c["m3"] == "fail" and "ratio-scale" in c["shortfall_m2"]


def test_m1_descriptive_with_one_study_and_effect_with_two():
    one = the_cell(cells_for(study_rows("g0")))
    assert one["m1"] == "pass_descriptive_only"
    two = the_cell(cells_for(study_rows("g0") + study_rows("g1")))
    assert two["m1"] == "pass_effect"


def test_m1_fails_without_exact_shared_dates_or_oiling():
    year_only = [mk(group="g", arm=a, unit=f"{a}{i}", date="", label="2012", value=10 + i) for a in ("treated", "untreated_control") for i in range(3)]
    c = the_cell(cells_for(year_only))
    assert c["m1"] == "fail" and c["m1_year_labels_accepted_studies"] == 1 and "exact date" in c["shortfall_m1"]
    no_oil = [dict(r, oiling_initial="") for r in study_rows("g")]
    assert the_cell(cells_for(no_oil))["m1"] == "fail"


def test_unoiled_reference_is_not_a_treatment_control():
    rows = [mk(group="g", arm="treated", unit="t1"), mk(group="g", arm="unoiled_reference", unit="r1", cgid="ref")]
    c = cells_for(rows)
    c = c[c["comparator_type"] == "unoiled_reference"].iloc[0]
    assert c["m1"] == "fail" and c["m2"] == "fail"


def test_m2_needs_dispersion_and_n_in_both_arms():
    rows = [mk(group="g", arm=a, unit=a, value=10 + (a == "treated")) for a in ("treated", "untreated_control")]  # one unit per arm
    assert the_cell(cells_for(rows))["m2"] == "fail"
    assert the_cell(cells_for(study_rows("g")))["m2"] == "pass"


def test_m4_needs_three_sites_with_three_units_per_arm_and_repeats():
    ok = [r for i in range(3) for r in study_rows(f"g{i}", n_units=3)]
    assert the_cell(cells_for(ok))["m4"] == "pass"
    few_units = [r for i in range(3) for r in study_rows(f"g{i}", n_units=2)]
    assert the_cell(cells_for(few_units))["m4"] == "fail"
    one_survey = [r for i in range(3) for r in study_rows(f"g{i}", n_units=3, dates=("2012-01-01",))]
    assert the_cell(cells_for(one_survey))["m4"] == "fail"
    two_sites = [r for i in range(2) for r in study_rows(f"g{i}", n_units=3)]
    c = the_cell(cells_for(two_sites))
    assert c["m4"] == "fail" and "needs 1 more independent sites" in c["shortfall_m4"]


def test_m5_needs_pre_and_post_on_both_arms_on_shared_dates():
    rows = []
    for ph, d in (("pre_treatment", "2011-01-01"), ("post_treatment", "2012-01-01")):
        for i in range(3):
            rows.append(mk(group="g", arm="treated", unit=f"t{i}", date=d, phase=ph, value=10 + i))
            rows.append(mk(group="g", arm="untreated_control", unit=f"c{i}", date=d, phase=ph, value=9 + i))
    assert the_cell(cells_for(rows))["m5"] == "pass_descriptive_only"      # one site: descriptive only
    assert the_cell(cells_for(study_rows("g")))["m5"] == "fail"            # phase not reported
    two = rows + [dict(r, independence_group="h", site="h", comparator_group_id="c_h", row_id=r["row_id"] + "h") for r in rows]
    assert the_cell(cells_for(two))["m5"] == "pass_inference"


def test_selection_flag_is_conservative():
    assert selection(["random"]) == "random"
    assert selection(["random_within_class"]) == "random"
    assert "confounded by selection" in selection(["non_random_class"])
    assert "not reported" in selection(["not_reported"])
    assert "confounded by selection" in selection(["random", "non_random_class"])


def selection(vals):
    return F.selection_label(";".join(vals))


def test_shared_control_is_reported():
    rows = study_rows("g", tech="manual_removal") + [r for r in study_rows("g", tech="mechanical_removal") if r["arm"] == "treated"]
    c = cells_for(rows)
    c = c[(c["technique"] == "manual_removal") & (c["comparator_type"] == "untreated_control")].iloc[0]
    assert c["shared_control_k_max"] == 2


# --- the pre-specified analysis function (synthetic numbers) ------------------------------------------------------------
def test_reml_hksj_on_homogeneous_effects_has_zero_tau2():
    y = np.array([0.50, 0.50, 0.50, 0.50, 0.50])
    v = np.array([0.04, 0.05, 0.06, 0.05, 0.04])
    r = F.random_effects_hksj(y, v)
    assert r["tau2"] == pytest.approx(0.0, abs=1e-8) and r["mu"] == pytest.approx(0.5)


def test_reml_tau2_recovers_known_heterogeneity_order_of_magnitude():
    rng = np.random.default_rng(0)
    y = rng.normal(0.3, 0.5, 400)
    v = np.full(400, 0.01)
    assert F.reml_tau2(y, v) == pytest.approx(0.25, rel=0.2)


def test_hksj_interval_formula_and_prediction_interval_wider():
    from scipy import stats
    y = np.array([0.1, 0.4, 0.9, 0.2, 0.6])
    v = np.array([0.05, 0.04, 0.06, 0.05, 0.07])
    r = F.random_effects_hksj(y, v)
    w = 1 / (v + r["tau2"])
    mu = (w * y).sum() / w.sum()
    se = math.sqrt((w * (y - mu) ** 2).sum() / (4 * w.sum()))
    assert r["se_hksj"] == pytest.approx(se)
    assert r["ci95"][1] - r["ci95"][0] == pytest.approx(2 * stats.t.ppf(0.975, 4) * se)
    assert (r["pi95"][1] - r["pi95"][0]) > (r["ci95"][1] - r["ci95"][0])
    with pytest.raises(ValueError):
        F.random_effects_hksj([0.1, 0.2], [0.1, 0.1])


def test_lrr_effect_splits_shared_control_n():
    y1, v1 = F.lrr_effect(20, 4, 5, 10, 2, 5, n_c_share=1)
    y2, v2 = F.lrr_effect(20, 4, 5, 10, 2, 5, n_c_share=2)
    assert y1 == y2 == pytest.approx(math.log(2)) and v2 > v1


# --- stored outputs -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("version,sfx", [("v1", ""), ("v2", "_v2")])
def test_script_output_is_reproducible(tmp_path, version, sfx):
    a, b = tmp_path / "a", tmp_path / "b"
    F.main(a, version)
    F.main(b, version)
    for name in (f"feasibility_matrix{sfx}.csv", f"feasibility_summary{sfx}.json", f"bay_jimmy_descriptive{sfx}.csv"):
        assert filecmp.cmp(a / name, b / name, shallow=False)
        assert filecmp.cmp(a / name, OUT / name, shallow=False)


def test_v1_result_is_the_session4_record():
    s = json.loads((OUT / "feasibility_summary.json").read_text())
    assert s["m3_cells"] == 0 and s["m4_cells"] == 0 and s["exploratory_analysis_run"] is False
    assert s["max_independent_studies_any_cell"] == 1 and s["max_independent_studies_any_cell_if_ai_verified"] == 2
    assert s["rows_counted_strict"] == 1304 and s["n_cells"] == 121 and s["table_rows"] == 1404
    assert set(s["input_sha256"]) >= {"results/v6_2_treatment/treatment_response_v1.csv"}


def test_v2_changes_only_where_expected_and_no_analysis_runs():
    v1 = pd.read_csv(OUT / "feasibility_matrix.csv", dtype=str, keep_default_na=False)
    v2 = pd.read_csv(OUT / "feasibility_matrix_v2.csv", dtype=str, keep_default_na=False)
    key = ["habitat", "endpoint", "endpoint_detail", "matrix", "depth_cm_top", "depth_cm_bottom", "pah_sum_definition",
           "analytical_basis", "unit_original", "technique", "comparator_type"]
    mm = v1.merge(v2, on=key, how="outer", suffixes=("_1", "_2"), indicator=True)
    assert (mm["_merge"] != "left_only").all() and (mm["_merge"] == "right_only").sum() == 19      # all v1 cells persist
    both = mm[mm["_merge"] == "both"]
    for m in ("m1", "m2", "m3", "m4", "m5"):                         # no protocol method result changes for any v1 cell
        assert (both[m + "_1"] == both[m + "_2"]).all()
    prot = v2[v2["endpoint_in_protocol"] == "True"]
    assert not (prot["independent_studies"].astype(int) > 1).any()   # Zengel 2021 adds the same plots, not a second study
    s = json.loads((OUT / "feasibility_summary_v2.json").read_text())
    assert s["table_version"] == "v2" and s["protocol_digest_sha256"] == F.sha256_file(F.PROTOCOL)
    assert s["m3_cells"] == 0 and s["m4_cells"] == 0 and s["exploratory_analysis_run"] is False
    assert s["max_independent_studies_any_cell"] == 2 and s["rows_counted_strict"] == s["rows_counted_if_ai_verified"] == 1638
    assert not (v2["m3"] == "pass").any() and not (v2["m4"] == "pass").any()
    assert set(s["input_sha256"]) >= {"results/v6_2_treatment/treatment_response_v2.csv"}


def test_real_table_result_matches_protocol_branch():
    s = json.loads((OUT / "feasibility_summary.json").read_text())
    assert s["protocol_digest_sha256"] == F.sha256_file(F.PROTOCOL)
    assert s["m3_cells"] == 0 and s["m4_cells"] == 0 and s["exploratory_analysis_run"] is False
    assert s["max_independent_studies_any_cell"] == 1
    assert set(s["input_sha256"]) >= {"results/v6_2_treatment/treatment_response_v1.csv"}
    m = pd.read_csv(OUT / "feasibility_matrix.csv", dtype=str, keep_default_na=False)
    assert not (m["m3"] == "pass").any() and not (m["m4"] == "pass").any()
    assert not (m["ai_extracted_rows_present"].astype(int) > m["rows_in_cell"].astype(int)).any()
    # PAH cells carry their definition, matrix and basis; none are pooled
    pah = m[m["endpoint"] == "sediment_pah"]
    assert (pah["pah_sum_definition"] != "").all()


def test_descriptive_table_has_no_inference_and_traces_to_table_rows():
    d = pd.read_csv(OUT / "bay_jimmy_descriptive_v2.csv", dtype=str, keep_default_na=False)
    assert not any(c for c in d.columns if any(w in c.lower() for w in ("p_value", "pvalue", "ci", "interval", "effect", "sd", "se")) and c != "status")
    assert (d["label"] == "descriptive, one site, not an effect estimate").all()
    ids = set(pd.read_csv(F.TABLE, dtype=str, keep_default_na=False)["row_id"])
    obs = d[d["status"] == "observed"]
    assert len(obs) and all(set(r.split(";")) <= ids for r in obs["row_ids"])
    ni = d[d["status"] == "not_observed"]
    assert len(ni) and (ni["technique"] == "mechanical_removal").all() and (ni["arm_mean"] == "").all()
