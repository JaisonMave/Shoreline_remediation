"""V8.2 WP05: multi-site workspace logic (no Streamlit).

Parse a CSV of sites with row-level validation, hold named groups of sites (JSON, schema versioned), compare site
characteristics and export a batch assessment. Reuses site_profile (WP06) for characteristics and applicability and, for
Louisiana SCAT cells only and only up to MAX_DECISION_RUNS sites, run_decision() (the authoritative Evidence Assessment). All
other sites are exported as profile + applicability only, and the export says so per row.

No risk score and no ranking: rows stay in input order, and a missing attribute is counted as missing, never as low risk.
Resource bounds: MAX_SITES sites per workspace/group/CSV, MAX_DECISION_RUNS engine runs per export, MAX_CSV_BYTES per file.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field

import pandas as pd

from . import site_profile as SP

MAX_SITES = 200
MAX_DECISION_RUNS = 25
MAX_CSV_BYTES = 1_000_000
SCHEMA_VERSION = 1
GROUP_KIND = "shoreline_site_group"
REQUIRED = ("site_id", "lat", "lon")
ALIASES = {"latitude": "lat", "lng": "lon", "long": "lon", "longitude": "lon", "id": "site_id", "name": "label",
           "shoreline_type": "habitat"}
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:\- ]{0,63}$")
NOT_A_RISK = ("Columns describe availability and missingness only. They are not a risk score, a priority or a ranking; "
              "rows are in input order, and a missing attribute is missing, not low risk.")
ENGINE_NOT_RUN = ("not run: the Evidence Assessment engine runs only for sites matching a Louisiana SCAT cell record, and "
                  f"at most {MAX_DECISION_RUNS} sites per export")


@dataclass
class ParseResult:
    sites: list = field(default_factory=list)
    errors: list = field(default_factory=list)      # {"row": int (1 = first data row, 0 = file), "message": str}

    @property
    def ok(self) -> bool:
        return not self.errors


def _err(res: ParseResult, row: int, msg: str) -> None:
    res.errors.append({"row": row, "message": msg})


def parse_sites_csv(source) -> ParseResult:
    """Parse CSV text or bytes (columns site_id, lat, lon; optional habitat, label). Valid rows are kept and each invalid row
    gets its own error; a file over MAX_SITES rows or MAX_CSV_BYTES is rejected whole."""
    res = ParseResult()
    if isinstance(source, bytes):
        if len(source) > MAX_CSV_BYTES:
            _err(res, 0, f"file is larger than {MAX_CSV_BYTES:,} bytes")
            return res
        try:
            source = source.decode("utf-8-sig")
        except UnicodeDecodeError:
            _err(res, 0, "file is not UTF-8 text")
            return res
    text = (source or "").lstrip("﻿")
    if len(text) > MAX_CSV_BYTES:
        _err(res, 0, f"text is larger than {MAX_CSV_BYTES:,} characters")
        return res
    if not text.strip():
        _err(res, 0, "no data: the CSV is empty")
        return res
    try:
        rd = csv.DictReader(io.StringIO(text))
        fields = [ALIASES.get((f or "").strip().lower(), (f or "").strip().lower()) for f in (rd.fieldnames or [])]
        missing = [c for c in REQUIRED if c not in fields]
        if missing:
            _err(res, 0, f"missing required column(s): {', '.join(missing)}; found: {', '.join(fields) or 'none'}")
            return res
        rd.fieldnames = fields
        rows = list(rd)
    except csv.Error as e:
        _err(res, 0, f"CSV could not be read: {e}")
        return res
    if not rows:
        _err(res, 0, "no data rows below the header")
        return res
    if len(rows) > MAX_SITES:
        _err(res, 0, f"{len(rows)} rows exceeds the limit of {MAX_SITES} sites; split the file")
        return res
    seen = {}
    for i, r in enumerate(rows, start=1):
        sid = (r.get("site_id") or "").strip()
        if not ID_RE.match(sid):
            _err(res, i, f"site_id {sid!r} is empty or not 1-64 letters, digits, space or _ . : -")
            continue
        if sid in seen:
            _err(res, i, f"duplicate site_id {sid!r} (first used in row {seen[sid]})")
            continue
        try:
            lat, lon = SP.validate_coordinates(r.get("lat"), r.get("lon"))
        except ValueError as e:
            _err(res, i, f"site {sid!r}: {e}")
            continue
        seen[sid] = i
        res.sites.append({"site_id": sid, "lat": lat, "lon": lon, "habitat": (r.get("habitat") or "").strip() or None,
                          "label": (r.get("label") or "").strip() or None})
    return res


def validate_sites(sites) -> ParseResult:
    """Same checks for sites given as dicts (e.g. restored from a group file)."""
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=["site_id", "lat", "lon", "habitat", "label"])
    w.writeheader()
    for s in sites:
        w.writerow({k: ("" if s.get(k) is None else s.get(k)) for k in w.fieldnames})
    return parse_sites_csv(out.getvalue())


# ----------------------------------------------------------------------------------------------------------- groups

def group_to_json(name: str, sites: list) -> str:
    name = (name or "").strip()
    if not name:
        raise ValueError("a group needs a name")
    res = validate_sites(sites)
    if res.errors:
        raise ValueError("; ".join(e["message"] for e in res.errors))
    return json.dumps({"kind": GROUP_KIND, "schema_version": SCHEMA_VERSION, "name": name, "n_sites": len(res.sites),
                       "sites": res.sites}, indent=2, allow_nan=False)


def group_from_json(text: str | bytes) -> tuple[str, list]:
    """(name, sites) from a saved group, or ValueError. Sites are re-validated; an unknown schema version is refused."""
    try:
        d = json.loads(text)
    except (ValueError, TypeError) as e:
        raise ValueError(f"group file is not valid JSON: {e}") from None
    if not isinstance(d, dict) or d.get("kind") != GROUP_KIND:
        raise ValueError("not a shoreline site group file")
    if d.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"unsupported group schema_version {d.get('schema_version')!r}; this version reads {SCHEMA_VERSION}")
    sites = d.get("sites")
    if not isinstance(sites, list):
        raise ValueError("group file has no 'sites' list")
    res = validate_sites(sites)
    if res.errors:
        raise ValueError("; ".join(f"row {e['row']}: {e['message']}" for e in res.errors))
    return str(d.get("name") or "").strip() or "unnamed group", res.sites


# ------------------------------------------------------------------------------------------------------- comparison

def _status(profile, model) -> str:
    return profile.applicability[model]["status"]


def _evidence_records(habitat_class: str | None) -> int | None:
    from . import evidence_catalog as EC
    if not habitat_class:
        return None
    cat = EC.load_catalog()
    key = {"salt_marsh": "marsh", "sand_beach": "sand/gravel beach", "mangrove": "mangrove", "rocky": "rocky/hard"}.get(habitat_class)
    return None if key is None else int((cat.habitat_class == key).sum())


def _attr(profile, name):
    for r in profile.rows:
        if r["attribute"] == name:
            return r["value"]
    return None


def profile_site(site: dict) -> SP.SiteProfile:
    return SP.build_profile(site["lat"], site["lon"], site.get("habitat"))


def compare_sites(sites: list, profiles: list | None = None) -> pd.DataFrame:
    """Characteristics side by side, in input order. Missing values are None (shown as missing), never a default."""
    if len(sites) > MAX_SITES:
        raise ValueError(f"{len(sites)} sites exceeds the limit of {MAX_SITES}")
    profiles = profiles or [profile_site(s) for s in sites]
    rows = []
    for s, p in zip(sites, profiles):
        ev = _evidence_records(p.habitat_class)
        monitoring = sum(1 for n in ("Observed edge loss (training period)", "NAIP trend comparison")
                         if _attr(p, n) is not None)
        row = {"site_id": s["site_id"], "label": s.get("label"), "lat": s["lat"], "lon": s["lon"],
               "habitat_stated": s.get("habitat"), "matched_map_point": None if p.point is None else p.point["point_id"],
               "habitat_inventory": _attr(p, "Habitat (map inventory)"), "esi_code": _attr(p, "ESI (SCAT shoreline segment)"),
               "fetch_mean_m": _attr(p, "Mean fetch"), "max_scat_oiling": _attr(p, "Maximum SCAT oiling class"),
               "evidence_records_for_habitat_class": ev, "monitoring_records_at_point": monitoring}
        for m in SP.PROFILE_MODELS:
            row[f"{m}_applicability"] = _status(p, m)
        row["attributes_available"] = p.n_attributes - p.n_missing
        row["attributes_missing"] = p.n_missing
        row["missing_attributes"] = "; ".join(p.missing_attributes())
        rows.append(row)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------- batch assessment

def _engine_summary(profile: SP.SiteProfile) -> dict:
    """run_decision() summary for a site matching a Louisiana SCAT cell; otherwise {'engine_run': False, 'engine_note'}.

    Uses the Advisor's settings (ui_constants.UI_DRAWS draws, default seed, salt-marsh cell) so the same cell gives the same
    bounds in both places. A stated habitat other than salt marsh is not run: the SCAT cell record is a salt-marsh cell.
    `engine_attempted` is True whenever run_decision() was called (successful or not); the export cap counts attempts.
    """
    cell = (profile.point or {}).get("cell")
    if not cell or cell not in SP._scat_cells().index:
        return {"engine_run": False, "engine_attempted": False, "engine_note": ENGINE_NOT_RUN}
    if profile.habitat_class not in (None, "salt_marsh"):
        return {"engine_run": False, "engine_attempted": False,
                "engine_note": ("not run: the engine was not run because the stated habitat "
                                f"('{profile.habitat_input}') differs from the SCAT salt-marsh cell record")}
    from . import decision_pipeline as D
    from .ui_constants import UI_DRAWS
    rec = SP._scat_cells().loc[cell].to_dict()
    rec["cell"] = cell
    try:
        rep = D.run_decision(rec, habitat="salt_marsh", n_draws=UI_DRAWS, label=str(cell))
    except Exception as e:      # an engine failure for one site must not stop the batch
        return {"engine_run": False, "engine_attempted": True, "engine_note": f"engine error: {type(e).__name__}: {e}"}
    return {"engine_run": True, "engine_attempted": True,
            "engine_note": f"run_decision() Evidence Assessment (n_draws={UI_DRAWS}, seed default)",
            "scope_tier": rep.scope_tier, "decision_outcome": rep.decision_outcome_label,
            "evidence_state": rep.evidence_state_label, "headline": rep.headline,
            "abstentions": len(rep.abstentions)}


def batch_assessment(sites: list, run_engine: bool = True) -> dict:
    """{'schema_version', 'scope_note', 'sites': [...]} with per-site profile, applicability and (bounded) engine summary."""
    if len(sites) > MAX_SITES:
        raise ValueError(f"{len(sites)} sites exceeds the limit of {MAX_SITES}")
    out, runs, attempts = [], 0, 0
    for s in sites:
        p = profile_site(s)
        eng = {"engine_run": False, "engine_note": "engine not requested: profile and applicability only"}
        if run_engine and (p.point or {}).get("cell"):
            if attempts < MAX_DECISION_RUNS:
                eng = _engine_summary(p)
                attempts += int(eng.get("engine_attempted", False))
                runs += int(eng["engine_run"])
            else:
                eng = {"engine_run": False, "engine_note": ENGINE_NOT_RUN}
        elif run_engine:
            eng = {"engine_run": False, "engine_note": ENGINE_NOT_RUN}
        out.append({"site": s, "profile": p.to_dict(), "engine": eng})
    return {"schema_version": SCHEMA_VERSION, "scope_note": NOT_A_RISK + " Applicability is not validation; engine "
            "results exist only where marked engine_run.", "n_sites": len(out), "n_engine_runs": runs, "sites": out}


def batch_to_json(batch: dict) -> str:
    return json.dumps(batch, indent=2, default=str, allow_nan=False)


def batch_to_csv(batch: dict) -> str:
    rows = []
    for e in batch["sites"]:
        s, p, g = e["site"], e["profile"], e["engine"]
        row = {"site_id": s["site_id"], "label": s.get("label"), "lat": s["lat"], "lon": s["lon"],
               "habitat_stated": s.get("habitat"), "matched_map_point": p["matched_point_id"],
               "attributes_missing": p["n_missing"], "attributes_total": p["n_attributes"]}
        for m, a in p["applicability"].items():
            row[f"{m}_applicability"] = a["status"]
        for k in ("engine_run", "engine_note", "scope_tier", "decision_outcome", "evidence_state"):
            row[k] = g.get(k)
        rows.append(row)
    return pd.DataFrame(rows).to_csv(index=False)
