"""International shoreline cases: loaders and checks (docs/INTERNATIONAL_VALIDATION_PLAN.md, Stage 1). No Streamlit import.

Data: data/external/intl_cases/ (see SOURCE.md there). Four locations: the Bay Jimmy development site and three external
incidents (Bouchard B-120 at Ram Island, Amoco Cadiz at Île Grande, Hebei Spirit on the Taean coast).

Rules enforced here:
- Case IDs carry a LOCAL- or INTL- prefix and can never be read as a Louisiana cell ID ("8018_32612" form).
- A case is plotted only with finite, in-range coordinates **and** a named location source; otherwise it is list-only.
  Every external point is an approximate study-area point, never a measured station.
- Observations keep their original value and unit. Conversions (feet to metres, increments, elapsed years) are derived here
  in separate columns and are never written back to the data files.
- Duplicate station/survey/variable rows, unexpected units and unknown evidence statuses are errors, not silently fixed.
- Treatment that the source does not document stays "unknown"; trampling categories are not treatments.
- A case marker grants no forecast eligibility. Eligibility comes only from endpoints.csv and validation/intl_benchmark.py.
"""
from __future__ import annotations

import datetime as dt
import math
import re
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "external" / "intl_cases"
RESULTS = ROOT / "results" / "intl_validation"
FT_TO_M = 0.3048

LOCAL_CASE = "LOCAL-BAYJIMMY"
CASE_PREFIXES = ("LOCAL-", "INTL-")
CELL_ID = re.compile(r"^\d+_\d+$")
POINT_KINDS = {"mapped_cell": "Mapped site cell (measured centroid)",
               "approximate_study_area": "Approximate study-area point (not a sampling station)"}

# Evidence status per case-endpoint pair. Plan Stage 2.6 separates unavailable records, incompatible endpoint, evaluated with
# poor performance and passed criteria; the extra states keep development-site, training-overlap, exploratory and
# display-only results from being read as any of those.
STATUSES = {
    "development_site": "Development site: scores are within-site, not external validation",
    "evaluated_exploratory": "Evaluated as an exploratory transfer: no agreed error criterion, so it cannot pass",
    "evaluated_poor_performance": "Evaluated: did not meet its agreed criteria",
    "passed_endpoint_criteria": "Passed its agreed endpoint criteria (promotion still needs separate scientific review)",
    "incompatible_endpoint": "Incompatible endpoint: the measured outcome does not match what the model predicts",
    "unavailable_records": "Records unavailable: the observations needed for a test could not be obtained",
    "training_overlap": "Used in model development: can illustrate, cannot independently validate",
    "summary_display_only": "Published summary shown at its original resolution; not scorable",
}
SCOPES = ("within_site", "exploratory_transfer", "in_scope", "none")
STAKE_VARIABLES = {"scarp_edge_distance_to_stake": "Scarp-edge distance to stake (lateral retreat)",
                   "scarp_height": "Scarp height", "undercut_depth": "Undercut depth"}


class CaseDataError(ValueError):
    """A case file breaks one of the rules in the module docstring."""


# ------------------------------------------------------------------ generic checks (also used by the tests on fixtures)

def check_case_id(case_id: str) -> None:
    if not isinstance(case_id, str) or not case_id.startswith(CASE_PREFIXES) or CELL_ID.match(case_id):
        raise CaseDataError(f"case id {case_id!r} must start with LOCAL- or INTL- and must not look like a cell id")


def coordinate_ok(lat, lon) -> bool:
    """True for finite latitude/longitude inside the valid ranges. Strings that parse as numbers are accepted."""
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return False
    return math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180


def check_no_duplicates(df: pd.DataFrame, keys: list, what: str) -> None:
    dup = df[df.duplicated(keys, keep=False)]
    if not dup.empty:
        first = dup.iloc[0][keys].to_dict()
        raise CaseDataError(f"{what}: {len(dup)} rows share {keys} (first: {first})")


def check_units(df: pd.DataFrame, column: str, allowed: set, what: str) -> None:
    bad = sorted(set(df[column].dropna().astype(str)) - set(allowed))
    if bad:
        raise CaseDataError(f"{what}: unexpected unit(s) {bad}; expected {sorted(allowed)}")


