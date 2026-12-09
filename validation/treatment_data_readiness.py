"""V6 Session 3: treatment-evidence readiness matrix.

For each (habitat, endpoint, technique), the matrix records how much paired treatment and observation evidence exists:
units, visits per unit, comparator availability, and why it is or is not ready for anything beyond description.

It writes results/ml_benchmarks/treatment_data_readiness.json and .csv, a new versioned path. No frozen result is
modified.

What it reads:
- The Bay Jimmy plot workbooks and the Zengel et al. 2015 group means (read only).
- The EVTHD and Refugio qualification records (read only; their decisions are reported, never changed).
- The existence, not the content, of the expected OR&R 42 files.

What it does not read:
- No CWV observation table, archive or tar. CWV-1.0 stays NO-GO before custodian metadata Q1-Q7.
- No outcome is modelled, and no effect or score is computed.

Output is deterministic: no run date. Source digests use the repo's hash policies.

    python -W ignore validation/treatment_data_readiness.py
"""
from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import integrity as IG, treatment_records as TR  # noqa: E402

OUT = ROOT / "results" / "ml_benchmarks"
SCHEMA = "treatment-data-readiness/1"
HABITAT = "10A salt marsh"
BJ_SITE = "bay_jimmy_zengel_plots"
BJ_EROSION = "data/external/zengel2022/zengel2022_griidc_erosion.xlsx"
BJ_VEG = "data/external/zengel2022_meta/dataset_compiled_for_GRIIDC.xlsx"
BJ_TPAH = "data/external/zengel2015/zengel2015_group_means.csv"
EVTHD_RECORD = "results/evthd_qualification/qualification_record.json"
REFUGIO_RECORD = "results/refugio_qualification/qualification_record.json"
ORR42_FILES = {                                        # expected deliverables of docs/F6_TREATMENT_RECORDS.md section 5
    "pdf": "data/external/dwh_treatment/NOAA_TM_NOS_ORR_42.pdf",
    "zones": "data/external/dwh_treatment/orr42_zones.gpkg",
    "georef_report": "data/external/dwh_treatment/orr42_georef.csv",
    "cell_join": "data/external/dwh_treatment/orr42_cell_join.csv",
    "qa_sheet": "data/external/dwh_treatment/orr42_qa.csv",
}
Z15 = "Zengel et al. 2015 PLoS ONE 10(7):e0132324, S1 Table"
Z22 = "Zengel et al. 2022 Sci. Rep. 12:13802; GRIIDC doi:10.7266/VF524143"
COLUMNS = ("source", "site", "habitat", "endpoint", "endpoint_detail", "technique_code", "treatment_status",
           "spatial_unit", "n_units", "n_unit_visits", "n_surveys", "min_visits_per_unit", "max_visits_per_unit",
           "first_survey", "last_survey", "common_origin", "comparator", "comparator_n_units", "shared_surveys",
           "unoiled_reference", "readiness", "blocking")
BJ_BLOCKING = ("one site with 5 to 9 plots per group: descriptive only, no effect size and no ML training set",
               "plots are shared across Zengel 2015 and 2022 (not independent sources)",
               "treatment details (dates, intensity, equipment, repeat visits, trampling) are not recorded in the repo")


def _digest(rel: str, policy) -> str:
    return IG.sha256_bytes((ROOT / rel).read_bytes(), policy)


def bay_jimmy_records() -> list:
    """Treatment records of the four Bay Jimmy plot groups, validated against the schema."""
    common = dict(unit_kind="plot_group", site=BJ_SITE, oiling_class="Heavy")
    nr = TR.NOT_RECORDED
    treated = dict(start_date=nr, end_date=nr, intensity=nr, equipment=nr, repeat_visits=nr, trampling_mitigation=nr,
                   evidence="LITERATURE", status="treated")
    recs = [
        TR.TreatmentRecord("bj:untreated_heavy", unit_id="untreated_heavy", status="untreated", source_ref=Z15,
                           evidence="LITERATURE", technique_code="natural_attenuation",
                           untreated_basis="documented_control_plot", note="Zengel 2015 'No Treatment' plots",
                           **common),
        TR.TreatmentRecord("bj:manual_removal_heavy", unit_id="manual_removal_heavy", source_ref=Z15,
                           technique_code="manual_removal", note="Zengel 2015 'Manual Treatment' plots", **treated,
                           **common),
        TR.TreatmentRecord("bj:mechanical_removal_heavy", unit_id="mechanical_removal_heavy", source_ref=Z15,
                           technique_code="mechanical_removal", note="Zengel 2015 'Mechanical Treatment' plots; "
                           "treatment in May-June 2011 (catalogue text, month only)", **treated, **common),
        TR.TreatmentRecord("bj:unoiled_reference", unit_id="unoiled_reference", status="untreated", source_ref=Z15,
                           evidence="LITERATURE", untreated_basis="documented_control_plot",
                           note="Zengel 2015 'Reference' plots (no observed oiling)", unit_kind="plot_group", site=BJ_SITE,
                           oiling_class="NOO"),
    ]
    for r in recs:
        problems = TR.validate_record(r)
        if problems:
            raise ValueError(f"{r.record_id}: {problems}")
    return recs


