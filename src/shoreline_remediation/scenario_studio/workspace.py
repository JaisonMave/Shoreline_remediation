"""Scenario Studio workspace contract: shoreline-scenario-workspace/1 (Stage S1).

A workspace holds one location, named shoreline points with stable IDs, scenario definitions and optional evidence references.
It is a hypothetical-scenario input document. It never requires an observational site, a screening run, run_decision() or a
populated evidence record, and it carries no recommendation fields. See docs/SCENARIO_STUDIO_WORKSPACE.md.

Failure kinds are kept apart, following projections.spec:

- WorkspaceError: the document is invalid (structure, IDs, references, units, coordinates, dates, origins, limits). Every
  problem is listed as (field path, message saying what to change). Nothing is calculated.
- Readiness (readiness()): a valid document can still be incomplete (a required value is null with a missing_reason) or ask
  for an endpoint that is not implemented yet (projections.spec.Unsupported). Both are reported per scenario, never as zeros.

A missing value (value null plus missing_reason) is never the same as a stated zero (value 0.0).

Identity: input_identity() hashes the calculation-relevant inputs only, with collections ordered by stable ID and display text
(title, description, names, notes) excluded, so renaming or reordering points or scenarios does not change it. The exact
document digest (document_sha256) changes with any edit. Runtime provenance (code revision, working-tree state, Python version,
time) is recorded only in export_record() and is never part of either identity.

Import safety: parse_text() accepts JSON text only, within MAX_IMPORT_BYTES and the count limits below; duplicate keys,
NaN/Infinity and unknown fields are rejected. Source references are inert text: nothing in a workspace is executed, opened as a
local path, fetched as a URL or used as application configuration.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import platform
import re
from dataclasses import dataclass, field

from src.shoreline_remediation.projections.spec import Unsupported
from src.shoreline_remediation.scenario_studio import equations as EQ

SCHEMA_VERSION = "shoreline-scenario-workspace/1"
SCHEMA_VERSIONS = (SCHEMA_VERSION,)
EXPORT_VERSION = "shoreline-scenario-workspace-export/1"
IDENTITY_POLICY = "scenario-workspace-input-identity/1"
REFERENCE_LABEL = "User-defined no-intervention reference"
HYPOTHETICAL_LABEL = ("Hypothetical scenario output: conditional on the stated assumptions. Not an observation, a validated "
                      "forecast or a recommendation.")
SCOPE_NOTE = ("Hypothetical arithmetic at a location or habitat does not extend any model's validated scope; Evidence "
              "Assessment screening and exclusions are unchanged and are not consulted here.")

ORIGINS = {
    "observed": "measured at this point (an observed station) on a stated date",
    "derived": "calculated from cited observations",
    "evidence_adopted": "a value deliberately adopted from cited evidence elsewhere; an assumption here, not a local observation",
    "user_assumption": "entered by the user as a hypothetical assumption",
    "demonstration_fixture": "synthetic value in a labelled demonstration workspace",
}
SOURCED_ORIGINS = ("observed", "derived", "evidence_adopted")
INTERVENTION_ORIGINS = ("user_assumption", "evidence_adopted", "demonstration_fixture")
LOCATION_ORIGINS = ("existing_study", "custom")
CONTEXT_KINDS = ("study_area_centroid", "user_defined")
DESIGNATIONS = {
    "hypothetical": ("user_placed", "evidence_adopted"),
    "study_context": ("study_area_centroid", "evidence_adopted"),
    "observed_station": ("station_record",),
}
COORDINATE_METHODS = ("user_placed", "evidence_adopted", "study_area_centroid", "station_record")
EVIDENCE_KINDS = ("projection_evidence", "study_location", "citation")
CRS = ("EPSG:4326",)

# Import limits (documented in docs/SCENARIO_STUDIO_WORKSPACE.md).
MAX_IMPORT_BYTES = 1_000_000
MAX_POINTS = 50
MAX_SCENARIOS = 25
MAX_EVIDENCE_REFS = 100
MAX_TEXT = 500
MAX_LONG_TEXT = 5_000
MAX_HORIZON_YEARS = 100
MIN_DATE, MAX_DATE = dt.date(1900, 1, 1), dt.date(2300, 12, 31)
ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}$")
_URL = re.compile(r"^https?://[^\s]+$")
_LOCAL_PATH = re.compile(r"^(?:[A-Za-z]:[\\/]|[\\/]|~|file:)|(?:^|[\\/])\.\.(?:[\\/]|$)")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
CENTROID_TOLERANCE_DEG = 1e-4


class WorkspaceError(ValueError):
    """Invalid workspace input. `problems` lists (field path, message) pairs."""

    def __init__(self, problems: list):
        self.problems = list(problems)
        super().__init__("Invalid scenario workspace:\n" + "\n".join(f"  - {p}: {m}" for p, m in self.problems))


# ---------------------------------------------------------------------------------------------------------------------
# Model

@dataclass(frozen=True)
class Input:
    value: float | None                 # None only with a missing_reason; 0.0 is a stated zero
    unit: str
    origin: str
    source_ref: str = ""                # an evidence_refs ref_id of this workspace
    as_of: str = ""                     # ISO date of the value (required for observed values)
    support: str = ""                   # temporal or spatial support, e.g. "mean rate 2013-2020"
    missing_reason: str = ""
    note: str = ""
    adoption: Adoption | None = None   # S4: which evidence record this value came from; omitted when absent


@dataclass(frozen=True)
class Adoption:
    """S4 attribution of an adopted value (optional; written only when present, so earlier documents keep their identity).
    'as_adopted': the value is the source value unchanged. 'user_modified': the user changed it afterwards; the record stays
    as context and the value is a user assumption. `transfer` lists mismatches the user explicitly accepted."""
    candidate_id: str
    adapter: str
    source_artifact: str                # repository-relative path, inert text (never opened from an imported workspace)
    source_sha256: str
    hash_policy: str
    adopted: tuple                      # (("value", 1.31), ("unit", "m/yr")) or (("lat", ..), ("lon", ..))
    status: str = "as_adopted"
    transfer: tuple = ()

    def get(self, k: str):
        return dict(self.adopted).get(k)


@dataclass(frozen=True)
class EvidenceRef:
    ref_id: str
    kind: str                           # projection_evidence | study_location | citation
    target: str = ""                    # catalogue ID for projection_evidence / study_location
    citation: str = ""
    locator: str = ""                   # inert text; never opened
    url: str = ""                       # inert text; never fetched


@dataclass(frozen=True)
class CoordinateProvenance:
    method: str
    source_ref: str = ""
    note: str = ""
    adoption: Adoption | None = None


@dataclass(frozen=True)
class Location:
    location_id: str
    name: str
    origin: str                         # existing_study | custom
    crs: str
    context_lat: float
    context_lon: float
    context_kind: str                   # study_area_centroid | user_defined
    study_ref: str = ""
    bbox: tuple | None = None           # (west, south, east, north) in degrees
    description: str = ""


@dataclass(frozen=True)
class Point:
    point_id: str
    name: str
    lat: float
    lon: float
    habitat: str
    designation: str                    # hypothetical | study_context | observed_station
    coordinate_provenance: CoordinateProvenance
    station_id: str = ""
    transect_id: str = ""
    note: str = ""


@dataclass(frozen=True)
class Intervention:
    intervention_id: str
    name: str
    start_date: str
    end_date: str                       # "" for an instantaneous event (concentration_first_order/1)
    basis: str
    parameters: dict                    # point_id -> {parameter: Input}
    peak_date: str = ""                 # S5: cover_temporary_change/1 only; omitted from documents when empty
    # V6 S2: optional explicit technique (an Evidence Assessment option code), chosen by the user and never inferred from the
    # name. It only selects read-only screening annotations (scenario_studio.screening); it is not a calculation input and is
    # excluded from input_sha256, scenario_input_sha256, point_input_sha256 and calculation_id. Omitted when empty.
    technique_code: str = ""


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    name: str
    point_ids: tuple
    endpoint: str
    equation: str
    start_date: str
    end_date: str
    cadence: str
    initial_conditions: dict            # point_id -> {parameter: Input}
    reference: dict                     # point_id -> {parameter: Input}  (the user-defined no-intervention reference)
    intervention: Intervention | None = None
    evidence_refs: tuple = ()
    description: str = ""
    metadata: dict | None = None        # S5: endpoint metadata (concentration_first_order/1); omitted when empty

    @property
    def reference_label(self) -> str:
        return REFERENCE_LABEL


@dataclass(frozen=True)
class Workspace:
    schema_version: str
    workspace_id: str
    title: str
    location: Location
    points: tuple
    scenarios: tuple
    evidence_refs: tuple = ()
    description: str = ""
    demonstration: bool = False

    def point(self, point_id: str) -> Point | None:
        return next((p for p in self.points if p.point_id == point_id), None)

    def scenario(self, scenario_id: str) -> Scenario | None:
        return next((s for s in self.scenarios if s.scenario_id == scenario_id), None)


# ---------------------------------------------------------------------------------------------------------------------
# Parsing helpers

class _P:
    """Collects problems while parsing."""

    def __init__(self):
        self.problems: list = []

    def add(self, path: str, msg: str) -> None:
        self.problems.append((path, msg))

    def obj(self, path: str, raw, required: tuple, optional: tuple = ()) -> dict | None:
        if not isinstance(raw, dict):
            self.add(path, "must be an object")
            return None
        allowed = required + optional
        for k in sorted(set(raw) - set(allowed)):
            self.add(f"{path}.{k}", "unknown field (check spelling); allowed: " + ", ".join(allowed))
        for k in required:
            if k not in raw:
                self.add(f"{path}.{k}", "required field is missing")
        return raw

    def text(self, path: str, v, *, required: bool = False, limit: int = MAX_TEXT) -> str:
        if v is None and not required:
            return ""
        if not isinstance(v, str):
            self.add(path, f"must be a string, got {type(v).__name__}")
            return ""
        if required and not v.strip():
            self.add(path, "must be a non-empty string")
        if len(v) > limit:
            self.add(path, f"is {len(v)} characters; the limit is {limit}")
        if _CONTROL.search(v):
            self.add(path, "contains control characters")
        return v

    def ident(self, path: str, v) -> str:
        if not isinstance(v, str) or not ID_PATTERN.match(v):
            self.add(path, f"{v!r} is not a valid ID: 1-80 characters, letters, digits, '_', '.', ':' or '-', starting with a "
                           "letter or digit")
            return v if isinstance(v, str) else ""
        return v

    def number(self, path: str, v, *, lo: float | None = None, hi: float | None = None) -> float | None:
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            self.add(path, f"must be a number, got {type(v).__name__}")
            return None
        if not math.isfinite(v):
            self.add(path, "must be finite")
            return None
        if (lo is not None and v < lo) or (hi is not None and v > hi):
            self.add(path, f"{v} is outside [{lo}, {hi}]")
            return None
        return float(v)

    def date(self, path: str, v) -> dt.date | None:
        if not isinstance(v, str):
            self.add(path, f"expected an ISO date string 'YYYY-MM-DD', got {type(v).__name__}")
            return None
        try:
            d = dt.date.fromisoformat(v)
        except ValueError:
            self.add(path, f"'{v}' is not an ISO date 'YYYY-MM-DD'")
            return None
        if len(v) != 10:
            self.add(path, f"'{v}' must be written as 'YYYY-MM-DD'")
            return None
        if not (MIN_DATE <= d <= MAX_DATE):
            self.add(path, f"{d} is outside the supported range {MIN_DATE} to {MAX_DATE}")
            return None
        return d

    def lst(self, path: str, v, limit: int, what: str) -> list:
        if v is None:
            return []
        if not isinstance(v, list):
            self.add(path, "must be a list")
            return []
        if len(v) > limit:
            self.add(path, f"has {len(v)} {what}; the limit is {limit}")
            return []
        return v

    def unique(self, path: str, ids: list, what: str) -> None:
        for dup in sorted({i for i in ids if ids.count(i) > 1}):
            self.add(path, f"duplicate {what} '{dup}'; IDs must be unique")


_INPUT_KEYS = ("value", "unit", "origin")
_INPUT_OPT = ("source_ref", "as_of", "support", "missing_reason", "note", "adoption")
ADOPTION_STATUSES = ("as_adopted", "user_modified")
TRANSFER_CODES = {
    "temporal_before_availability": "the scenario starts before the record was available (its target survey)",
    "spatial_offsite": "the point is more than the site's spatial support away from the record's site",
    "habitat_mismatch": "the point's habitat differs from the record's feature (salt-marsh edge)",
    "different_location": "the workspace location is not the record's study location",
    # V6 S3 (Bay Jimmy plot-group records)
    "group_condition": "the record is from another plot group or treatment condition than the point's assumed condition",
    "basis_unverified": "the record's dry or wet mass basis is not recorded, so it may differ from the scenario's basis",
    "observation_date_differs": "the scenario starts more than a month after the observation used as its initial state",
}
_SHA = re.compile(r"^[0-9a-f]{64}$")


def _adoption(p: _P, path: str, raw, kind: str) -> Adoption | None:
    """Validate an adoption record. kind 'input' needs adopted value and unit; 'coordinates' needs adopted lat and lon."""
    from src.shoreline_remediation import integrity as IG
    r = p.obj(path, raw, ("candidate_id", "adapter", "source_artifact", "source_sha256", "hash_policy", "adopted", "status"),
              ("transfer",))
    if r is None:
        return None
    cid = p.ident(f"{path}.candidate_id", r.get("candidate_id"))
    adapter = p.text(f"{path}.adapter", r.get("adapter"), required=True)
    art = p.text(f"{path}.source_artifact", r.get("source_artifact"), required=True)
    if art and _LOCAL_PATH.search(art):
        p.add(f"{path}.source_artifact", "must be a repository-relative path; it is recorded as text and never opened from "
                                         "an imported workspace")
    sha = r.get("source_sha256")
    if not (isinstance(sha, str) and _SHA.match(sha)):
        p.add(f"{path}.source_sha256", "must be a 64-character lowercase hexadecimal SHA-256")
    if r.get("hash_policy") not in IG.POLICIES:
        p.add(f"{path}.hash_policy", f"must be one of {', '.join(IG.POLICIES)}")
    status = r.get("status")
    if status not in ADOPTION_STATUSES:
        p.add(f"{path}.status", f"must be one of {', '.join(ADOPTION_STATUSES)}")
    need = ("value", "unit") if kind == "input" else ("lat", "lon")
    a = p.obj(f"{path}.adopted", r.get("adopted"), need)
    adopted = ()
    if a is not None:
        vals = []
        for k in need:
            if k == "unit":
                vals.append((k, p.text(f"{path}.adopted.unit", a.get("unit"), required=True)))
            else:
                lim = {"lat": 90, "lon": 180}.get(k)
                v = p.number(f"{path}.adopted.{k}", a.get(k), lo=-lim if lim else None, hi=lim)
                vals.append((k, v))
        adopted = tuple(vals)
    tr = p.lst(f"{path}.transfer", r.get("transfer"), len(TRANSFER_CODES), "transfer codes")
    for t in tr:
        if t not in TRANSFER_CODES:
            p.add(f"{path}.transfer", f"{t!r} is not one of {', '.join(TRANSFER_CODES)}")
    return Adoption(cid, adapter, art, sha if isinstance(sha, str) else "", str(r.get("hash_policy") or ""), adopted,
                    status if isinstance(status, str) else "", tuple(t for t in tr if isinstance(t, str)))


def _input(p: _P, path: str, raw, refs: set, demo: bool) -> Input | None:
    r = p.obj(path, raw, _INPUT_KEYS, _INPUT_OPT)
    if r is None:
        return None
    value, unit, origin = r.get("value"), p.text(f"{path}.unit", r.get("unit"), required=True), r.get("origin")
    missing = p.text(f"{path}.missing_reason", r.get("missing_reason"))
    num = None
    if value is None:
        if "value" in r and not missing.strip():
            p.add(f"{path}.missing_reason", "a null value needs a missing_reason (a stated zero is written as 0)")
    else:
        if missing:
            p.add(f"{path}.missing_reason", "only allowed when value is null")
        num = p.number(f"{path}.value", value)
    if origin not in ORIGINS:
        p.add(f"{path}.origin", f"{origin!r} is not one of {', '.join(ORIGINS)}")
    src = r.get("source_ref") or ""
    if src:
        p.ident(f"{path}.source_ref", src)
        if src not in refs:
            p.add(f"{path}.source_ref", f"'{src}' is not in this workspace's evidence_refs; add it there first")
    elif origin in SOURCED_ORIGINS:
        p.add(f"{path}.source_ref", f"origin '{origin}' needs a source_ref naming one of the workspace evidence_refs")
    if origin == "demonstration_fixture" and not demo:
        p.add(f"{path}.origin", "'demonstration_fixture' values are only allowed when the workspace has demonstration true")
    as_of = r.get("as_of") or ""
    if as_of:
        p.date(f"{path}.as_of", as_of)
    elif origin == "observed" and value is not None:
        p.add(f"{path}.as_of", "an observed value needs the date it was observed")
    adoption = _adoption(p, f"{path}.adoption", r["adoption"], "input") if r.get("adoption") is not None else None
    if adoption is not None:
        if not src:
            p.add(f"{path}.source_ref", "an adopted value keeps a source_ref to its evidence reference")
        if adoption.status == "as_adopted":
            if origin != "evidence_adopted":
                p.add(f"{path}.origin", "a value marked 'as_adopted' must have origin 'evidence_adopted'")
            if num is None or adoption.get("value") is None or num != adoption.get("value") or unit != adoption.get("unit"):
                p.add(f"{path}.adoption.status", "the value differs from the adopted source value, so it is a user "
                                                 "modification: set status 'user_modified' and origin 'user_assumption'")
        elif adoption.status == "user_modified" and origin != "user_assumption":
            p.add(f"{path}.origin", "a user-modified adopted value is a 'user_assumption'; the source record is kept as context")
    return Input(num, unit, origin if isinstance(origin, str) else "", src if isinstance(src, str) else "",
                 as_of if isinstance(as_of, str) else "", p.text(f"{path}.support", r.get("support")), missing,
                 p.text(f"{path}.note", r.get("note"), limit=MAX_LONG_TEXT), adoption)


def _evidence_ref(p: _P, path: str, raw, catalogues: dict) -> EvidenceRef | None:
    r = p.obj(path, raw, ("ref_id", "kind"), ("target", "citation", "locator", "url"))
    if r is None:
        return None
    rid, kind = p.ident(f"{path}.ref_id", r.get("ref_id")), r.get("kind")
    target = p.text(f"{path}.target", r.get("target"))
    citation = p.text(f"{path}.citation", r.get("citation"), limit=MAX_LONG_TEXT)
    locator = p.text(f"{path}.locator", r.get("locator"))
    url = p.text(f"{path}.url", r.get("url"), limit=2048)
    if kind not in EVIDENCE_KINDS:
        p.add(f"{path}.kind", f"{kind!r} is not one of {', '.join(EVIDENCE_KINDS)}")
    elif kind == "citation":
        if not citation.strip():
            p.add(f"{path}.citation", "a citation reference needs the citation text")
        if target:
            p.add(f"{path}.target", "only used by projection_evidence and study_location references")
    else:
        known = catalogues[kind]
        if target not in known:
            p.add(f"{path}.target", f"unknown {kind} '{target}'; known: {', '.join(sorted(known))}")
    if locator and _LOCAL_PATH.search(locator):
        p.add(f"{path}.locator", "must not be an absolute or parent-relative local path; locators are descriptive text "
                                 "(sheet, table, page) and are never opened")
    if url and not _URL.match(url):
        p.add(f"{path}.url", "must be an http(s) URL; it is stored as text and never fetched")
    return EvidenceRef(rid, kind if isinstance(kind, str) else "", target, citation, locator, url)


def _location(p: _P, raw, catalogues: dict) -> Location | None:
    path = "location"
    r = p.obj(path, raw, ("location_id", "name", "origin", "crs", "context"), ("study_ref", "bbox", "description"))
    if r is None:
        return None
    lid = p.ident(f"{path}.location_id", r.get("location_id"))
    name = p.text(f"{path}.name", r.get("name"), required=True)
    origin, crs = r.get("origin"), r.get("crs")
    study = r.get("study_ref") or ""
    studies = catalogues["study_location"]
    if crs not in CRS:
        p.add(f"{path}.crs", f"{crs!r} is not supported; coordinates are WGS84 longitude/latitude, write 'EPSG:4326'")
    if origin not in LOCATION_ORIGINS:
        p.add(f"{path}.origin", f"{origin!r} is not one of {', '.join(LOCATION_ORIGINS)}")
    elif origin == "existing_study" and study not in studies:
        p.add(f"{path}.study_ref", f"an existing_study location needs a known study ID; got {study!r}; known: "
                                   + ", ".join(sorted(studies)))
    elif origin == "custom" and study:
        p.add(f"{path}.study_ref", "a custom location has no study_ref; use origin 'existing_study' to link a catalogued study")
    c = p.obj(f"{path}.context", r.get("context"), ("lat", "lon", "kind"))
    lat = lon = None
    kind = ""
    if c is not None:
        lat = p.number(f"{path}.context.lat", c.get("lat"), lo=-90, hi=90)
        lon = p.number(f"{path}.context.lon", c.get("lon"), lo=-180, hi=180)
        kind = c.get("kind")
        if kind not in CONTEXT_KINDS:
            p.add(f"{path}.context.kind", f"{kind!r} is not one of {', '.join(CONTEXT_KINDS)}")
        elif kind == "study_area_centroid":
            ref = studies.get(study) if origin == "existing_study" else None
            if ref is None:
                p.add(f"{path}.context.kind", "a study_area_centroid needs an existing_study location; use 'user_defined'")
            elif lat is not None and lon is not None and (abs(lat - ref[0]) > CENTROID_TOLERANCE_DEG
                                                          or abs(lon - ref[1]) > CENTROID_TOLERANCE_DEG):
                p.add(f"{path}.context", f"does not match the catalogued study-area point of '{study}' ({ref[0]}, {ref[1]}); "
                                         "use those values or kind 'user_defined'")
    bbox = None
    if r.get("bbox") is not None:
        b = r["bbox"]
        if not (isinstance(b, list) and len(b) == 4):
            p.add(f"{path}.bbox", "must be [west, south, east, north] in degrees")
        else:
            w, s, e, n = (p.number(f"{path}.bbox[{i}]", x, lo=-180 if i % 2 == 0 else -90, hi=180 if i % 2 == 0 else 90)
                          for i, x in enumerate(b))
            if None not in (w, s, e, n):
                if not (w < e and s < n):
                    p.add(f"{path}.bbox", "needs west < east and south < north (boxes across the antimeridian are not supported)")
                bbox = (w, s, e, n)
    return Location(lid, name, origin if isinstance(origin, str) else "", crs if isinstance(crs, str) else "",
                    lat if lat is not None else math.nan, lon if lon is not None else math.nan,
                    kind if isinstance(kind, str) else "", study, bbox,
                    p.text(f"{path}.description", r.get("description"), limit=MAX_LONG_TEXT))


def _habitat_problem(name: str) -> str:
    from src.shoreline_remediation import habitat as H
    try:
        H.normalise(name, strict=True)
    except KeyError:
        return (f"'{name}' is not a recognised habitat; use a name from data/knowledge/tables/habitat.csv, for example "
                "'salt_marsh', 'mangrove', 'sand_beach' or 'rocky_shore'")
    return ""


def _technique_code(p: "_P", path: str, v) -> str:
    """V6 S2: an optional explicit technique, which must be a code of the screening catalogue. Never inferred from a name."""
    code = p.text(path, v)
    if not code:
        return ""
    from src.shoreline_remediation.scenario_studio import screening as SC
    known = SC.technique_codes()
    if code not in known:
        p.add(path, f"'{code}' is not a technique code of the screening catalogue; use one of: {', '.join(known)}, or omit "
                    "it (the intervention is then shown as not screened)")
        return ""
    return code


def _point(p: _P, i: int, raw, refs: set) -> Point | None:
    path = f"points[{i}]"
    r = p.obj(path, raw, ("point_id", "name", "lat", "lon", "habitat", "designation", "coordinate_provenance"),
              ("station_id", "transect_id", "note"))
    if r is None:
        return None
    pid = p.ident(f"{path}.point_id", r.get("point_id"))
    name = p.text(f"{path}.name", r.get("name"), required=True)
    lat = p.number(f"{path}.lat", r.get("lat"), lo=-90, hi=90)
    lon = p.number(f"{path}.lon", r.get("lon"), lo=-180, hi=180)
    habitat = p.text(f"{path}.habitat", r.get("habitat"), required=True)
    if habitat.strip():
        bad = _habitat_problem(habitat)
        if bad:
            p.add(f"{path}.habitat", bad)
    des = r.get("designation")
    if des not in DESIGNATIONS:
        p.add(f"{path}.designation", f"{des!r} is not one of {', '.join(DESIGNATIONS)}")
    cp = p.obj(f"{path}.coordinate_provenance", r.get("coordinate_provenance"), ("method",), ("source_ref", "note", "adoption"))
    prov = CoordinateProvenance("")
    if cp is not None:
        method, src = cp.get("method"), cp.get("source_ref") or ""
        if method not in COORDINATE_METHODS:
            p.add(f"{path}.coordinate_provenance.method", f"{method!r} is not one of {', '.join(COORDINATE_METHODS)}")
        elif des in DESIGNATIONS and method not in DESIGNATIONS[des]:
            hint = (" A study-area centroid is not a sampling station." if method == "study_area_centroid" else "")
            p.add(f"{path}.coordinate_provenance.method", f"a '{des}' point cannot use '{method}'; allowed: "
                                                          + ", ".join(DESIGNATIONS[des]) + "." + hint)
        if method in ("evidence_adopted", "study_area_centroid", "station_record"):
            if not src:
                p.add(f"{path}.coordinate_provenance.source_ref", f"'{method}' coordinates need a source_ref (evidence_refs)")
        if src:
            p.ident(f"{path}.coordinate_provenance.source_ref", src)
            if src not in refs:
                p.add(f"{path}.coordinate_provenance.source_ref", f"'{src}' is not in this workspace's evidence_refs")
        cad = (_adoption(p, f"{path}.coordinate_provenance.adoption", cp["adoption"], "coordinates")
               if cp.get("adoption") is not None else None)
        if cad is not None:
            if not src:
                p.add(f"{path}.coordinate_provenance.source_ref", "adopted coordinates keep a source_ref to their evidence")
            if cad.status == "as_adopted":
                if method != "evidence_adopted":
                    p.add(f"{path}.coordinate_provenance.method", "coordinates marked 'as_adopted' use 'evidence_adopted'")
                if (lat, lon) != (cad.get("lat"), cad.get("lon")):
                    p.add(f"{path}.coordinate_provenance.adoption.status", "the point was moved from the adopted "
                          "coordinates: set status 'user_modified' and method 'user_placed'")
            elif cad.status == "user_modified" and method != "user_placed":
                p.add(f"{path}.coordinate_provenance.method", "moved coordinates are 'user_placed'; the source is kept as context")
        prov = CoordinateProvenance(method if isinstance(method, str) else "", src if isinstance(src, str) else "",
                                    p.text(f"{path}.coordinate_provenance.note", cp.get("note"), limit=MAX_LONG_TEXT), cad)
    station = p.text(f"{path}.station_id", r.get("station_id"))
    transect = p.text(f"{path}.transect_id", r.get("transect_id"))
    if des == "observed_station" and not station.strip():
        p.add(f"{path}.station_id", "an observed_station point needs the station ID from its source record")
    if des != "observed_station" and station:
        p.add(f"{path}.station_id", f"only an observed_station has a station_id; a '{des}' point is not a sampling station")
    if des == "hypothetical" and transect:
        p.add(f"{path}.transect_id", "a hypothetical point has no measured transect; link related evidence through "
                                     "evidence_refs instead")
    return Point(pid, name, lat if lat is not None else math.nan, lon if lon is not None else math.nan, habitat,
                 des if isinstance(des, str) else "", prov, station, transect,
                 p.text(f"{path}.note", r.get("note"), limit=MAX_LONG_TEXT))


def _point_inputs(p: _P, path: str, raw, point_ids: tuple, expected: dict | None, refs: set, demo: bool,
                  points: dict, role: str) -> dict:
    """{point_id: {parameter: Input}} covering exactly the scenario's points. expected None: endpoint not implemented, so
    parameter names are kept but not checked against a contract."""
    out: dict = {}
    if not isinstance(raw, dict):
        p.add(path, "must be an object keyed by point_id")
        return out
    for pid in sorted(set(raw) - set(point_ids)):
        p.add(f"{path}.{pid}", "is not one of this scenario's point_ids; remove it or add the point to point_ids")
    for pid in point_ids:
        if pid not in raw:
            p.add(f"{path}.{pid}", f"missing; every selected point needs its own {role} inputs (nothing is filled in)")
            continue
        params = raw[pid]
        if not isinstance(params, dict):
            p.add(f"{path}.{pid}", "must be an object keyed by parameter name")
            continue
        got: dict = {}
        if expected is not None:
            for k in sorted(set(params) - set(expected)):
                p.add(f"{path}.{pid}.{k}", f"unknown {role} parameter; this equation uses: {', '.join(expected) or 'none'}")
            for k in expected:
                if k not in params:
                    p.add(f"{path}.{pid}.{k}", f"required; give a value in {expected[k].unit}, or null with a missing_reason")
        for k, v in params.items():
            ip = f"{path}.{pid}.{k}"
            if expected is not None and k not in expected:
                continue
            if expected is None and not ID_PATTERN.match(str(k)):
                p.add(ip, "parameter names follow the ID rules")
                continue
            inp = _input(p, ip, v, refs, demo)
            if inp is None:
                continue
            if expected is not None and inp.unit != expected[k].unit:
                p.add(f"{ip}.unit", f"'{k}' must be given in '{expected[k].unit}', got '{inp.unit}' (no unit conversion is done)")
            if expected is not None and inp.value is not None:
                _domain(p, f"{ip}.value", k, inp.value, expected[k])
            pt = points.get(pid)
            if inp.origin == "observed" and pt is not None and pt.designation != "observed_station":
                p.add(f"{ip}.origin", f"point '{pid}' is '{pt.designation}', so it has no local observations; a value taken "
                                      "from evidence elsewhere is 'evidence_adopted'")
            if role == "intervention" and inp.origin not in INTERVENTION_ORIGINS and inp.origin in ORIGINS:
                p.add(f"{ip}.origin", "an intervention effect is an assumption here: use 'user_assumption' or "
                                      "'evidence_adopted' with a source (no measured effect exists for this point)")
            got[k] = inp
        out[pid] = got
    return out


def _domain(p: _P, path: str, name: str, v: float, par) -> None:
    """The parameter's mathematical domain from its contract (S5). Out-of-domain values are refused, never clipped."""
    if par.lo is not None and (v <= par.lo if par.lo_open else v < par.lo):
        p.add(path, f"'{name}' must be {'greater than' if par.lo_open else 'at least'} {par.lo:g} {par.unit}; got {v:g}")
    if par.hi is not None and v > par.hi:
        p.add(path, f"'{name}' must be at most {par.hi:g} {par.unit}; got {v:g}")


