"""V8.2 WP06: one consolidated site profile for a latitude/longitude (no Streamlit).

One row per attribute, grouped as the WP06 specification lists them: habitat/ESI, fetch/exposure, elevation/slope,
tide/inundation/connectivity, vegetation, historical change, spill/oiling, sensitivity and input quality. Each row carries a
value, unit, source dataset, date, resolution and a provenance tag (the Scenario Studio badge vocabulary, plus "Reference
station" and "User-supplied"). Existing datasets only: the map point inventory (atlas_points), its habitat gate
(atlas_habitat), the NAIP trend comparison (atlas_naip), the SCAT record of the Louisiana cells (p5_sites.csv) and the CO-OPS
station list. Where no dataset covers the point the row says "Unavailable - <reason>"; nothing is filled from Louisiana
values, from a neighbouring point beyond the map's 200 m match radius, or from a proxy presented as a measurement. A missing
attribute is missing; it is never a low value and never a risk score.

Model applicability is read from applicability.assess (the one place that decides validated / experimental / extrapolation /
abstain).
"""
from __future__ import annotations

import re

import json
import math
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import pandas as pd

from . import applicability as AP
from . import atlas_habitat, atlas_naip, atlas_points
from .scenario_studio import badges

ROOT = Path(__file__).resolve().parents[2]
COOPS_STATIONS = ROOT / "data" / "external" / "coops_tides" / "stations_waterlevels.json"
PROFILE_MODELS = ("edge_loss_v1", "pah_decline_v1")      # the two models with a validated scope (Deepwater Horizon only)

GROUPS = ("Habitat / ESI", "Fetch / exposure", "Elevation / slope", "Tide / inundation / connectivity", "Vegetation",
          "Historical change", "Spill / oiling", "Sensitivity", "Input quality")
OBSERVED = badges.label("observed")
DERIVED = badges.label("derived")
UNAVAILABLE = badges.label("unavailable")
REFERENCE = "Reference station"
USER = "User-supplied"
ROW_COLUMNS = ["group", "attribute", "value", "unit", "provenance", "source", "date", "resolution", "note"]
NO_RISK_NOTE = ("This profile lists what is known and what is missing. It is not a risk score: a missing attribute is "
                "missing, not low.")
MATCH_NOTE = f"Matched to the nearest map point within {atlas_points.NEAREST_M:g} m; otherwise no point record is used."


def _row(group, attribute, value=None, unit="", provenance=UNAVAILABLE, source="", date="", resolution="", note="") -> dict:
    return {"group": group, "attribute": attribute, "value": value, "unit": unit, "provenance": provenance,
            "source": source, "date": date, "resolution": resolution, "note": note}


def _unavailable(group, attribute, reason, unit="") -> dict:
    return _row(group, attribute, None, unit, UNAVAILABLE, note=f"Unavailable - {reason}")


def _finite(v) -> bool:
    try:
        return v is not None and math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


def _num(v):
    return round(float(v), 4) if _finite(v) else None


def validate_coordinates(lat, lon) -> tuple[float, float]:
    """(lat, lon) as floats, or ValueError saying what is wrong."""
    try:
        la, lo = float(lat), float(lon)
    except (TypeError, ValueError):
        raise ValueError(f"latitude and longitude must be numbers (got {lat!r}, {lon!r})") from None
    if not (math.isfinite(la) and math.isfinite(lo)):
        raise ValueError("latitude and longitude must be finite numbers")
    if not -90 <= la <= 90:
        raise ValueError(f"latitude {la:g} is outside -90 to 90")
    if not -180 <= lo <= 180:
        raise ValueError(f"longitude {lo:g} is outside -180 to 180")
    return la, lo


@lru_cache(maxsize=1)
def _scat_cells() -> pd.DataFrame:
    return pd.read_csv(atlas_points.LA_PATH, dtype={"cell": str}).set_index("cell")


@lru_cache(maxsize=1)
def _coops() -> list:
    if not COOPS_STATIONS.exists():
        return []
    try:
        return [s for s in json.loads(COOPS_STATIONS.read_text(encoding="utf-8")).get("stations", [])
                if _finite(s.get("lat")) and _finite(s.get("lng"))]
    except (OSError, ValueError):
        return []