def _visits(frame, unit: str, when: str) -> dict:
    per = frame.groupby(unit)[when].nunique()
    return {"n_units": int(per.size), "n_unit_visits": int(per.sum()), "n_surveys": int(frame[when].nunique()),
            "min_visits_per_unit": int(per.min()), "max_visits_per_unit": int(per.max()),
            "first_survey": str(frame[when].min())[:10], "last_survey": str(frame[when].max())[:10]}


def bay_jimmy_rows() -> list:
    import pandas as pd
    from src.shoreline_remediation import recovery_trajectories as T
    from src.shoreline_remediation.projections import catalogue as PC
    groups = PC.SITES[BJ_SITE].plot_groups
    rec = {r.unit_id: r for r in bay_jimmy_records()}
    pos, veg = T.field_positions(), T.vegetation_plots()
    tp = pd.read_csv(ROOT / BJ_TPAH, encoding="utf-8-sig")
    tp = tp[(tp.study == "main") & (tp.metric == "tPAH (mg/kg)")].dropna(subset=["mean"])
    rows = []
    plan = (("untreated_heavy", "unoiled_reference"), ("manual_removal_heavy", "untreated_heavy"),
            ("mechanical_removal_heavy", "untreated_heavy"))
    for gid, comp in plan:
        g, c, r = groups[gid], groups[comp], rec[gid]
        base = {"source": "Bay Jimmy plots (Zengel 2015/2022)", "site": BJ_SITE, "habitat": HABITAT,
                "technique_code": r.technique_code, "treatment_status": r.status, "spatial_unit": "field plot",
                "comparator": comp, "unoiled_reference": True}
        # cumulative edge retreat since 4 Dec 2010
        p, q = pos[pos.key == g.loader_key], pos[pos.key == c.loader_key]
        origin = bool((p.t0.abs() < 1e-9).all())
        shared = len(set(p.date) & set(q.date))
        rows.append({**base, "endpoint": "cumulative_shoreline_retreat", "endpoint_detail": "plot edge position, m",
                     **_visits(p, "pid", "date"), "common_origin": origin, "comparator_n_units": int(q.pid.nunique()),
                     "shared_surveys": shared,
                     "readiness": "descriptive_only" if origin else "not_observed_since_origin",
                     "blocking": BJ_BLOCKING if origin else ((g.ineligible.get("cumulative_shoreline_retreat")
                                                              or "no common origin"),) + BJ_BLOCKING})
        # total vegetation cover
        p, q = veg[veg.key == g.loader_key], veg[veg.key == c.loader_key]
        rows.append({**base, "endpoint": "total_vegetation_cover", "endpoint_detail": "plot visual estimate, %",
                     **_visits(p.assign(Year=p.Year.astype(int).astype(str)), "pid", "Year"), "common_origin": None,
                     "comparator_n_units": int(q.pid.nunique()), "shared_surveys": len(set(p.Year) & set(q.Year)),
                     "readiness": "descriptive_only", "blocking": BJ_BLOCKING})
        # soil tPAH, 0-10 cm (group means only: plot-level values are not published)
        p, q = tp[tp.treatment == g.zengel2015_name], tp[tp.treatment == c.zengel2015_name]
        rows.append({**base, "endpoint": "soil_tpah_0_10cm", "endpoint_detail": "group mean of 43-45 compound tPAH, "
                     "mg/kg, basis not recorded", "n_units": int(p.n.max()), "n_unit_visits": int(p.n.sum()),
                     "n_surveys": int(p.year.nunique()), "min_visits_per_unit": None, "max_visits_per_unit": None,
                     "first_survey": str(int(p.year.min())), "last_survey": str(int(p.year.max())),
                     "common_origin": None, "comparator_n_units": int(q.n.max()),
                     "shared_surveys": len(set(p.year) & set(q.year)), "readiness": "descriptive_only",
                     "blocking": ("group means only: per-plot visits are not published",
                                  "0-10 cm tPAH is not the DIVER 0-2 cm 58-PAH quantity") + BJ_BLOCKING})
    return rows