def _metadata(p: _P, path: str, raw, contract) -> dict:
    """Endpoint metadata (S5). Unknown fields and wrong types are errors; empty values are allowed in a draft and reported
    as missing by readiness(), so one incomplete scenario does not block the others."""
    fields = {f.name: f for f in contract.metadata}
    if not fields:
        if raw is not None:
            p.add(path, f"equation {contract.equation_id} takes no endpoint metadata")
        return {}
    r = p.obj(path, raw if raw is not None else {}, (), tuple(fields))
    out = {}
    if r is None:
        return out
    for name, f in fields.items():
        v = r.get(name)
        fp = f"{path}.{name}"
        if v is None or v == "":
            out[name] = None if f.kind == "number" else ""
        elif f.kind == "number":
            out[name] = p.number(fp, v, lo=0)
        elif f.kind == "choice":
            if v not in f.choices:
                p.add(fp, f"{v!r} is not one of {', '.join(f.choices)}")
            out[name] = v if isinstance(v, str) else ""
        else:
            out[name] = p.text(fp, v, required=True)
    top, bottom = out.get("depth_top"), out.get("depth_bottom")
    if isinstance(top, float) and isinstance(bottom, float) and bottom <= top:
        p.add(f"{path}.depth_bottom", f"the bottom of the depth interval ({bottom:g}) must be below its top ({top:g})")
    return out


