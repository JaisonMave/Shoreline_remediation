"""Scenario Studio Stage S4: optional evidence adapters (read-only; no Streamlit, no editing, no calculation).

An adapter turns committed, lightweight evidence artifacts for one study location into:
- Candidate rows: values that can be adopted deliberately as scenario assumptions, each with its source digest, dates,
  spatial support, method, limitations and reuse terms;
- ContextItem rows: evidence shown for information only, with the reason it cannot be adopted.

Evidence is optional. A location without an adapter, a missing or malformed file, or a failed integrity check gives an
ordinary "none" or "unavailable" EvidenceSet with the reason; no calculation is ever blocked by it.

Grand Bay (GB-1.0, adapter 'grand-bay-gb1/1'). Audit of the frozen outputs in results/grand_bay_gps/ (read-only):
- Rate candidates: pairs.csv, identical set, column C_rate_m_per_yr: the rule-C local rate. It is the least-squares slope
  through the origin of the pair's per-transect positions against elapsed time, using surveys dated on or before the
  cutoff only (protocol section 7; docs/EXTERNAL_RETREAT_PROTOCOL.md section 4). Units m/yr; positive = landward (marsh
  lost), negative = seaward, kept as published. Fitting window: the site's origin survey to the cutoff
  (C_history_years, C_surveys_used).
- There is one rate per (site, cutoff, target), not one per site: the pair's transects are those with a position at both the
  cutoff and the target survey, so the same cutoff can give different rates for different targets (116 of 164 site-cutoffs
  do). Every record is a separate candidate; none is a default or preferred value.
- Temporal availability: the rate uses positions dated on or before the cutoff, but which transects enter the fit depends on
  the target survey's coverage. A record is therefore treated as available only from its target date: a scenario starting
  earlier would be using later information, so adoption then needs an explicit transfer assumption.
- Spatial support: the site's used transects (transects.csv, status USED). A point within SPATIAL_SUPPORT_M (100 m) of one
  of that site's anchors is treated as on-site; farther needs an explicit transfer. The 100 m value is an operational
  matching convention for the UI, borrowed from the GB-1.0 protocol's site-assignment scale. It is not a validated
  scientific transfer distance, and being within it says nothing about whether a rate applies at the point.
- Coordinate candidates: used transect anchors, converted from NAD83 / UTM zone 16N (EPSG:26916) to latitude/longitude
  (NAD83 is used as WGS84; they differ by about 1 m here). An anchor is a study-context coordinate on the origin survey's
  mapped edge, not a sampling station.
- Context only, never adopted: rule A (persistence, a rule not a measurement), rule B (the frozen Bay Jimmy rate, an
  out-of-population transfer), the two-survey pairs (no rule-C fit, C_ORIGIN_CUTOFF) and the site MAE/bias summaries
  (errors, not rates).
- Integrity: benchmark_evidence.load_view (record, protocol freeze and aggregation checks), plus the record's counts of
  pairs and used transects, plus required columns. Artifact digests are raw-bytes SHA-256 (docs/HASH_POLICY.md; the files
  are stored with LF in Git).
- Reuse: USGS data release doi:10.5066/P9W8TNQM (GBNERR field data). USGS asks to be acknowledged as originator of the
  data in derivative products; acknowledge USGS SPCMSC and GBNERR (data/external/grand_bay_gps/SOURCE.md).

Guadalete (GV-1.0) and the international case catalogue: context only. GV-1.0 compares map editions of a mapped edge; its
stability is not a physical retreat rate and is never offered as one.

Bay Jimmy (V6 S3, adapter 'bay-jimmy-zengel/1', study location LOCAL-BAYJIMMY). Read-only plot-group records of the Zengel
et al. field plots (heavily oiled Spartina/Juncus marsh, northern Barataria Bay), read directly from the committed files:
- Positions and rates: data/external/zengel2022/zengel2022_griidc_erosion.xlsx (GRIIDC doi:10.7266/VF524143, CC0), sheets
  'GIS field erosion points' (dated transect distances, two transects per plot) and 'GIS field erosion' (plot types). The
  cumulative retreat of a plot is the mean of its two transects' landward movement since its first survey on or after
  4 December 2010; only plots first surveyed on that origin enter a group (as in recovery_trajectories.field_positions).
  Position records are group means at each later survey (m, positive = landward). Rate records are the constant-rate (M0)
  least-squares slope through the origin of those positions on surveys dated on or before a cutoff (m/yr); one record per
  group and cutoff, available from the cutoff. The untreated fit to the last survey equals GB-1.0 rule B.
- Total vegetation cover: data/external/zengel2022_meta/dataset_compiled_for_GRIIDC.xlsx (GRIIDC doi:10.7266/n7-cn03-z792,
  source 'Zengel (B)'), plot types from the erosion workbook sheet 'DSAS lumped'. Group mean of plot visual estimates (%),
  2011 to 2016; the survey month after 2012 is not recorded (September assumed, as in projections.evidence).
- Soil tPAH: data/external/zengel2015/zengel2015_group_means.csv (Zengel et al. 2015 S1 Table, transcribed): group mean,
  SE and n, 0-10 cm cores, 43 to 45 compounds, dry or wet basis not recorded. It is not the DIVER 0-2 cm 58-PAH sum.
- Plot transect anchors: the first dated edge position (LAT_DD, LON_DD) of each transect on or after the origin, a
  study-context coordinate, never a sampling station.
Mapping and gates. Each record lists the (equation, role, parameter) it can fill. The untreated, heavily oiled group fills
directly; the manual, mechanical and reference groups fill initial states only as an explicit 'group_condition' transfer;
the unoiled reference group also fills the reference-condition parameters (decaying-excess background rate, logistic target
cover, chemistry background). Manual-removal rates are inspection only (a treated rate is not an untreated reference rate,
and the manual-vs-untreated contrast is not an effect size); mechanical plots have no retreat record (no 2010 origin).
Hard blocks: another endpoint, equation or parameter; a unit other than the record's (no conversion); a value outside the
parameter's domain; a point identified with a 100 m NAIP edge cell (for example 8018_32612) or that is another observed
station; and, for tPAH, a scenario whose analyte, matrix or depth is blank or differs (analyte must be a PAH total of 43 to
45 compounds, matrix soil or sediment, depth 0 to 10 cm). Transfers: another location, before the record existed, more than
SPATIAL_SUPPORT_M from the group's plot anchors, a habitat other than salt marsh, another plot group, an unrecorded mass
basis (always, for tPAH) and a scenario start more than a month after an observed initial state. Plots are shared across
the 2015 and 2022 sources and calibrate the scenario composer's treatment terms; they are not independent of each other.
Digests: xlsx raw bytes; the CSV portable-text-v1 (docs/HASH_POLICY.md).
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import math
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from src.shoreline_remediation import integrity as IG
from src.shoreline_remediation.scenario_studio import equations as EQ

ROOT = Path(__file__).resolve().parents[3]
GB_ID = "BENCH-GRANDBAY-GB1"
GV_ID = "BENCH-GUADALETE-GV1"
GB_ADAPTER = "grand-bay-gb1/1"
GB_PAIRS = "results/grand_bay_gps/pairs.csv"
GB_TRANSECTS = "results/grand_bay_gps/transects.csv"
GB_RECORD = "results/grand_bay_gps/evaluation_record.json"
GB_SITE_SUMMARY = "results/grand_bay_gps/site_summary.csv"
GB_REF_RATES, GB_REF_ANCHORS = "gb1-local-rates", "gb1-transect-anchors"
SPATIAL_SUPPORT_M = 100.0      # operational UI/source matching convention, not a validated transfer threshold
MARSH_ESI = "10A"
REUSE_GB = ("USGS data release doi:10.5066/P9W8TNQM (Grand Bay NERR RTK-GPS shorelines, edition 1.0). USGS requests "
            "acknowledgement as originator of the data in derivative products; acknowledge USGS SPCMSC and GBNERR.")
PAIR_COLUMNS = ("site", "set", "cutoff", "target", "n_units", "feature_mixed_scarp", "C_rate_m_per_yr", "C_surveys_used",
                "C_history_years", "lead_years")
TRANSECT_COLUMNS = ("transect_id", "site", "anchor_x", "anchor_y", "status")
RATE_METHOD = ("GB-1.0 rule C local calibration: least-squares slope through the origin of the pair's per-transect "
               "landward positions against elapsed time, fitted on surveys dated on or before the cutoff only.")
RATE_LIMITATIONS = (
    "A mapped-edge displacement rate at one reserve site, not a validated forecast; GB-1.0 is descriptive and has no "
    "agreed operational tolerance.",
    "The transects in the fit are those with a position at both the cutoff and the target survey, so the record is "
    "treated as available only from the target date.",
    "Survey uncertainty is comparable to many of the displacements; adjacent transects share information.",
    "Rates are kept as published: negative means the mapped edge moved seaward.",
)

BJ_ID = "LOCAL-BAYJIMMY"
BJ_ADAPTER = "bay-jimmy-zengel/1"
BJ_SITE = "bay_jimmy_zengel_plots"
BJ_EROSION = "data/external/zengel2022/zengel2022_griidc_erosion.xlsx"
BJ_VEG = "data/external/zengel2022_meta/dataset_compiled_for_GRIIDC.xlsx"
BJ_TPAH = "data/external/zengel2015/zengel2015_group_means.csv"
BJ_ORIGIN = "2010-12-04"
BJ_NAIP_CELL = "8018_32612"
NAIP_CELL_PATTERN = re.compile(r"(?<!\d)\d{3,5}_\d{4,6}(?!\d)")
BJ_UNTREATED = "untreated_heavy"
BJ_REFERENCE = "unoiled_reference"
BJ_TPAH_DEPTH_CM = (0.0, 10.0)
BJ_TPAH_ANALYTES = (43, 45)
OBSERVATION_WINDOW_DAYS = 31
# evidence_refs added on adoption: (ref_id, projection_evidence target, citation, locator)
BJ_REFS = {
    "positions": ("bj-zengel2022-field-positions", "zengel2022_griidc_field_positions",
                  "Zengel et al. 2022, Sci. Rep. 12:13802: Bay Jimmy field shoreline positions (GRIIDC doi:10.7266/VF524143, CC0)",
                  f"{BJ_EROSION}, sheets 'GIS field erosion points' and 'GIS field erosion'"),
    "vegetation": ("bj-zengel2022-vegetation", "zengel2022_griidc_vegetation",
                   "Zengel et al. 2022 compiled vegetation dataset, source 'Zengel (B)' (GRIIDC doi:10.7266/n7-cn03-z792)",
                   f"{BJ_VEG}, sheet 'Dataset'; plot types from {BJ_EROSION}, sheet 'DSAS lumped'"),
    "tpah": ("bj-zengel2015-group-means", "zengel2015_s1_group_means",
             "Zengel et al. 2015, PLoS ONE 10(7): e0132324, S1 Table group means (transcribed)",
             f"{BJ_TPAH}, metric 'tPAH (mg/kg)', study 'main'"),
    "anchors": ("bj-plot-transect-anchors", "zengel2022_griidc_field_positions",
                "Zengel et al. 2022 Bay Jimmy plot transects: first dated edge position on or after 4 Dec 2010 "
                "(GRIIDC doi:10.7266/VF524143, CC0)", f"{BJ_EROSION}, sheet 'GIS field erosion points', LAT_DD and LON_DD"),
}
REUSE_BJ = ("GRIIDC data sets doi:10.7266/VF524143 (CC0) and doi:10.7266/n7-cn03-z792; Zengel et al. 2015 PLoS ONE (CC BY 4.0) "
            "S1 Table. Cite the papers and data sets.")
BJ_COMMON_LIMITS = (
    "One site and a few plots: a description of these plots, not a validated forecast for another shoreline.",
    "The same plots are reported by Zengel et al. 2015 and 2022 and calibrate the scenario composer's treatment terms; "
    "they are not independent evidence for one another.",
)


class EvidenceUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    adapter: str
    kind: str                           # "rate" | "coordinates"
    study_ref: str
    site: str
    source_artifact: str
    source_sha256: str
    hash_policy: str
    method: str
    limitations: tuple
    reuse: str
    endpoint: str = ""
    parameter: str = ""                 # retreat_piecewise_rate/1 parameter it can fill ('retreat_rate') or ''
    value: float | None = None
    unit: str = ""
    sign: str = ""
    cutoff: str = ""
    target: str = ""
    history_start: str = ""
    history_years: float | None = None
    surveys_used: int | None = None
    n_units: int | None = None
    available_from: str = ""            # first date at which every piece of information in the record existed
    feature_mixed_scarp: bool = False
    lat: float | None = None
    lon: float | None = None
    transect_id: str = ""
    adoptable: bool = True
    unavailable_reason: str = ""
    # V6 S3 (Bay Jimmy): what the record can fill, and its plot-group support. Empty for Grand Bay records.
    fills: tuple = ()                   # ((equation, role, parameter, mode), ...); mode own | group | condition
    group_label: str = ""
    plots: str = ""
    se: float | None = None
    survey_period: str = ""
    analyte: str = ""
    depth: str = ""
    mass_basis: str = ""

    def support_text(self) -> str:
        if self.adapter == BJ_ADAPTER:
            return _bj_support(self)
        if self.kind == "rate":
            return (f"GB-1.0 site {self.site}, rule-C local rate fitted {self.history_start} to cutoff {self.cutoff} "
                    f"({self.surveys_used} surveys, {self.n_units} transects selected for target {self.target}); "
                    f"available from {self.available_from}")
        return f"GB-1.0 site {self.site}, used transect {self.transect_id}, anchor on the origin survey's mapped edge"


@dataclass(frozen=True)
class ContextItem:
    title: str
    text: str
    source: str
    adoptable: bool = False
    reason: str = ""


@dataclass(frozen=True)
class EvidenceSet:
    study_ref: str
    status: str                         # available | context_only | unavailable | none
    reason: str = ""
    candidates: tuple = ()
    context: tuple = ()
    site_anchors: dict = field(default_factory=dict)       # site -> ((lat, lon), ...) of used anchors

    def rates(self, site: str | None = None) -> list:
        return [c for c in self.candidates if c.kind == "rate" and (site is None or c.site == site)]

    def coordinates(self, site: str | None = None) -> list:
        return [c for c in self.candidates if c.kind == "coordinates" and (site is None or c.site == site)]

    def records(self, kind: str, site: str | None = None) -> list:
        return [c for c in self.candidates if c.kind == kind and (site is None or c.site == site)]

    def candidate(self, cid: str) -> Candidate | None:
        return next((c for c in self.candidates if c.candidate_id == cid), None)


# ---------------------------------------------------------------------------------------------------------------------
# UTM inverse (Krüger series, GRS80; accurate to well under a millimetre within the zone)

def utm_to_latlon(easting: float, northing: float, zone: int = 16, north: bool = True) -> tuple:
    a, f = 6378137.0, 1 / 298.257222101
    k0, e0 = 0.9996, 500000.0
    n = f / (2 - f)
    big_a = a / (1 + n) * (1 + n ** 2 / 4 + n ** 4 / 64)
    beta = (n / 2 - 2 * n ** 2 / 3 + 37 * n ** 3 / 96, n ** 2 / 48 + n ** 3 / 15, 17 * n ** 3 / 480)
    delta = (2 * n - 2 * n ** 2 / 3 - 2 * n ** 3, 7 * n ** 2 / 3 - 8 * n ** 3 / 5, 56 * n ** 3 / 15)
    xi = (northing - (0.0 if north else 10000000.0)) / (k0 * big_a)
    eta = (easting - e0) / (k0 * big_a)
    xi_p = xi - sum(b * math.sin(2 * j * xi) * math.cosh(2 * j * eta) for j, b in enumerate(beta, 1))
    eta_p = eta - sum(b * math.cos(2 * j * xi) * math.sinh(2 * j * eta) for j, b in enumerate(beta, 1))
    chi = math.asin(math.sin(xi_p) / math.cosh(eta_p))
    lat = chi + sum(d * math.sin(2 * j * chi) for j, d in enumerate(delta, 1))
    lon0 = math.radians((zone - 1) * 6 - 180 + 3)
    lon = lon0 + math.atan2(math.sinh(eta_p), math.cos(xi_p))
    return math.degrees(lat), math.degrees(lon)


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance (mean Earth radius); adequate for the 100 m support check."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371008.8 * math.asin(min(1.0, math.sqrt(h)))


# ---------------------------------------------------------------------------------------------------------------------
# Loading

def _read(root: Path, rel: str) -> tuple:
    p = root / rel
    try:
        data = p.read_bytes()
    except FileNotFoundError:
        raise EvidenceUnavailable(f"{rel} is missing") from None
    except OSError as e:
        raise EvidenceUnavailable(f"{rel} could not be read ({e.__class__.__name__})") from None
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise EvidenceUnavailable(f"{rel} is not UTF-8 text") from None
    return text, IG.sha256_bytes(data, IG.RAW_BYTES)


def _csv(text: str, rel: str, required: tuple) -> list:
    rows = list(csv.DictReader(io.StringIO(text)))
    missing = [c for c in required if not rows or c not in rows[0]]
    if missing:
        raise EvidenceUnavailable(f"{rel} lacks required column(s): {', '.join(missing)}")
    return rows


def _float(v, what: str) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise EvidenceUnavailable(f"{what} is not a number ({v!r})") from None
    if not math.isfinite(x):
        raise EvidenceUnavailable(f"{what} is not finite")
    return x


def _date(v: str, what: str) -> str:
    try:
        return dt.date.fromisoformat(str(v)).isoformat()
    except ValueError:
        raise EvidenceUnavailable(f"{what} is not an ISO date ({v!r})") from None


def grand_bay(root: Path | None = None) -> EvidenceSet:
    """The Grand Bay evidence set, or an 'unavailable' set with the reason. Never raises for a bad artifact."""
    root = ROOT if root is None else Path(root)
    try:
        return _grand_bay_cached(str(root), *(_stamp(root / r) for r in (GB_PAIRS, GB_TRANSECTS, GB_RECORD, GB_SITE_SUMMARY)))
    except EvidenceUnavailable as e:
        return EvidenceSet(GB_ID, "unavailable", f"Grand Bay evidence is unavailable: {e}. Calculations do not need it.")


def _stamp(p: Path) -> tuple:
    try:
        s = p.stat()
        return (s.st_size, s.st_mtime_ns)
    except OSError:
        return (None, None)


@lru_cache(maxsize=4)
def _grand_bay_cached(root_s: str, *_stamps) -> EvidenceSet:
    from src.shoreline_remediation import benchmark_evidence as B
    root = Path(root_s)
    view, why = B.view_or_unavailable(GB_ID, root)
    if view is None:
        raise EvidenceUnavailable(f"the GB-1.0 record failed its checks ({why})")
    import json
    rec = json.loads((root / GB_RECORD).read_text(encoding="utf-8"))
    counts = rec.get("counts") or {}
    ptext, psha = _read(root, GB_PAIRS)
    ttext, tsha = _read(root, GB_TRANSECTS)
    pairs = _csv(ptext, GB_PAIRS, PAIR_COLUMNS)
    trans = _csv(ttext, GB_TRANSECTS, TRANSECT_COLUMNS)
    if len(pairs) != rec.get("n_pairs_written"):
        raise EvidenceUnavailable(f"{GB_PAIRS} has {len(pairs)} rows; the record says {rec.get('n_pairs_written')}")
    ident = [r for r in pairs if r["set"] == "identical"]
    if len(ident) != counts.get("pairs_identical"):
        raise EvidenceUnavailable(f"{GB_PAIRS} has {len(ident)} identical-set rows; the record says "
                                  f"{counts.get('pairs_identical')}")
    used = [r for r in trans if r["status"] == "USED"]
    if len(used) != counts.get("transects_used"):
        raise EvidenceUnavailable(f"{GB_TRANSECTS} has {len(used)} used transects; the record says {counts.get('transects_used')}")
    ssum, _ = _read(root, GB_SITE_SUMMARY)
    origins = {r["site"]: r["origin"] for r in _csv(ssum, GB_SITE_SUMMARY, ("site", "origin"))}
    anchors: dict = {}
    coords = []
    for r in used:
        lat, lon = utm_to_latlon(_float(r["anchor_x"], f"{r['transect_id']} anchor_x"),
                                 _float(r["anchor_y"], f"{r['transect_id']} anchor_y"))
        anchors.setdefault(r["site"], []).append((lat, lon))
        coords.append(Candidate(
            f"gb1-anchor:{r['transect_id']}", GB_ADAPTER, "coordinates", GB_ID, r["site"], GB_TRANSECTS, tsha, IG.RAW_BYTES,
            "Transect anchor cast every 10 m along the site's origin GBNERR survey (protocol section 5), converted from "
            "NAD83 / UTM 16N (EPSG:26916).",
            ("A study-context coordinate on the origin survey's mapped edge, not a sampling station or a measured position "
             "of today's shoreline.", "NAD83 is used as WGS84 (about 1 m difference here)."),
            REUSE_GB, lat=round(lat, 7), lon=round(lon, 7), transect_id=r["transect_id"]))
    rates, context = [], []
    for r in ident:
        if r["C_rate_m_per_yr"] in ("", None):
            continue
        site, cutoff, target = r["site"], _date(r["cutoff"], "cutoff"), _date(r["target"], "target")
        start = origins.get(site, "")
        problems = []
        if site not in anchors:
            problems.append("its site has no used transect anchors, so spatial support is unknown")
        if not start:
            problems.append("the site's origin survey date is missing")
        rates.append(Candidate(
            f"gb1-rate:{site}:{cutoff}:{target}", GB_ADAPTER, "rate", GB_ID, site, GB_PAIRS, psha, IG.RAW_BYTES,
            RATE_METHOD, RATE_LIMITATIONS + (("Site flagged FEATURE_MIXED_SCARP: the mapped feature mixes scarp and "
                                              "non-scarp edges.",) if r["feature_mixed_scarp"] == "True" else ()),
            REUSE_GB, endpoint=EQ.RETREAT_ENDPOINT, parameter="retreat_rate",
            value=_float(r["C_rate_m_per_yr"], f"{site} {cutoff}->{target} C rate"), unit="m/yr",
            sign="positive = landward (marsh lost)", cutoff=cutoff, target=target, history_start=start,
            history_years=_float(r["C_history_years"], "C_history_years"), surveys_used=int(_float(r["C_surveys_used"],
                                                                                                    "C_surveys_used")),
            n_units=int(_float(r["n_units"], "n_units")), available_from=target,
            feature_mixed_scarp=r["feature_mixed_scarp"] == "True",
            adoptable=not problems, unavailable_reason="; ".join(problems)))
    two = sum(1 for r in pairs if r["set"] == "two_survey")
    context = (
        ContextItem("Two-survey pairs (no local rate)", f"{two} pairs use the origin survey as the cutoff, so rule C cannot "
                    "be fitted (C_ORIGIN_CUTOFF). They carry no rate to adopt.", GB_PAIRS, reason="no local fit exists"),
        ContextItem("Rule A: persistence", "Forecasts no further movement. It is a benchmark rule, not a measurement; enter "
                    "0 m/yr yourself if you want that assumption.", GB_PAIRS, reason="a rule, not an observed rate"),
        ContextItem("Rule B: frozen Bay Jimmy rate", f"{view['bay_jimmy_rate_m_per_yr']:.4f} m/yr from heavily oiled, "
                    "untreated Louisiana plots, applied here as an out-of-population transfer test. Not a Grand Bay rate.",
                    GB_PAIRS, reason="Louisiana value; never filled in for another location"),
        ContextItem("Site error summaries (MAE and bias)", "How far each rule's forecasts were from the mapped edge. These "
                    "are errors, not rates, and are never converted into a retreat rate.", GB_SITE_SUMMARY,
                    reason="error statistics, not rates"),
        ContextItem("What GB-1.0 supports", " ".join(view.get("supported", [])) if isinstance(view.get("supported"), (list, tuple))
                    else "Descriptive regional mapped-edge agreement; operational tolerance pending.", GB_RECORD),
    )
    return EvidenceSet(GB_ID, "available", "", tuple(rates) + tuple(coords), context,
                       {k: tuple(v) for k, v in anchors.items()})


def context_only(study_ref: str, root: Path | None = None) -> EvidenceSet:
    """Guadalete and the international cases: summaries only, never adoptable parameters."""
    from src.shoreline_remediation import benchmark_evidence as B, intl_cases as I
    if study_ref == GV_ID:
        view, why = B.view_or_unavailable(GV_ID, root)
        if view is None:
            return EvidenceSet(study_ref, "unavailable", f"Guadalete evidence is unavailable: {why}.")
        s = B.spec(GV_ID)
        return EvidenceSet(study_ref, "context_only", "GV-1.0 compares map editions of a mapped edge. Its stability is not a "
                           "physical retreat rate, so nothing here can be adopted as a scenario parameter.",
                           context=(ContextItem(f"{s.name}: {s.protocol_version}", s.claim, s.record,
                                                reason="map-edition comparison, not a physical rate"),
                                    ContextItem("Feature and method", f"{s.endpoint}. {s.observation_method}", s.record),
                                    ContextItem("What it does not support", " ".join(s.unsupported), s.record)))
    c = I.case(study_ref)
    if c is not None:
        return EvidenceSet(study_ref, "context_only", "International case records are summaries at their published "
                           "resolution; none is a parameter compatible with retreat_piecewise_rate/1.",
                           context=(ContextItem(str(c.get("name")), str(c.get("summary") or ""), "data/external/intl_cases",
                                                reason="published summary, not a scenario parameter"),
                                    ContextItem("Location", f"{c.get('point_kind')}: approximate study area, not a sampling "
                                                "station ({c.get('location_source')}).", "data/external/intl_cases")))
    return EvidenceSet(study_ref or "", "none", "No evidence adapter exists for this location. None is needed: every "
                       "scenario can be calculated from your own assumptions.")


# ---------------------------------------------------------------------------------------------------------------------
# Bay Jimmy plot groups (V6 S3)

def _bj_support(c: Candidate) -> str:
    g = f"Bay Jimmy {c.group_label}" + (f" (plots {c.plots})" if c.plots else "")
    if c.kind == "rate":
        return (f"{g}: constant-rate fit to the group's positions from {c.history_start} to cutoff {c.cutoff} "
                f"({c.surveys_used} surveys, {c.n_units} plots); available from {c.available_from}")
    if c.kind == "coordinates":
        return f"{g}: transect {c.transect_id}, first dated edge position on or after {BJ_ORIGIN}"
    what = {"position": f"mean cumulative retreat since {BJ_ORIGIN}", "cover": "mean total vegetation cover",
            "concentration": f"mean soil tPAH, {c.depth}"}.get(c.kind, c.kind)
    return f"{g}: {what}, {c.survey_period}, n = {c.n_units} plots; available from {c.available_from}"


def _plot_key(p: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", str(p)))


def _plots(ids) -> str:
    return ", ".join(sorted({str(i) for i in ids}, key=_plot_key))


def _bytes(root: Path, rel: str) -> bytes:
    try:
        return (root / rel).read_bytes()
    except FileNotFoundError:
        raise EvidenceUnavailable(f"{rel} is missing") from None
    except OSError as e:
        raise EvidenceUnavailable(f"{rel} could not be read ({e.__class__.__name__})") from None


def bay_jimmy(root: Path | None = None) -> EvidenceSet:
    """The Bay Jimmy plot-group evidence set, or an 'unavailable' set with the reason. Never raises for a bad artifact."""
    root = ROOT if root is None else Path(root)
    try:
        return _bay_jimmy_cached(str(root), *(_stamp(root / r) for r in (BJ_EROSION, BJ_VEG, BJ_TPAH, GB_RECORD)))
    except EvidenceUnavailable as e:
        return EvidenceSet(BJ_ID, "unavailable", f"Bay Jimmy evidence is unavailable: {e}. Calculations do not need it.")


@lru_cache(maxsize=4)
def _bay_jimmy_cached(root_s: str, *_stamps) -> EvidenceSet:
    root = Path(root_s)
    ero, veg, pah = (_bytes(root, r) for r in (BJ_EROSION, BJ_VEG, BJ_TPAH))
    sha = {"ero": IG.sha256_bytes(ero, IG.RAW_BYTES), "veg": IG.sha256_bytes(veg, IG.RAW_BYTES),
           "pah": IG.sha256_bytes(pah, IG.PORTABLE_TEXT_V1)}
    try:
        return _bay_jimmy_build(root, ero, veg, pah, sha)
    except EvidenceUnavailable:
        raise
    except Exception as e:                                     # a malformed workbook must not break the page
        raise EvidenceUnavailable(f"a Bay Jimmy source could not be read as expected ({e.__class__.__name__}: {e})") from None


def _bay_jimmy_build(root: Path, ero: bytes, veg: bytes, pah: bytes, sha: dict) -> EvidenceSet:
    import warnings

    import numpy as np
    import pandas as pd
    from src.shoreline_remediation import recovery_trajectories as T
    from src.shoreline_remediation.projections import catalogue as PC, evidence as PE
    groups = PC.SITES[BJ_SITE].plot_groups
    by_key = {g.loader_key: g for g in groups.values()}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")                        # openpyxl header/footer notices
        book = pd.read_excel(io.BytesIO(ero), sheet_name=["GIS field erosion points", "GIS field erosion", "DSAS lumped"])
        vbook = pd.read_excel(io.BytesIO(veg), sheet_name="Dataset", na_values=["NA"])
    tp = pd.read_csv(io.BytesIO(pah), encoding="utf-8-sig")
    origin = pd.Timestamp(BJ_ORIGIN)

    # Field positions (as recovery_trajectories.field_positions, read from these bytes)
    pts, kinds = book["GIS field erosion points"], book["GIS field erosion"]
    types = kinds.assign(pid=kinds.PLOT_ID.astype(str).str.replace(" ", ""))[["pid", "PLOT_TYPE"]].drop_duplicates()
    d = pts.assign(pid=pts.PLOT_ID.astype(str).str.replace(" ", ""), tid=pts.GPS_POINT_ID.astype(str),
                   side=pts.GPS_POINT_ID.astype(str).str.rsplit("_", n=1).str[-1],
                   date=pd.to_datetime(pts.GPS_DATE)).merge(types, on="pid", how="left")
    if d.PLOT_TYPE.isna().any():
        raise EvidenceUnavailable(f"{BJ_EROSION}: field positions without a plot type ({sorted(d[d.PLOT_TYPE.isna()].pid.unique())})")
    d["key"] = d.PLOT_TYPE.str.strip().map(T.FIELD_TYPES)
    d = d[d.date >= origin]
    g = d.groupby(["pid", "key", "side", "date"], as_index=False).DIST_TRANSECT.mean()
    first = (g.sort_values("date").groupby(["pid", "side"]).first()[["DIST_TRANSECT", "date"]]
             .rename(columns={"DIST_TRANSECT": "d0", "date": "date0"}))
    g = g.join(first, on=["pid", "side"])
    g["inc"] = g.d0 - g.DIST_TRANSECT
    o = T.decimal_year(origin)
    g["t"] = g.date.map(T.decimal_year) - o
    g["t0"] = g.date0.map(T.decimal_year) - o
    pos = g.groupby(["pid", "key", "date", "t", "t0"], as_index=False).inc.mean()

    lim_pos = ("Mean of two staked transects per plot (tape and DGPS, about 10 cm); retreat before the 4 December 2010 "
               "survey is not included.",) + BJ_COMMON_LIMITS
    cands = []
    for key in ("untreated", "manual", "reference_plots"):
        grp = by_key[key]
        own = grp.group_id == BJ_UNTREATED
        q = pos[(pos.key == key) & np.isclose(pos.t0, 0.0)]
        dates = sorted(q.date.unique())
        for when in dates:
            s = q[q.date == when]
            t_c = float(s.t.iloc[0])
            if t_c <= 0:
                continue
            day = pd.Timestamp(when).date().isoformat()
            n = int(s.pid.nunique())
            mode = "own" if own else "group"
            cands.append(Candidate(
                f"bj-position:{grp.group_id}:{day}", BJ_ADAPTER, "position", BJ_ID, grp.group_id, BJ_EROSION, sha["ero"],
                IG.RAW_BYTES, f"Group mean of plot cumulative retreat since {BJ_ORIGIN} (mean of the plot's two transects) "
                "at this survey; plots first surveyed on the origin only.", lim_pos, REUSE_BJ,
                endpoint=EQ.RETREAT_ENDPOINT, parameter="initial_cumulative_retreat", value=float(s.inc.mean()), unit="m",
                sign="positive = landward (marsh lost)", history_start=BJ_ORIGIN, n_units=n, available_from=day,
                se=float(s.inc.std(ddof=1) / math.sqrt(n)) if n > 1 else None,
                fills=((EQ.RETREAT_EQUATION, "initial", "initial_cumulative_retreat", mode),
                       (EQ.RETREAT_DECAY_EQUATION, "initial", "initial_cumulative_retreat", mode)),
                group_label=grp.label, plots=_plots(s.pid), survey_period=day))
            u = q[q.t <= t_c + 1e-12]
            rate = float((u.t * u.inc).sum() / (u.t ** 2).sum())
            if key == "manual":
                fills, ok, why = (), False, ("a treated group's rate is not an untreated reference rate, and the manual-"
                                             "vs-untreated contrast is not an effect size; shown for inspection only")
            elif own:
                fills, ok, why = ((EQ.RETREAT_EQUATION, "reference", "retreat_rate", "own"),), True, ""
            else:
                fills, ok, why = ((EQ.RETREAT_EQUATION, "reference", "retreat_rate", "group"),
                                  (EQ.RETREAT_DECAY_EQUATION, "reference", "background_rate", "condition")), True, ""
            cands.append(Candidate(
                f"bj-rate:{grp.group_id}:{day}", BJ_ADAPTER, "rate", BJ_ID, grp.group_id, BJ_EROSION, sha["ero"], IG.RAW_BYTES,
                "Constant-rate (M0) least-squares slope through the origin of the group's plot cumulative retreat against "
                f"elapsed time since {BJ_ORIGIN}, on surveys dated on or before the cutoff only.",
                ("A historical description of these plots' edge retreat, not a validated forecast.",) + lim_pos, REUSE_BJ,
                endpoint=EQ.RETREAT_ENDPOINT, parameter=fills[0][2] if fills else "retreat_rate", value=rate,
                unit="m/yr", sign="positive = landward (marsh lost)", cutoff=day, history_start=BJ_ORIGIN,
                history_years=round(t_c, 3), surveys_used=int(u.date.nunique()), n_units=int(u.pid.nunique()),
                available_from=day, fills=fills, group_label=grp.label, plots=_plots(u.pid), adoptable=ok,
                unavailable_reason=why))

    # Total vegetation cover (as recovery_trajectories.vegetation_plots and projections.evidence.vegetation_observed)
    v = vbook[vbook.Source == "Zengel (B)"].assign(pid=lambda x: x["Site ID"].astype(str).str.replace(" ", ""))
    vt = book["DSAS lumped"][["PLOT_ID", "PLOT_TYPE"]].drop_duplicates()
    vt = vt.assign(pid=vt.PLOT_ID.astype(str).str.replace(" ", ""), key=vt.PLOT_TYPE.str.strip().map(T.PLOT_TYPES))
    v = v.merge(vt[["pid", "key"]], on="pid", how="left")
    if v.key.isna().any():
        raise EvidenceUnavailable(f"{BJ_VEG}: vegetation plots without a plot type ({sorted(v[v.key.isna()].pid.unique())})")
    v = v.dropna(subset=["TotalCover"])
    for grp in groups.values():
        own, ref = grp.group_id == BJ_UNTREATED, grp.group_id == BJ_REFERENCE
        mode = "own" if own else "group"
        for year, s in v[v.key == grp.loader_key].groupby("Year"):
            year = int(year)
            period, basis = PE.VEG_PERIOD.get(year, (f"September {year}", "assumed (survey month not recorded)"))
            n, vals = int(s.pid.nunique()), s.TotalCover.astype(float)
            fills = ((EQ.COVER_EQUATION, "initial", "initial_cover", mode),
                     (EQ.COVER_LOGISTIC_EQUATION, "initial", "initial_cover", mode))
            if ref:
                fills += ((EQ.COVER_LOGISTIC_EQUATION, "reference", "target_cover", "condition"),)
            cands.append(Candidate(
                f"bj-cover:{grp.group_id}:{year}", BJ_ADAPTER, "cover", BJ_ID, grp.group_id, BJ_VEG, sha["veg"], IG.RAW_BYTES,
                "Group mean of plot visual estimates of total vegetation cover (all species) at this survey.",
                (f"Survey period {period}: {basis}.", "Later surveys may follow fewer plots of the group.") + BJ_COMMON_LIMITS,
                REUSE_BJ, endpoint=EQ.COVER_ENDPOINT, parameter="initial_cover", value=float(vals.mean()), unit="%",
                n_units=n, available_from=PE.month_end(year, 9).isoformat(),
                se=float(vals.std(ddof=1) / math.sqrt(n)) if n > 1 else None, fills=fills, group_label=grp.label,
                plots=_plots(s.pid), survey_period=period))

    # Soil tPAH (Zengel et al. 2015 S1 Table)
    for grp in groups.values():
        own, ref = grp.group_id == BJ_UNTREATED, grp.group_id == BJ_REFERENCE
        r = tp[(tp.study == "main") & (tp.metric == "tPAH (mg/kg)") & (tp.treatment == grp.zengel2015_name)]
        for _, q in r.dropna(subset=["mean"]).sort_values("year").iterrows():
            year, n = int(q.year), int(q.n)
            period, _m0, m1 = PE.PAH_PERIOD[year]
            ids, membership = PE.plot_membership(grp, EQ.CONC_ENDPOINT, year, n)
            fills = ((EQ.CONC_EQUATION, "initial", "initial_concentration", "own" if own else "group"),)
            if ref:
                fills += ((EQ.CONC_EQUATION, "reference", "background", "condition"),)
            cands.append(Candidate(
                f"bj-tpah:{grp.group_id}:{year}", BJ_ADAPTER, "concentration", BJ_ID, grp.group_id, BJ_TPAH, sha["pah"],
                IG.PORTABLE_TEXT_V1, "Published group mean, standard error and n of soil tPAH (S1 Table), transcribed.",
                (PE.TPAH_ANALYTE + ".", f"Plot membership: {membership}.",
                 "Not comparable with the DIVER 0-2 cm 58-PAH sums used by pah_decline_v1 (different depth and analyte "
                 "list).") + BJ_COMMON_LIMITS,
                REUSE_BJ, endpoint=EQ.CONC_ENDPOINT, parameter="initial_concentration", value=float(q["mean"]),
                unit="mg/kg", n_units=n, available_from=PE.month_end(year, m1).isoformat(), se=float(q.se), fills=fills,
                group_label=grp.label, plots=ids or "", survey_period=period, analyte="tPAH (43 to 45 compounds)",
                depth="0-10 cm cores", mass_basis="not recorded"))

    # Plot transect anchors
    anchors: dict = {}
    firsts = d.sort_values("date", kind="stable").groupby("tid", sort=False).first().reset_index()
    for r in sorted(firsts.itertuples(), key=lambda x: (_plot_key(x.pid), x.tid)):
        grp = by_key.get(r.key)
        lat, lon = _float(r.LAT_DD, f"{r.tid} LAT_DD"), _float(r.LON_DD, f"{r.tid} LON_DD")
        if grp is None:
            continue
        anchors.setdefault(grp.group_id, []).append((lat, lon))
        cands.append(Candidate(
            f"bj-plot-edge:{r.tid}", BJ_ADAPTER, "coordinates", BJ_ID, grp.group_id, BJ_EROSION, sha["ero"], IG.RAW_BYTES,
            f"First dated marsh-edge position of plot transect {r.tid} on or after {BJ_ORIGIN} "
            f"({pd.Timestamp(r.date).date().isoformat()}), LAT_DD/LON_DD as published.",
            ("A study-context coordinate on a plot transect's mapped edge, not a sampling station or today's shoreline.",
             "Datum as published in the GRIIDC workbook (treated as WGS84)."),
            REUSE_BJ, lat=round(lat, 7), lon=round(lon, 7), transect_id=r.tid, group_label=grp.label, plots=str(r.pid)))
    if BJ_UNTREATED not in anchors:
        raise EvidenceUnavailable(f"{BJ_EROSION} has no untreated plot transects")
    mech = groups.get("mechanical_removal_heavy")
    final = max((c for c in cands if c.kind == "rate" and c.site == BJ_UNTREATED), key=lambda c: c.cutoff)
    try:
        import json
        frozen = json.loads((root / GB_RECORD).read_text(encoding="utf-8")).get("bay_jimmy_rate_m_per_yr")
    except (OSError, ValueError):
        frozen = None
    rule_b = (f"The untreated fit to the last survey ({final.cutoff}) is {final.value:.6f} m/yr" +
              (f", equal to the GB-1.0 frozen rule-B rate {frozen:.6f} m/yr." if isinstance(frozen, (int, float))
               and abs(frozen - final.value) < 1e-6 else ". The GB-1.0 rule-B record could not be compared."))
    naip = PC.KNOWN_NON_PROJECTION_SITES.get(f"bay_jimmy_cell_{BJ_NAIP_CELL}", ("", ""))[1]
    man = max((c for c in cands if c.kind == "rate" and c.site == "manual_removal_heavy"), key=lambda c: c.cutoff,
              default=None)
    context = (
        ContextItem("Manual removal vs untreated", f"To {final.cutoff}: untreated {final.value:.2f} m/yr ({final.n_units} "
                    "plots)" + (f", manual removal {man.value:.2f} m/yr ({man.n_units} plots)" if man else "") + ". With "
                    "a few plots at one site and no record of what the manual plots would have done untreated, the "
                    "contrast is not an effect size; manual rates are listed for inspection only.", BJ_EROSION,
                    reason="treated-group contrast, not an effect size"),
        ContextItem(f"NAIP edge cell {BJ_NAIP_CELL}", naip or "A 100 m NAIP edge cell is a different spatial unit from the "
                    "field plots.", "projections.catalogue.KNOWN_NON_PROJECTION_SITES",
                    reason="different spatial support; adoption is blocked for a point identified with an edge cell"),
        ContextItem("DIVER soil PAH", "The DIVER chemistry used by pah_decline_v1 is a 0-2 cm 58-PAH sum; these records are "
                    "0-10 cm tPAH of 43 to 45 compounds with unrecorded dry/wet basis. They are not interchangeable.",
                    BJ_TPAH, reason="different depth and analyte list"),
        ContextItem("Mechanical removal plots: no retreat record",
                    (mech.ineligible.get(EQ.RETREAT_ENDPOINT) if mech else "") or "No 4 December 2010 origin.",
                    BJ_EROSION, reason="cumulative retreat since the common origin is not observed"),
        ContextItem("Shared plots", PC.SHARED_PLOTS_NOTE, "projections.catalogue.SHARED_PLOTS_NOTE",
                    reason="the sources are not independent"),
        ContextItem("GB-1.0 rule B", rule_b + " That value is used there as an out-of-population transfer test; here it "
                    "is a Bay Jimmy record.", GB_RECORD, reason="cross-check only"),
    )
    return EvidenceSet(BJ_ID, "available", "", tuple(cands), context, {k: tuple(v) for k, v in anchors.items()})


def bj_all_anchors(evset: EvidenceSet) -> tuple:
    return tuple(a for v in evset.site_anchors.values() for a in v)


def for_location(location: dict, root: Path | None = None) -> EvidenceSet:
    """Dispatch by the workspace location (a draft dict). Custom locations have no adapter."""
    ref = (location.get("study_ref") or "") if location.get("origin") == "existing_study" else ""
    if ref == GB_ID:
        return grand_bay(root)
    if ref == BJ_ID:
        return bay_jimmy(root)
    if ref:
        return context_only(ref, root)
    return EvidenceSet("", "none", "This is a custom location: no evidence is linked, and none is needed for a "
                       "hypothetical calculation.")


# ---------------------------------------------------------------------------------------------------------------------
# Compatibility of one candidate with one target (pure; used by the editor and the page)

@dataclass(frozen=True)
class Compatibility:
    status: str                         # direct | transfer_required | incompatible
    issues: tuple = ()                  # (code, message)

    @property
    def transfer_codes(self) -> tuple:
        return tuple(c for c, _ in self.issues)


def assess_rate(cand: Candidate, evset: EvidenceSet, location: dict, scenario: dict, point: dict) -> Compatibility:
    """Can `cand` fill this point's reference retreat_rate in this scenario? Hard incompatibilities block adoption;
    temporal, spatial, habitat and location mismatches need an explicit transfer assumption."""
    hard = []
    if cand.kind != "rate" or not cand.adoptable:
        hard.append(("not_adoptable", cand.unavailable_reason or "this record is context only"))
    if scenario.get("endpoint") != EQ.RETREAT_ENDPOINT or cand.endpoint != EQ.RETREAT_ENDPOINT:
        hard.append(("endpoint", f"the record is for {cand.endpoint or 'another quantity'}, the scenario is "
                                  f"{scenario.get('endpoint')}"))
    if scenario.get("equation") != EQ.RETREAT_EQUATION:
        hard.append(("equation", f"no contract maps this record onto equation {scenario.get('equation')}"))
    expected = EQ.RETREAT_PIECEWISE_RATE.params("reference").get(cand.parameter)
    if expected is None or cand.unit != expected.unit:
        hard.append(("unit", f"the record is in {cand.unit or 'no unit'}; the reference rate needs m/yr (no conversion)"))
    if not cand.sign.startswith("positive = landward"):
        hard.append(("sign", "the record's sign convention is not 'positive = landward'"))
    if cand.value is None or not math.isfinite(cand.value):
        hard.append(("value", "the record has no finite value"))
    if not (cand.cutoff and cand.target and cand.history_start and cand.available_from):
        hard.append(("metadata", "the record lacks its cutoff, target or fitting-window dates"))
    if hard:
        return Compatibility("incompatible", tuple(hard))
    soft = []
    if location.get("study_ref") != cand.study_ref or location.get("origin") != "existing_study":
        soft.append(("different_location", f"the record is from {cand.study_ref}; this workspace is "
                                           f"'{location.get('name')}'"))
    start = scenario.get("start_date") or ""
    if start < cand.available_from:
        soft.append(("temporal_before_availability", f"the scenario starts {start}, before the record existed "
                                                     f"({cand.available_from}, its target survey)"))
    lat, lon = point.get("lat"), point.get("lon")
    anchors = evset.site_anchors.get(cand.site, ())
    if isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and anchors:
        near = min(distance_m(lat, lon, a, b) for a, b in anchors)
        if near > SPATIAL_SUPPORT_M:
            soft.append(("spatial_offsite", f"the point is {near:,.0f} m from the nearest used transect of site "
                                            f"{cand.site} (support {SPATIAL_SUPPORT_M:.0f} m)"))
    else:
        soft.append(("spatial_offsite", "the point's distance to the site cannot be checked"))
    from src.shoreline_remediation import habitat as H
    if H.normalise(point.get("habitat") or "") != MARSH_ESI:
        soft.append(("habitat_mismatch", f"the point is '{point.get('habitat')}'; the record is a salt-marsh edge rate"))
    return Compatibility("transfer_required" if soft else "direct", tuple(soft))


def assess_coordinates(cand: Candidate, location: dict) -> Compatibility:
    if cand.kind != "coordinates" or cand.lat is None or cand.lon is None:
        return Compatibility("incompatible", (("not_coordinates", "this record carries no coordinates"),))
    if location.get("origin") != "existing_study" or location.get("study_ref") != cand.study_ref:
        msg = ("a Grand Bay transect anchor can only place a point in the Grand Bay workspace" if cand.adapter == GB_ADAPTER
               else "a Bay Jimmy plot transect anchor can only place a point in the Bay Jimmy workspace")
        return Compatibility("incompatible", (("different_location", msg),))
    return Compatibility("direct")


def reference(cand: Candidate) -> tuple:
    """(ref_id, kind, target, citation, locator) of the evidence_ref that adopting `cand` adds to a workspace."""
    if cand.adapter == GB_ADAPTER:
        if cand.kind == "coordinates":
            return (GB_REF_ANCHORS, "study_location", cand.study_ref,
                    "GB-1.0 Grand Bay transect anchors (origin survey; USGS doi:10.5066/P9W8TNQM; GBNERR field data)",
                    f"{cand.source_artifact}, status USED (frozen output)")
        return (GB_REF_RATES, "study_location", cand.study_ref,
                "GB-1.0 Grand Bay mapped-edge benchmark: rule-C local rates (USGS doi:10.5066/P9W8TNQM; GBNERR field data)",
                f"{cand.source_artifact}, identical set, column C_rate_m_per_yr (frozen output)")
    key = {"rate": "positions", "position": "positions", "cover": "vegetation", "concentration": "tpah",
           "coordinates": "anchors"}[cand.kind]
    rid, target, citation, locator = BJ_REFS[key]
    return rid, "projection_evidence", target, citation, locator


def fill_targets(cand: Candidate, scenario: dict) -> list:
    """[(role, parameter, mode)] this record can fill in the scenario's current equation (Bay Jimmy records)."""
    if scenario.get("endpoint") != cand.endpoint:
        return []
    return [(r, p, m) for e, r, p, m in cand.fills if e == scenario.get("equation")]