def orr42_status(absent: tuple = ()) -> dict:
    """OR&R 42 ingestion state. `absent` names expected files to treat as missing, so the V6 record (made before the PDF
    was saved on 9 Dec 2026) can still be regenerated byte for byte: build(absent=V6_ABSENT)."""
    present = {k: (ROOT / v).exists() and k not in absent for k, v in ORR42_FILES.items()}
    status = "ingested" if all(present.values()) else "not_ingested"
    return {"status": status, "expected_files": ORR42_FILES, "present": present,
            "figures": {str(k): v for k, v in TR.ORR42_FIGURES.items()},
            "contract": {"georef_control_points": list(TR.GEOREF_CONTROL_POINTS),
                         "georef_max_rmse_m": TR.GEOREF_MAX_RMSE_M, "join_buffer_m": TR.JOIN_BUFFER_M,
                         "cell_crs": TR.NAIP_CRS, "qa": f"{TR.QA_PASS}/{TR.QA_SAMPLE} per group",
                         "class_status": TR.CLASS_STATUS},
            "reason": ("" if status == "ingested" else
                       ("the OR&R 42 PDF is saved (owner-approved download, 9 Dec 2026) but no figure is georeferenced, "
                        "digitised, joined or QA-checked" if present["pdf"] else
                        "the OR&R 42 PDF is not saved (NOAA IR returned HTTP 403 to scripted downloads); no figure is "
                        "georeferenced, digitised, joined or QA-checked"))}


def orr42_rows(orr: dict) -> list:
    out = []
    for code, cls in (("manual_removal", "treated"), ("mechanical_removal", "treated"),
                      (TR.TREATED_UNSPECIFIED, "treated"), ("natural_attenuation", "set_aside")):
        out.append({"source": "NOAA TM NOS OR&R 42 (STR S3-045 zones; Figure 39 set-asides)",
                    "site": "northern Barataria Bay", "habitat": HABITAT,
                    "endpoint": "edge_loss_v1 (after a cell join)", "endpoint_detail": "100 m NAIP edge cells",
                    "technique_code": code, "treatment_status": TR.CLASS_STATUS[cls], "spatial_unit": "map zone line",
                    "n_units": None, "n_unit_visits": None, "n_surveys": None, "min_visits_per_unit": None,
                    "max_visits_per_unit": None, "first_survey": "", "last_survey": "", "common_origin": None,
                    "comparator": "set_aside" if cls == "treated" else "", "comparator_n_units": None,
                    "shared_surveys": None, "unoiled_reference": False, "readiness": orr["status"],
                    "blocking": (orr["reason"],) if orr["reason"] else ()})
    return out


def closed_rows() -> list:
    out = []
    for name, rel in (("EVTHD", EVTHD_RECORD), ("Refugio", REFUGIO_RECORD)):
        d = json.loads((ROOT / rel).read_text(encoding="utf-8"))["decisions"]
        if any(v.get("eligible") for v in d.values()):
            raise RuntimeError(f"{name} record now marks a decision eligible; the track must be re-reviewed, not "
                               "silently reopened")
        out.append({"source": f"{name} qualification record", "site": name, "habitat": "mixed / not salt marsh"
                    if name == "Refugio" else "salt marsh not established", "endpoint": "soil_pah",
                    "endpoint_detail": "PAH chemistry (no treatment fields)", "technique_code": "",
                    "treatment_status": "treatment_unknown", "spatial_unit": "station",
                    "n_units": d["A_full_model"]["eligible_stations"], "n_unit_visits": None, "n_surveys": None,
                    "min_visits_per_unit": None, "max_visits_per_unit": None, "first_survey": "", "last_survey": "",
                    "common_origin": None, "comparator": "", "comparator_n_units": None,
                    "shared_surveys": None, "unoiled_reference": False, "readiness": "closed",
                    "blocking": tuple(d["A_full_model"]["blocking"]) + (
                        f"repeat visits (strict): {d['B_class_rate_vs_persistence']['repeat_visits_strict']}",)})
    out.append({"source": "CWV-1.0 field transects (DIVER CWV)", "site": "DWH coastal wetland vegetation plots",
                "habitat": HABITAT, "endpoint": "field transect endpoint (CWV-1.0 protocol)",
                "endpoint_detail": "not opened", "technique_code": "", "treatment_status": "treatment_unknown",
                "spatial_unit": "field plot", "n_units": None, "n_unit_visits": None, "n_surveys": None,
                "min_visits_per_unit": None, "max_visits_per_unit": None, "first_survey": "", "last_survey": "",
                "common_origin": None, "comparator": "", "comparator_n_units": None, "shared_surveys": None,
                "unoiled_reference": False, "readiness": "no_go",
                "blocking": ("NO-GO before custodian metadata answers Q1-Q7 (docs/CWV_QUALIFICATION_MATRIX.md); "
                             "observation tables are not opened",)})
    return out


