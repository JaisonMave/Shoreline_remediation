"""Habitat and input-quality gate for shoreline points (V6.2 Session 2).

The gate says, for one shoreline point, whether it is a salt-marsh edge of the kind the marsh-edge retreat models
represent, and how trustworthy its environmental inputs are. Every answer carries reason codes and the sources behind
it. It is interpretable rules, not a score: no probability is reported, because none has been calibrated against
independent observations.

Habitat categories (`CATEGORIES`):
- `qualified_marsh_edge`: the definition sources agree that the point is a vegetated tidal-marsh edge on open tidal water.
- `probable_marsh_edge`: tidal marsh is present and nothing rules the point out, but at least one check is marginal,
  missing or in conflict.
- `non_marsh_shoreline`: at least one check rules out a tidal salt-marsh edge (no tidal marsh, built or cropped land,
  no water, water only in isolated ponds, unvegetated shore).
- `insufficient_data`: a source the decision needs is missing.

Regions use the sources available there:
- external study locations (`qualify_external`): ESA WorldCover 2021, Global tidal marshes 2020 v2.6, JRC Global
  Surface Water and Sentinel-2 L2A 2020-2022, from data/external/map_points_v6_2/habitat_evidence.csv;
- Louisiana NAIP cells (`qualify_louisiana`): NOAA ESI 10A and the NAIP 2010 edge-cell construction;
- Texas TXY cells (`qualify_texas`): ESI 10A and the TXY-3.0 eligibility at 2012. No source dated after 2018 is
  used over the TXY footprint (HT-1.0 Tier 2 stays unspent).

Reference datasets used to evaluate the gate (USFWS NWI, OpenStreetMap, NOAA C-CAP, NAIP, AI visual labels) are never
rule inputs here; see docs/V6_2_HABITAT_EVALUATION_PROTOCOL.md (HQ-1.0).

Nothing here changes a forecast, a model state, a scope tier or a recommendation. The dashboard and the model
applicability layer may read `applicability()` later.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_PATH = ROOT / "data" / "external" / "map_points_v6_2" / "habitat_evidence.csv"

QUALIFIED, PROBABLE, NON_MARSH, INSUFFICIENT = ("qualified_marsh_edge", "probable_marsh_edge", "non_marsh_shoreline",
                                                "insufficient_data")
CATEGORIES = (QUALIFIED, PROBABLE, NON_MARSH, INSUFFICIENT)
CATEGORY_TEXT = {
    QUALIFIED: "Qualified salt-marsh edge",
    PROBABLE: "Probable but uncertain salt-marsh edge",
    NON_MARSH: "Non-marsh shoreline",
    INSUFFICIENT: "Insufficient data",
}

# Reason codes. Prefix: + supports a marsh edge, - rules it out, ? makes it uncertain, ! data missing.
REASONS = {
    # supporting
    "TM_MAJORITY": "+ the global tidal-marsh map covers most of the cell's land",
    "MARSH_WATER_CONTACT": "+ tidal-marsh pixels touch water inside the cell",
    "OPEN_TIDAL_WATER": "+ the water in the cell connects to open water",
    "VEGETATED": "+ Sentinel-2 summer NDVI of the marsh is vegetated",
    "ESI_10A": "+ NOAA ESI classes the shoreline 10A (salt marsh)",
    "NAIP_EDGE_CELL": "+ built as a NAIP marsh-edge cell",
    "EDGE_BAND": "+ land share at the cutoff is inside the edge band",
    # ruling out
    "NO_TIDAL_MARSH": "- the tidal-marsh map finds little or no marsh on the cell's land",
    "BUILT_OR_CROP": "- built-up or cropland covers a large share of the cell's land",
    "NO_WATER": "- no water in the cell, so it is not a shoreline edge",
    "ISOLATED_WATER": "- the water in the cell is mostly isolated ponds (e.g. aquaculture, salt pans, impoundments)",
    "UNVEGETATED": "- the marsh side is not vegetated in summer (flat, beach or bare)",
    "NOT_ESI_10A": "- not an ESI 10A salt-marsh shoreline",
    "NOT_ELIGIBLE": "- excluded by the source inventory's eligibility rules",
    # uncertain
    "TM_PARTIAL": "? the tidal-marsh map covers only part of the cell's land",
    "NO_MARSH_WATER_CONTACT": "? tidal-marsh pixels do not touch water inside the cell (marsh interior or a different edge)",
    "WEAK_VEGETATION": "? summer NDVI is low for a vegetated marsh",
    "SEASONAL_WATER": "? much of the cell's water is seasonal or new, as in managed ponds",
    "PARTLY_ISOLATED_WATER": "? part of the cell's water is in isolated ponds",
    "SOME_BUILT_OR_CROP": "? some built-up or cropland in the cell",
    "EDGE_BAND_OUTSIDE": "? land share at the cutoff is outside the 0.1-0.9 edge band",
    # missing
    "MISSING_TIDAL_MARSH_MAP": "! tidal-marsh map value missing",
    "MISSING_WORLDCOVER": "! WorldCover value missing",
    "MISSING_SURFACE_WATER": "! JRC surface-water value missing",
    "MISSING_SENTINEL2": "! no clear Sentinel-2 summer observation; vegetation not checked",
    "MISSING_ESI": "! no ESI shoreline class",
    "MISSING_LAND_SHARE": "! land share at the cutoff missing",
}
# Missing sources that make the habitat undecidable (a missing Sentinel-2 value only makes it uncertain).
BLOCKING_MISSING = ("MISSING_TIDAL_MARSH_MAP", "MISSING_WORLDCOVER", "MISSING_SURFACE_WATER", "MISSING_ESI",
                    "MISSING_LAND_SHARE")

SOURCES = {
    "worldcover": "ESA WorldCover 2021 v200, 10 m (CC BY 4.0)",
    "tidal_marsh": "Global tidal marshes 2020 v2.6, Worthington et al., doi:10.5281/zenodo.8420753, 10 m (CC BY 4.0)",
    "jrc_gsw": "JRC Global Surface Water 1984-2020, Pekel et al. 2016, 30 m",
    "sentinel2": "Sentinel-2 L2A, June-September 2020-2022, 10-20 m (contains modified Copernicus Sentinel data)",
    "esi": "NOAA Environmental Sensitivity Index shoreline classes",
    "naip_2010": "NAIP 2010 1 m edge-cell construction (scripts/build_edge_cells.py)",
    "txy_2012": "TXY-3.0 NAIP 2012 inputs and eligibility (data/external/txy_marsh_v2/)",
}


@dataclass(frozen=True)
class Rules:
    """Thresholds of the external-point rule. Set from physical reasoning and development-block points only
    (HQ-1.0 section 6); frozen by digest before evaluation."""
    tm_qualified: float = 0.5          # tidal-marsh share of land for a qualified edge (the V6.1 majority rule)
    tm_min: float = 0.2                # below this the cell is not tidal marsh
    built_crop_max: float = 0.10       # built-up + cropland share of land above which a qualified call is withheld
    built_crop_exclude: float = 0.30   # ... above which the cell is non-marsh
    water_min: float = 0.02            # minimum water share (JRC or Sentinel-2) for a shoreline edge
    open_water_min: float = 0.5        # share of the cell's water connected to open water for a qualified call
    isolated_exclude: float = 0.8      # share of the cell's water in small isolated ponds above which non-marsh
    # seasonal + new JRC water share of the cell at or above which a qualified call is withheld. Set to a majority of
    # the cell (0.5, was 0.3 before the development review): tidal flooding registers as JRC seasonal water at marsh
    # edges: on US development blocks 0.3 flagged 29 of 41 NWI edge cells; 0.5 raises qualified development edge
    # cells from 6 to 13 with no false positive added (docs/V6_2_HABITAT_QUALITY_REPORT.md, development review).
    seasonal_max: float = 0.5
    contact_min_px: int = 2            # tidal-marsh pixels 4-adjacent to water for an edge
    ndvi_veg: float = 0.30             # summer NDVI of the marsh side for "vegetated"
    ndvi_bare: float = 0.15            # ... below which the shore is unvegetated
    edge_band: tuple = (0.10, 0.90)    # land-share band of an edge cell (DWH training definition)

    def as_dict(self) -> dict:
        d = dataclasses.asdict(self)
        d["edge_band"] = list(d["edge_band"])
        return d

    def digest(self) -> str:
        return hashlib.sha256(json.dumps(self.as_dict(), sort_keys=True).encode()).hexdigest()


RULES = Rules()


@dataclass
class Qualification:
    category: str
    reasons: list = field(default_factory=list)
    sources: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"habitat_category": self.category, "habitat_label": CATEGORY_TEXT[self.category],
                "reason_codes": ";".join(self.reasons), "sources": ";".join(self.sources)}


def _num(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def _decide(reasons: list) -> str:
    if any(r in BLOCKING_MISSING for r in reasons):
        return INSUFFICIENT
    if any(REASONS[r].startswith("-") for r in reasons):
        return NON_MARSH
    if any(REASONS[r][0] in "?!" for r in reasons):
        return PROBABLE
    return QUALIFIED


def qualify_external(row, rules: Rules = RULES) -> Qualification:
    """Category for one external map point from its habitat_evidence.csv row (a mapping or pandas row)."""
    g = row.get if hasattr(row, "get") else (lambda k, d=None: getattr(row, k, d))
    reasons, sources = [], ["worldcover", "tidal_marsh", "jrc_gsw"]
    tm, occ = _num(g("gtm_share_land")), _num(g("jrc_occ_mean"))
    wc_built = _num(g("wc_built"))
    if tm is None:
        reasons.append("MISSING_TIDAL_MARSH_MAP")
    if wc_built is None:
        reasons.append("MISSING_WORLDCOVER")
    if occ is None:
        reasons.append("MISSING_SURFACE_WATER")
    if reasons:
        return Qualification(INSUFFICIENT, reasons, sources)

    # habitat on the land side
    if tm < rules.tm_min:
        reasons.append("NO_TIDAL_MARSH")
    elif tm < rules.tm_qualified:
        reasons.append("TM_PARTIAL")
    else:
        reasons.append("TM_MAJORITY")
    built_crop = (wc_built or 0.0) + (_num(g("wc_crop")) or 0.0)
    if built_crop >= rules.built_crop_exclude:
        reasons.append("BUILT_OR_CROP")
    elif built_crop >= rules.built_crop_max:
        reasons.append("SOME_BUILT_OR_CROP")

    # water side: there is water, and it is open tidal water rather than ponds
    jrc_w, s2_w = _num(g("jrc_water_share")) or 0.0, _num(g("s2_water_share"))
    if max(jrc_w, s2_w or 0.0) < rules.water_min:
        reasons.append("NO_WATER")
    else:
        open_share = _num(g("water_open_connected_share"))
        iso_share = _num(g("water_small_isolated_share")) or 0.0
        if jrc_w < rules.water_min:
            pass  # water seen by Sentinel-2 only (intertidal or recent); connectivity not measured on JRC water
        elif iso_share >= rules.isolated_exclude:
            reasons.append("ISOLATED_WATER")
        elif open_share is None or open_share < rules.open_water_min:
            reasons.append("PARTLY_ISOLATED_WATER")
        else:
            reasons.append("OPEN_TIDAL_WATER")
        seasonal = (_num(g("jrc_seasonal_share")) or 0.0) + (_num(g("jrc_new_water_share")) or 0.0)
        if seasonal >= rules.seasonal_max:
            reasons.append("SEASONAL_WATER")

    # the edge itself: marsh touches water
    contact = max(_num(g("marsh_water_contact_px")) or 0.0, _num(g("marsh_s2water_contact_px")) or 0.0)
    if "NO_TIDAL_MARSH" not in reasons and "NO_WATER" not in reasons:
        reasons.append("MARSH_WATER_CONTACT" if contact >= rules.contact_min_px else "NO_MARSH_WATER_CONTACT")

    # vegetation (Sentinel-2)
    ndvi = _num(g("s2_ndvi_marsh_median"))
    if ndvi is None:
        ndvi = _num(g("s2_ndvi_land_median"))
    if ndvi is None:
        reasons.append("MISSING_SENTINEL2")
    else:
        sources.append("sentinel2")
        if ndvi < rules.ndvi_bare:
            reasons.append("UNVEGETATED")
        elif ndvi < rules.ndvi_veg:
            reasons.append("WEAK_VEGETATION")
        else:
            reasons.append("VEGETATED")
    return Qualification(_decide(reasons), reasons, sources)


def qualify_louisiana(row) -> Qualification:
    """Louisiana NAIP cells (data/demo/p5_sites.csv). The habitat is NOAA ESI 10A and the edge comes from the NAIP 2010
    edge-cell construction; no new source is added here."""
    g = row.get if hasattr(row, "get") else (lambda k, d=None: getattr(row, k, d))
    esi = g("esi_main")
    if esi is None or (isinstance(esi, float) and math.isnan(esi)) or str(esi).strip() == "":
        return Qualification(INSUFFICIENT, ["MISSING_ESI"], ["esi"])
    reasons = ["ESI_10A" if str(esi).strip().upper().startswith("10A") else "NOT_ESI_10A", "NAIP_EDGE_CELL"]
    if str(g("status", "in_scope")) != "in_scope":
        reasons.append("NOT_ELIGIBLE")
    return Qualification(_decide(reasons), reasons, ["esi", "naip_2010"])


def qualify_texas(row, rules: Rules = RULES) -> Qualification:
    """Texas TXY cells (data/external/txy_marsh_v2/prefeatures.csv): the TXY-3.0 cohort is ESI 10A by construction;
    eligibility and the 2012 land share are inputs already opened in TXY-3.0. Nothing after 2018 is read."""
    g = row.get if hasattr(row, "get") else (lambda k, d=None: getattr(row, k, d))
    reasons = ["ESI_10A"]
    elig = str(g("prefeature_eligible", "")).strip().lower()
    if elig not in ("true", "1", "1.0"):
        reasons.append("NOT_ELIGIBLE")
    lf = _num(g("land_fraction_2012"))
    if lf is None:
        reasons.append("MISSING_LAND_SHARE")
    else:
        lo, hi = rules.edge_band
        reasons.append("EDGE_BAND" if lo <= lf <= hi else "EDGE_BAND_OUTSIDE")
    return Qualification(_decide(reasons), reasons, ["esi", "txy_2012"])


def qualify_frame(df: pd.DataFrame, region: str = "external", rules: Rules = RULES) -> pd.DataFrame:
    """One row per input row: the input id columns plus habitat_category, habitat_label, reason_codes, sources."""
    fn = {"external": lambda r: qualify_external(r, rules), "louisiana": qualify_louisiana,
          "texas": lambda r: qualify_texas(r, rules)}[region]
    out = pd.DataFrame([fn(r).to_dict() for _, r in df.iterrows()], index=df.index)
    ids = [c for c in ("point_id", "cell_id", "cell", "location_id", "basin") if c in df.columns]
    return pd.concat([df[ids], out], axis=1)


# ---------------------------------------------------------------- input quality

INPUT_REASONS = {
    "TRAINING_SENSOR": "inputs come from the same sensors and dates the models were fitted on (NAIP 2010, Landsat 5)",
    "OTHER_SENSOR": "inputs come from other sensors (WorldCover 2021 / Landsat 8) than the models were fitted on; "
                    "every forecast is an extrapolation",
    "TREND_SENSOR_DISAGREEMENT": "the Landsat trend input disagrees with a 1 m NAIP trend at this location",
    "MISSING_INPUT": "a model input is missing",
    "FEW_SCENES": "the trend input rests on fewer Landsat scenes than the build's minimum",
}


def input_quality(row, region: str, min_scenes: int = 5, trend_gap: float | None = None) -> dict:
    """Input-quality grade for one point: `adequate`, `uncertain` or `missing`, with reasons. `trend_gap` is the
    location's measured |Landsat - NAIP| trend difference in m/yr where one exists (results/v6_2_input_quality/)."""
    g = row.get if hasattr(row, "get") else (lambda k, d=None: getattr(row, k, d))
    needed = ("water_1km_2010", "water_250m_2010", "fetch_mean_m", "pre_rate") if region == "louisiana" else \
        ("water_1km_t0", "water_250m_t0", "fetch_mean_m", "pre_rate")
    reasons = []
    if any(_num(g(k)) is None for k in needed):
        return {"input_grade": "missing", "input_reasons": "MISSING_INPUT"}
    reasons.append("TRAINING_SENSOR" if region == "louisiana" else "OTHER_SENSOR")
    if region == "external":
        n = [_num(g(k)) for k in ("n_scenes_A", "n_scenes_B")]
        if any(v is not None and v < min_scenes for v in n):
            reasons.append("FEW_SCENES")
        if trend_gap is not None and trend_gap >= 0.5:
            reasons.append("TREND_SENSOR_DISAGREEMENT")
    grade = "adequate" if reasons == ["TRAINING_SENSOR"] else "uncertain"
    return {"input_grade": grade, "input_reasons": ";".join(reasons)}


def applicability(habitat: Qualification, inputs: dict) -> dict:
    """Combined gate for later use by the dashboard and the model applicability layer. A forecast may be computed only
    for a qualified or probable marsh edge with inputs present; it never changes a model's state or scope tier, and an
    allowed forecast outside the validated scope stays an extrapolation."""
    allowed = habitat.category in (QUALIFIED, PROBABLE) and inputs.get("input_grade") != "missing"
    return {"forecast_allowed": allowed, **habitat.to_dict(), **inputs,
            "caution": habitat.category == PROBABLE or inputs.get("input_grade") == "uncertain"}


def load_evidence(path: Path = EVIDENCE_PATH) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"point_id": str, "location_id": str}) if path.exists() else pd.DataFrame()
