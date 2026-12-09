"""Treatment-response evidence table schema "treatment-response/1" (V6.2 Session 4, Task C).

One row is one observation (or one reported summary statistic) of a treated or comparator unit at a time. A row links to a
`treatment_records/1` record (`treatment_record_id`) and never replaces it: the status vocabulary, the `untreated` /
`treatment_unknown` distinction and `status_from_label` are imported from `treatment_records`.

Schema and validators only. Nothing here computes an effect size, fits a model or ranks a treatment.

Rules enforced by `validate_row` / `validate_table`:
- Missing is blank plus an explicit entry in `missing_flags` (`field:not_reported`). Nothing is imputed.
- `untreated_control` / `unoiled_reference` rows need a documented basis (`treatment_records.UNTREATED_BASES`). A missing
  treatment record is `treatment_unknown`, never `untreated`.
- `technique_code` is blank or one of `treatment_records.treated_codes()` (the Scenario Studio screening catalogue plus
  `treated_unspecified`). A code is never inferred from free text; an unmatched label stays in `technique_label_original`
  and the row carries `technique_code:not_in_catalogue`.
- A harmonised value is allowed only where the original is already on the endpoint's canonical unit and basis
  (`CANONICAL_UNITS`). PAH sums, matrices and analytical bases are never merged: `value_harmonised` stays blank.
- Within an `independence_group` a physical observation appears once (`physical_key`); a second source reporting the same
  observation is a separate row only if it is a different aggregation level, and then it lists the plot-level rows it
  summarises in `overlap_row_ids`.
"""
from __future__ import annotations

import datetime as dt
import math
import re
from dataclasses import dataclass

from src.shoreline_remediation import treatment_records as TR

SCHEMA_VERSION = "treatment-response/1"
LINKED_SCHEMA = TR.SCHEMA_VERSION
STATUSES = TR.STATUSES
NOT_REPORTED = "not_reported"

EVIDENCE_KINDS = ("primary_measurement", "derived_value", "literature_summary", "ai_extracted", "illustrative_assumption")
OWNER_BLANKET_VERIFICATION = "owner_verified_blanket_2026-12-09"
VERIFICATION_STATUSES = ("source_file_parsed", "transcribed_in_repo_unverified", "ai_extracted_owner_attested",
                         "ai_extracted_unverified", "abstract_only_unverified", "not_applicable", OWNER_BLANKET_VERIFICATION)
# statuses under which an ai_extracted row counts as human-verified (frozen feasibility protocol section 1). The blanket status
# is a project-owner attestation made in session on 2026-12-09: it is not a row-by-row source check and not an expert review.
HUMAN_VERIFIED_STATUSES = (OWNER_BLANKET_VERIFICATION,)
ARMS = ("treated", "untreated_control", "unoiled_reference", "treatment_unknown")
ASSIGNMENTS = ("not_reported", "non_random_class", "random_within_class", "random")
PHASES = ("pre_treatment", "post_treatment", "spans_treatment", "not_reported")
OILING_BASES = ("measured", "assigned_by_source", NOT_REPORTED)
FIXED_ENDPOINTS = ("cumulative_shoreline_retreat", "vegetation_cover_total", "stem_density", "sediment_pah", "soil_tph")
ENDPOINT_OTHER = re.compile(r"^other:[a-z0-9_]{2,60}$")
STATISTICS = ("value", "mean", "median")
DISPERSION_TYPES = ("sd", "se", "ci95", "range", "not_reported")
UNIT_KINDS = TR.UNIT_KINDS + ("transect",)
MATRICES = ("marsh_surface_soil", "sediment", "water_column", "oil", "tissue", "vegetation", "intertidal_biota", "not_applicable",
            NOT_REPORTED)
# endpoints that may carry a harmonised value, with the only (unit, basis) they accept as already canonical
CANONICAL_UNITS = {"cumulative_shoreline_retreat": "m", "vegetation_cover_total": "%", "other:marsh_edge_erosion_rate": "m/yr"}
PAH_ENDPOINTS = ("sediment_pah",)
ID_PATTERN = re.compile(r"^[A-Za-z0-9_.:+()=\- ]{1,120}$")
FLAGGABLE = ("source_row", "date", "survey_label", "days_since_origin", "oiling_initial", "dispersion_value", "dispersion_type",
             "n_replicates", "depth_cm_top", "depth_cm_bottom", "pah_sum_definition", "analytical_basis", "technique_code",
             "treatment_record_id", "value_harmonised", "matrix")


