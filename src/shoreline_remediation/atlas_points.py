"""Comprehensive map (V6.1): every shoreline point the repository holds inputs for, grouped by location. Data access only.

Three kinds of points, never mixed up:
- Louisiana NAIP edge cells (data/demo/p5_sites.csv): the training cells of edge_loss_v1 and HT-1.0, basin by basin.
- Texas upper-coast cells (data/external/txy_marsh_v2/prefeatures.csv): the TXY-3.0 footprint, 2012 inputs.
- Derived shoreline points around external study locations (data/external/map_points_v6_1_tm/points_inputs.csv, built by
  scripts/build_map_points.py --habitat tidal_marsh: marsh from the Global tidal marshes 2020 map, land/water and
  exposure from ESA WorldCover 2021, trend from Landsat 8). No observation exists or is implied at them. The first,
  WorldCover-only build (data/external/map_points_v6_1/) is kept as the record its habitat checks describe.

A point carries inputs, a habitat and its location; forecasts are computed by point_forecasts. Study-area markers and
benchmark locations stay in intl_cases / benchmark_evidence.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
LA_PATH = ROOT / "data" / "demo" / "p5_sites.csv"
TX_PATH = ROOT / "data" / "external" / "txy_marsh_v2" / "prefeatures.csv"
TX_RESULTS = ROOT / "results" / "txy_edge_v3" / "cell_results.csv"
EXT_PATH = ROOT / "data" / "external" / "map_points_v6_1_tm" / "points_inputs.csv"
EXT_PATH_WORLDCOVER = ROOT / "data" / "external" / "map_points_v6_1" / "points_inputs.csv"   # first build, record only
LAYER_CAP = 1500                     # Louisiana basins are sampled for drawing (as map_sites.LAYER_CAP)
NEAREST_M = 200.0

# Data credits shown on the map, in the point panels and in every downloaded table (one place, used everywhere).
# ESA WorldCover is CC BY 4.0 and asks for exactly this attribution; Landsat and NAIP are US public domain.
WORLDCOVER_CREDIT = ("\u00a9 ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by "
                     "ESA WorldCover consortium (CC BY 4.0)")
LANDSAT_CREDIT = "Landsat 5 and Landsat 8 Collection 2 Level-2 imagery courtesy of the U.S. Geological Survey"
TIDAL_MARSH_CREDIT = ("Global tidal marshes 2020 v2.6, Worthington et al., doi:10.5281/zenodo.8420753 (CC BY 4.0)")
NAIP_CREDIT = "NAIP aerial imagery courtesy of the USDA Farm Production and Conservation Business Center"
ACCESS_NOTE = "WorldCover and Landsat 8 accessed through the Microsoft Planetary Computer"
ATTRIBUTION = f"{TIDAL_MARSH_CREDIT}. {WORLDCOVER_CREDIT}. {LANDSAT_CREDIT}. {NAIP_CREDIT}. {ACCESS_NOTE}."


@dataclass(frozen=True)
class Location:
    location_id: str
    label: str
    colour: str                      # legend colour (hex)
    kind: str                        # louisiana_basin | texas | external
    calibration: str | None          # HT-1.0 site term key in models/hier_transfer_v1.json, or None (uncalibrated)
    status: str                      # site_evidence.STATUS_TEXT key for a point of this location that is not a training cell
    inputs_as_of: str
    input_source: str
    lat: float
    lon: float
    zoom: float
    case_id: str | None = None       # intl_cases case or benchmark_evidence location for the evidence panel


LOCATIONS: tuple[Location, ...] = (
    Location("louisiana:barataria", "Barataria Bay, Louisiana", "#28B8A5", "louisiana_basin", "louisiana:barataria", "in_scope",
             "2010", "NAIP 2010 (1 m) land map; Landsat 5 1999-2008 trend", 29.45, -89.95, 9.5, "LOCAL-BAYJIMMY"),
    Location("louisiana:breton", "Breton Sound, Louisiana", "#4E9BE8", "louisiana_basin", "louisiana:breton", "in_scope",
             "2010", "NAIP 2010 (1 m) land map; Landsat 5 1999-2008 trend", 29.55, -89.55, 9.5),
    Location("louisiana:terrebonne", "Terrebonne Bay, Louisiana", "#9B8CF2", "louisiana_basin", "louisiana:terrebonne",
             "in_scope", "2010", "NAIP 2010 (1 m) land map; Landsat 5 1999-2008 trend", 29.2, -90.6, 9.5),
    Location("texas", "Upper Texas coast (TXY-3.0)", "#F2A541", "texas", "texas", "texas_cell", "2012",
             "NAIP 2012 land map; Landsat 5 2000-2011 trend", 29.3, -94.95, 11.0),
    Location("GB-1.0", "Grand Bay, Mississippi (GB-1.0)", "#E26D5A", "external", None, "external_point", "2021",
             "Global tidal marshes 2020 (marsh); ESA WorldCover 2021 (land/water, 10 m); Landsat 8 2013-2022 trend", 30.359, -88.4188, 11.5, "BENCH-GRANDBAY-GB1"),
    Location("GV-1.0", "Guadalete estuary, Spain (GV-1.0)", "#D17BD8", "external", None, "external_point", "2021",
             "Global tidal marshes 2020 (marsh); ESA WorldCover 2021 (land/water, 10 m); Landsat 8 2013-2022 trend", 36.5987, -6.1844, 11.5, "BENCH-GUADALETE-GV1"),
    Location("INTL-B120-RAMISLAND", "Ram Island, Buzzards Bay (Bouchard B-120)", "#FFD166", "external", None, "external_point",
             "2021", "Global tidal marshes 2020 (marsh); ESA WorldCover 2021 (land/water, 10 m); Landsat 8 2013-2022 trend", 41.618, -70.802, 12.0, "INTL-B120-RAMISLAND"),
    Location("INTL-FLORIDA-WILDHARBOR", "Wild Harbor, West Falmouth (barge Florida)", "#7ED957", "external", None,
             "external_point", "2021", "Global tidal marshes 2020 (marsh); ESA WorldCover 2021 (land/water, 10 m); Landsat 8 2013-2022 trend", 41.635, -70.644, 12.0,
             "INTL-FLORIDA-WILDHARBOR"),
    Location("INTL-AMOCO-ILEGRANDE", "Ile Grande, Brittany (Amoco Cadiz)", "#B6D9CF", "external", None, "external_point", "2021",
             "Global tidal marshes 2020 (marsh); ESA WorldCover 2021 (land/water, 10 m); Landsat 8 2013-2022 trend", 48.80, -3.575, 11.5, "INTL-AMOCO-ILEGRANDE"),
    Location("INTL-HEBEI-TAEAN", "Taean coast, Korea (Hebei Spirit)", "#FF8FAB", "external", None, "external_point", "2021",
             "Global tidal marshes 2020 (marsh); ESA WorldCover 2021 (land/water, 10 m); Landsat 8 2013-2022 trend", 36.78, 126.145, 10.0, "INTL-HEBEI-TAEAN"),
)
BY_ID = {loc.location_id: loc for loc in LOCATIONS}
ALL_VIEW = {"latitude": 32.0, "longitude": -40.0, "zoom": 1.3}

COLUMNS = ["point_id", "location_id", "lat", "lon", "habitat", "marsh_edge", "status", "water_1km", "water_250m",
           "fetch_mean_m", "pre_rate", "inputs_valid", "cell", "observed_rate", "observed_label"]


def location(location_id: str | None) -> Location | None:
    return BY_ID.get(location_id) if location_id else None


def attribution(location_id: str | None) -> str:
    """The data credit for one location's inputs (WorldCover + Landsat outside Louisiana/Texas, NAIP + Landsat inside)."""
    loc = location(location_id)
    if loc is None:
        return ATTRIBUTION
    if loc.kind == "external":
        return f"{TIDAL_MARSH_CREDIT}. {WORLDCOVER_CREDIT}. {LANDSAT_CREDIT}. {ACCESS_NOTE}."
    return f"{NAIP_CREDIT}. {LANDSAT_CREDIT}."