def _haversine_km(la1, lo1, la2, lo2) -> float:
    p1, p2 = math.radians(la1), math.radians(la2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lo2 - lo1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def nearest_tide_station(lat: float, lon: float) -> dict | None:
    """Nearest cached CO-OPS water-level station with its distance in km, or None when the cache is absent."""
    st = _coops()
    if not st:
        return None
    best = min(st, key=lambda s: _haversine_km(lat, lon, float(s["lat"]), float(s["lng"])))
    return {"id": str(best.get("id")), "name": best.get("name"), "state": best.get("state"),
            "distance_km": round(_haversine_km(lat, lon, float(best["lat"]), float(best["lng"])), 1)}


@dataclass
class SiteProfile:
    lat: float
    lon: float
    habitat_input: str | None
    point: dict | None                       # the matched map point (atlas_points row), or None
    location_kind: str | None
    rows: list = field(default_factory=list)
    applicability: dict = field(default_factory=dict)     # model_id -> dict(status, label, reasons, abstain_reasons, ...)
    habitat_class: str | None = None
    note: str = NO_RISK_NOTE

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.rows, columns=ROW_COLUMNS)

    @property
    def n_attributes(self) -> int:
        return len(self.rows)

    @property
    def n_missing(self) -> int:
        return sum(1 for r in self.rows if r["provenance"] == UNAVAILABLE)

    def missing_attributes(self) -> list:
        return [f'{r["group"]}: {r["attribute"]}' for r in self.rows if r["provenance"] == UNAVAILABLE]

    def to_dict(self) -> dict:
        return {"lat": self.lat, "lon": self.lon, "habitat_input": self.habitat_input,
                "matched_point_id": None if self.point is None else self.point.get("point_id"),
                "habitat_class": self.habitat_class, "n_attributes": self.n_attributes, "n_missing": self.n_missing,
                "rows": [dict(r) for r in self.rows], "applicability": self.applicability, "note": self.note}


_SALT_MARSH_TERMS = {"salt_marsh", "saltmarsh", "salt_marsh_10a", "10a", "spartina", "esi_10a", "salt_marsh_(10a)"}
_BEACH_TERMS = {"sand_beach", "sandy_beach", "sand", "beach", "fine_sand_beach", "sand_beaches"}


def _habitat_class(habitat: str | None, point: dict | None) -> str | None:
    """Habitat class understood by applicability.SCOPES; never guessed from coordinates."""
    if habitat and str(habitat).strip():
        h = re.sub(r"[\s\-]+", "_", str(habitat).strip().lower())
        toks = set(re.split(r"[^a-z0-9]+", h)) - {""}
        if "mangrove" in toks or h.startswith("mangrove"):
            return "mangrove"
        # Only explicit salt-marsh terms; "freshwater marsh", "brackish marsh", "not marsh" etc. stay unknown classes.
        negated = bool(toks & {"not", "no", "non", "nonsalt"})
        if h in _SALT_MARSH_TERMS or (not negated and (("salt" in toks and "marsh" in toks) or "saltmarsh" in toks)):
            return "salt_marsh"
        if h in _BEACH_TERMS:
            return "sand_beach"
        return h
    if point is not None and bool(point.get("marsh_edge")):
        return "salt_marsh"
    return None


def _model_applicability(lat, lon, hclass, point, scat) -> dict:
    inputs = {}
    confirmed = False
    if point is not None:
        inputs = {"water_1km_2010": point.get("water_1km"), "water_250m_2010": point.get("water_250m"),
                  "fetch_mean_m": point.get("fetch_mean_m"), "pre_rate": point.get("pre_rate")}
        confirmed = point.get("status") == "in_scope" and str(point.get("location_id", "")).startswith("louisiana:")
    if scat is not None and isinstance(scat.get("max_oiling"), str) and scat["max_oiling"].strip():
        inputs["oiling_class"] = scat["max_oiling"]
    out = {}
    for mid in PROFILE_MODELS:
        a = AP.assess(mid, habitat_class=hclass, lat=lat, lon=lon, inputs=inputs, site_confirmed=confirmed)
        out[mid] = {"model_id": mid, "status": a.status, "label": a.label, "registry_state": a.registry_state,
                    "reasons": list(a.reasons), "abstain_reasons": list(a.abstain_reasons),
                    "shows_number": a.shows_number, "may_be_called_validated": a.may_be_called_validated}
    return out