def missing_metadata(contract, metadata: dict | None) -> list:
    return [f.name for f in contract.metadata if (metadata or {}).get(f.name) in (None, "")]


def _scenario(p: _P, i: int, raw, points: dict, refs: set, demo: bool) -> Scenario | None:
    path = f"scenarios[{i}]"
    r = p.obj(path, raw, ("scenario_id", "name", "point_ids", "endpoint", "equation", "start_date", "end_date", "cadence",
                          "initial_conditions", "reference"), ("intervention", "evidence_refs", "description",
                                                               "endpoint_metadata"))
    if r is None:
        return None
    sid = p.ident(f"{path}.scenario_id", r.get("scenario_id"))
    name = p.text(f"{path}.name", r.get("name"), required=True)
    pids = p.lst(f"{path}.point_ids", r.get("point_ids"), MAX_POINTS, "points")
    if "point_ids" in r and not pids:
        p.add(f"{path}.point_ids", "select at least one point")
    if any(not isinstance(x, str) for x in pids):
        p.add(f"{path}.point_ids", "point IDs must be strings")
    pids = [x for x in pids if isinstance(x, str)]
    p.unique(f"{path}.point_ids", pids, "point")
    for x in pids:
        if x not in points:
            p.add(f"{path}.point_ids", f"unknown point '{x}'; defined points: {', '.join(points) or 'none'}")
    pids = tuple(dict.fromkeys(pids))
    endpoint, equation = r.get("endpoint"), r.get("equation")
    contract = None
    if endpoint in EQ.ENDPOINT_EQUATIONS:
        if equation not in EQ.ENDPOINT_EQUATIONS[endpoint]:
            p.add(f"{path}.equation", f"{equation!r} is not a supported equation version for '{endpoint}'; supported: "
                                      + ", ".join(EQ.ENDPOINT_EQUATIONS[endpoint]))
        else:
            contract = EQ.CONTRACTS[equation]
    elif endpoint not in EQ.PLANNED_ENDPOINTS:
        p.add(f"{path}.endpoint", f"{endpoint!r} is not a Scenario Studio endpoint; implemented: "
                                  + ", ".join(EQ.ENDPOINT_EQUATIONS) + "; planned: " + ", ".join(EQ.PLANNED_ENDPOINTS))
    elif not isinstance(equation, str) or not equation.strip():
        p.add(f"{path}.equation", "must be a non-empty string")
    start = p.date(f"{path}.start_date", r.get("start_date")) if "start_date" in r else None
    end = p.date(f"{path}.end_date", r.get("end_date")) if "end_date" in r else None
    if start and end:
        if end <= start:
            p.add(f"{path}.end_date", f"{end} must be after start_date {start}")
        elif (end - start).days > MAX_HORIZON_YEARS * 366:
            p.add(f"{path}.end_date", f"the horizon exceeds the {MAX_HORIZON_YEARS}-year limit")
    if "cadence" in r and r["cadence"] not in EQ.CADENCES:
        p.add(f"{path}.cadence", f"{r['cadence']!r} is not one of {', '.join(EQ.CADENCES)}")
    known_contract = endpoint in EQ.PLANNED_ENDPOINTS or contract is not None
    metadata = _metadata(p, f"{path}.endpoint_metadata", r.get("endpoint_metadata"), contract) if contract else {}
    if contract is None and isinstance(r.get("endpoint_metadata"), dict):
        metadata = dict(r["endpoint_metadata"])            # planned endpoint: kept as imported, not interpreted
    expect = (lambda role: contract.params(role, metadata) if contract else None)
    init = _point_inputs(p, f"{path}.initial_conditions", r.get("initial_conditions"), pids, expect("initial"), refs, demo,
                         points, "initial") if known_contract and "initial_conditions" in r else {}
    if known_contract and start:
        for pid, params in init.items():
            for k, inp in params.items():
                observed_on = _safe_date(inp.as_of) if inp.as_of else None
                if observed_on and observed_on > start:
                    p.add(f"{path}.initial_conditions.{pid}.{k}.as_of",
                          f"{inp.as_of} is after start_date {start}; an initial condition cannot be dated after the start")
    ref_raw = p.obj(f"{path}.reference", r.get("reference"), ("parameters",)) if "reference" in r else None
    reference = (_point_inputs(p, f"{path}.reference.parameters", ref_raw.get("parameters"), pids, expect("reference"), refs,
                               demo, points, "reference") if known_contract and ref_raw and "parameters" in ref_raw else {})
    if contract is not None and contract.equation_id == EQ.CONC_EQUATION:
        for pid in pids:
            c0 = init.get(pid, {}).get("initial_concentration")
            b = reference.get(pid, {}).get("background")
            if c0 and b and c0.value is not None and b.value is not None and b.value > c0.value:
                p.add(f"{path}.reference.parameters.{pid}.background",
                      f"background {b.value:g} is above the initial concentration {c0.value:g}; this decline-only equation "
                      "needs 0 <= background <= initial concentration (nothing is reinterpreted)")
    intervention = None
    if r.get("intervention") is not None:
        ip = f"{path}.intervention"
        iv = p.obj(ip, r["intervention"], ("intervention_id", "name", "start_date", "basis", "parameters"),
                   ("end_date", "peak_date", "technique_code"))
        if iv is not None:
            iid = p.ident(f"{ip}.intervention_id", iv.get("intervention_id"))
            dates = contract.intervention_dates if contract else ("start_date", "end_date")
            s = p.date(f"{ip}.start_date", iv.get("start_date")) if "start_date" in iv else None
            e = pk = None
            for k in ("end_date", "peak_date"):
                given = iv.get(k) not in (None, "")
                if k in dates and not given:
                    p.add(f"{ip}.{k}", "required for this equation")
                elif k not in dates and given:
                    p.add(f"{ip}.{k}", f"not used by {equation}: " + (
                        "the event is instantaneous on start_date; leave end_date empty" if k == "end_date"
                        else "only a temporary cover change has a peak date"))
                elif given:
                    d = p.date(f"{ip}.{k}", iv.get(k))
                    if k == "end_date":
                        e = d
                    else:
                        pk = d
            if s and e and e <= s:
                p.add(f"{ip}.end_date", f"{e} must be after the intervention start_date {s}")
            if pk and s and not s < pk:
                p.add(f"{ip}.peak_date", f"{pk} must be after the effect start {s}")
            if pk and e and not pk < e:
                p.add(f"{ip}.peak_date", f"{pk} must be before the effect end {e}")
            if s and start and s < start:
                p.add(f"{ip}.start_date", f"{s} is before the scenario start_date {start}")
            if s and end and s >= end:
                p.add(f"{ip}.start_date", f"{s} is on or after the scenario end_date {end}; move it earlier or extend the "
                                          "scenario")
            basis = p.text(f"{ip}.basis", iv.get("basis"), required=True, limit=MAX_LONG_TEXT)
            technique = _technique_code(p, f"{ip}.technique_code", iv.get("technique_code"))
            params = (_point_inputs(p, f"{ip}.parameters", iv.get("parameters"), pids, expect("intervention"), refs, demo,
                                    points, "intervention") if known_contract and "parameters" in iv else {})
            intervention = Intervention(iid, p.text(f"{ip}.name", iv.get("name"), required=True),
                                        iv.get("start_date", ""), iv.get("end_date") or "", basis, params,
                                        iv.get("peak_date") or "", technique)
    sev = p.lst(f"{path}.evidence_refs", r.get("evidence_refs"), MAX_EVIDENCE_REFS, "references")
    for x in sev:
        if x not in refs:
            p.add(f"{path}.evidence_refs", f"'{x}' is not in this workspace's evidence_refs")
    p.unique(f"{path}.evidence_refs", [x for x in sev if isinstance(x, str)], "evidence reference")
    return Scenario(sid, name, pids, endpoint if isinstance(endpoint, str) else "",
                    equation if isinstance(equation, str) else "", r.get("start_date", ""), r.get("end_date", ""),
                    r.get("cadence", ""), init, reference, intervention, tuple(x for x in sev if isinstance(x, str)),
                    p.text(f"{path}.description", r.get("description"), limit=MAX_LONG_TEXT), metadata or None)