def _louisiana() -> pd.DataFrame:
    d = pd.read_csv(LA_PATH, dtype={"cell": str})
    d = d[d.basin.isin(["barataria", "breton", "terrebonne"]) & (d.esi_main == "10A") & (d.status == "in_scope")]
    return pd.DataFrame({
        "point_id": "la:" + d.cell, "location_id": "louisiana:" + d.basin, "lat": d.lat, "lon": d.lon,
        "habitat": "salt marsh edge (ESI 10A)", "marsh_edge": True, "status": d.status,
        "water_1km": d.water_1km_2010, "water_250m": d.water_250m_2010, "fetch_mean_m": d.fetch_mean_m, "pre_rate": d.pre_rate,
        "inputs_valid": True, "cell": d.cell, "observed_rate": d.observed_rate,
        "observed_label": "Observed NAIP 2010-2015 edge loss (training data)"})


def _texas() -> pd.DataFrame:
    t = pd.read_csv(TX_PATH)
    obs = pd.read_csv(TX_RESULTS, usecols=["cell_id", "rate_2018"]) if TX_RESULTS.exists() else pd.DataFrame(columns=["cell_id", "rate_2018"])
    t = t.merge(obs, on="cell_id", how="left")
    return pd.DataFrame({
        "point_id": "tx:" + t.cell_id, "location_id": "texas", "lat": t.center_lat, "lon": t.center_lon,
        "habitat": "salt marsh edge (TXY cohort, ESI 10A)", "marsh_edge": True, "status": "texas_cell",
        "water_1km": t.water_1km_t0, "water_250m": t.water_250m_t0, "fetch_mean_m": t.fetch_mean_m, "pre_rate": t.pre_rate,
        "inputs_valid": t.prefeature_eligible.astype(bool), "cell": None, "observed_rate": t.rate_2018,
        "observed_label": "Observed NAIP 2012-2018 edge loss (TXY-3.0, opened calibration period)"})