def naip_cell_reference(point: dict) -> str:
    """A 100 m NAIP edge-cell ID ('ix_iy', for example 8018_32612) named by the point, or ''."""
    for k in ("station_id", "transect_id", "name", "note"):
        m = NAIP_CELL_PATTERN.search(str(point.get(k) or ""))
        if m:
            return m.group(0)
    return ""


def _depth_cm(md: dict) -> tuple | None:
    top, bottom, unit = md.get("depth_top"), md.get("depth_bottom"), md.get("depth_unit")
    nums = [v for v in (top, bottom) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)]
    if len(nums) != 2 or unit not in ("cm", "m"):
        return None
    f = 100.0 if unit == "m" else 1.0
    return top * f, bottom * f


def chemistry_problems(md: dict) -> list:
    """Hard analyte, matrix and depth mismatches between a scenario's metadata and a Bay Jimmy tPAH record."""
    out = []
    analyte, matrix = str(md.get("analyte") or "").strip(), str(md.get("matrix") or "").strip()
    lo, hi = BJ_TPAH_ANALYTES
    counts = [int(n) for n in re.findall(r"\d+", analyte)]
    if not analyte:
        out.append(("analyte", f"state the scenario's analyte first; the record is total PAH of {lo} to {hi} compounds"))
    elif "pah" not in analyte.lower() or any(not lo <= n <= hi for n in counts):
        out.append(("analyte", f"the scenario's analyte is '{analyte}'; the record is total PAH of {lo} to {hi} compounds "
                               "(Zengel et al. 2015), not a 58-PAH (DIVER) or 16-PAH sum"))
    elif not counts:
        out.append(("analyte", f"the scenario's analyte '{analyte}' does not state how many compounds are summed; the "
                               f"record is total PAH of {lo} to {hi} compounds (for example write 'tPAH (43-45)')"))
    if not matrix:
        out.append(("matrix", "state the scenario's matrix first; the record is marsh soil"))
    elif not re.search(r"soil|sediment", matrix, re.IGNORECASE):
        out.append(("matrix", f"the scenario's matrix is '{matrix}'; the record is marsh soil"))
    depth = _depth_cm(md)
    top, bottom = BJ_TPAH_DEPTH_CM
    if depth is None:
        out.append(("depth", f"state the scenario's sampling depth first; the record is {top:g} to {bottom:g} cm cores"))
    elif abs(depth[0] - top) > 1e-9 or abs(depth[1] - bottom) > 1e-9:
        out.append(("depth", f"the scenario's depth is {depth[0]:g} to {depth[1]:g} cm; the record is {top:g} to "
                             f"{bottom:g} cm cores (DIVER 0-2 cm samples are a different depth)"))
    return out