def treatment_status(text) -> str:
    """'unknown' unless the source text names a documented treatment without qualification. Never infers 'untreated'."""
    t = str(text or "").strip().lower()
    if not t or t.startswith("unknown") or "not documented" in t or "unknown at stake level" in t:
        return "unknown"
    return "documented"


# ------------------------------------------------------------------ cases and endpoints

@lru_cache(maxsize=1)
def load_cases(path: str = str(DATA / "cases.csv")) -> pd.DataFrame:
    """Case registry with resolved coordinates and a `mappable` flag. Bay Jimmy takes its point from the mapped cell."""
    d = pd.read_csv(path, dtype=str, keep_default_na=False)
    for cid in d.case_id:
        check_case_id(cid)
    check_no_duplicates(d, ["case_id"], "cases.csv")
    lat, lon = [], []
    for r in d.itertuples():
        if r.point_kind == "mapped_cell":
            row = _bay_jimmy_cell()
            lat.append(row["lat"] if row else None)
            lon.append(row["lon"] if row else None)
        else:
            lat.append(float(r.lat) if coordinate_ok(r.lat, r.lon) else None)
            lon.append(float(r.lon) if coordinate_ok(r.lat, r.lon) else None)
    d["lat"], d["lon"] = lat, lon
    unknown_kind = set(d.point_kind) - set(POINT_KINDS)
    if unknown_kind:
        raise CaseDataError(f"cases.csv: unknown point_kind {sorted(unknown_kind)}")
    d["mappable"] = [coordinate_ok(a, b) and bool(src.strip()) for a, b, src in zip(d.lat, d.lon, d.location_source)]
    d["spatial_precision_km"] = pd.to_numeric(d.spatial_precision_km, errors="coerce")
    d["regional_zoom"] = pd.to_numeric(d.regional_zoom, errors="coerce")
    return d


def _bay_jimmy_cell() -> dict | None:
    from src.shoreline_remediation import map_sites as M
    try:
        return M.cell_by_id(M.EXAMPLE_CELL)
    except Exception:
        return None


def case(case_id: str) -> dict | None:
    d = load_cases()
    row = d[d.case_id == case_id]
    return None if row.empty else row.iloc[0].to_dict()


def case_ids() -> list:
    return load_cases().case_id.tolist()


@lru_cache(maxsize=1)
def load_endpoints(path: str = str(DATA / "endpoints.csv")) -> pd.DataFrame:
    d = pd.read_csv(path, dtype=str, keep_default_na=False)
    check_no_duplicates(d, ["endpoint_id"], "endpoints.csv")
    bad = sorted(set(d.evidence_status) - set(STATUSES))
    if bad:
        raise CaseDataError(f"endpoints.csv: unknown evidence status {bad}")
    bad = sorted(set(d.test_scope) - set(SCOPES))
    if bad:
        raise CaseDataError(f"endpoints.csv: unknown test scope {bad}")
    return d


def endpoints_for(case_id: str) -> pd.DataFrame:
    e = load_endpoints()
    return e[e.case_id == case_id].reset_index(drop=True)


def admission_problems(cases: pd.DataFrame | None = None, endpoints: pd.DataFrame | None = None) -> list:
    """Stage 1 acceptance: every case has endpoints, and every endpoint has either traceable measurements or a specific,
    documented gap (reason code, reason, custodian and, for unavailable records, an exact request)."""
    cases = load_cases() if cases is None else cases
    endpoints = load_endpoints() if endpoints is None else endpoints
    out = []
    for cid in cases.case_id:
        if not (endpoints.case_id == cid).any():
            out.append(f"{cid}: no endpoint rows")
    for r in endpoints.itertuples():
        if r.case_id not in set(cases.case_id):
            out.append(f"{r.endpoint_id}: unknown case {r.case_id}")
        if not r.reason_code.strip() or not r.reason.strip():
            out.append(f"{r.endpoint_id}: reason code and reason are required")
        if not r.citations.strip():
            out.append(f"{r.endpoint_id}: no citation")
        if r.evidence_status == "unavailable_records" and (not r.request.strip() or not r.data_custodian.strip()):
            out.append(f"{r.endpoint_id}: an unavailable record needs a custodian and an exact request")
    return out


# ------------------------------------------------------------------ observations