def _external() -> pd.DataFrame:
    if not EXT_PATH.exists():
        return pd.DataFrame(columns=COLUMNS)
    e = pd.read_csv(EXT_PATH)
    return pd.DataFrame({
        "point_id": e.point_id, "location_id": e.location_id, "lat": e.lat, "lon": e.lon,
        "habitat": e.habitat.astype(str).where(~e.marsh_edge.astype(bool), "tidal marsh").radd("WorldCover: ").where(
            ~e.marsh_edge.astype(bool), "Global tidal marshes 2020: tidal marsh"),
        "marsh_edge": e.marsh_edge.astype(bool), "status": "external_point",
        "water_1km": e.water_1km_t0, "water_250m": e.water_250m_t0, "fetch_mean_m": e.fetch_mean_m, "pre_rate": e.pre_rate,
        "inputs_valid": e[["water_1km_t0", "water_250m_t0", "fetch_mean_m", "pre_rate"]].notna().all(axis=1),
        "cell": None, "observed_rate": float("nan"), "observed_label": "No observation at this derived point"})


@lru_cache(maxsize=1)
def load_points() -> pd.DataFrame:
    """All map points, one row each, in COLUMNS order. Louisiana is complete here; drawing samples it (layer_points)."""
    parts = [p for p in (_louisiana(), _texas(), _external()) if not p.empty]
    d = pd.concat(parts, ignore_index=True)[COLUMNS]
    return d.dropna(subset=["lat", "lon"]).reset_index(drop=True)


def layer_points(points: pd.DataFrame | None = None, cap: int = LAYER_CAP) -> pd.DataFrame:
    """Points to draw: every non-Louisiana point and a deterministic sample of at most `cap` cells per Louisiana basin."""
    d = load_points() if points is None else points
    out = []
    for loc_id, g in d.groupby("location_id", sort=False):
        out.append(g.sample(n=cap, random_state=0) if loc_id.startswith("louisiana:") and len(g) > cap else g)
    return pd.concat(out, ignore_index=True) if out else d.iloc[:0]


def point_by_id(point_id: str, points: pd.DataFrame | None = None) -> dict | None:
    d = load_points() if points is None else points
    r = d[d.point_id == str(point_id)]
    return None if r.empty else r.iloc[0].to_dict()


def nearest_point(lat, lon, max_m: float = NEAREST_M, points: pd.DataFrame | None = None) -> dict | None:
    """The nearest map point within `max_m` metres, or None. Never creates a point."""
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(lat) and math.isfinite(lon)):
        return None
    d = load_points() if points is None else points
    dlat = max_m / 111_000.0
    near = d[(d.lat - lat).abs() <= dlat]
    if near.empty:
        return None
    k = math.cos(math.radians(lat))
    dist = ((near.lat - lat) * 111_000.0) ** 2 + ((near.lon - lon) * 111_000.0 * k) ** 2
    i = dist.idxmin()
    return near.loc[i].to_dict() if dist[i] ** 0.5 <= max_m else None


def location_summary(points: pd.DataFrame | None = None) -> pd.DataFrame:
    d = load_points() if points is None else points
    rows = []
    for loc in LOCATIONS:
        g = d[d.location_id == loc.location_id]
        rows.append({"Location": loc.label, "Points": len(g), "Marsh edge": int(g.marsh_edge.sum()),
                     "With valid inputs": int((g.marsh_edge & g.inputs_valid).sum()), "Inputs as of": loc.inputs_as_of,
                     "Input source": loc.input_source})
    return pd.DataFrame(rows)