def assess_value(cand: Candidate, evset: EvidenceSet, location: dict, scenario: dict, point: dict, role: str,
                 param: str) -> Compatibility:
    """Can the Bay Jimmy record `cand` fill this point's `role` `param` in this scenario? Hard incompatibilities block
    adoption; location, time, spatial, habitat, plot-group and mass-basis differences need an explicit transfer."""
    hard = []
    if cand.adapter != BJ_ADAPTER or cand.kind == "coordinates" or not cand.adoptable:
        hard.append(("not_adoptable", cand.unavailable_reason or "this record is context only"))
    mode = next((m for e, r, p, m in cand.fills if (e, r, p) == (scenario.get("equation"), role, param)), None)
    if scenario.get("endpoint") != cand.endpoint:
        hard.append(("endpoint", f"the record is for {cand.endpoint or 'another quantity'}, the scenario is "
                                  f"{scenario.get('endpoint')}"))
    elif mode is None and cand.adoptable:
        hard.append(("parameter", f"no contract maps this record onto the {role} {param.replace('_', ' ')} of equation "
                                  f"{scenario.get('equation')}"))
    md = scenario.get("endpoint_metadata") or {}
    contract = EQ.CONTRACTS.get(scenario.get("equation"))
    par = contract.params(role, md).get(param) if contract is not None else None
    if par is not None and cand.unit != par.unit:
        hard.append(("unit", f"the record is in {cand.unit or 'no unit'}; this input needs {par.unit} (no conversion)"))
    if cand.value is None or not math.isfinite(cand.value):
        hard.append(("value", "the record has no finite value"))
    elif par is not None:
        v = cand.value
        if par.lo is not None and (v < par.lo or (par.lo_open and v == par.lo)):
            hard.append(("value", f"{v:g} is outside this input's domain ({'>' if par.lo_open else '>='} {par.lo:g})"))
        elif par.hi is not None and v > par.hi:
            hard.append(("value", f"{v:g} is outside this input's domain (<= {par.hi:g})"))
    cell = naip_cell_reference(point)
    if cell:
        hard.append(("spatial_support", f"the point is identified with NAIP edge cell {cell}; Bay Jimmy records are field "
                                        "plot transects, a different spatial unit from a 100 m NAIP edge cell, and are never "
                                        "equated with one"))
    if point.get("designation") == "observed_station":
        hard.append(("spatial_support", f"the point is observed station {point.get('station_id') or '(unnamed)'}; a plot-"
                                        "group mean is not an observation of that station"))
    if cand.kind == "concentration":
        hard += chemistry_problems(md)
    if hard:
        return Compatibility("incompatible", tuple(hard))
    soft = []
    if location.get("study_ref") != cand.study_ref or location.get("origin") != "existing_study":
        soft.append(("different_location", f"the record is from {cand.study_ref}; this workspace is "
                                           f"'{location.get('name')}'"))
    start = scenario.get("start_date") or ""
    if start < cand.available_from:
        soft.append(("temporal_before_availability", f"the scenario starts {start or '(no date)'}, before the record "
                                                     f"existed ({cand.available_from})"))
    elif role == "initial":
        try:
            gap = (dt.date.fromisoformat(start) - dt.date.fromisoformat(cand.available_from)).days
        except ValueError:
            gap = None
        if gap is None or gap > OBSERVATION_WINDOW_DAYS:
            soft.append(("observation_date_differs", f"the scenario starts {start}, "
                         + (f"{gap} days after" if gap is not None else "not comparable with")
                         + f" the observation ({cand.survey_period}, available {cand.available_from}); the observed state "
                           "is used as the state at the start"))
    anchors = bj_all_anchors(evset) if mode == "condition" else evset.site_anchors.get(cand.site, ())
    where = "the nearest Bay Jimmy plot transect" if mode == "condition" else f"the nearest {cand.group_label} transect"
    lat, lon = point.get("lat"), point.get("lon")
    if isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and anchors:
        near = min(distance_m(lat, lon, a, b) for a, b in anchors)
        if near > SPATIAL_SUPPORT_M:
            soft.append(("spatial_offsite", f"the point is {near:,.0f} m from {where} (support {SPATIAL_SUPPORT_M:.0f} m)"))
    else:
        soft.append(("spatial_offsite", "the point's distance to the plots cannot be checked"))
    from src.shoreline_remediation import habitat as H
    if H.normalise(point.get("habitat") or "") != MARSH_ESI:
        soft.append(("habitat_mismatch", f"the point is '{point.get('habitat')}'; the record is from salt-marsh plots"))
    if mode == "group":
        soft.append(("group_condition", f"the record is from the {cand.group_label}; using it here assumes the point is in "
                                        "that condition, not the untreated, heavily oiled condition"))
    if cand.kind == "concentration":
        soft.append(("basis_unverified", f"the record's dry or wet basis is not recorded; the scenario states "
                                         f"'{md.get('mass_basis') or 'no basis'}'"))
    return Compatibility("transfer_required" if soft else "direct", tuple(soft))