@dataclass(frozen=True)
class FieldSpec:
    name: str
    type: str
    allowed: str
    required: str          # "yes" | "if_available" (blank needs a missing flag) | "no"
    description: str
    missing_rule: str


def _fs(*a):
    return FieldSpec(*a)


BLANK_FLAG = "blank allowed only with `<field>:not_reported` in missing_flags"
FIELDS = (
    _fs("row_id", "string", "1-120 chars; letters, digits, _ . : + ( ) = - space", "yes", "Stable, unique row key built from the source and the observation, never from row order.", "never missing"),
    _fs("schema_version", "string", SCHEMA_VERSION, "yes", "Schema of this row.", "never missing"),
    _fs("source_id", "string", "free label", "yes", "Source label (dataset or literature source).", "never missing"),
    _fs("source_file", "string", "repo-relative path", "yes", "File the value was parsed from.", "never missing"),
    _fs("source_sheet", "string", "sheet name or column group", "yes", "Sheet (xlsx) or table name; `csv` for flat files.", "never missing"),
    _fs("source_row", "string", "row number or cell reference in source_file/source_sheet", "if_available", "Row in the source (spreadsheet row number for xlsx/csv data row index +2 for csv).", BLANK_FLAG),
    _fs("source_sha256", "string", "64 hex", "yes", "SHA-256 of source_file, raw-bytes policy (src/shoreline_remediation/integrity.py).", "never missing"),
    _fs("evidence_kind", "enum", "|".join(EVIDENCE_KINDS), "yes", "primary_measurement: value read from a source data file as measured; derived_value: computed from primary rows or authors' derived rates; literature_summary: summary statistic published in a paper and transcribed in the repo; ai_extracted: extracted by an AI agent from a PDF/web page without independent human check; illustrative_assumption: starter or prior without data.", "never missing"),
    _fs("verification_status", "enum", "|".join(VERIFICATION_STATUSES), "yes", "How the value was checked against the original.", "never missing"),
    _fs("spill", "string", "free label", "yes", "Spill or experiment.", "never missing"),
    _fs("site", "string", "free label", "yes", "Site or study area.", "never missing"),
    _fs("habitat", "string", "free label", "yes", "Habitat as stated by the source.", "never missing"),
    _fs("unit_kind", "enum", "|".join(UNIT_KINDS), "yes", "Kind of observed unit.", "never missing"),
    _fs("unit_id", "string", "ID_PATTERN", "yes", "Unit identifier (plot, plot_group, transect, ...).", "never missing"),
    _fs("arm", "enum", "|".join(ARMS), "yes", "Role of the unit: treated; untreated_control (documented oiled, untreated comparator); unoiled_reference; treatment_unknown (no treatment record).", "never missing"),
    _fs("treatment_status", "enum", "|".join(STATUSES), "yes", "treatment_records status. An unoiled reference is `untreated` with a documented basis.", "never missing"),
    _fs("untreated_basis", "enum", "|".join(TR.UNTREATED_BASES), "no", "Required when treatment_status is untreated.", "blank unless untreated"),
    _fs("technique_code", "enum", "catalogued code (treatment_records.treated_codes()) or blank", "if_available", "Catalogued technique only; never inferred from free text.", BLANK_FLAG + "; `technique_code:not_in_catalogue` if a label exists but is not catalogued; blank without flag for untreated/reference arms"),
    _fs("technique_label_original", "string", "free text", "no", "Technique label exactly as the source gives it (kept beside the catalogued code).", "blank if none"),
    _fs("treatment_record_id", "string", "treatment_records record_id", "if_available", "Link to the treatment_records/1 record of the unit or group; not a copy of its fields.", BLANK_FLAG),
    _fs("comparator_group_id", "string", "free label", "yes", "Units that share a control or comparator within one comparison set carry the same id.", "never missing"),
    _fs("assignment", "enum", "|".join(ASSIGNMENTS), "yes", "How units were assigned to arms, as stated in the repo's source notes.", "`not_reported`"),
    _fs("oiling_initial", "string", "as reported (e.g. Heavy, NOO)", "if_available", "Initial oiling class as reported.", BLANK_FLAG),
    _fs("oiling_initial_basis", "enum", "|".join(OILING_BASES), "yes", "measured, or assigned_by_source (class given, measurement not in this row).", "`not_reported`"),
    _fs("endpoint", "enum", "|".join(FIXED_ENDPOINTS) + "|other:<slug>", "yes", "Endpoint.", "never missing"),
    _fs("endpoint_detail", "string", "free text", "yes", "What exactly was measured and in what form.", "never missing"),
    _fs("matrix", "enum", "|".join(MATRICES), "if_available", "Sampled matrix.", BLANK_FLAG),
    _fs("depth_cm_top", "number", ">=0", "if_available", "Top of sampled depth interval, cm.", BLANK_FLAG),
    _fs("depth_cm_bottom", "number", ">= depth_cm_top", "if_available", "Bottom of sampled depth interval, cm.", BLANK_FLAG),
    _fs("pah_sum_definition", "string", "free text", "if_available", "PAH sum definition (analyte set); required for sediment_pah or any PAH value.", BLANK_FLAG),
    _fs("analytical_basis", "string", "free text", "if_available", "dry/wet weight, organic-carbon normalised, ratio to hopane, ...; required for concentrations.", BLANK_FLAG),
    _fs("date", "date", "ISO date", "if_available", "Observation date.", BLANK_FLAG),
    _fs("survey_label", "string", "free text", "if_available", "Survey/period label when no date is given (year or period).", BLANK_FLAG),
    _fs("phase", "enum", "|".join(PHASES), "yes", "Observation relative to the treatment: pre_treatment, post_treatment, spans_treatment (a period covering it) or not_reported (treatment dates are not recorded).", "`not_reported`"),
    _fs("time_origin", "string", "free text", "no", "What days_since_origin counts from.", "blank if days_since_origin blank"),
    _fs("days_since_origin", "number", "any", "if_available", "Days from time_origin to the observation (as reported by literature rows).", BLANK_FLAG),
    _fs("value_original", "number", "finite", "yes", "Value exactly as reported (float parsed without rounding).", "row is not created if absent"),
    _fs("unit_original", "string", "free text", "yes", "Unit exactly as reported.", "never missing"),
    _fs("value_harmonised", "number", "finite; equals value_original", "if_available", "Only where the original is already on the endpoint's canonical unit and basis.", BLANK_FLAG + "; reason in harmonisation_rule"),
    _fs("unit_harmonised", "string", "CANONICAL_UNITS", "no", "Canonical unit when value_harmonised is set.", "blank with value_harmonised"),
    _fs("harmonisation_rule", "string", "identity_canonical_unit:<unit> | not_harmonised:<reason>", "yes", "Rule applied or reason none was applied.", "never missing"),
    _fs("statistic", "enum", "|".join(STATISTICS), "yes", "What value_original is.", "never missing"),
    _fs("dispersion_type", "enum", "|".join(DISPERSION_TYPES), "yes", "Type of dispersion reported.", "`not_reported`"),
    _fs("dispersion_value", "number", ">=0", "if_available", "Dispersion value as reported.", BLANK_FLAG),
    _fs("n_replicates", "integer", ">=1", "if_available", "Replicates behind a mean or summary.", BLANK_FLAG),
    _fs("repeated_measure_id", "string", "free label", "no", "Entity measured repeatedly (plot, transect); rows sharing it are not independent.", "blank if none"),
    _fs("independence_group", "string", "free label", "yes", "Rows from the same physical units share one group even across sources.", "never missing"),
    _fs("overlap_row_ids", "string", "row_ids separated by ;", "no", "Plot-level rows that this summary row aggregates (same physical observations).", "blank if none"),
    _fs("physical_key", "string", "derived", "yes", "Key of the physical observation (independence group, unit, endpoint, matrix, depth, time, statistic level).", "never missing"),
    _fs("missing_flags", "string", "`field:not_reported` separated by ;", "no", "Explicit missing-value flags.", "blank when nothing is missing"),
    _fs("notes", "string", "free text", "no", "Caveats.", "blank if none"),
)
COLUMNS = tuple(f.name for f in FIELDS)
_NUMERIC = {f.name for f in FIELDS if f.type in ("number", "integer")}