def _safe_date(s: str) -> dt.date | None:
    try:
        return dt.date.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def study_catalogue() -> dict:
    """Known study-location IDs -> (lat, lon) of their catalogued study-area point. Read from the existing catalogues; these
    points are study-area markers, never sampling stations."""
    from src.shoreline_remediation import benchmark_evidence as B, intl_cases as I
    out = {}
    for bid in B.location_ids():
        s = B.spec(bid)
        out[bid] = (float(s.lat), float(s.lon))
    cases = I.load_cases()
    for r in cases.itertuples():
        out[r.case_id] = (float(r.lat), float(r.lon))
    return out


def _catalogues() -> dict:
    from src.shoreline_remediation.projections import catalogue as PC
    return {"projection_evidence": dict.fromkeys(PC.EVIDENCE), "study_location": study_catalogue()}


_TOP = ("schema_version", "workspace_id", "title", "location", "points", "scenarios")
_TOP_OPT = ("evidence_refs", "description", "demonstration")


def from_dict(raw) -> Workspace:
    """Parse and validate a workspace. Raises WorkspaceError listing every problem found."""
    p = _P()
    r = p.obj("(root)", raw, _TOP, _TOP_OPT)
    if r is None:
        raise WorkspaceError(p.problems)
    if r.get("schema_version") not in SCHEMA_VERSIONS:
        hint = (" (that is a research projection spec; load it with projections.spec)"
                if str(r.get("schema_version", "")).startswith("shoreline-projection-spec/") else "")
        raise WorkspaceError([("schema_version", f"{r.get('schema_version')!r} is not supported; expected "
                                                 + ", ".join(SCHEMA_VERSIONS) + hint)])
    wid = p.ident("workspace_id", r.get("workspace_id"))
    title = p.text("title", r.get("title"), required=True)
    demo = r.get("demonstration", False)
    if not isinstance(demo, bool):
        p.add("demonstration", "must be true or false")
        demo = False
    cats = _catalogues()
    evs = [_evidence_ref(p, f"evidence_refs[{i}]", x, cats)
           for i, x in enumerate(p.lst("evidence_refs", r.get("evidence_refs"), MAX_EVIDENCE_REFS, "references"))]
    evs = [e for e in evs if e is not None]
    p.unique("evidence_refs", [e.ref_id for e in evs], "evidence reference")
    refs = {e.ref_id for e in evs}
    loc = _location(p, r.get("location"), cats)
    raw_points = p.lst("points", r.get("points"), MAX_POINTS, "points")
    if "points" in r and isinstance(r["points"], list) and not r["points"]:
        p.add("points", "add at least one point")
    pts = [x for x in (_point(p, i, x, refs) for i, x in enumerate(raw_points)) if x is not None]
    p.unique("points", [x.point_id for x in pts], "point_id")
    points = {x.point_id: x for x in pts}
    if loc is not None and loc.bbox is not None:
        w, s, e, n = loc.bbox
        for x in pts:
            if math.isfinite(x.lat) and math.isfinite(x.lon) and not (w <= x.lon <= e and s <= x.lat <= n):
                p.add(f"points.{x.point_id}", f"({x.lat}, {x.lon}) lies outside the location bbox; move it or widen the bbox")
    raw_sc = p.lst("scenarios", r.get("scenarios"), MAX_SCENARIOS, "scenarios")
    scs = [x for x in (_scenario(p, i, x, points, refs, demo) for i, x in enumerate(raw_sc)) if x is not None]
    p.unique("scenarios", [x.scenario_id for x in scs], "scenario_id")
    description = p.text("description", r.get("description"), limit=MAX_LONG_TEXT)
    if p.problems:
        raise WorkspaceError(p.problems)
    return Workspace(SCHEMA_VERSION, wid, title, loc, tuple(pts), tuple(scs), tuple(evs), description, demo)


