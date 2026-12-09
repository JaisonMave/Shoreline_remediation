"""V6.2 Session 4 Task C: build the versioned treatment-response evidence table ("treatment-response/1").

Default (v2, 9 December 2026): writes results/v6_2_treatment/treatment_response_v2.csv, treatment_response_v2_manifest.json,
treatment_response_dictionary_v2.csv and literature_verification.csv. v2 = v1 content plus (a) the Zengel 2021 planting-analysis
dataset (data/external/zengel2021/, primary measurements of the same Bay Jimmy plots) and (b) the project owner's blanket
attestation of the AI-extracted literature rows (verification_status owner_verified_blanket_2026-12-09: not a row-by-row source
check and not an expert review). `--version v1` rebuilds the Session 4 record treatment_response_v1.csv (+ its manifest)
byte-for-byte; it never touches the v2 files. Descriptive harmonisation only: no effect size, no model, no ranking.

Inputs (read only): the Bay Jimmy files data/external/zengel2022/*.xlsx, data/external/zengel2022_meta/*.xlsx,
data/external/zengel2015/zengel2015_group_means.csv, and data/knowledge/literature_effects.csv. It opens no CWV archive, no
EVTHD/Refugio/EVOS data and fetches nothing. Parsing constants (paths, origin date, tPAH depth and analyte count, the
treatment-record links) are imported from the existing readers rather than repeated.

Usage: python scripts/build_treatment_response_v6_2.py [--version v2|v1]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import warnings
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import integrity as IG                                   # noqa: E402
from src.shoreline_remediation import recovery_trajectories as T                        # noqa: E402
from src.shoreline_remediation import treatment_records as TR                           # noqa: E402
from src.shoreline_remediation import treatment_response as TRS                         # noqa: E402
from src.shoreline_remediation.scenario_studio import evidence as EV                    # noqa: E402
from validation import treatment_data_readiness as READY                                # noqa: E402

OUT = ROOT / "results" / "v6_2_treatment"
GENERATED_BY = "scripts/build_treatment_response_v6_2.py"
ERO = EV.BJ_EROSION
VEG = EV.BJ_VEG
Z15 = EV.BJ_TPAH
Z15_XLSX = "data/external/zengel2015/zengel2015_S1_Table.xlsx"
LIT = "data/knowledge/literature_effects.csv"
Z21 = "data/external/zengel2021/zengel2021_planting_analysis.xlsx"
Z21_SHEET = "planting analysis dataset"
Z21_COORD_SHEET = "site coordinates"
Z21_TREATMENT = {"Oiled Control": "UNTREATED", "Reference": "REFERENCE", "Mechanical Treatment": "MECHANICAL",
                 "Mechanical Treatment, Planted": "PLANTED"}
OWNER_NOTE = ("owner blanket attestation 2026-12-09: the project owner stated in session that the AI-extracted literature review "
              "was reviewed and approved; not a recorded row-by-row source check; not an expert review")
ATTEST_SCOPE = ("blanket approval of all AI-extracted literature rows stated in session on 9 Dec 2026; not a recorded "
                "row-by-row source check; not an expert review")
VERSIONS = ("v1", "v2")
SPILL = "Deepwater Horizon 2010"
SITE = "Bay Jimmy, northern Barataria Bay, LA (Zengel plots)"
HABITAT = "salt marsh (Spartina alterniflora edge), 10A"
GROUP = "bay_jimmy_plots"                        # Zengel 2015 and 2022 report the same plots
SPILL_DATE = pd.Timestamp("2010-04-20")
ORIGIN_TXT = "2010-04-20 DWH wellhead explosion (convention; not the date oil reached the plots)"
HAZ = ("sha256", )

# plot type label (any of the workbook spellings) -> group definition
GROUPS = {
    "UNTREATED": dict(gid="untreated_heavy", arm="untreated_control", status="untreated", code="", comp="bj_main_untreated_heavy",
                      oil="Heavy", rec="bj:untreated_heavy", s1="No Treatment"),
    "MANUAL": dict(gid="manual_removal_heavy", arm="treated", status="treated", code="manual_removal",
                   comp="bj_main_untreated_heavy", oil="Heavy", rec="bj:manual_removal_heavy", s1="Manual Treatment"),
    "MECHANICAL": dict(gid="mechanical_removal_heavy", arm="treated", status="treated", code="mechanical_removal",
                       comp="bj_main_untreated_heavy", oil="Heavy", rec="bj:mechanical_removal_heavy", s1="Mechanical Treatment"),
    "PLANTED": dict(gid="mechanical_planted_heavy", arm="treated", status="treated", code="planting (after mechanical cleanup)",
                    comp="bj_planting_mechanical_unplanted", oil="Heavy", rec="", s1="Mechanical (Planted)"),
    "REFERENCE": dict(gid="unoiled_reference", arm="unoiled_reference", status="untreated", code="",
                      comp="bj_main_unoiled_reference", oil="NOO", rec="bj:unoiled_reference", s1="Reference"),
    "MECH_CONTROL": dict(gid="mechanical_unplanted_heavy", arm="treated", status="treated", code="mechanical_removal",
                         comp="bj_planting_mechanical_unplanted", oil="Heavy", rec="", s1="Mechanical (Control)"),
}
TYPE_MAP = {"UNTREATED": "UNTREATED", "MAN. TREATMENT": "MANUAL", "TREATED - MANUAL": "MANUAL", "MECH. TREATMENT": "MECHANICAL",
            "TREATED - MECHANICAL": "MECHANICAL", "TREATED - PLANTED": "PLANTED", "REFERENCE": "REFERENCE"}
S1_GROUP = {g["s1"]: k for k, g in GROUPS.items()}
ASSIGN_NOTE = ("Treatment classes were not randomised (mechanical plots are where crews worked; untreated plots were the only "
               "comparable untreated areas): src/shoreline_remediation/treatment_effects.py module docstring, from Zengel et al. 2015.")
S1_ENDPOINTS = {
    "Shoreline Retreat (m yr-1)": ("other:shoreline_retreat_rate", "marsh edge retreat rate per year, group mean (not cumulative retreat)", "m/yr", "not_applicable"),
    "Total Vegetation Cover (%)": ("vegetation_cover_total", "total vegetation cover, group mean of plot visual estimates", "%", "vegetation"),
    "Spartina alterniflora Cover (%)": ("other:spartina_cover_pct", "Spartina alterniflora cover, group mean", "%", "vegetation"),
    "Oiled Vegetation Mat Cover (%)": ("other:oiled_vegetation_mat_cover_pct", "oiled vegetation mat cover, group mean", "%", "vegetation"),
    "Surface Oil Cover (%)": ("other:surface_oil_cover_pct", "surface oil cover, group mean", "%", "not_applicable"),
    "tPAH (mg/kg)": ("sediment_pah", "total PAH of the marsh surface soil, group mean", "mg/kg", "marsh_surface_soil"),
    "Crab Burrow Density (m-2)": ("other:crab_burrow_density", "crab burrow density, group mean", "m-2", "intertidal_biota"),
    "Total Periwinkle Density (m-2)": ("other:periwinkle_density_total", "total periwinkle density, group mean", "m-2", "intertidal_biota"),
    "Adult Periwinkle Density (m-2)": ("other:periwinkle_density_adult", "adult periwinkle density, group mean", "m-2", "intertidal_biota"),
    "Sub-Adult Periwinkle Density (m-2)": ("other:periwinkle_density_subadult", "sub-adult periwinkle density, group mean", "m-2", "intertidal_biota"),
    "Juvenile Periwinkle Density (m-2)": ("other:periwinkle_density_juvenile", "juvenile periwinkle density, group mean", "m-2", "intertidal_biota"),
}

_sha: dict = {}


def sha(rel: str) -> str:
    if rel not in _sha:
        _sha[rel] = IG.sha256_bytes((ROOT / rel).read_bytes(), IG.RAW_BYTES)
    return _sha[rel]


def clean(x) -> str:
    return re.sub(r"[^A-Za-z0-9_.:+()=\- ]", "_", str(x)).strip()


def num_str(x) -> str:
    """Exact text of a numeric value (repr round-trips a float without rounding)."""
    f = float(x)
    return str(int(f)) if f.is_integer() and abs(f) < 1e15 else repr(f)


def base(src_file: str, sheet: str, row: int | str, kind: str, verification: str, gdef: dict, unit_kind: str, unit_id: str,
         **kw) -> dict:
    harm_unit = kw.pop("harm_unit", "")
    r = dict(schema_version=TRS.SCHEMA_VERSION, source_file=src_file, source_sheet=sheet, source_row=str(row),
             source_sha256=sha(src_file), evidence_kind=kind, verification_status=verification, spill=SPILL, site=SITE,
             habitat=HABITAT, unit_kind=unit_kind, unit_id=unit_id, arm=gdef["arm"], treatment_status=gdef["status"],
             untreated_basis="documented_control_plot" if gdef["status"] == "untreated" else "", technique_code=gdef["code"],
             technique_label_original="", treatment_record_id=gdef["rec"], comparator_group_id=gdef["comp"],
             assignment="random_within_class" if gdef["comp"].startswith("bj_planting") else "non_random_class",
             oiling_initial=gdef["oil"], oiling_initial_basis="assigned_by_source", independence_group=GROUP, phase="not_reported")
    r.update(kw)
    if harm_unit and r.get("unit_original") == harm_unit and r["endpoint"] in TRS.CANONICAL_UNITS and \
            TRS.CANONICAL_UNITS[r["endpoint"]] == harm_unit:
        r.update(value_harmonised=r["value_original"], unit_harmonised=harm_unit, harmonisation_rule=f"identity_canonical_unit:{harm_unit}")
    elif not r.get("harmonisation_rule"):
        r["harmonisation_rule"] = "not_harmonised:no canonical unit and basis defined for this endpoint"
    return r


def plot_types() -> dict:
    """Plot id -> group key, from the erosion workbook (same assignment used by recovery_trajectories)."""
    out = {}
    for sheet in ("DSAS lumped", "DSAS annual", "GIS field erosion", "Shear strength"):
        d = pd.read_excel(ROOT / ERO, sheet_name=sheet)
        for pid, ty in d[["PLOT_ID", "PLOT_TYPE"]].drop_duplicates().itertuples(index=False):
            k, key = str(pid).replace(" ", ""), TYPE_MAP[str(ty).strip()]
            if out.setdefault(k, key) != key:
                raise ValueError(f"plot {k}: conflicting plot types between sheets ({out[k]} vs {key})")
    return out


def bay_jimmy_rows() -> tuple:
    recs = {r.record_id: r for r in READY.bay_jimmy_records()}
    for g in GROUPS.values():
        if g["rec"] and g["rec"] not in recs:
            raise ValueError(f"treatment record {g['rec']} not found")
    types = plot_types()
    rows = []

    # 1. field edge positions (primary): one row per GPS reading
    pts = pd.read_excel(ROOT / ERO, sheet_name="GIS field erosion points")
    seen = Counter()
    for i, p in pts.iterrows():
        pid = str(p.PLOT_ID).replace(" ", "")
        gdef = GROUPS[types[pid]]
        d = pd.Timestamp(p.GPS_DATE)
        n = seen[(p.GPS_POINT_ID, d)] = seen[(p.GPS_POINT_ID, d)] + 1
        rows.append(base(ERO, "GIS field erosion points", i + 2, "primary_measurement", "source_file_parsed", gdef, "transect",
                         clean(p.GPS_POINT_ID),
                         row_id=f"BJ22:pts:{clean(p.GPS_POINT_ID)}:{d:%Y%m%d}" + (f":r{n}" if n > 1 else ""),
                         source_id="zengel2022_griidc_erosion", endpoint="other:edge_position_along_transect",
                         endpoint_detail="DIST_TRANSECT: distance along the plot side transect, m (shrinks as the edge retreats)",
                         matrix="not_applicable", date=f"{d:%Y-%m-%d}", survey_label="" if n == 1 else f"same-date reading {n}",
                         time_origin=ORIGIN_TXT, days_since_origin=num_str((d - SPILL_DATE).days),
                         value_original=num_str(p.DIST_TRANSECT), unit_original="m", statistic="value", dispersion_type="not_reported",
                         repeated_measure_id=clean(p.GPS_POINT_ID),
                         harmonisation_rule="not_harmonised:an edge position along a transect is not a retreat; retreat is the derived rows",
                         notes=f"PLOT_ID={pid}; plot group {gdef['gid']}; lat/lon in the source are not carried"
                               + ("; second reading of the same transect on the same date" if n > 1 else "")))

    # 2. cumulative retreat (derived with the existing reader): plot mean since the plot's first survey on/after 2010-12-04
    fp = T.field_positions()
    first = fp.groupby("pid").date.min()
    for _, p in fp.iterrows():
        if p.date == first[p.pid]:
            continue                                                  # baseline survey: zero by construction, not an observation
        pid = str(p.pid)
        gdef = GROUPS[types[pid]]
        rows.append(base(ERO, "GIS field erosion points", "derived from sheet rows", "derived_value", "source_file_parsed", gdef,
                         "plot", pid, row_id=f"BJ22:cumret:{pid}:{p.date:%Y%m%d}", source_id="zengel2022_griidc_erosion",
                         endpoint="cumulative_shoreline_retreat",
                         endpoint_detail=f"retreat of the plot edge since the plot's first dated survey on/after {T.ORIGIN:%Y-%m-%d} "
                                         f"(baseline survey {first[pid]:%Y-%m-%d}), mean over plot sides, m; "
                                         "src/shoreline_remediation/recovery_trajectories.field_positions",
                         matrix="not_applicable", date=f"{p.date:%Y-%m-%d}", time_origin=ORIGIN_TXT,
                         days_since_origin=num_str((p.date - SPILL_DATE).days), value_original=num_str(p.inc), unit_original="m",
                         statistic="mean", dispersion_type="not_reported", repeated_measure_id=pid, harm_unit="m",
                         notes="derived by this repository from the primary GPS rows (duplicate same-date readings averaged); "
                               "baseline survey rows (zero by construction) are omitted"))

    # 3. DSAS annual and lumped erosion rates (authors' derived rates, remote sensing); positive = erosion
    for sheet, tag in (("DSAS annual", "annual"), ("DSAS lumped", "lumped")):
        d = pd.read_excel(ROOT / ERO, sheet_name=sheet)
        for i, p in d.iterrows():
            pid = str(p.PLOT_ID).replace(" ", "")
            gdef = GROUPS[types[pid]]
            rows.append(base(ERO, sheet, i + 2, "derived_value", "source_file_parsed", gdef, "plot", pid,
                             row_id=f"BJ22:dsas_{tag}:{pid}:{p.TIME_PERIOD}", source_id="zengel2022_griidc_erosion",
                             endpoint="other:marsh_edge_erosion_rate",
                             endpoint_detail=f"DSAS remote-sensing erosion rate, {tag} increment; positive = erosion, negative = accretion",
                             matrix="not_applicable", survey_label=f"{tag} {p.TIME_PERIOD}", value_original=num_str(p.EROSION_RATE),
                             unit_original="m/yr", statistic="mean", dispersion_type="se", dispersion_value=num_str(p.SE),
                             n_replicates=num_str(p.N), repeated_measure_id=pid, harm_unit="m/yr",
                             notes=f"authors' DSAS rate over {int(p.N)} transects (not independent replicates); SD={num_str(p.SD)}; "
                                   f"OILED={p.OILED}"
                                   + ("; overlaps the annual increments of the same plot (same shoreline positions)" if tag == "lumped" else "")))

    # 4. field-measured (GPS) erosion rate by plot and period
    d = pd.read_excel(ROOT / ERO, sheet_name="GIS field erosion")
    for i, p in d.iterrows():
        pid = str(p.PLOT_ID).replace(" ", "")
        gdef = GROUPS[types[pid]]
        rows.append(base(ERO, "GIS field erosion", i + 2, "derived_value", "source_file_parsed", gdef, "plot", pid,
                         row_id=f"BJ22:field_rate:{pid}:{p.TIME_PERIOD}", source_id="zengel2022_griidc_erosion",
                         endpoint="other:marsh_edge_erosion_rate_field_gps",
                         endpoint_detail="field GPS erosion rate; positive = erosion, negative = accretion",
                         matrix="not_applicable", survey_label=f"period {p.TIME_PERIOD}", value_original=num_str(p.EROSION_RATE),
                         unit_original="m/yr", statistic="value", dispersion_type="not_reported", repeated_measure_id=pid,
                         harmonisation_rule="not_harmonised:field GPS rate; method differs from the remote-sensing DSAS rate",
                         notes="the source says there may be several transects per plot; one value per plot and period is given"))

    # 5. soil shear strength (primary, undated)
    d = pd.read_excel(ROOT / ERO, sheet_name="Shear strength")
    for i, p in d.iterrows():
        pid = str(p.PLOT_ID).replace(" ", "")
        gdef = GROUPS[types[pid]]
        rows.append(base(ERO, "Shear strength", i + 2, "primary_measurement", "source_file_parsed", gdef, "plot", pid,
                         row_id=f"BJ22:shear:{pid}", source_id="zengel2022_griidc_erosion", endpoint="other:soil_shear_strength",
                         endpoint_detail="soil shear strength by plot; sampling depth and date not given in the source",
                         matrix="marsh_surface_soil", value_original=num_str(p.SHST_KPA), unit_original="kPa", statistic="value",
                         dispersion_type="not_reported", repeated_measure_id=pid,
                         harmonisation_rule="not_harmonised:no canonical unit and basis defined for this endpoint"))

    # 6. vegetation, plot-year (primary; source 'Zengel (B)')
    v = pd.read_excel(ROOT / VEG, sheet_name="Dataset", na_values=["NA"])
    zb = v[v.Source == "Zengel (B)"]
    veg_cols = (("TotalCover", "vegetation_cover_total", "total vegetation cover, plot visual estimate, marsh zone 1 (0-6 m from the seaward edge)", "%"),
                ("SpartinaCover", "other:spartina_cover_pct", "Spartina cover, plot visual estimate, marsh zone 1", "%"),
                ("VegHeight", "other:vegetation_height_cm", "vegetation height, marsh zone 1", "cm"))
    veg_ids: dict = {}
    zb_lookup: dict = {}
    for i, p in zb.iterrows():
        pid = str(p["Site ID"]).replace(" ", "")
        gdef = GROUPS[types[pid]]
        if (p["Site type"] == "Reference") != (gdef["arm"] == "unoiled_reference"):
            raise ValueError(f"vegetation plot {pid}: Site type {p['Site type']} disagrees with the erosion workbook plot type")
        for col, ep, detail, unit in veg_cols:
            if pd.isna(p[col]):
                continue
            rid = f"BJ22V:{pid}:{int(p.Year)}:{col}"
            rows.append(base(VEG, "Dataset", i + 2, "primary_measurement", "source_file_parsed", gdef, "plot", pid, row_id=rid,
                             source_id="zengel2022_meta_veg_ZengelB", endpoint=ep, endpoint_detail=detail,
                             matrix="vegetation", survey_label=str(int(p.Year)), value_original=num_str(p[col]), unit_original=unit,
                             statistic="value", dispersion_type="not_reported", repeated_measure_id=pid, harm_unit=unit if ep == "vegetation_cover_total" else "",
                             notes=f"plot group from {ERO} sheet 'DSAS lumped' (sha256 {sha(ERO)[:12]}...); survey month not recorded; "
                                   "the same plots are reported by Zengel et al. 2015"))
            veg_ids.setdefault((gdef["gid"], ep, str(int(p.Year))), []).append(rid)
            zb_lookup[(pid, int(p.Year), ep)] = (rid, num_str(p[col]), detail)

    # 7. Zengel 2015 S1 group means (literature summary, same plots)
    s1 = pd.read_csv(ROOT / Z15)
    n_nd = 0
    s1_rows = []
    for i, p in s1.iterrows():
        if pd.isna(p["mean"]):
            n_nd += 1
            continue
        key = S1_GROUP[p.treatment]
        gdef = GROUPS[key]
        ep, detail, unit, matrix = S1_ENDPOINTS[p.metric]
        pre = p.study == "pre_treatment"
        ov = veg_ids.get((gdef["gid"], ep, str(int(p.year))), []) if p.study == "main" else []
        r = base(Z15, "csv", i + 2, "literature_summary", "transcribed_in_repo_unverified", gdef, "plot_group", gdef["gid"],
                 row_id=f"ZEN15:{p.study}:{clean(ep.replace('other:', ''))}:{int(p.year)}:{gdef['gid']}", source_id="zengel2015_S1_table",
                 endpoint=ep, endpoint_detail=detail, matrix=matrix, survey_label=f"{int(p.year)} ({p.study})",
                 phase="pre_treatment" if pre else "not_reported", value_original=num_str(p["mean"]), unit_original=unit,
                 statistic="mean", dispersion_type="se", dispersion_value=num_str(p.se), n_replicates=num_str(p.n),
                 harm_unit=unit if ep == "vegetation_cover_total" else "", overlap_row_ids=";".join(ov),
                 notes=f"group mean +- SE from the authors' S1 Table (csv transcribed in the repo; not re-checked against {Z15_XLSX} here); "
                       "the plots are the same physical plots as the Zengel 2022 plot-level rows (not independent)"
                       + ("; plot-level rows for this group and year are linked in overlap_row_ids"
                          if ov else "; plot-level period correspondence not verified"))
        if ep == "sediment_pah":
            r.update(depth_cm_top=num_str(EV.BJ_TPAH_DEPTH_CM[0]), depth_cm_bottom=num_str(EV.BJ_TPAH_DEPTH_CM[1]),
                     pah_sum_definition=f"tPAH, {EV.BJ_TPAH_ANALYTES[0]}-{EV.BJ_TPAH_ANALYTES[1]} compounds (count varies by sample)",
                     analytical_basis="", harmonisation_rule="not_harmonised:PAH sum definition, depth and analytical basis are not "
                     "comparable with other PAH sources; kept as reported")
        if p.study == "planting":
            r["notes"] += ("; planting sub-experiment: 'Mechanical (Control)' is a mechanically treated, unplanted comparator "
                           "(arm treated), not an untreated control")
        s1_rows.append(r)
    rows.extend(s1_rows)
    bay_jimmy_rows.zb_lookup = zb_lookup
    return rows, n_nd


Z21_COLS = (   # column, endpoint, detail, unit, in_zengel_b_column
    ("Oil Cover (%)", "other:surface_oil_cover_pct", "surface oil cover, plot visual estimate (Zengel 2021 dataset)", "%", None),
    ("tpah (mg/kg)", "sediment_pah", "tPAH, plot value (Zengel 2021 dataset column 'tpah (mg/kg)')", "mg/kg", None),
    ("Total Cover (%)", "vegetation_cover_total", "total vegetation cover, plot visual estimate (Zengel 2021 dataset; marsh zone not "
     "stated in the file)", "%", "TotalCover"),
    ("Spartina Cover (%)", "other:spartina_cover_pct", "Spartina cover, plot visual estimate (Zengel 2021 dataset; marsh zone not "
     "stated in the file)", "%", "SpartinaCover"),
    ("Juncus Cover (%)", "other:juncus_cover_pct", "Juncus cover, plot visual estimate (Zengel 2021 dataset)", "%", None),
    ("Paspalum Cover (%)", "other:paspalum_cover_pct", "Paspalum cover, plot visual estimate (Zengel 2021 dataset)", "%", None),
    ("Veg Height (cm)", "other:vegetation_height_cm", "vegetation height (Zengel 2021 dataset; marsh zone not stated in the file)",
     "cm", "VegHeight"),
)
MATRIX_BY_EP = {"other:surface_oil_cover_pct": "not_applicable", "sediment_pah": ""}   # others: vegetation
Z21_TPAH_DEF = ("tPAH as named in the dataset column 'tpah (mg/kg)'; the GRIIDC landing-page description (as relayed by the project "
                "owner in session 2026-12-09) says total PAH including alkylated homologues; analyte list and count are not "
                "stated in the file")


def zengel2021_rows(types: dict, lookup: dict) -> tuple:
    """Zengel 2021 planting-analysis dataset (same Bay Jimmy plots). Treatment labels are checked against the erosion-workbook plot
    types (error on conflict). A total cover, Spartina cover or vegetation height value that is already a Zengel (B) plot-year row
    (identical value required, else error) is kept as a linked duplicate report: same endpoint_detail as the existing row,
    `overlap_row_ids` = that row, and it never counts toward a study (feasibility script, duplicate rule)."""
    f = ROOT / Z21
    d = pd.read_excel(f, sheet_name=Z21_SHEET)
    coords = pd.read_excel(f, sheet_name=Z21_COORD_SHEET)
    coord_labels: dict = {}
    for sid, tr in coords[["SiteID", "Treatment"]].itertuples(index=False):
        coord_labels.setdefault(str(sid).strip(), set()).add(str(tr).strip())
    rows, links = [], []
    for i, p in d.iterrows():
        raw = str(p.SiteID).strip()
        m = re.match(r"^(.*?)\s*\((\w+)\)$", raw)
        base_id, pid = (m.group(1), m.group(2)) if m else (raw, raw)
        label = str(p.Treatment).strip()
        if label not in Z21_TREATMENT:
            raise ValueError(f"Zengel 2021 site {raw}: unknown treatment label {label!r}")
        if pid not in types:
            raise ValueError(f"Zengel 2021 site {raw}: plot {pid} is not in the erosion workbook")
        if types[pid] != Z21_TREATMENT[label]:
            raise ValueError(f"Zengel 2021 site {raw}: treatment {label!r} conflicts with erosion-workbook plot type {types[pid]}")
        if label not in coord_labels.get(base_id, set()):
            raise ValueError(f"Zengel 2021 site {raw}: treatment {label!r} not among the coordinate-sheet labels {coord_labels.get(base_id)}")
        gdef = GROUPS[types[pid]]
        year = int(p.Year)
        for col, ep, detail, unit, zb_col in Z21_COLS:
            val = num_str(p[col])
            kw = {}
            dup = lookup.get((pid, year, ep)) if zb_col else None
            sl = str(year)
            note = f"Zengel 2021 planting-analysis dataset, sheet '{Z21_SHEET}', SiteID {raw}, treatment label {label!r}; the plot is one of the Bay Jimmy plots of Zengel 2015/2022 (not an independent site); lat/lon in the source are not carried"
            if dup:
                rid0, v0, detail = dup
                if float(v0) != float(val):
                    raise ValueError(f"Zengel 2021 {raw} {year} {col}: value {val} differs from the Zengel (B) row {rid0} ({v0})")
                kw["overlap_row_ids"] = rid0
                sl = f"{year} (duplicate report, Zengel 2021 dataset)"
                note += f"; same physical observation and identical value as {rid0}: linked in overlap_row_ids, not counted twice"
                links.append((f"BJ21:{pid}:{year}:{clean(col)}", rid0))
            if ep == "sediment_pah":
                kw.update(pah_sum_definition=Z21_TPAH_DEF, analytical_basis="", depth_cm_top="", depth_cm_bottom="")
                note += ("; matrix, sampling depth and analytical basis (dry/wet weight, normalisation) are not stated in the file; "
                         "not comparable with the 43-45 compound 0-10 cm tPAH of Zengel 2015")
            rows.append(base(Z21, Z21_SHEET, i + 2, "primary_measurement", "source_file_parsed", gdef, "plot", pid,
                             row_id=f"BJ21:{pid}:{year}:{clean(col)}", source_id="zengel2021_griidc_planting", endpoint=ep,
                             endpoint_detail=detail, matrix=MATRIX_BY_EP.get(ep, "vegetation"),
                             survey_label=sl, value_original=val, unit_original=unit, statistic="value", dispersion_type="not_reported",
                             repeated_measure_id=pid, harm_unit=unit if ep == "vegetation_cover_total" else "", notes=note, **kw))
    return rows, links


def literature_verification_rows() -> list:
    """One sidecar row per data/knowledge/literature_effects.csv row (all are ai_extracted): previous status = the csv status and the
    verification_status the v1 table gave the row (blank when the row never entered the table)."""
    d = pd.read_csv(ROOT / LIT)
    v1_rows, _ = literature_rows("v1")
    v2_rows, excl = literature_rows("v2")
    prev = {r["row_id"].split(":")[1]: r["verification_status"] for r in v1_rows}
    in_v2 = {r["row_id"].split(":")[1] for r in v2_rows}
    why = dict(excl)
    out = []
    for _, p in d.iterrows():
        eid = p.effect_id
        out.append(dict(
            row_id=f"LIT:{eid}", effect_id=eid, source_file=LIT, source_sha256=sha(LIT),
            citation=str(p.citation), doi="" if pd.isna(p.doi) else str(p.doi), evidence_kind="ai_extracted",
            extracted_by=str(p.extracted_by), previous_csv_status=str(p.status), previous_checked_by=str(p.checked_by),
            previous_table_verification_status=prev.get(eid, "not_in_table_v1"),
            new_status=TRS.OWNER_BLANKET_VERIFICATION, reviewer="project owner", date="2026-12-09",
            in_treatment_response_v2="yes" if eid in in_v2 else "no", reason_not_in_table=why.get(eid, "") if eid not in in_v2 else "",
            scope_note=ATTEST_SCOPE))
    return out


def literature_rows(version: str = "v2"):
    d = pd.read_csv(ROOT / LIT)
    cat = TR.treated_codes()
    excl = []
    rows = []
    both = d.treated_mean.notna() & d.control_mean.notna()
    for i, p in d.iterrows():
        eid = p.effect_id
        if not both[i]:
            excl.append((eid, "effect-only or qualitative row: no numeric treated and comparator values"))
            continue
        if p.technology == "oiling_effect":
            excl.append((eid, "oiled-versus-unoiled contrast, not a treatment comparison"))
            continue
        if eid in LIT_EXCLUDED:
            excl.append((eid, LIT_EXCLUDED[eid]))
            continue
        doi = "" if pd.isna(p.doi) else str(p.doi)
        sid = f"doi:{doi}" if doi else "cite:" + clean(str(p.citation))[:60]
        ver = "abstract_only_unverified" if p.status == "abstract_only" else "ai_extracted_owner_attested"
        if version == "v2":
            ver = TRS.OWNER_BLANKET_VERIFICATION
        ugroup = f"lit:{doi or clean(str(p.citation))[:60]}"
        uoc = str(p.untreated_oiled_control)
        na = p.technology == "natural_attenuation"
        t_arm = dict(arm="untreated_control", status="untreated", basis="documented_no_treatment", code="", label="natural attenuation") if na else \
            dict(arm="treated", status="treated", basis="", code=p.technology if p.technology in cat else "", label=str(p.technology))
        if na:
            c_arm = dict(arm="unoiled_reference", status="untreated", basis="documented_control_plot", code="", label="")
        elif uoc.startswith("yes"):
            c_arm = dict(arm="untreated_control", status="untreated", basis="documented_no_treatment", code="", label="")
        else:
            c_arm = dict(arm="treatment_unknown", status="treatment_unknown", basis="", code="", label="")
        metric = str(p.metric)
        matrix = "water_column" if "water column" in metric else "sediment" if "sediment" in metric else ""
        pah = re.search(r"PAH\d*", metric)
        for side, a in (("treated", t_arm), ("comparator", c_arm)):
            mean, spread, stype, n = ((p.treated_mean, p.treated_spread, p.treated_spread_type, p.n_treated) if side == "treated"
                                      else (p.control_mean, p.control_spread, p.control_spread_type, p.n_control))
            ns = _int(n)
            st = str(stype).split(" ")[0].lower() if not pd.isna(stype) else ""
            dtype = st if st in ("sd", "se") else "range" if st == "range" else "not_reported"
            sp = _float(spread)
            if dtype != "not_reported" and sp is None:
                dtype = "not_reported"
            flags = []
            if side == "treated" and a["status"] == "treated" and not a["code"]:
                flags.append("technique_code:not_in_catalogue")
            tdays = _float(p.time_since_treatment_days)
            row = dict(
                row_id=f"LIT:{eid}:{side}", source_id=sid, source_file=LIT, source_sheet=str(p.group_file), source_row=str(i + 2),
                source_sha256=sha(LIT), evidence_kind="ai_extracted", verification_status=ver, spill=str(p.spill_or_experiment),
                site=str(p.location) if not pd.isna(p.location) else "not_reported", habitat=str(p.habitat), unit_kind="plot_group",
                unit_id=f"{eid}_{side}", arm=a["arm"], treatment_status=a["status"], untreated_basis=a["basis"],
                technique_code=a["code"], technique_label_original=a["label"] if side == "treated" else "",
                treatment_record_id="", comparator_group_id=f"lit:{eid}", assignment="not_reported",
                oiling_initial="" if pd.isna(p.oiling_degree) else str(p.oiling_degree),
                oiling_initial_basis="assigned_by_source" if not pd.isna(p.oiling_degree) else "not_reported",
                endpoint="other:" + re.sub(r"[^a-z0-9]+", "_", metric.lower()).strip("_")[:54], endpoint_detail=f"{p.outcome}: {metric}",
                matrix=matrix, pah_sum_definition=pah.group(0) if pah else "", phase="post_treatment" if tdays is not None else "not_reported",
                time_origin="treatment, as reported in the source row" if tdays is not None else "",
                days_since_origin=num_str(tdays) if tdays is not None else "", value_original=num_str(mean),
                unit_original=str(p.unit), harmonisation_rule="not_harmonised:literature value kept as reported (ai_extracted; "
                "units, bases and matrices differ between studies)", statistic="value" if ns == 1 else "mean", dispersion_type=dtype,
                dispersion_value=num_str(sp) if dtype != "not_reported" else "", n_replicates=str(ns) if ns else "",
                independence_group=ugroup, missing_flags=";".join(flags),
                notes=f"{p.citation} | {p.source_location} | value_origin={p.value_origin} | extracted_by={p.extracted_by} | "
                      f"checked_by={p.checked_by} | grade={p.grade} | untreated_oiled_control='{uoc}'"
                      + ("" if side == "treated" else "; comparator type as stated by the extraction, not independently verified")
                      + (f"; raw spread text {stype}: {spread}" if dtype == "not_reported" and not pd.isna(spread) else "")
                      + (f"; {OWNER_NOTE}" if version == "v2" else ""))
            if na and side == "comparator":
                row["notes"] += "; comparator taken as the unoiled reference named in the metric 'oiled minus reference shoreline retreat'"
            rows.append(row)
    return rows, excl


LIT_EXCLUDED = {
    "B023": "ratio of post-recovery abundances: derived ratio, not a per-arm observation",
    "B024": "time to convergence (abstract only): derived duration, not a per-arm observation",
    "B030": "pressure threshold, not an outcome of a treated unit",
    "B031": "synthesis of recovery time (abstract only), not a per-arm observation",
    "B054": "before/overnight comparison of one treated area, not treated vs untreated",
    "B055": "count of listed products, not an outcome",
}


def _float(x):
    try:
        f = float(x)
    except (TypeError, ValueError):
        return None
    return f if f == f else None


def _int(x):
    f = _float(x)
    return int(f) if f is not None and f >= 1 and f == int(f) else None


def build(version: str = "v2"):
    """Return (rows, n_nd, excluded). v1 = the Session 4 record; v2 adds the Zengel 2021 rows and the owner blanket attestation."""
    if version not in VERSIONS:
        raise ValueError(f"version must be one of {VERSIONS}")
    warnings.filterwarnings("ignore")
    bj, n_nd = bay_jimmy_rows()
    lit, excluded = literature_rows(version)
    z21 = []
    if version == "v2":
        lookup = dict(bay_jimmy_rows.zb_lookup)
        z21, _ = zengel2021_rows(plot_types(), lookup)
    rows = [TRS.finalize(r) for r in bj + z21 + lit]
    problems = TRS.validate_table(rows)
    if problems:
        raise ValueError("table does not validate:\n" + "\n".join(problems[:30]))
    return rows, n_nd, excluded


def manifest(rows, n_nd, excluded, version: str = "v1") -> dict:
    inputs = {rel: sha(rel) for rel in sorted({r["source_file"] for r in rows} | {Z15_XLSX})}
    fname = "treatment_response_v1.csv" if version == "v1" else "treatment_response_v2.csv"
    c = lambda k: dict(sorted(Counter(r[k] for r in rows).items()))                      # noqa: E731
    by_src = Counter(r["source_id"] for r in rows)
    out = {
        "schema_version": TRS.SCHEMA_VERSION, "linked_schema": TRS.LINKED_SCHEMA, "generated_by": GENERATED_BY,
        "output": f"results/v6_2_treatment/{fname}", "n_rows": len(rows), "inputs_sha256": inputs,
        "hash_policy": IG.RAW_BYTES, "rows_by_source": dict(sorted(by_src.items())), "rows_by_evidence_kind": c("evidence_kind"),
        "rows_by_endpoint": c("endpoint"), "rows_by_arm": c("arm"), "rows_by_verification_status": c("verification_status"),
        "rows_by_independence_group": {k: v for k, v in sorted(Counter(r["independence_group"] for r in rows).items())
                                       if k == GROUP} | {"lit:*": sum(1 for r in rows if r["independence_group"].startswith("lit:"))},
        "rows_with_harmonised_value": sum(1 for r in rows if r["value_harmonised"] != ""),
        "zengel2015_nd_rows_skipped": n_nd,
        "literature_rows_excluded_by_reason": {why: sum(1 for _, w in excluded if w == why) for why in sorted({w for _, w in excluded})},
        "literature_rows_excluded_ids": {why: [e for e, w in excluded if w == why] for why in sorted({w for _, w in excluded})
                                          if not why.startswith("effect-only")},
        "literature_effect_only_ids": [e for e, w in excluded if w.startswith("effect-only")],
        "not_opened": ["data/external/dwh_treatment/CWV_Feb2011_FieldObservations.tar", "results/evthd_qualification/",
                       "results/refugio_qualification/", "data/external/evthd_goa/", "data/external/evos_lingering_oil/"],
        "note": "Descriptive evidence table. No effect size, model or ranking. Software validation is not scientific validation.",
    }
    if version == "v2":
        z = [r for r in rows if r["source_id"] == "zengel2021_griidc_planting"]
        out["table_version"] = "v2"
        out["supersedes_for_current_use"] = "results/v6_2_treatment/treatment_response_v1.csv (kept unchanged as the Session 4 record)"
        out["zengel2021_rows"] = len(z)
        out["zengel2021_rows_linked_duplicates_of_zengel_B"] = sum(1 for r in z if r["overlap_row_ids"])
        out["zengel2021_rows_new_physical_observations"] = sum(1 for r in z if not r["overlap_row_ids"])
        out["literature_verification_sidecar"] = "results/v6_2_treatment/literature_verification.csv"
        out["literature_verification_note"] = ATTEST_SCOPE
        out["noaa_orr42_pdf"] = "data/external/dwh_treatment/NOAA_TM_NOS_ORR_42.pdf present; not ingested, not georeferenced (needs its own protocol)"
    return out


def write_csv(path: Path, fields, rows) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(fields), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main(version: str = "v2", out: Path | None = None) -> int:
    out = Path(out) if out else OUT
    rows, n_nd, excluded = build(version)
    out.mkdir(parents=True, exist_ok=True)
    if version == "v1":
        write_csv(out / "treatment_response_v1.csv", TRS.COLUMNS, rows)
        (out / "treatment_response_manifest.json").write_text(
            json.dumps(manifest(rows, n_nd, excluded, "v1"), indent=2, sort_keys=False) + "\n", encoding="utf-8")
    else:
        write_csv(out / "treatment_response_v2.csv", TRS.COLUMNS, rows)
        write_csv(out / "treatment_response_dictionary_v2.csv",
                  ["field", "type", "allowed_values", "required", "description", "missing_value_rule"], TRS.dictionary_rows())
        side = literature_verification_rows()
        write_csv(out / "literature_verification.csv", list(side[0]), side)
        (out / "treatment_response_v2_manifest.json").write_text(
            json.dumps(manifest(rows, n_nd, excluded, "v2") | {"literature_verification_rows": len(side),
                       "literature_verification_rows_in_table": sum(1 for r in side if r["in_treatment_response_v2"] == "yes")},
                       indent=2, sort_keys=False) + "\n", encoding="utf-8")
    print(f"wrote {len(rows)} rows ({version}) to {out}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v2", choices=VERSIONS)
    ap.add_argument("--out", default=None, help="output directory (default results/v6_2_treatment; use a scratch dir to test v1)")
    a = ap.parse_args()
    sys.exit(main(a.version, a.out))