def dictionary_rows() -> list:
    return [{"field": f.name, "type": f.type, "allowed_values": f.allowed, "required": f.required,
             "description": f.description, "missing_value_rule": f.missing_rule} for f in FIELDS]


def _blank(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v)) or str(v).strip() == ""


def _num(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def flags(row: dict) -> set:
    return {t.strip() for t in str(row.get("missing_flags", "") or "").split(";") if t.strip()}


def physical_key(row: dict) -> str:
    """Key of a physical observation within an independence group. The aggregation level (unit_kind, statistic) is part of it,
    so a group mean and the plot values it summarises are different keys (linked through `overlap_row_ids`)."""
    parts = [row.get(k, "") for k in ("independence_group", "unit_kind", "unit_id", "endpoint", "endpoint_detail", "matrix",
                                      "depth_cm_top", "depth_cm_bottom", "pah_sum_definition", "analytical_basis", "date",
                                      "survey_label", "statistic", "arm", "repeated_measure_id")]
    return "|".join("" if _blank(p) else str(p) for p in parts)


def validate_row(row: dict, catalogue=None) -> list:
    """Problems with one row (a dict with the schema fields); [] when valid. `catalogue` defaults to the Scenario Studio
    technique catalogue plus `treated_unspecified`."""
    r = {k: ("" if _blank(v) else v) for k, v in row.items()}
    g = lambda k: r.get(k, "")                                                          # noqa: E731
    out = []
    missing_cols = [c for c in COLUMNS if c not in r]
    if missing_cols:
        return [f"missing columns {missing_cols}"]
    if g("schema_version") != SCHEMA_VERSION:
        out.append(f"schema_version must be {SCHEMA_VERSION}")
    for k in ("row_id", "unit_id"):
        if not ID_PATTERN.match(str(g(k))):
            out.append(f"{k} must match {ID_PATTERN.pattern} (got {g(k)!r})")
    for k in ("source_id", "source_file", "source_sheet", "spill", "site", "habitat", "endpoint_detail", "unit_original",
              "comparator_group_id", "independence_group", "harmonisation_rule", "source_sha256"):
        if not str(g(k)).strip():
            out.append(f"{k} is required")
    if g("source_sha256") and not re.fullmatch(r"[0-9a-f]{64}", str(g("source_sha256"))):
        out.append("source_sha256 must be 64 lowercase hex characters")
    for k, allowed in (("evidence_kind", EVIDENCE_KINDS), ("verification_status", VERIFICATION_STATUSES), ("arm", ARMS),
                       ("treatment_status", STATUSES), ("unit_kind", UNIT_KINDS), ("assignment", ASSIGNMENTS),
                       ("oiling_initial_basis", OILING_BASES), ("phase", PHASES), ("statistic", STATISTICS),
                       ("dispersion_type", DISPERSION_TYPES)):
        if g(k) not in allowed:
            out.append(f"{k} must be one of {allowed} (got {g(k)!r})")
    ep = str(g("endpoint"))
    if ep not in FIXED_ENDPOINTS and not ENDPOINT_OTHER.match(ep):
        out.append(f"endpoint must be one of {FIXED_ENDPOINTS} or 'other:<slug>' (got {ep!r})")
    if g("matrix") and g("matrix") not in MATRICES:
        out.append(f"matrix must be one of {MATRICES}")
    fl = flags(r)
    for t in fl:
        if not re.fullmatch(r"[a-z_]+:(not_reported|not_in_catalogue|not_applicable)", t):
            out.append(f"malformed missing flag {t!r}")
    # numbers
    for k in _NUMERIC:
        if g(k) != "" and _num(g(k)) is None:
            out.append(f"{k} must be a finite number (got {g(k)!r})")
    if _num(g("value_original")) is None:
        out.append("value_original is required and must be a finite number")
    if g("dispersion_value") != "" and (_num(g("dispersion_value")) or 0) < 0:
        out.append("dispersion_value must be >= 0")
    if g("n_replicates") != "":
        n = _num(g("n_replicates"))
        if n is None or n < 1 or n != int(n):
            out.append("n_replicates must be an integer >= 1")
    if g("date") != "":
        try:
            dt.date.fromisoformat(str(g("date")))
        except ValueError:
            out.append(f"date must be an ISO date (got {g('date')!r})")
    top, bot = _num(g("depth_cm_top")), _num(g("depth_cm_bottom"))
    if (top is None) != (bot is None):
        out.append("depth_cm_top and depth_cm_bottom must be given together")
    if top is not None and bot is not None and (top < 0 or bot < top):
        out.append("depth interval must satisfy 0 <= top <= bottom")
    # treatment logic
    st, arm = g("treatment_status"), g("arm")
    if st == "untreated" and g("untreated_basis") not in TR.UNTREATED_BASES:
        out.append(f"an untreated row needs untreated_basis in {TR.UNTREATED_BASES}")
    if st != "untreated" and g("untreated_basis"):
        out.append("untreated_basis is only for untreated rows")
    if arm in ("untreated_control", "unoiled_reference") and st != "untreated":
        out.append(f"arm {arm} requires treatment_status untreated (a missing record is treatment_unknown, never untreated)")
    if arm == "treated" and st != "treated":
        out.append("arm treated requires treatment_status treated")
    if arm == "treatment_unknown" and st != "treatment_unknown":
        out.append("arm treatment_unknown requires treatment_status treatment_unknown")
    if st == "treatment_unknown" and arm != "treatment_unknown":
        out.append("treatment_status treatment_unknown requires arm treatment_unknown")
    cat = tuple(TR.treated_codes()) if catalogue is None else tuple(catalogue)
    code = g("technique_code")
    if code and code not in cat:
        out.append(f"technique_code {code!r} is not in the catalogue (a code is never inferred from free text)")
    if st == "treated" and not code and "technique_code:not_in_catalogue" not in fl and "technique_code:not_reported" not in fl:
        out.append("a treated row without a catalogued technique_code needs technique_code:not_in_catalogue or :not_reported")
    if st != "treated" and code:
        out.append("technique_code is only for treated rows")
    # explicit missing flags
    for k in FLAGGABLE:
        if g(k) == "" and not any(t.startswith(k + ":") for t in fl) and not _flag_exempt(k, r, fl):
            out.append(f"{k} is blank without an explicit {k}:not_reported flag")
    # concentrations
    if ep in PAH_ENDPOINTS or "pah" in ep:
        for k in ("pah_sum_definition", "analytical_basis", "matrix"):
            if g(k) == "" and f"{k}:not_reported" not in fl:
                out.append(f"PAH row needs {k} or {k}:not_reported")
    # harmonisation
    hv, hu = g("value_harmonised"), g("unit_harmonised")
    if hv != "":
        if ep in PAH_ENDPOINTS or "pah" in ep:
            out.append("a PAH value is never harmonised across sums, matrices or bases")
        if ep not in CANONICAL_UNITS:
            out.append(f"endpoint {ep!r} has no canonical unit; value_harmonised must be blank")
        elif g("unit_original") != CANONICAL_UNITS[ep] or hu != CANONICAL_UNITS[ep]:
            out.append(f"value_harmonised needs unit_original and unit_harmonised = {CANONICAL_UNITS[ep]!r}")
        if _num(hv) is None or _num(hv) != _num(g("value_original")):
            out.append("value_harmonised must equal value_original (identity rule only)")
        if not str(g("harmonisation_rule")).startswith("identity_canonical_unit:"):
            out.append("harmonisation_rule must be identity_canonical_unit:<unit> when value_harmonised is set")
        if g("evidence_kind") in ("ai_extracted", "illustrative_assumption"):
            out.append("ai_extracted and illustrative rows are not harmonised")
    else:
        if hu:
            out.append("unit_harmonised without value_harmonised")
        if not str(g("harmonisation_rule")).startswith("not_harmonised:"):
            out.append("harmonisation_rule must be not_harmonised:<reason> when value_harmonised is blank")
    if g("statistic") in ("mean", "median") and g("dispersion_type") == "not_reported" and g("dispersion_value") != "":
        out.append("dispersion_value given but dispersion_type is not_reported")
    if g("dispersion_type") not in ("", "not_reported") and g("dispersion_value") == "" and "dispersion_value:not_reported" not in fl:
        out.append("dispersion_type given without dispersion_value")
    if g("days_since_origin") != "" and not g("time_origin"):
        out.append("days_since_origin needs time_origin")
    if g("evidence_kind") == "ai_extracted" and g("verification_status") in ("source_file_parsed",):
        out.append("ai_extracted rows cannot be source_file_parsed")
    if g("evidence_kind") == "primary_measurement" and g("verification_status") != "source_file_parsed":
        out.append("primary_measurement rows must be source_file_parsed")
    return out


def _flag_exempt(k: str, r: dict, fl: set) -> bool:
    """Fields whose blank is meaningful without a flag."""
    if k == "technique_code":
        return r.get("treatment_status") != "treated"
    if k in ("date", "survey_label"):
        return bool(r.get("date") or r.get("survey_label"))        # one of the two is enough
    if k == "days_since_origin":
        return True                                                 # derived; absence follows from date / origin
    if k in ("pah_sum_definition", "analytical_basis"):
        return not (str(r.get("endpoint")) in PAH_ENDPOINTS or "pah" in str(r.get("endpoint")) or "tph" in str(r.get("endpoint"))
                    or "concentration" in str(r.get("endpoint")))
    if k in ("depth_cm_top", "depth_cm_bottom"):
        return r.get("matrix") in ("not_applicable", "vegetation", "water_column", "intertidal_biota")
    if k == "value_harmonised":
        return True                                                 # covered by harmonisation_rule
    if k == "matrix":
        return False
    if k == "source_row":
        return False
    return False


def validate_table(rows, catalogue=None) -> list:
    """Table-level problems: unique row_id, no duplicate physical observation within an independence group, correct
    `physical_key`, resolvable overlap links, no harmonised value where bases differ within a comparison of one endpoint."""
    out, ids, keys = [], {}, {}
    rows = list(rows)
    for i, r in enumerate(rows):
        rid = r.get("row_id", "")
        if rid in ids:
            out.append(f"duplicate row_id {rid!r} (rows {ids[rid]} and {i})")
        ids[rid] = i
        pk = physical_key(r)
        if r.get("physical_key", "") != pk:
            out.append(f"{rid}: physical_key does not match its fields")
        if pk in keys:
            out.append(f"duplicate physical observation {pk!r} in rows {keys[pk]} and {i} (same independence_group)")
        keys[pk] = i
        for p in validate_row(r, catalogue):
            out.append(f"{rid}: {p}")
    for r in rows:
        for o in [x for x in str(r.get("overlap_row_ids", "") or "").split(";") if x]:
            if o not in ids:
                out.append(f"{r.get('row_id')}: overlap_row_ids refers to unknown row {o!r}")
    # harmonised values of one endpoint must share one canonical unit and basis (no mixing of PAH sums, matrices, bases)
    by_ep: dict = {}
    for r in rows:
        if not _blank(r.get("value_harmonised")):
            by_ep.setdefault(r["endpoint"], set()).add((r.get("unit_harmonised"), r.get("matrix") or "", r.get("analytical_basis") or "",
                                                       r.get("pah_sum_definition") or ""))
    for ep, bases in by_ep.items():
        units = {b[0] for b in bases}
        if len(units) > 1 or any(b[3] or b[2] for b in bases):
            out.append(f"endpoint {ep}: harmonised values mix units or carry PAH/basis definitions {sorted(bases)}")
    return out


def status_for_label(label) -> str:
    """Treatment status for a source label; delegates to treatment_records (a blank label is treatment_unknown)."""
    return TR.status_from_label(label)


def finalize(row: dict) -> dict:
    """Complete a row built from source values: add `field:not_reported` for every blank flaggable field that needs one,
    keep any flag already present (e.g. `technique_code:not_in_catalogue`), and set `physical_key`. Never fills a value."""
    r = {c: ("" if _blank(row.get(c)) else row.get(c)) for c in COLUMNS}
    r["schema_version"] = SCHEMA_VERSION
    fl = flags(r)
    for k in FLAGGABLE:
        if r[k] == "" and not _flag_exempt(k, r, fl) and not any(t.startswith(k + ":") for t in fl):
            fl.add(f"{k}:not_reported")
    # value_harmonised blank is explained by harmonisation_rule, not by a flag
    fl = {t for t in fl if t != "value_harmonised:not_reported" and not (t.startswith("days_since_origin") and False)}
    r["missing_flags"] = ";".join(sorted(fl))
    r["physical_key"] = physical_key(r)
    return r
