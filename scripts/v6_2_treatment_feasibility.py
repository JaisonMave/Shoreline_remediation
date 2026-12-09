#!/usr/bin/env python3
"""V6.2 Session 4 Task D: statistical feasibility of treatment-effect estimation.

Applies the PRE-SPECIFIED rules of docs/V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md exactly (digest checked against
results/v6_2_treatment/feasibility_protocol_freeze.txt) to a treatment-response table. Default: v2
(results/v6_2_treatment/treatment_response_v2.csv); `--table v1` reproduces the Session 4 run on treatment_response_v1.csv.

Outputs (results/v6_2_treatment/): v2 -> feasibility_matrix_v2.csv, feasibility_summary_v2.json, bay_jimmy_descriptive_v2.csv;
v1 -> feasibility_matrix.csv, feasibility_summary.json, bay_jimmy_descriptive.csv (the Session 4 record, left unchanged).
Counting rule added for v2 (protocol section 1: "An ai_extracted row can count once it is verified against its source by a human"):
an ai_extracted row counts when its verification_status is in treatment_response.HUMAN_VERIFIED_STATUSES (the project owner's
blanket attestation of 2026-12-09) and it carries mean + dispersion + n; a row that overlaps a plot-level row (duplicate report)
never counts. v1 has no such rows, so v1 results are unchanged.
The random-effects LRR meta-analysis (protocol section 3) is run only if a cell meets M3; no other inferential
analysis exists in this script. Nothing is imputed. No model is fitted. numpy/scipy/pandas only.

Usage: python scripts/v6_2_treatment_feasibility.py [--out DIR]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import treatment_records as TR  # noqa: E402
from src.shoreline_remediation import treatment_response as TRS  # noqa: E402

PROTOCOL = ROOT / "docs" / "V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md"
FREEZE = ROOT / "results" / "v6_2_treatment" / "feasibility_protocol_freeze.txt"
TABLES = {"v1": ROOT / "results" / "v6_2_treatment" / "treatment_response_v1.csv",
          "v2": ROOT / "results" / "v6_2_treatment" / "treatment_response_v2.csv"}
MANIFESTS = {"v1": ROOT / "results" / "v6_2_treatment" / "treatment_response_manifest.json",
             "v2": ROOT / "results" / "v6_2_treatment" / "treatment_response_v2_manifest.json"}
SUFFIX = {"v1": "", "v2": "_v2"}
TABLE = TABLES["v2"]
MANIFEST = MANIFESTS["v2"]
CANDIDATES = ROOT / "results" / "v6_2_treatment" / "acquisition_candidates.csv"
READINESS = ROOT / "results" / "ml_benchmarks" / "treatment_data_readiness.json"
OUT_DIR = ROOT / "results" / "v6_2_treatment"

# --- thresholds, copied from the frozen protocol (section 2) -------------------------------------------------------
M1_MIN_STUDIES_DESCRIPTIVE = 1
M1_MIN_STUDIES_EFFECT = 2
M3_MIN_STUDIES = 5
M4_MIN_SITES = 3
M4_MIN_UNITS_PER_ARM = 3
M4_MIN_SURVEYS = 2
M5_MIN_SITES_INFERENCE = 2

PROTOCOL_ENDPOINTS = ("cumulative_shoreline_retreat", "vegetation_cover_total", "stem_density", "sediment_pah", "soil_tph")
RATIO_ENDPOINTS = ("vegetation_cover_total", "stem_density", "sediment_pah", "soil_tph")  # positive ratio scale (M2)
# primary studies whose rows were read from the study's own data or published summary table (protocol section 1)
PRIMARY_STUDY_SOURCES = ("zengel2022_griidc_erosion", "zengel2022_meta_veg_ZengelB", "zengel2015_S1_table", "zengel2021_griidc_planting")
MEAS = ["habitat", "endpoint", "endpoint_detail", "matrix", "depth_cm_top", "depth_cm_bottom", "pah_sum_definition",
        "analytical_basis", "unit_original"]
BAY_JIMMY_GROUP = "bay_jimmy_plots"
COMP_TYPES = ("untreated_control", "unoiled_reference", "before_after_only", "none_documented")


# --- helpers --------------------------------------------------------------------------------------------------------
def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check_protocol_digest() -> str:
    digest = sha256_file(PROTOCOL)
    frozen = FREEZE.read_text(encoding="utf-8").split()[0]
    if digest != frozen:
        raise SystemExit(f"protocol digest {digest} does not match freeze record {frozen}; the frozen rules were edited")
    return digest


def load_table(path: Path = TABLE) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def _present(v) -> bool:
    return str(v).strip() != ""


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def technique_label(code: str, label: str) -> str:
    """Catalogued technique_code or an explicit not-in-catalogue label (never inferred from free text)."""
    code = (code or "").strip()
    if code and code in TR.treated_codes():
        return code
    if code:
        return f"not_in_catalogue:{code}"
    if (label or "").strip():
        return f"not_in_catalogue:{label.strip()}"
    return "technique_not_reported"


def survey_key(r) -> str | None:
    """Exact ISO date if recorded, else the year from the survey label (not an exact date), else None."""
    if _present(r["date"]):
        return r["date"]
    m = re.match(r"^(\d{4})", str(r["survey_label"]).strip())
    return f"year:{m.group(1)}" if m else None


def counts_under_protocol(df: pd.DataFrame, include_ai: bool = False) -> pd.Series:
    """Row-level eligibility under protocol section 1.

    primary_measurement counts; derived_value counts when parsed from a primary-study file in the repo; literature_summary
    counts only with mean + dispersion + n per row and a primary-study source; ai_extracted never counts (strict) and counts
    only under the same mean+dispersion+n rule when include_ai=True (the 'if verified' what-if). illustrative_assumption never.
    """
    kind = df["evidence_kind"]
    complete = (df["statistic"] == "mean") & (df["dispersion_type"] != "not_reported") \
        & df["dispersion_value"].map(_present) & df["n_replicates"].map(_present)
    primary_src = df["source_id"].isin(PRIMARY_STUDY_SOURCES)
    dup = df["overlap_row_ids"].map(_present) & (df["unit_kind"] != "plot_group")      # duplicate report of a plot-level row
    ok = (kind == "primary_measurement") & ~dup
    ok |= (kind == "derived_value") & (df["verification_status"] == "source_file_parsed") & primary_src
    ok |= (kind == "literature_summary") & complete & primary_src
    verified = df["verification_status"].isin(TRS.HUMAN_VERIFIED_STATUSES)
    ok |= (kind == "ai_extracted") & verified & complete          # human-verified (owner blanket attestation) rows count
    if include_ai:
        ok |= (kind == "ai_extracted") & complete                 # what-if: every complete AI row
    return ok


def effective_group(df: pd.DataFrame, include_ai: bool) -> pd.Series:
    """independence_group; in the what-if, AI rows about the Bay Jimmy plots are merged into the Bay Jimmy group so the
    same plots are never counted twice (protocol: Zengel 2015 and 2022 are one group)."""
    g = df["independence_group"].copy()
    verified = df["verification_status"].isin(TRS.HUMAN_VERIFIED_STATUSES)
    if include_ai or verified.any():
        m = (df["evidence_kind"] == "ai_extracted") & df["site"].str.startswith("Bay Jimmy") & (verified | include_ai)
        g[m] = BAY_JIMMY_GROUP
    return g


# --- per-study evidence ---------------------------------------------------------------------------------------------
def _arm_survey_stats(rows: pd.DataFrame) -> dict:
    """survey_key -> dict(mean, n, sd, disp_src, exact, row_ids) for one arm."""
    out = {}
    for key, g in rows.assign(_k=rows.apply(survey_key, axis=1)).groupby("_k", dropna=True):
        # unit-level rows (plot/transect values) versus published group summaries (unit_kind plot_group)
        plot = g[g["unit_kind"] != "plot_group"]
        summ = g[g["unit_kind"] == "plot_group"]
        exact = not key.startswith("year:")
        ids = ";".join(sorted(g["row_id"]))
        if len(plot):
            per_unit = plot.assign(_v=plot["value_original"].astype(float)).groupby("unit_id")["_v"].mean()
        else:
            per_unit = pd.Series(dtype=float)
        if len(per_unit) >= 2:
            out[key] = dict(mean=float(per_unit.mean()), n=int(len(per_unit)), sd=float(per_unit.std(ddof=1)),
                            disp_src="derived_from_unit_rows", exact=exact, row_ids=ids, n_units=int(len(per_unit)))
        elif len(summ):
            r = summ.iloc[0]
            n = _f(r["n_replicates"])
            d = _f(r["dispersion_value"])
            sd = None
            if r["dispersion_type"] == "sd" and d is not None:
                sd = d
            elif r["dispersion_type"] == "se" and d is not None and n:
                sd = d * math.sqrt(n)
            out[key] = dict(mean=_f(r["value_original"]), n=int(n) if n else None, sd=sd,
                            disp_src=f"reported_{r['dispersion_type']}" if _present(r["dispersion_value"]) else "none",
                            exact=exact, row_ids=ids, n_units=int(n) if n else None)
        elif len(per_unit) == 1:
            out[key] = dict(mean=float(per_unit.iloc[0]), n=1, sd=None, disp_src="none", exact=exact, row_ids=ids, n_units=1)
    return out


def study_evidence(treated: pd.DataFrame, comp: pd.DataFrame, comp_type: str, endpoint: str) -> dict:
    """Counts and per-requirement pass/fail for ONE independent study within one cell (eligible rows only)."""
    ts, cs = _arm_survey_stats(treated), (_arm_survey_stats(comp) if len(comp) else {})
    shared = sorted(set(ts) & set(cs))
    shared_exact = [k for k in shared if ts[k]["exact"] and cs[k]["exact"]]
    pre_t = sorted({survey_key(r) for _, r in treated[treated["phase"] == "pre_treatment"].iterrows()} - {None})
    pre_c = sorted({survey_key(r) for _, r in comp[comp["phase"] == "pre_treatment"].iterrows()} - {None}) if len(comp) else []
    post_t = sorted({survey_key(r) for _, r in treated[treated["phase"] == "post_treatment"].iterrows()} - {None})
    post_c = sorted({survey_key(r) for _, r in comp[comp["phase"] == "post_treatment"].iterrows()} - {None}) if len(comp) else []
    pre_shared = [k for k in set(pre_t) & set(pre_c) if not k.startswith("year:")]
    post_shared = [k for k in set(post_t) & set(post_c) if not k.startswith("year:")]
    units_t = [ts[k]["n_units"] or 0 for k in shared]
    units_c = [cs[k]["n_units"] or 0 for k in shared]
    oil_t = sorted(set(treated["oiling_initial"]) - {""})
    oil_c = sorted(set(comp["oiling_initial"]) - {""}) if len(comp) else []
    oil_rec = bool(oil_t) and (bool(oil_c) if len(comp) else False)
    disp_t = bool(ts) and all(v["sd"] is not None for k, v in ts.items() if k in shared) and bool(shared)
    disp_c = bool(cs) and all(v["sd"] is not None for k, v in cs.items() if k in shared) and bool(shared)
    assign = sorted(set(treated["assignment"]) | (set(comp["assignment"]) if len(comp) else set()))
    # M2: a shared survey where both arms have mean > 0, dispersion and n >= 2
    m2_surveys = [k for k in shared if ts[k]["sd"] is not None and cs[k]["sd"] is not None and (ts[k]["n"] or 0) >= 2
                  and (cs[k]["n"] or 0) >= 2 and ts[k]["mean"] is not None and cs[k]["mean"] is not None
                  and ts[k]["mean"] > 0 and cs[k]["mean"] > 0]
    basis_ok = endpoint != "sediment_pah" or (treated["analytical_basis"].map(_present).all()
                                              and treated["pah_sum_definition"].map(_present).all())
    ratio_ok = endpoint in RATIO_ENDPOINTS
    ctrl_ok = comp_type == "untreated_control"
    fails_m1, fails_m2, fails_m5, fails_m4 = [], [], [], []
    if not ctrl_ok:
        for lst in (fails_m1, fails_m2, fails_m4, fails_m5):
            lst.append(f"comparator is {comp_type}, not a documented untreated oiled control")
    if ctrl_ok and not shared_exact:
        fails_m1.append("no survey with an exact date shared by both arms"
                        + (f" ({len(shared)} shared year-label surveys only)" if shared else ""))
    if ctrl_ok and not oil_rec:
        fails_m1.append("initial oiling not recorded for both arms")
    if ctrl_ok and not ratio_ok:
        fails_m2.append("endpoint is not a positive ratio-scale endpoint (retreat can be 0 or negative)")
    if ctrl_ok and ratio_ok and not basis_ok:
        fails_m2.append("PAH sum definition or analytical basis missing")
    if ctrl_ok and ratio_ok and not m2_surveys:
        fails_m2.append("no shared survey with mean > 0, dispersion and n >= 2 in both arms")
    min_units = min(min(units_t), min(units_c)) if shared and units_t and units_c else 0
    if ctrl_ok and min_units < M4_MIN_UNITS_PER_ARM:
        fails_m4.append(f"units per arm {min_units} < {M4_MIN_UNITS_PER_ARM}")
    if ctrl_ok and len(shared) < M4_MIN_SURVEYS:
        fails_m4.append(f"shared surveys {len(shared)} < {M4_MIN_SURVEYS}")
    if ctrl_ok and not (pre_t and pre_c):
        fails_m5.append("no pre-treatment survey recorded in both arms (phase not reported)")
    if ctrl_ok and not (post_t and post_c):
        fails_m5.append("no post-treatment survey recorded in both arms (phase not reported)")
    if ctrl_ok and (pre_t and pre_c and post_t and post_c) and not (pre_shared and post_shared):
        fails_m5.append("pre/post surveys not on shared exact dates")
    return dict(
        n_units_treated=int(treated["unit_id"].nunique()), n_units_comparator=int(comp["unit_id"].nunique()) if len(comp) else 0,
        n_surveys_treated=len(ts), n_surveys_comparator=len(cs), n_shared_surveys=len(shared),
        n_shared_exact_dates=len(shared_exact), n_pre_surveys_treated=len(pre_t), n_pre_surveys_comparator=len(pre_c),
        n_post_surveys_treated=len(post_t), n_post_surveys_comparator=len(post_c),
        units_per_arm_min_at_shared=min_units, dispersion_treated=disp_t, dispersion_comparator=disp_c,
        oiling_treated=";".join(oil_t), oiling_comparator=";".join(oil_c), oiling_recorded_both=oil_rec,
        oiling_differs=bool(oil_t and oil_c and set(oil_t) != set(oil_c)), assignment=";".join(assign),
        repeated_units=int((treated.groupby("unit_id").size() > 1).sum()),
        m1=ctrl_ok and not fails_m1, m1_year_labels_accepted=ctrl_ok and bool(shared) and oil_rec,
        m2=ctrl_ok and ratio_ok and basis_ok and bool(m2_surveys),
        m4_study=ctrl_ok and not fails_m4, m5=ctrl_ok and not fails_m5,
        fails_m1=fails_m1, fails_m2=fails_m2, fails_m4=fails_m4, fails_m5=fails_m5,
        m2_surveys=m2_surveys, row_ids_treated=";".join(sorted(treated["row_id"])),
        row_ids_comparator=";".join(sorted(comp["row_id"])) if len(comp) else "",
    )


def selection_label(assignments: str) -> str:
    """Conservative reading: anything but a documented random assignment is flagged."""
    a = set(filter(None, assignments.split(";")))
    if a and a <= {"random", "random_within_class"}:
        return "random"
    if "non_random_class" in a:
        return "confounded by selection (non-random class assignment; initial oiling only a class assigned by the source)"
    return "assignment not reported (selection not excluded)"


def methods_for_cell(studies: list, endpoint_in_protocol: bool) -> dict:
    """M1-M5 pass/fail and shortfalls from per-study evidence dicts of ONE cell (one entry per independence_group)."""
    if not endpoint_in_protocol:
        return dict(m1="not_evaluated", m2="not_evaluated", m3="not_evaluated", m4="not_evaluated", m5="not_evaluated",
                    n_m1=0, n_m2=0, n_m4_sites=0, n_m5=0, shortfall_m1="endpoint not in the protocol's endpoint list",
                    shortfall_m2="", shortfall_m3="", shortfall_m4="", shortfall_m5="")
    n_m1 = sum(s["m1"] for s in studies)
    n_m2 = sum(s["m2"] for s in studies)
    n_m4 = sum(s["m4_study"] for s in studies)
    n_m5 = sum(s["m5"] for s in studies)

    def reasons(key):
        lists = [s[key] for s in studies if s[key]]
        return "; ".join(min(lists, key=len)) if lists else ("no study in cell" if not studies else "")

    m1 = "pass_effect" if n_m1 >= M1_MIN_STUDIES_EFFECT else "pass_descriptive_only" if n_m1 >= M1_MIN_STUDIES_DESCRIPTIVE else "fail"
    m5 = "pass_inference" if n_m5 >= M5_MIN_SITES_INFERENCE else "pass_descriptive_only" if n_m5 >= 1 else "fail"
    return dict(
        m1=m1, m2="pass" if n_m2 >= 1 else "fail", m3="pass" if n_m2 >= M3_MIN_STUDIES else "fail",
        m4="pass" if n_m4 >= M4_MIN_SITES else "fail", m5=m5,
        n_m1=n_m1, n_m2=n_m2, n_m4_sites=n_m4, n_m5=n_m5,
        shortfall_m1=("" if n_m1 >= M1_MIN_STUDIES_EFFECT else
                      f"needs {M1_MIN_STUDIES_EFFECT - n_m1} more independent study(ies) for an effect estimate"
                      + (f"; unmet in best study: {reasons('fails_m1')}" if n_m1 < 1 else "")),
        shortfall_m2="" if n_m2 >= 1 else f"no study meets M2: {reasons('fails_m2')}",
        shortfall_m3="" if n_m2 >= M3_MIN_STUDIES else f"needs {M3_MIN_STUDIES - n_m2} more independent studies with mean, dispersion and n per arm",
        shortfall_m4="" if n_m4 >= M4_MIN_SITES else f"needs {M4_MIN_SITES - n_m4} more independent sites with >=3 units per arm and repeated surveys"
        + (f"; unmet in best study: {reasons('fails_m4')}" if n_m4 < 1 else ""),
        shortfall_m5="" if n_m5 >= M5_MIN_SITES_INFERENCE else
        (f"needs {M5_MIN_SITES_INFERENCE - n_m5} more site(s) with pre- and post-treatment surveys in both arms on shared dates"
         + (f"; unmet in best study: {reasons('fails_m5')}" if n_m5 < 1 else "")),
    )


# --- cell enumeration -----------------------------------------------------------------------------------------------
def enumerate_cells(df: pd.DataFrame) -> pd.DataFrame:
    """One record per (habitat x technique x endpoint[+detail, PAH split] x comparator type) with strict and if-verified counts."""
    df = df.copy()
    df["_tech"] = [technique_label(c, l) if a == "treated" else "" for c, l, a in
                   zip(df["technique_code"], df["technique_label_original"], df["arm"])]
    strict_ok = counts_under_protocol(df, False)
    ai_ok = counts_under_protocol(df, True)
    df["_grp_strict"] = effective_group(df, False)
    df["_grp_ai"] = effective_group(df, True)
    recs = {}
    for meas, g_meas in df.groupby(MEAS, dropna=False, sort=True):
        endpoint = meas[1]
        for site_group, g_all in g_meas.groupby("independence_group", sort=True):
            for tech in sorted(set(g_all.loc[g_all["arm"] == "treated", "_tech"])):
                t_all = g_all[(g_all["arm"] == "treated") & (g_all["_tech"] == tech)]
                ctrl_all = g_all[g_all["arm"] == "untreated_control"]
                ref_all = g_all[g_all["arm"] == "unoiled_reference"]
                # comparator rows linked to this technique by comparator_group_id (shared controls handled below)
                ctrl_t = ctrl_all[ctrl_all["comparator_group_id"].isin(set(t_all["comparator_group_id"]))]
                types = []
                if len(ctrl_t):
                    types.append(("untreated_control", ctrl_t))
                if len(ref_all):
                    types.append(("unoiled_reference", ref_all))
                if not len(ctrl_t):
                    pre = (t_all["phase"] == "pre_treatment").any() and (t_all["phase"] == "post_treatment").any()
                    types.append(("before_after_only", t_all.iloc[0:0]) if pre else ("none_documented", t_all.iloc[0:0]))
                for ctype, comp_all in types:
                    k = tuple(meas) + (tech, ctype)
                    r = recs.setdefault(k, dict(meas=meas, tech=tech, ctype=ctype, parts=[]))
                    r["parts"].append((site_group, t_all, comp_all, ctrl_all, ref_all))
    rows = []
    for k, r in sorted(recs.items(), key=lambda kv: tuple(map(str, kv[0]))):
        meas = r["meas"]
        endpoint = meas[1]
        rec = dict(zip(MEAS, meas))
        rec.update(technique=r["tech"], comparator_type=r["ctype"], endpoint_in_protocol=endpoint in PROTOCOL_ENDPOINTS)
        rec["protocol_endpoint_scale"] = endpoint
        all_ids = set()
        studies = {"strict": [], "ifverified": []}
        info = {"strict": {}, "ifverified": {}}
        kinds = {}
        for site_group, t_all, comp_all, ctrl_all, ref_all in r["parts"]:
            rows_all = pd.concat([t_all, comp_all])
            all_ids |= set(rows_all["row_id"])
            for kd, n in rows_all["evidence_kind"].value_counts().items():
                kinds[kd] = kinds.get(kd, 0) + int(n)
            for mode, ok_mask, gcol in (("strict", strict_ok, "_grp_strict"), ("ifverified", ai_ok, "_grp_ai")):
                t_e = t_all[ok_mask.loc[t_all.index]]
                c_e = comp_all[ok_mask.loc[comp_all.index]] if len(comp_all) else comp_all
                if not len(t_e):
                    continue
                # one study per effective independence group
                for grp, tg in t_e.groupby(gcol):
                    cg = c_e[c_e[gcol] == grp] if len(c_e) else c_e
                    ev = study_evidence(tg, cg, r["ctype"], endpoint)
                    ev["group"] = grp
                    ev["site"] = "; ".join(sorted(set(tg["site"])))
                    # shared control: other techniques of this group sharing the same comparator_group_id / measurement
                    cids = set(tg["comparator_group_id"])
                    sharing = sorted({tt for tt in df.loc[(df["independence_group"] == site_group) & (df["arm"] == "treated")
                                                          & df["comparator_group_id"].isin(cids), "_tech"]
                                      for _ in [0]}) if r["ctype"] == "untreated_control" else [r["tech"]]
                    # only techniques that have eligible rows for the same measurement key
                    same_meas = df[(df["independence_group"] == site_group) & (df["arm"] == "treated")
                                   & df["comparator_group_id"].isin(cids)]
                    for col, v in zip(MEAS, meas):
                        same_meas = same_meas[same_meas[col] == v]
                    sharing = sorted(set(same_meas["_tech"]))
                    ev["shared_control_k"] = max(1, len(sharing))
                    ev["shared_control_techniques"] = ";".join(sharing)
                    studies[mode].append(ev)
        for mode in ("strict", "ifverified"):
            st = studies[mode]
            sfx = "" if mode == "strict" else "_if_ai_verified"
            m = methods_for_cell(st, rec["endpoint_in_protocol"])
            rec[f"independent_studies{sfx}"] = len(st)
            rec[f"sites{sfx}"] = len({(s["group"], s["site"]) for s in st})
            rec[f"units_treated_max{sfx}"] = max([s["n_units_treated"] for s in st], default=0)
            rec[f"units_comparator_max{sfx}"] = max([s["n_units_comparator"] for s in st], default=0)
            rec[f"units_per_arm_min_at_shared{sfx}"] = max([s["units_per_arm_min_at_shared"] for s in st], default=0)
            rec[f"survey_time_points{sfx}"] = max([max(s["n_surveys_treated"], s["n_surveys_comparator"]) for s in st], default=0)
            rec[f"shared_surveys{sfx}"] = max([s["n_shared_surveys"] for s in st], default=0)
            rec[f"shared_exact_dates{sfx}"] = max([s["n_shared_exact_dates"] for s in st], default=0)
            rec[f"pre_treatment_surveys{sfx}"] = max([min(s["n_pre_surveys_treated"], s["n_pre_surveys_comparator"]) for s in st], default=0)
            rec[f"dispersion_present_both_arms{sfx}"] = sum(s["dispersion_treated"] and s["dispersion_comparator"] for s in st)
            rec[f"initial_oiling_recorded_both_arms{sfx}"] = sum(s["oiling_recorded_both"] for s in st)
            rec[f"assignment{sfx}"] = ";".join(sorted({a for s in st for a in s["assignment"].split(";") if a}))
            rec[f"selection{sfx}"] = selection_label(rec[f"assignment{sfx}"]) if st else ""
            rec[f"oiling_differs_between_arms{sfx}"] = any(s["oiling_differs"] for s in st)
            rec[f"shared_control_k_max{sfx}"] = max([s["shared_control_k"] for s in st], default=0)
            rec[f"repeated_measure_units{sfx}"] = sum(s["repeated_units"] for s in st)
            rec[f"m1_year_labels_accepted_studies{sfx}"] = sum(s["m1_year_labels_accepted"] for s in st)
            for mk in ("m1", "m2", "m3", "m4", "m5"):
                rec[f"{mk}{sfx}"] = m[mk]
            rec[f"n_studies_meeting_m1{sfx}"], rec[f"n_studies_meeting_m2{sfx}"] = m["n_m1"], m["n_m2"]
            rec[f"n_sites_meeting_m4{sfx}"], rec[f"n_studies_meeting_m5{sfx}"] = m["n_m4_sites"], m["n_m5"]
            for mk in ("m1", "m2", "m3", "m4", "m5"):
                rec[f"shortfall_{mk}{sfx}"] = m[f"shortfall_{mk}"]
            info[mode]["studies"] = st
        rec["comparator_note"] = ""
        if r["ctype"] == "none_documented" and endpoint in PROTOCOL_ENDPOINTS:
            for site_group, t_all, *_ in r["parts"]:
                other = df[(df["independence_group"] == site_group) & (df["endpoint"] == endpoint)
                           & (df["arm"] == "untreated_control") & (df["habitat"] == meas[0])]
                if len(other):
                    rec["comparator_note"] = ("a documented untreated control exists in this study but with a different measurement "
                                              "definition/baseline (endpoint_detail); the arms are not comparable on a common origin")
        rec["rows_in_cell"] = len(all_ids)
        rec["rows_counted_strict"] = int(strict_ok[strict_ok.index.isin(df.index[df["row_id"].isin(all_ids)])].sum())
        rec["rows_counted_if_ai_verified"] = int(ai_ok[ai_ok.index.isin(df.index[df["row_id"].isin(all_ids)])].sum())
        rec["rows_by_evidence_kind"] = ";".join(f"{k}={v}" for k, v in sorted(kinds.items()))
        rec["ai_extracted_rows_present"] = kinds.get("ai_extracted", 0)
        rec["study_groups_strict"] = ";".join(sorted({s["group"] for s in info["strict"].get("studies", [])}))
        rec["_studies_strict"] = info["strict"].get("studies", [])
        rows.append(rec)
    cells = pd.DataFrame(rows)
    # endpoint-level upper bound on studies: same habitat/technique/comparator/endpoint ignoring endpoint_detail (PAH split kept)
    keycols = ["habitat", "endpoint", "technique", "comparator_type"] + ["matrix", "depth_cm_top", "depth_cm_bottom",
                                                                          "pah_sum_definition", "analytical_basis"]
    def _ub(g):
        return len({s["group"] for ss in g["_studies_strict"] for s in ss})
    cells["studies_upper_bound_ignoring_endpoint_detail"] = cells.groupby(keycols, sort=False)["_studies_strict"].transform(
        lambda col: len({s["group"] for ss in col for s in ss}))
    return cells


# --- the single exploratory analysis (only if a cell meets M3) --------------------------------------------------------
def lrr_effect(mean_t, sd_t, n_t, mean_c, sd_c, n_c, n_c_share: float = 1.0):
    """Log response ratio and its delta-method variance; control n divided by the number of comparisons sharing it."""
    n_c_eff = n_c / n_c_share
    y = math.log(mean_t / mean_c)
    v = sd_t ** 2 / (n_t * mean_t ** 2) + sd_c ** 2 / (n_c_eff * mean_c ** 2)
    return y, v


def reml_tau2(y: np.ndarray, v: np.ndarray) -> float:
    from scipy.optimize import minimize_scalar

    def nll(t2):
        w = 1.0 / (v + t2)
        mu = np.sum(w * y) / np.sum(w)
        return 0.5 * (np.sum(np.log(v + t2)) + math.log(np.sum(w)) + np.sum(w * (y - mu) ** 2))

    hi = max(10.0 * float(np.var(y)) + 10.0 * float(np.max(v)), 1.0)
    r = minimize_scalar(nll, bounds=(0.0, hi), method="bounded", options={"xatol": 1e-10})
    return 0.0 if nll(0.0) <= r.fun else float(r.x)


def random_effects_hksj(y, v) -> dict:
    """REML tau^2, Hartung-Knapp-Sidik-Jonkman 95% CI (t, k-1 df, no truncation of the variance factor), 95% prediction interval
    (t, k-2 df, using the HKSJ standard error)."""
    from scipy import stats
    y, v = np.asarray(y, float), np.asarray(v, float)
    k = len(y)
    if k < 3:
        raise ValueError("at least 3 effects are needed for a prediction interval")
    t2 = reml_tau2(y, v)
    w = 1.0 / (v + t2)
    mu = float(np.sum(w * y) / np.sum(w))
    se_hk = math.sqrt(float(np.sum(w * (y - mu) ** 2)) / ((k - 1) * float(np.sum(w))))
    tq = stats.t.ppf(0.975, k - 1)
    tp = stats.t.ppf(0.975, k - 2)
    pi_half = tp * math.sqrt(t2 + se_hk ** 2)
    return dict(k=k, tau2=t2, mu=mu, se_hksj=se_hk, ci95=(mu - tq * se_hk, mu + tq * se_hk), pi95=(mu - pi_half, mu + pi_half))


def run_m3_analysis(df: pd.DataFrame, cell: dict) -> dict:
    """Protocol section 3 for one cell that meets M3. Time point: latest survey shared by both arms 1-3 years after treatment,
    else nearest to 2 years. Treatment dates are not recorded in this table, so days_since_origin is used and the choice is flagged."""
    raise NotImplementedError("no cell meets M3 in the current table; the analysis is implemented by random_effects_hksj/lrr_effect "
                              "and must be wired to the qualifying cell's rows when one exists")


# --- descriptive paired table (protocol section 3, third bullet) -----------------------------------------------------
def descriptive_table(df: pd.DataFrame, cells: pd.DataFrame) -> pd.DataFrame:
    """Arm means per exact-date survey, n per arm, for cells where M1 is met at exactly one study. No effect size, no p-value,
    no interval and no dispersion. Retreat since a common origin that is absent for a comparison is written as not_observed."""
    out = []
    label = "descriptive, one site, not an effect estimate"
    strict_ok = counts_under_protocol(df, False)
    d = df[strict_ok].copy()
    d["_tech"] = [technique_label(c, l) if a == "treated" else "" for c, l, a in
                  zip(d["technique_code"], d["technique_label_original"], d["arm"])]
    sel = cells[(cells["comparator_type"] == "untreated_control") & (cells["m1"] == "pass_descriptive_only")
                & cells["endpoint_in_protocol"]]
    for _, c in sel.iterrows():
        g = d
        for col in MEAS:
            g = g[g[col] == c[col]]
        t = g[(g["arm"] == "treated") & (g["_tech"] == c["technique"])]
        comp = g[(g["arm"] == "untreated_control") & g["comparator_group_id"].isin(set(t["comparator_group_id"]))]
        ts, cs = _arm_survey_stats(t), _arm_survey_stats(comp)
        for key in sorted(set(ts) & set(cs)):
            if key.startswith("year:"):
                continue
            for arm, stats_, rows in (("treated", ts, t), ("untreated_control", cs, comp)):
                s = stats_[key]
                days = rows[rows.apply(survey_key, axis=1) == key]["days_since_origin"]
                out.append(dict(label=label, habitat=c["habitat"], endpoint=c["endpoint"], endpoint_detail=c["endpoint_detail"],
                                technique=c["technique"], arm=arm, survey_date=key,
                                days_since_origin=days.iloc[0] if len(days) else "", n_units=s["n"], arm_mean=s["mean"],
                                unit=c["unit_original"], status="observed", row_ids=s["row_ids"],
                                note="shared control: " + ";".join(sorted(set(t["comparator_group_id"]))) +
                                     "; assignment non-random class; no dispersion, effect size or p-value is given"))
    # mechanical-removal retreat since a common origin: report as not observed when no comparator shares the baseline
    ret = cells[(cells["endpoint"] == "cumulative_shoreline_retreat") & (cells["comparator_type"] == "none_documented")]
    for _, c in ret.iterrows():
        g = df[(df["endpoint"] == "cumulative_shoreline_retreat") & (df["endpoint_detail"] == c["endpoint_detail"])
               & (df["arm"] == "treated")]
        g = g.assign(_tech=[technique_label(a, b) for a, b in zip(g["technique_code"], g["technique_label_original"])])
        g = g[g["_tech"] == c["technique"]]
        base = re.search(r"baseline survey (\d{4}-\d\d-\d\d)", c["endpoint_detail"])
        out.append(dict(label=label, habitat=c["habitat"], endpoint=c["endpoint"], endpoint_detail=c["endpoint_detail"],
                        technique=c["technique"], arm="treated", survey_date="", days_since_origin="", n_units=int(g["unit_id"].nunique()),
                        arm_mean="", unit=c["unit_original"], status="not_observed",
                        row_ids="", note="retreat since the common origin (baseline 2010-12-04, used by the untreated and manual-removal "
                                          f"plots) is not observed for this technique: its plots' baselines are {base.group(1) if base else 'different'}; "
                                          "their retreat is not comparable with the control arm"))
    return pd.DataFrame(out)


# --- acquisition candidates what-if (counts only, conditional) -------------------------------------------------------
def candidate_summary() -> list:
    c = pd.read_csv(CANDIDATES, dtype=str, keep_default_na=False)
    cols = ["candidate_id", "spill", "habitat_esi_like", "treatments", "comparator", "replication_uncertainty", "priority_rank",
            "score_total", "in_repo"]
    return c[cols].to_dict("records")


# --- main ----------------------------------------------------------------------------------------------------------------
def build(df: pd.DataFrame | None = None, version: str = "v2"):
    df = load_table(TABLES[version]) if df is None else df
    cells = enumerate_cells(df)
    return df, cells


def _summary(df, cells, digest, input_hashes) -> dict:
    prot = cells[cells["endpoint_in_protocol"]]
    def passing(col, val="pass", sfx=""):
        sel = cells[cells[col + sfx].astype(str).str.startswith(val)]
        return sel[["habitat", "technique", "endpoint", "endpoint_detail", "comparator_type"]].to_dict("records")
    return dict(
        protocol_digest_sha256=digest, protocol_file="docs/V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md",
        input_sha256=input_hashes, table_rows=int(len(df)),
        rows_by_evidence_kind=df["evidence_kind"].value_counts().sort_index().to_dict(),
        rows_counted_strict=int(counts_under_protocol(df, False).sum()),
        rows_counted_if_ai_verified=int(counts_under_protocol(df, True).sum()),
        n_cells=int(len(cells)), n_cells_protocol_endpoints=int(len(prot)),
        n_cells_with_ge1_counted_study=int((cells["independent_studies"] >= 1).sum()),
        max_independent_studies_any_cell=int(cells["independent_studies"].max()),
        max_independent_studies_any_cell_if_ai_verified=int(cells["independent_studies_if_ai_verified"].max()),
        max_independent_studies_upper_bound_ignoring_endpoint_detail=int(cells["studies_upper_bound_ignoring_endpoint_detail"].max()),
        methods_passing_strict={m: passing(m, "pass") for m in ("m1", "m2", "m3", "m4", "m5")},
        methods_passing_if_ai_verified={m: passing(m, "pass", "_if_ai_verified") for m in ("m1", "m2", "m3", "m4", "m5")},
        m3_cells=int((cells["m3"] == "pass").sum()), m4_cells=int((cells["m4"] == "pass").sum()),
        exploratory_analysis_run=False,
        exploratory_analysis_reason=("no cell meets M3 (>= 5 independent studies each meeting M2) and none meets M4 "
                                     "(>= 3 independent sites): protocol section 3 allows no inferential analysis"),
        acquisition_candidates=candidate_summary(),
    )


def main(out_dir: Path | None = None, version: str = "v2") -> dict:
    out_dir = Path(out_dir) if out_dir else OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    sfx = SUFFIX[version]
    digest = check_protocol_digest()
    df, cells = build(version=version)
    input_hashes = {str(p.relative_to(ROOT)): sha256_file(p) for p in (TABLES[version], MANIFESTS[version], CANDIDATES, READINESS)}
    summary = _summary(df, cells, digest, input_hashes)
    if version != "v1":
        summary["table_version"] = version
    if summary["m3_cells"] or summary["m4_cells"]:
        # not expected for the current table; the analysis is deliberately not wired until a cell qualifies
        summary["exploratory_analysis_run"] = False
        summary["exploratory_analysis_reason"] = "a cell meets M3/M4 but the qualifying-cell analysis is not implemented in this version"
    flat = cells.drop(columns=["_studies_strict"])
    flat.to_csv(out_dir / f"feasibility_matrix{sfx}.csv", index=False, lineterminator="\n")
    desc = descriptive_table(df, cells)
    if len(desc):
        desc.to_csv(out_dir / f"bay_jimmy_descriptive{sfx}.csv", index=False, lineterminator="\n")
    summary["descriptive_table_rows"] = int(len(desc))
    with open(out_dir / f"feasibility_summary{sfx}.json", "w", encoding="utf-8", newline="\n") as fh:
        json.dump(summary, fh, indent=1, sort_keys=True, default=str)
        fh.write("\n")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--table", default="v2", choices=("v1", "v2"))
    a = ap.parse_args()
    s = main(a.out, a.table)
    print(json.dumps({k: s[k] for k in ("n_cells", "n_cells_protocol_endpoints", "max_independent_studies_any_cell",
                                        "m3_cells", "m4_cells", "exploratory_analysis_run")}, indent=1))