V6_ABSENT = ("pdf",)                    # state of the frozen V6 record in results/ml_benchmarks/ (PDF not yet saved)
OUT_V2 = ROOT / "results" / "v6_2_treatment"


def build(absent: tuple = ()) -> dict:
    orr = orr42_status(absent)
    rows = bay_jimmy_rows() + orr42_rows(orr) + closed_rows()
    rows = [{k: r.get(k) for k in COLUMNS} for r in rows]
    for r in rows:
        r["blocking"] = list(r["blocking"])
    sources = {BJ_EROSION: _digest(BJ_EROSION, IG.RAW_BYTES), BJ_VEG: _digest(BJ_VEG, IG.RAW_BYTES),
               BJ_TPAH: _digest(BJ_TPAH, IG.PORTABLE_TEXT_V1), EVTHD_RECORD: _digest(EVTHD_RECORD, IG.PORTABLE_TEXT_V1),
               REFUGIO_RECORD: _digest(REFUGIO_RECORD, IG.PORTABLE_TEXT_V1)}
    ready = [r for r in rows if r["readiness"] in ("ready", "ingested")]
    return {
        "schema": SCHEMA, "treatment_record_schema": TR.SCHEMA_VERSION,
        "question": "Which (habitat, endpoint, technique) combinations have paired treatment and repeated-observation "
                    "evidence, with a comparator, that could support more than description?",
        "generated_by": "validation/treatment_data_readiness.py", "sources": sources,
        "gates": {"CWV-1.0": "NO-GO", "EVTHD": "closed", "Refugio": "closed", "OR&R 42": orr["status"]},
        "orr42": orr, "treatment_records": [r.as_dict() for r in bay_jimmy_records()],
        "status_rule": "untreated = documented set-aside, control or no-treatment decision; a missing record is "
                       "treatment_unknown, never untreated",
        "rows": rows,
        "conclusion": (f"{len(ready)} of {len(rows)} rows are ready beyond description. Bay Jimmy plot groups give "
                       "descriptive paired evidence at one site (5 to 9 plots per group); mechanical-removal retreat "
                       "since the common origin is not observed. OR&R 42 is the only open segment-scale treatment "
                       f"source and is {orr['status'].replace('_', ' ')}. CWV-1.0 stays NO-GO and EVTHD/Refugio stay "
                       "closed. No treatment model is supported."),
    }


def csv_text(record: dict) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    for r in record["rows"]:
        w.writerow({k: ("; ".join(v) if isinstance(v, list) else "" if v is None else v) for k, v in r.items()})
    return buf.getvalue()


def json_text(record: dict) -> str:
    return json.dumps(record, indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    """Write the current readiness record to results/v6_2_treatment/ (v2). The V6 record in results/ml_benchmarks/ is
    frozen and is never rewritten; tests regenerate it in memory with build(absent=V6_ABSENT)."""
    record = build()
    OUT_V2.mkdir(parents=True, exist_ok=True)
    (OUT_V2 / "treatment_data_readiness_v2.json").write_bytes(json_text(record).encode("utf-8"))
    (OUT_V2 / "treatment_data_readiness_v2.csv").write_bytes(csv_text(record).encode("utf-8"))
    print(f"{len(record['rows'])} rows -> {(OUT_V2 / 'treatment_data_readiness_v2.csv').relative_to(ROOT).as_posix()}")
    print(record["conclusion"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