def build_profile(lat, lon, habitat: str | None = None) -> SiteProfile:
    """Profile of one point. `habitat` is an optional user statement (shown as User-supplied, never verified)."""
    lat, lon = validate_coordinates(lat, lon)
    point = atlas_points.nearest_point(lat, lon)
    loc = atlas_points.location(point["location_id"]) if point else None
    kind = loc.kind if loc else None
    scat = None
    if point is not None and point.get("cell") and point["cell"] in _scat_cells().index:
        scat = _scat_cells().loc[point["cell"]].to_dict()
    hclass = _habitat_class(habitat, point)
    rows: list = []
    where = f"map point {point['point_id']}" if point else None
    src_inputs = loc.input_source if loc else ""
    asof = loc.inputs_as_of if loc else ""
    nopoint = f"no map point within {atlas_points.NEAREST_M:g} m of this location in the repository's point inventory"

    # Habitat / ESI
    G = GROUPS[0]
    if habitat and str(habitat).strip():
        rows.append(_row(G, "Habitat (as stated)", str(habitat).strip(), "", USER, "User statement", "", "",
                         "Not verified against any dataset."))
    if point is not None:
        rows.append(_row(G, "Habitat (map inventory)", point.get("habitat"), "", DERIVED, src_inputs, asof, "point",
                         MATCH_NOTE))
        hq = atlas_habitat.point_habitat(point, kind)
        rows.append(_row(G, "Habitat quality gate", hq.get("label"), "", DERIVED, hq.get("source", ""), "", "point",
                         "An input check of where this point sits, not a forecast skill."))
    elif not (habitat and str(habitat).strip()):
        rows.append(_unavailable(G, "Habitat", nopoint + "; no habitat was stated"))
    if scat is not None and isinstance(scat.get("esi_main"), str):
        rows.append(_row(G, "ESI (SCAT shoreline segment)", scat["esi_main"], "", OBSERVED,
                         "SCAT shoreline record, data/demo/p5_sites.csv", "2010", "shoreline segment",
                         f"Segment {scat.get('segment')}. ESI codes are as recorded in SCAT; NOAA ESI crosswalks "
                         "still need human review."))
    else:
        rows.append(_unavailable(G, "ESI code", "no SCAT shoreline-segment record for this point in the repository"))

    # Fetch / exposure
    G = GROUPS[1]
    if point is not None and _finite(point.get("fetch_mean_m")):
        rows.append(_row(G, "Mean fetch", _num(point["fetch_mean_m"]), "m", DERIVED, src_inputs, asof, "point",
                         "Derived from the land/water map of the input year."))
    else:
        rows.append(_unavailable(G, "Mean fetch", nopoint if point is None else "fetch is not recorded for this point", "m"))

    # Elevation / slope
    G = GROUPS[2]
    rows.append(_unavailable(G, "Elevation", "no verified elevation dataset is wired into the platform's point inventory", "m"))
    rows.append(_unavailable(G, "Slope", "no verified slope dataset is wired into the platform's point inventory", "deg"))

    # Tide / inundation / connectivity
    G = GROUPS[3]
    ts = nearest_tide_station(lat, lon)
    if ts is not None:
        rows.append(_row(G, "Nearest tide gauge", f"{ts['name']} ({ts['id']}, {ts['state']}), {ts['distance_km']:g} km away",
                         "", REFERENCE, "NOAA CO-OPS water-level station list", "", "station",
                         "A station location, not the tide at this point."))
    else:
        rows.append(_unavailable(G, "Nearest tide gauge", "the CO-OPS station list is not present in this checkout"))
    if point is not None and _finite(point.get("water_250m")):
        rows.append(_row(G, "Water fraction within 250 m", _num(point["water_250m"]), "fraction", DERIVED, src_inputs, asof,
                         "point", "Land-cover water share; not inundation frequency or hydrological connectivity."))
        rows.append(_row(G, "Water fraction within 1 km", _num(point.get("water_1km")), "fraction", DERIVED, src_inputs, asof,
                         "point", "Land-cover water share; not inundation frequency or hydrological connectivity."))
    else:
        rows.append(_unavailable(G, "Water fraction within 250 m / 1 km", nopoint if point is None else "not recorded"))
    rows.append(_unavailable(G, "Inundation frequency and connectivity",
                             "no point-level inundation or connectivity dataset is wired in"))

    # Vegetation
    G = GROUPS[4]
    ext = None
    if point is not None and kind == "external":
        e = _external_row(point["point_id"])
        if e is not None and _finite(e.get("tm_share_land")):
            ext = e
    if ext is not None:
        rows.append(_row(G, "Tidal-marsh share of land", _num(ext["tm_share_land"]), "fraction", DERIVED,
                         atlas_points.TIDAL_MARSH_CREDIT, "2020", "30 m map", "A mapped extent, not vegetation cover or health."))
    else:
        rows.append(_unavailable(G, "Vegetation cover", "no vegetation-cover dataset covers this point"))

    # Historical change
    G = GROUPS[5]
    if point is not None and _finite(point.get("pre_rate")):
        rows.append(_row(G, "Pre-spill / trend edge-loss rate", _num(point["pre_rate"]), "m/yr", DERIVED, src_inputs, asof,
                         "point", "Trend from imagery; a model input, not an observation of the future."))
    else:
        rows.append(_unavailable(G, "Trend edge-loss rate", nopoint if point is None else "not recorded", "m/yr"))
    if point is not None and _finite(point.get("observed_rate")):
        rows.append(_row(G, "Observed edge loss (training period)", _num(point["observed_rate"]), "m/yr", OBSERVED,
                         point.get("observed_label", ""), "", "point"))
    else:
        rows.append(_unavailable(G, "Observed edge loss", "no observation at this point" if point else nopoint, "m/yr"))
    nt = atlas_naip.naip_trend(point["point_id"]) if point is not None else None
    if nt is not None:
        rows.append(_row(G, "NAIP trend comparison", nt.get("pre_rate_naip"), "m/yr", DERIVED, atlas_naip.SOURCE,
                         f"{nt.get('naip_year_A')}-{nt.get('naip_year_B')}", "1 m imagery", atlas_naip.NOTE))
    else:
        rows.append(_unavailable(G, "NAIP trend comparison", "no NAIP comparison for this point"))

    # Spill / oiling
    G = GROUPS[6]
    if scat is not None and isinstance(scat.get("max_oiling"), str) and scat["max_oiling"].strip():
        rows.append(_row(G, "Maximum SCAT oiling class", scat["max_oiling"], "", OBSERVED,
                         "SCAT shoreline record, data/demo/p5_sites.csv", "2010", "shoreline segment"))
        fo = scat.get("first_oil")
        rows.append(_row(G, "First oiling date", None if pd.isna(fo) else fo, "", OBSERVED, "SCAT shoreline record",
                         "", "shoreline segment") if isinstance(fo, str) and fo else
                    _unavailable(G, "First oiling date", "none recorded (no oil observed or not dated)"))
    else:
        rows.append(_unavailable(G, "Oiling", "no SCAT or spill record for this point in the repository; unrecorded oiling "
                                              "is not the same as no oiling"))

    # Sensitivity
    G = GROUPS[7]
    rows.append(_unavailable(G, "Shoreline sensitivity ranking",
                             "no verified NOAA ESI sensitivity crosswalk; transcribed ratings await source verification "
                             "and human review"))

    # Input quality
    G = GROUPS[8]
    if point is not None:
        hq = atlas_habitat.point_habitat(point, kind)
        rows.append(_row(G, "Input grade", hq.get("input_grade") or "record", "", DERIVED, hq.get("source", ""), "", "point",
                         "; ".join(hq.get("input_reasons", [])) or ""))
        rows.append(_row(G, "Inputs valid for the edge-loss model", bool(point.get("inputs_valid")), "", DERIVED,
                         "atlas_points", "", "point"))
    else:
        rows.append(_unavailable(G, "Input quality", nopoint))

    return SiteProfile(lat, lon, habitat, point, kind, rows, _model_applicability(lat, lon, hclass, point, scat), hclass)


@lru_cache(maxsize=1)
def _external_table() -> pd.DataFrame:
    p = atlas_points.EXT_PATH
    return pd.read_csv(p).set_index("point_id") if p.exists() else pd.DataFrame()


def _external_row(point_id: str) -> dict | None:
    t = _external_table()
    return t.loc[point_id].to_dict() if not t.empty and point_id in t.index else None