# ---------------------------------------------------------------------------------------------------------------------
# Serialisation

def adoption_dict(a: Adoption) -> dict:
    return {"candidate_id": a.candidate_id, "adapter": a.adapter, "source_artifact": a.source_artifact,
            "source_sha256": a.source_sha256, "hash_policy": a.hash_policy, "adopted": dict(a.adopted), "status": a.status,
            "transfer": list(a.transfer)}


def _input_dict(x: Input) -> dict:
    d = {"value": x.value, "unit": x.unit, "origin": x.origin, "source_ref": x.source_ref, "as_of": x.as_of,
         "support": x.support, "missing_reason": x.missing_reason, "note": x.note}
    if x.adoption is not None:                  # S4; absent otherwise, so S1-S3 documents and identities are unchanged
        d["adoption"] = adoption_dict(x.adoption)
    return d


def _provenance_dict(c: CoordinateProvenance) -> dict:
    d = {"method": c.method, "source_ref": c.source_ref, "note": c.note}
    if c.adoption is not None:
        d["adoption"] = adoption_dict(c.adoption)
    return d


def _inputs_dict(m: dict) -> dict:
    return {pid: {k: _input_dict(v) for k, v in sorted(params.items())} for pid, params in sorted(m.items())}


def to_dict(ws: Workspace) -> dict:
    """The complete JSON-compatible document. Every field is written, so the output is deterministic for a given workspace;
    points and scenarios keep their display order."""
    loc = ws.location
    return {
        "schema_version": ws.schema_version, "workspace_id": ws.workspace_id, "title": ws.title,
        "description": ws.description, "demonstration": ws.demonstration,
        "location": {"location_id": loc.location_id, "name": loc.name, "origin": loc.origin, "study_ref": loc.study_ref,
                     "crs": loc.crs, "context": {"lat": loc.context_lat, "lon": loc.context_lon, "kind": loc.context_kind},
                     "bbox": list(loc.bbox) if loc.bbox else None, "description": loc.description},
        "points": [{"point_id": x.point_id, "name": x.name, "lat": x.lat, "lon": x.lon, "habitat": x.habitat,
                    "designation": x.designation,
                    "coordinate_provenance": _provenance_dict(x.coordinate_provenance),
                    "station_id": x.station_id, "transect_id": x.transect_id, "note": x.note} for x in ws.points],
        "scenarios": [{"scenario_id": s.scenario_id, "name": s.name, "description": s.description,
                       "point_ids": list(s.point_ids), "endpoint": s.endpoint, "equation": s.equation,
                       "start_date": s.start_date, "end_date": s.end_date, "cadence": s.cadence,
                       "initial_conditions": _inputs_dict(s.initial_conditions),
                       "reference": {"parameters": _inputs_dict(s.reference)},
                       "intervention": None if s.intervention is None else _intervention_dict(s.intervention),
                       "evidence_refs": list(s.evidence_refs), **_metadata_dict(s)} for s in ws.scenarios],
        "evidence_refs": [{"ref_id": e.ref_id, "kind": e.kind, "target": e.target, "citation": e.citation,
                           "locator": e.locator, "url": e.url} for e in ws.evidence_refs],
    }