@lru_cache(maxsize=1)
def stake_observations(path: str = str(DATA / "b120_stakes.csv")) -> pd.DataFrame:
    """B-120 stake survey as transcribed (original feet), plus derived columns: value_m, survey midpoint date."""
    d = pd.read_csv(path, dtype={"value_original": str, "original_site": int}, keep_default_na=False)
    return _derive_stakes(d)


def _derive_stakes(d: pd.DataFrame) -> pd.DataFrame:
    check_no_duplicates(d, ["station_id", "survey", "variable"], "stake observations")
    check_units(d, "unit_original", {"ft"}, "stake observations")
    d = d.copy()
    d["value_ft"] = pd.to_numeric(d.value_original.replace("", None), errors="coerce")
    d["value_m"] = d.value_ft * FT_TO_M                         # derived; the original stays in value_original
    start = pd.to_datetime(d.survey_window_start)
    end = pd.to_datetime(d.survey_window_end)
    d["survey_mid"] = start + (end - start) / 2
    d["treatment_status"] = d.treatment.map(treatment_status)
    return d


def stake_panel(location: str = "RI", category: str = "C", variable: str = "scarp_edge_distance_to_stake",
                obs: pd.DataFrame | None = None) -> tuple:
    """Balanced panel of one location and category for one variable, in the evaluation frame shape (pid, d, t, t0, inc), and
    the attrition table (step, n_stakes, reason). Stakes missing any survey are excluded with a reason, never filled."""
    obs = stake_observations() if obs is None else obs
    v = obs[obs.variable == variable]
    steps = [("source stakes (Table H-3)", v.station_id.nunique(), "")]
    v = v[v.location_code == location]
    steps.append((f"location {location}", v.station_id.nunique(), "other marsh excluded (LOCATION_DIFFERENT_MARSH)"))
    v = v[v.category_code == category]
    steps.append((f"category {category}", v.station_id.nunique(), "other trampling categories excluded (TREATMENT_DISTURBED)"))
    complete = v.groupby("station_id").value_m.apply(lambda s: s.notna().all())
    v = v[v.station_id.isin(complete[complete].index)]
    steps.append(("value at every survey", v.station_id.nunique(), "missing stake or not assessed (MISSING_SURVEY)"))
    origin = v.survey_mid.min()
    g = pd.DataFrame({"pid": v.station_id, "d": v.survey_mid.dt.date.map(dt.date.isoformat),
                      "t": (v.survey_mid - origin).dt.days / 365.25, "t0": 0.0, "inc": v.value_m}).reset_index(drop=True)
    return g, pd.DataFrame(steps, columns=["step", "n_stakes", "exclusion_reason"])


@lru_cache(maxsize=1)
def hebei_regional(path: str = str(DATA / "hebei_regional_pah.csv")) -> pd.DataFrame:
    d = pd.read_csv(path, dtype=str, keep_default_na=False)
    check_no_duplicates(d, ["campaign_month", "analyte_group"], "Hebei Spirit regional PAH")
    check_units(d, "unit_original", {"ng/g dry weight"}, "Hebei Spirit regional PAH")
    for c in ("min_original", "max_original", "mean_original", "months_after_spill"):
        d[c.replace("_original", "")] = pd.to_numeric(d[c].replace("", None), errors="coerce")
    d["date"] = pd.to_datetime(d.campaign_month + "-15")
    return d


@lru_cache(maxsize=1)
def amoco_windows(path: str = str(DATA / "amoco_recovery_windows.csv")) -> pd.DataFrame:
    d = pd.read_csv(path, dtype=str, keep_default_na=False)
    check_no_duplicates(d, ["window_id"], "Amoco Cadiz recovery windows")
    d["recovery_low_years"] = pd.to_numeric(d.recovery_low_years)
    d["recovery_high_years"] = pd.to_numeric(d.recovery_high_years)
    d["high_is_open"] = d.high_is_open.str.lower() == "true"
    return d


@lru_cache(maxsize=1)
def source_manifest(path: str = str(DATA / "source_manifest.csv")) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False)


# ------------------------------------------------------------------ benchmark results and export

def load_evaluation(path: Path = RESULTS / "evaluation_record.json") -> dict | None:
    """The exported evaluation record of validation/intl_benchmark.py, or None when it has not been run."""
    import json
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