def _intervention_dict(iv: Intervention) -> dict:
    d = {"intervention_id": iv.intervention_id, "name": iv.name, "start_date": iv.start_date, "end_date": iv.end_date,
         "basis": iv.basis, "parameters": _inputs_dict(iv.parameters)}
    if iv.peak_date:                            # S5; absent otherwise
        d["peak_date"] = iv.peak_date
    if iv.technique_code:                       # V6 S2; absent otherwise, so documents without one are byte-identical
        d["technique_code"] = iv.technique_code
    return d


def _metadata_dict(s: Scenario) -> dict:
    return {"endpoint_metadata": dict(sorted(s.metadata.items()))} if s.metadata else {}


def dumps(ws: Workspace) -> str:
    """Deterministic workspace JSON (UTF-8 text, LF line endings, trailing newline)."""
    return json.dumps(to_dict(ws), indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def _canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def _id_inputs(m: dict) -> dict:
    return {pid: {k: {f: v for f, v in _input_dict(x).items() if f != "note"} for k, x in params.items()}
            for pid, params in m.items()}


def _point_identity(x: Point) -> dict:
    d = {"point_id": x.point_id, "lat": x.lat, "lon": x.lon, "habitat": x.habitat, "designation": x.designation,
         "coordinate_method": x.coordinate_provenance.method, "coordinate_source_ref": x.coordinate_provenance.source_ref,
         "station_id": x.station_id, "transect_id": x.transect_id}
    if x.coordinate_provenance.adoption is not None:
        d["coordinate_adoption"] = adoption_dict(x.coordinate_provenance.adoption)
    return d


def _scenario_identity(s: Scenario, only: str | None = None) -> dict:
    pick = (lambda m: {k: v for k, v in m.items() if only is None or k == only})
    iv = s.intervention
    return {"scenario_id": s.scenario_id, "point_ids": sorted(s.point_ids) if only is None else [only],
            "endpoint": s.endpoint, "equation": s.equation, "start_date": s.start_date, "end_date": s.end_date,
            "cadence": s.cadence, "initial_conditions": _id_inputs(pick(s.initial_conditions)),
            "reference": _id_inputs(pick(s.reference)),
            "intervention": None if iv is None else {"intervention_id": iv.intervention_id, "start_date": iv.start_date,
                                                     "end_date": iv.end_date, "parameters": _id_inputs(pick(iv.parameters)),
                                                     **({"peak_date": iv.peak_date} if iv.peak_date else {})},
            "evidence_refs": sorted(s.evidence_refs), **_metadata_dict(s)}


def identity_dict(ws: Workspace) -> dict:
    """The calculation-relevant inputs: display text excluded, collections ordered by stable ID."""
    loc = ws.location
    return {"identity_policy": IDENTITY_POLICY, "schema_version": ws.schema_version, "demonstration": ws.demonstration,
            "location": {"location_id": loc.location_id, "origin": loc.origin, "study_ref": loc.study_ref, "crs": loc.crs,
                         "context": [loc.context_lat, loc.context_lon, loc.context_kind],
                         "bbox": list(loc.bbox) if loc.bbox else None},
            "points": [_point_identity(x) for x in sorted(ws.points, key=lambda x: x.point_id)],
            "scenarios": [_scenario_identity(s) for s in sorted(ws.scenarios, key=lambda s: s.scenario_id)],
            "evidence_refs": [{"ref_id": e.ref_id, "kind": e.kind, "target": e.target, "citation": e.citation,
                               "locator": e.locator, "url": e.url} for e in sorted(ws.evidence_refs, key=lambda e: e.ref_id)]}


def input_identity(ws: Workspace) -> dict:
    """input_sha256 / input_id (first 16 hex characters, as projection run IDs) of the canonical inputs, and the exact
    document digest. Neither includes runtime provenance."""
    h = hashlib.sha256(_canonical(identity_dict(ws))).hexdigest()
    return {"identity_policy": IDENTITY_POLICY, "input_sha256": h, "input_id": h[:16],
            "document_sha256": hashlib.sha256(dumps(ws).encode("utf-8")).hexdigest()}


def point_input_sha256(ws: Workspace, point_id: str) -> str:
    """Identity of one point's calculation inputs across every scenario that selects it; unchanged by renaming or reordering
    points and by edits that only affect other points."""
    x = ws.point(point_id)
    if x is None:
        raise KeyError(f"unknown point '{point_id}'")
    body = {"identity_policy": IDENTITY_POLICY, "point": _point_identity(x),
            "scenarios": [_scenario_identity(s, point_id) for s in sorted(ws.scenarios, key=lambda s: s.scenario_id)
                          if point_id in s.point_ids]}
    return hashlib.sha256(_canonical(body)).hexdigest()


def scenario_input_sha256(ws: Workspace, scenario_id: str) -> str:
    """Identity of one scenario's calculation inputs: the scenario, its selected points and the evidence references it or
    its inputs cite. Display text and list order are excluded, so renaming or reordering does not change it, and edits to
    other scenarios or unselected points do not either. Added in S2; workspace input identities are unchanged."""
    s = ws.scenario(scenario_id)
    if s is None:
        raise KeyError(f"unknown scenario '{scenario_id}'")
    pts = sorted((ws.point(pid) for pid in s.point_ids), key=lambda x: x.point_id)
    cited = set(s.evidence_refs) | {x.coordinate_provenance.source_ref for x in pts}
    blocks = [s.initial_conditions, s.reference] + ([s.intervention.parameters] if s.intervention else [])
    cited |= {i.source_ref for b in blocks for params in b.values() for i in params.values()}
    loc = ws.location
    body = {"identity_policy": IDENTITY_POLICY, "schema_version": ws.schema_version, "demonstration": ws.demonstration,
            "crs": loc.crs, "scenario": _scenario_identity(s), "points": [_point_identity(x) for x in pts],
            "evidence_refs": [{"ref_id": e.ref_id, "kind": e.kind, "target": e.target, "citation": e.citation,
                               "locator": e.locator, "url": e.url}
                              for e in sorted(ws.evidence_refs, key=lambda e: e.ref_id) if e.ref_id in cited]}
    return hashlib.sha256(_canonical(body)).hexdigest()


def runtime_provenance() -> dict:
    """How and where this export was made. Never an input and never part of the input identity."""
    from src.shoreline_remediation import provenance as PV
    return {"python": platform.python_version(), "exported_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            **PV.source_provenance()}


def export_record(ws: Workspace, runtime: dict | None = None) -> dict:
    """Downloadable record: the workspace inputs, their identity and the runtime provenance, kept in separate blocks."""
    return {"export_version": EXPORT_VERSION, "label": HYPOTHETICAL_LABEL, "workspace": to_dict(ws),
            "identity": input_identity(ws), "runtime_provenance": runtime if runtime is not None else runtime_provenance()}


@dataclass(frozen=True)
class ImportResult:
    workspace: Workspace
    identity: dict
    recorded_identity: dict | None = None          # from an export record; never trusted, only compared
    notes: tuple = field(default_factory=tuple)

    @property
    def identity_matches(self) -> bool | None:
        if self.recorded_identity is None:
            return None
        return self.recorded_identity.get("input_sha256") == self.identity["input_sha256"]


def _no_duplicates(pairs: list) -> dict:
    keys = [k for k, _ in pairs]
    dups = sorted({k for k in keys if keys.count(k) > 1})
    if dups:
        raise WorkspaceError([("(file)", "duplicate JSON keys: " + ", ".join(dups) + " (a repeated key would silently "
                                         "override the first value)")])
    return dict(pairs)


def _reject_constant(name: str):
    raise WorkspaceError([("(file)", f"'{name}' is not allowed; values must be finite numbers or null")])


def parse_text(data: str | bytes) -> ImportResult:
    """Import a workspace file or an export record. Only JSON is parsed; nothing is executed, opened or fetched."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    if not isinstance(data, (bytes, bytearray)):
        raise WorkspaceError([("(file)", "expected JSON text or bytes")])
    if len(data) > MAX_IMPORT_BYTES:
        raise WorkspaceError([("(file)", f"the file is {len(data):,} bytes; the import limit is {MAX_IMPORT_BYTES:,} bytes")])
    try:
        text = bytes(data).decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise WorkspaceError([("(file)", f"not UTF-8 text ({exc})")]) from None
    try:
        raw = json.loads(text, object_pairs_hook=_no_duplicates, parse_constant=_reject_constant)
    except json.JSONDecodeError as exc:
        raise WorkspaceError([("(file)", f"not valid JSON: {exc}")]) from None
    except RecursionError:
        raise WorkspaceError([("(file)", "the JSON is nested too deeply")]) from None
    recorded, notes = None, ()
    if isinstance(raw, dict) and "export_version" in raw:
        if raw.get("export_version") != EXPORT_VERSION:
            raise WorkspaceError([("export_version", f"{raw.get('export_version')!r} is not supported; expected {EXPORT_VERSION}")])
        extra = sorted(set(raw) - {"export_version", "label", "workspace", "identity", "runtime_provenance"})
        if extra:
            raise WorkspaceError([(k, "unknown field in the export record") for k in extra])
        recorded = raw.get("identity") if isinstance(raw.get("identity"), dict) else None
        notes = ("Runtime provenance in the export record was not used as input.",)
        raw = raw.get("workspace")
    ws = from_dict(raw)
    result = ImportResult(ws, input_identity(ws), recorded, notes)
    if result.identity_matches is False:
        result = ImportResult(ws, result.identity, recorded, notes + (
            "The recorded input identity differs from the imported inputs: the workspace was edited after export.",))
    return result


# ---------------------------------------------------------------------------------------------------------------------
# Readiness: complete inputs, missing values and endpoints not implemented yet

@dataclass(frozen=True)
class ScenarioReadiness:
    scenario_id: str
    status: str                         # inputs_complete | missing_inputs | endpoint_not_implemented
    missing: tuple = ()                 # actionable messages; missing values are never replaced
    notes: tuple = ()
    unsupported: Unsupported | None = None


def readiness(ws: Workspace) -> list:
    """Per-scenario readiness. 'inputs_complete' means the contract's inputs are all stated; it does not mean a calculation
    has been run. scenario_studio.retreat.run() calculates only scenarios that report 'inputs_complete'."""
    out = []
    for s in ws.scenarios:
        if s.endpoint in EQ.PLANNED_ENDPOINTS:
            out.append(ScenarioReadiness(s.scenario_id, "endpoint_not_implemented",
                                         unsupported=Unsupported("endpoint_not_implemented", EQ.PLANNED_ENDPOINTS[s.endpoint],
                                                                 "endpoint")))
            continue
        c = EQ.CONTRACTS[s.equation]
        missing, notes = [], [SCOPE_NOTE, f"Reference: {REFERENCE_LABEL.lower()}; it is not measured natural recovery."]
        blocks = [("initial condition", s.initial_conditions), ("reference", s.reference)]
        if s.intervention is not None:
            blocks.append((f"intervention '{s.intervention.intervention_id}'", s.intervention.parameters))
        for pid in s.point_ids:
            for label, block in blocks:
                for k, inp in block.get(pid, {}).items():
                    if inp.value is None:
                        missing.append(f"Point '{pid}': {label} '{k}' is missing ({inp.missing_reason}). Enter a value in "
                                       f"{inp.unit} as a user assumption, or adopt a compatible evidence value.")
            rate = s.reference.get(pid, {}).get("retreat_rate")
            if rate is not None and rate.value is not None and rate.value < 0:
                notes.append(f"Point '{pid}': a negative reference rate is an assumed seaward advance ({c.sign_convention}).")
            if s.intervention is not None and rate is not None and rate.value is not None:
                d = s.intervention.parameters.get(pid, {}).get("rate_change")
                if d is not None and d.value is not None and rate.value + d.value < 0 <= rate.value:
                    notes.append(f"Point '{pid}': the treated rate {rate.value + d.value:g} m/yr is an assumed seaward advance.")
        for name in missing_metadata(c, s.metadata):
            field = next(f for f in c.metadata if f.name == name)
            missing.append(f"Endpoint metadata '{name}' is not stated: {field.meaning}. Nothing is assumed or converted.")
        if c.equation_id == EQ.COVER_EQUATION:
            notes.append("Cover: the reference holds the initial cover; the intervention is an assumed temporary change that "
                         "returns to the reference after its end date. This is not a recovery or succession forecast.")
        if c.equation_id == EQ.COVER_LOGISTIC_EQUATION:
            notes.append("Cover (logistic): the reference recovers from the initial cover towards the stated target at the "
                         "stated rate. This is an assumed curve shape, not a fitted or validated recovery model.")
        if c.equation_id == EQ.RETREAT_DECAY_EQUATION:
            notes.append("Retreat (decaying excess): the reference rate is a background rate plus an excess that halves every "
                         "half-life. This is an assumed curve shape, not fitted to this point.")
        if c.equation_id == EQ.CONC_EQUATION:
            notes.append("Concentration only: a decline towards background is not degradation, destruction, mass removal or "
                         "ecological recovery. No dry/wet or analyte conversion is done.")
        if s.intervention is not None:
            notes.append("The intervention effect is an assumption; it is not a measured treatment effect and implies no "
                         "recommendation.")
        out.append(ScenarioReadiness(s.scenario_id, "missing_inputs" if missing else "inputs_complete", tuple(missing),
                                     tuple(notes)))
    return out