IV2_RECORD = ROOT / "results" / "intl_validation_iv2" / "evaluation_record.json"
IV2_VERSION = "IV-2.0"
# Endpoint -> the (site, spill_relation) groups of the IV-2 record it shows. Fixed here, not chosen from the scores.
IV2_ENDPOINT_GROUPS = {
    "WH-RETREAT-PROXY": (("WILD_HARBOR", "post_spill"),),
    "B120-RETREAT-PROXY": (("RAM_ISLAND", "spans_spill"), ("LONG_ISLAND", "spans_spill"), ("LEISURE_SHORES", "spans_spill"),
                           ("LONG_ISLAND", "pre_spill")),
}


def load_iv2(path: Path = IV2_RECORD) -> dict | None:
    """The exported record of validation/external_retreat_benchmark.py (protocol IV-2), or None when it has not been run."""
    return load_evaluation(path)


def iv2_scored(endpoint_id: str, rec: dict | None = None) -> dict:
    """IV-2 result for one endpoint in the shape the case panel and export use: forecast-interval count, per-group scores (MAE
    and signed bias in metres for rules A, B and C on identical intervals), the pairs themselves and a verdict. Empty when the
    endpoint is not an IV-2 endpoint or the record is missing."""
    groups = IV2_ENDPOINT_GROUPS.get(endpoint_id)
    rec = load_iv2() if rec is None else rec
    if not groups or not rec:
        return {}
    out, n = [], 0
    for site, rel in groups:
        g = rec["groups"].get(f"{site}|{rel}", {})
        s = g.get("identical_ABC") or {}
        if not s:
            continue
        pairs = [p for p in rec["pairs"] if p["site"] == site and p["spill_relation"] == rel and p["set"] == "identical"]
        n += s["n_intervals"]
        out.append({"site": site, "spill_relation": rel, "n_intervals": s["n_intervals"], "n_unit_intervals": s["n_unit_intervals"],
                    "precision_m": s["mean_precision_m"], "scores": s["scores"], "interpretation": g.get("interpretation_identical", ""),
                    "pairs": pairs})
    return {"n_forecast_pairs": n, "groups": out, "benchmark_version": IV2_VERSION,
            "scores_identical_pairs": {f"{g['site']}|{g['spill_relation']}": g["scores"] for g in out},
            "verdict": ("evaluated_exploratory (IV-2): feature-proxy shoreline data, no agreed acceptance criterion "
                        "(operational tolerance pending); no model status changed")}


def scored_endpoints(evaluation: dict | None = None, iv2: dict | None = None) -> dict:
    """Every scored or abstaining endpoint record: IV-1 entries unchanged, plus IV-2 entries for its endpoints."""
    evaluation = load_evaluation() if evaluation is None else evaluation
    out = dict((evaluation or {}).get("endpoints", {}))
    for eid in IV2_ENDPOINT_GROUPS:
        s = iv2_scored(eid, iv2)
        if s:
            out[eid] = s
    return out


def export_rows(case_id: str, evaluation: dict | None = None) -> list:
    """One row per endpoint of a case for the report/export path: case, endpoint, evidence status in words, reason, provenance
    and benchmark version. Scores are copied from the evaluation record when it holds this endpoint."""
    evaluation = load_evaluation() if evaluation is None else evaluation
    c = case(case_id)
    if c is None:
        raise CaseDataError(f"unknown case {case_id!r}")
    scored = scored_endpoints(evaluation)
    out = []
    for r in endpoints_for(case_id).itertuples():
        s = scored.get(r.endpoint_id, {})
        out.append({
            "case_id": case_id, "case": c["name"], "spill": c["spill"], "spill_year": c["spill_year"],
            "endpoint_id": r.endpoint_id, "endpoint": r.endpoint, "unit": r.unit, "candidate_model": r.candidate_model,
            "model_version": r.model_version, "test_scope": r.test_scope, "evidence_status": r.evidence_status,
            "evidence_status_text": STATUSES[r.evidence_status], "reason_code": r.reason_code, "reason": r.reason,
            "citations": r.citations, "data_custodian": r.data_custodian, "access_status": r.access_status,
            "request": r.request, "location_source": c["location_source"], "point_kind": POINT_KINDS[c["point_kind"]],
            "benchmark_version": s.get("benchmark_version") or (evaluation or {}).get("benchmark_version", "not run"),
            "scored_pairs": s.get("n_forecast_pairs", 0), "scores": s.get("scores_identical_pairs", {}),
            "verdict": s.get("verdict", ""),
        })
    return out
