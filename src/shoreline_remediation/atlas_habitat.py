"""Independent habitat and shoreline-edge check of the V6.1 external map points (read-only loader).

The map uses the rebuilt inventory (data/external/map_points_v6_1_tm/), whose marsh points come from the Global tidal
marshes 2020 map. Its checks are built by scripts/check_map_point_habitat.py --inventory tidal_marsh into
data/external/map_points_v6_1_tm_habitat/ and by scripts/build_map_point_image_check.py --inventory tidal_marsh into
data/external/map_points_v6_1_tm_imagecheck/. Because the tidal-marsh map now defines the marsh points, it is not used
as an independent check here; the first build's checks (data/external/map_points_v6_1_habitat/, _imagecheck/) remain
the record of the WorldCover-only inventory. Columns of the check file:
- `inventory_marsh`: the map inventory's own marsh flag; `worldcover_marsh`: WorldCover 2021 herbaceous wetland, for
  comparison only.
- NOAA C-CAP 2016 (30 m) majority land class per 100 m point cell, at the three US locations only; class 18
  "Estuarine Emergent Wetland" is salt marsh. `agreement` compares it with the inventory's marsh flag.
- JRC Global Surface Water 1984-2020 occurrence; `gsw_edge` says whether a 200 m box around the cell holds both land
  and water.
- Global tidal marshes 2020 v2.6 (Worthington et al., doi:10.5281/zenodo.8420753, 10 m, CC BY 4.0): `tm_marsh` is a
  tidal-marsh majority of the cell's land pixels. It is circular for this inventory and is not counted as a check.

This is a data-quality check of where a point sits. It never changes a point, an input, a forecast or a grade.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "data" / "external" / "map_points_v6_1_tm_habitat"
FLAG = "inventory_marsh"            # the map inventory's own marsh flag in the check file
PATH = DIR / "habitat_crosscheck.csv"
SUMMARY_PATH = DIR / "location_summary.csv"
AGREEMENT_TEXT = {
    "agree": "NOAA C-CAP 2016 agrees with the map's habitat at this point.",
    "disagree": "NOAA C-CAP 2016 disagrees with the map's habitat at this point.",
    "no_independent_source": "NOAA C-CAP does not cover this location.",
}
TM_TEXT = {"agree": "The global tidal-marsh map (2020) agrees with the WorldCover habitat at this point.",
           "disagree": "The global tidal-marsh map (2020) disagrees with the WorldCover habitat at this point."}
SOURCE_LINE = ("Habitat check: NOAA C-CAP 2016 land cover (US locations only), Global tidal marshes 2020 v2.6 "
               "(Worthington et al., CC BY 4.0) and JRC Global Surface Water 1984-2020 (Pekel et al. 2016). "
               "A data-quality check, not a validation of any forecast.")


def _bool(v):
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    return True if s == "true" else False if s == "false" else None


@lru_cache(maxsize=1)
def _table() -> pd.DataFrame:
    if not PATH.exists():
        return pd.DataFrame()
    d = pd.read_csv(PATH, dtype={"point_id": str, "location_id": str, "ccap_class": str, "ccap_class_name": str,
                                 "note": str, "agreement": str}, keep_default_na=False)
    for c in (FLAG, "worldcover_marsh", "ccap_marsh", "gsw_edge", "tm_marsh"):
        if c in d.columns:
            d[c] = d[c].map(_bool)
    for c in ("gsw_occurrence", "gsw_water_share", "ccap_marsh_share", "tm_marsh_share"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d


def habitat_check(point_id: str) -> dict | None:
    """The check row for one external point, with a plain-language `summary`, or None (no row: e.g. Louisiana/Texas)."""
    d = _table()
    if d.empty:
        return None
    r = d[d.point_id == str(point_id)]
    if r.empty:
        return None
    row = r.iloc[0].to_dict()
    parts = [AGREEMENT_TEXT.get(row["agreement"], "")]
    if row["agreement"] in ("agree", "disagree") and row.get("ccap_class_name"):
        parts.append(f"C-CAP majority land class: {row['ccap_class_name']}.")
    if row.get(FLAG) is not None and row.get("worldcover_marsh") is not None:
        parts.append("WorldCover 2021 also marks herbaceous wetland here." if row["worldcover_marsh"]
                     else "WorldCover 2021 does not mark herbaceous wetland here.")
    if row["gsw_edge"] is True:
        parts.append("JRC surface water shows a land/water edge here.")
    elif row["gsw_edge"] is False:
        parts.append("JRC surface water shows no land/water edge within 200 m.")
    row["summary"] = " ".join(p for p in parts if p)
    return row


@lru_cache(maxsize=1)
def location_agreement() -> pd.DataFrame:
    """One row per external location: points, WorldCover marsh, C-CAP confirmations, edge counts, agreement rate."""
    if not SUMMARY_PATH.exists():
        return pd.DataFrame()
    return pd.read_csv(SUMMARY_PATH, keep_default_na=False)


# ------------------------------------------------------------------ habitat warnings (display convention)
# Combines the data-quality checks into one warning per external location, plus point-level notes:
# - the blind visual image check (data/external/map_points_v6_1_tm_imagecheck/labels.csv; AI visual interpretation
#   of NAIP 1 m / Sentinel-2 10 m chips by a fresh agent that saw only the images, not expert review), and
# - the NOAA C-CAP 2016 confirmation (US locations only).
# The Global tidal marshes 2020 confirmation counted for the first (WorldCover-only) inventory; it defines the marsh
# points of the rebuilt inventory, so tm_confirmation() returns (None, None) for it.
# The thresholds below are a declared display convention, not a validation rule. They change no point, input,
# forecast, grade or scope tier.
LABELS_PATH = ROOT / "data" / "external" / "map_points_v6_1_tm_imagecheck" / "labels.csv"
LABEL_FLAG = "inventory_marsh_edge"
STRONG_BELOW = 0.5      # confirmation share (visual or C-CAP) below which the habitat is unreliable
CAUTION_BELOW = 0.8     # confirmation share below which a caution is shown
VISUAL_LABELS = {"marsh_edge": "a vegetated marsh edge", "marsh_interior": "marsh interior",
                 "open_water": "open water", "tidal_flat_or_beach": "a tidal flat or beach",
                 "upland_or_built": "upland or built land", "unclear": "an unclear surface"}
WARNING_NOTE = ("Marsh points come from the global tidal-marsh map 2020 (Worthington et al.). Habitat warnings combine a "
                "blind visual check of sampled points (AI visual interpretation of 1 m NAIP or 10 m Sentinel-2 imagery, "
                "not expert review) and NOAA C-CAP 2016 where available. They are a display "
                "convention: forecasts are still computed, and every forecast outside Louisiana stays an extrapolation.")


@lru_cache(maxsize=1)
def _labels() -> pd.DataFrame:
    if not LABELS_PATH.exists():
        return pd.DataFrame()
    d = pd.read_csv(LABELS_PATH, dtype=str, keep_default_na=False)
    d[LABEL_FLAG] = d[LABEL_FLAG].map(_bool)
    return d


def visual_confirmation(location_id: str) -> tuple:
    """(confirmed, checked): sampled marsh-edge points of the map that look like a marsh edge, unclear chips excluded."""
    d = _labels()
    if d.empty:
        return 0, 0
    s = d[(d.location_id == str(location_id)) & (d[LABEL_FLAG] == True) & (d.label != "unclear")]  # noqa: E712
    return int((s.label == "marsh_edge").sum()), int(len(s))


def ccap_confirmation(location_id: str) -> tuple:
    """(confirmed, marsh points) from the C-CAP check, or (None, None) where no C-CAP was available."""
    s = location_agreement()
    if s.empty:
        return None, None
    r = s[s.location_id == str(location_id)]
    if r.empty or str(r.iloc[0][f"n_{FLAG}_confirmed_by_ccap"]) in ("", "nan"):
        return None, None
    return int(float(r.iloc[0][f"n_{FLAG}_confirmed_by_ccap"])), int(float(r.iloc[0][f"n_{FLAG}"]))


def tm_confirmation(location_id: str) -> tuple:
    """(confirmed, marsh points) from the global tidal-marsh map, or (None, None) where it is not an independent check
    (the rebuilt inventory takes its marsh points from that map, so it is never one here)."""
    if FLAG == "inventory_marsh":
        return None, None
    s = location_agreement()
    if s.empty or "n_worldcover_marsh_confirmed_by_tidal_marsh" not in s.columns:
        return None, None
    r = s[s.location_id == str(location_id)]
    if r.empty or str(r.iloc[0]["n_worldcover_marsh_confirmed_by_tidal_marsh"]) in ("", "nan"):
        return None, None
    return int(float(r.iloc[0]["n_worldcover_marsh_confirmed_by_tidal_marsh"])), int(float(r.iloc[0]["n_worldcover_marsh"]))


@lru_cache(maxsize=None)
def location_warning(location_id: str) -> dict | None:
    """{level: strong|caution|checked, title, text} for an external location, or None where no check exists."""
    vc, vn = visual_confirmation(location_id)
    cc, cn = ccap_confirmation(location_id)
    tc, tn = tm_confirmation(location_id)
    if not vn and cc is None and tc is None:
        return None
    shares = [x for x in (vc / vn if vn else None, cc / cn if cn else None, tc / tn if tn else None) if x is not None]
    parts = []
    if vn:
        parts.append(f"A blind visual check found a marsh edge at {vc} of {vn} sampled points that the map marks as "
                     f"marsh edge.")
    if cn:
        parts.append(f"NOAA C-CAP 2016 confirms salt marsh at {cc} of {cn} marsh points.")
    if tn:
        parts.append(f"The global tidal-marsh map (2020) confirms tidal marsh at {tc} of {tn} marsh points.")
    if min(shares) < STRONG_BELOW:
        level, title = "strong", "Habitat unreliable here"
        parts.append("Most forecasts at this location probably sit on land that is not a marsh edge (for example "
                     "paddies, salt pans, aquaculture ponds, tidal flats or water). Treat them as illustrations only.")
    elif min(shares) < CAUTION_BELOW:
        level, title = "caution", "Habitat partly confirmed"
        parts.append("Some points marked as marsh edge are not; check the imagery before relying on a point.")
    else:
        level, title = "checked", "Habitat largely confirmed"
        parts.append("The habitat check supports the marsh-edge assignment here; the forecasts remain extrapolations.")
    return {"level": level, "title": title, "text": " ".join(parts), "visual": (vc, vn), "ccap": (cc, cn),
            "tidal_marsh": (tc, tn)}


def point_notes(point_id: str) -> list:
    """Point-level habitat notes: the visual label (if sampled) and a C-CAP disagreement (if any)."""
    notes = []
    d = _labels()
    if not d.empty:
        r = d[d.point_id == str(point_id)]
        if not r.empty:
            lab = r.iloc[0]["label"]
            notes.append(f"Visual check of {r.iloc[0]['image_source']} imagery ({r.iloc[0]['image_date']}): "
                         f"{VISUAL_LABELS.get(lab, lab)} ({r.iloc[0]['confidence']} confidence).")
    h = habitat_check(point_id)
    if h and h.get("agreement") == "disagree":
        notes.append(AGREEMENT_TEXT["disagree"] + (f" C-CAP majority land class: {h['ccap_class_name']}."
                                                   if h.get("ccap_class_name") else ""))
    if FLAG != "inventory_marsh" and h and h.get("tm_agreement") == "disagree":
        notes.append(TM_TEXT["disagree"])
    return notes


def warnings_table() -> pd.DataFrame:
    """One row per external location with the warning level, for the location table."""
    rows = []
    for loc in sorted(set(location_agreement().get("location_id", pd.Series(dtype=str)))):
        w = location_warning(loc)
        if w:
            rows.append({"location_id": loc, "habitat_warning": w["title"], "level": w["level"],
                         "visual_confirmed": f"{w['visual'][0]}/{w['visual'][1]}" if w["visual"][1] else "",
                         "ccap_confirmed": f"{w['ccap'][0]}/{w['ccap'][1]}" if w["ccap"][1] else "",
                         "tidal_marsh_confirmed": (f"{w['tidal_marsh'][0]}/{w['tidal_marsh'][1]}"
                                                   if w["tidal_marsh"][1] else "")})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ V6.2 Session 5: habitat qualification per point
# Reads the Session 2 qualified inventory (data/external/map_points_v6_2/qualified_inventory.csv, HQ-1.0 gate). It covers
# the 259 derived external points only. Louisiana NAIP cells and Texas TXY cells are not rescored by the gate; they carry
# their own source record (SCAT ESI 10A shoreline; the TXY-3.0 cohort of NAIP marsh-edge cells), stated as such.
# This is an INPUT check. It is never forecast confidence, and the gate's 80% independently confirmed precision target was
# not demonstrated (docs/V6_2_HABITAT_QUALITY_REPORT.md), so it is a screening aid.
QUALIFIED_PATH = ROOT / "data" / "external" / "map_points_v6_2" / "qualified_inventory.csv"
GATE_NOTE = ("Habitat check: an input check of where this point sits (Session 2 habitat gate), not a measure of forecast "
             "accuracy. The gate's 80% precision target was not demonstrated, so treat it as a screening aid.")
RECORD_SOURCES = {
    "louisiana_basin": "SCAT shoreline record (ESI 10A salt marsh) and NAIP edge-cell build; not rescored by the Session 2 gate.",
    "texas": "TXY-3.0 cohort of NAIP marsh-edge cells (ESI 10A); not rescored by the Session 2 gate.",
}


@lru_cache(maxsize=1)
def _qualified() -> pd.DataFrame:
    if not QUALIFIED_PATH.exists():
        return pd.DataFrame()
    return pd.read_csv(QUALIFIED_PATH, dtype=str, keep_default_na=False).set_index("point_id", drop=False)


def _codes(s: str) -> list:
    return [c for c in str(s or "").split(";") if c]


def qualification(point_id: str) -> dict | None:
    """Session 2 qualification of one derived external point, or None (Louisiana/Texas points and unknown ids).

    Keys: category, habitat_key (ui_status.HABITAT key), label, reasons (plain text), input_grade, input_reasons (plain
    text), forecast_allowed, caution, source. Unknown categories map to 'missing', never 'qualified'."""
    from . import habitat_qualification as HQ, ui_status as S
    d = _qualified()
    if d.empty or str(point_id) not in d.index:
        return None
    r = d.loc[str(point_id)]
    return {"point_id": str(point_id), "category": r["habitat_category"], "habitat_key": S.habitat_key(r["habitat_category"]),
            "label": r["habitat_label"],
            "reasons": [HQ.REASONS.get(c, c).lstrip("+-?! ").strip() for c in _codes(r["reason_codes"])],
            "reason_codes": _codes(r["reason_codes"]), "input_grade": r["input_grade"],
            "input_reasons": [HQ.INPUT_REASONS.get(c, c) for c in _codes(r["input_reasons"])],
            "forecast_allowed": str(r["forecast_allowed"]).lower() == "true",
            "caution": str(r["caution"]).lower() == "true", "source": "Session 2 habitat gate (HQ-1.0)"}


def point_habitat(point: dict, location_kind: str | None = None) -> dict:
    """Habitat-quality record for any map point (a row of atlas_points). Louisiana basin and Texas cells are 'qualified' by
    their own record, an external point by the gate; an external point missing from the inventory is 'missing'."""
    q = qualification(point.get("point_id"))
    if q is not None:
        return q
    if location_kind in RECORD_SOURCES:
        return {"point_id": point.get("point_id"), "category": "record", "habitat_key": "qualified",
                "label": "Salt-marsh edge cell (record)", "reasons": [], "reason_codes": [], "input_grade": "",
                "input_reasons": [],
                "forecast_allowed": True, "caution": False, "source": RECORD_SOURCES[location_kind]}
    return {"point_id": point.get("point_id"), "category": "insufficient_data", "habitat_key": "missing",
            "label": "Insufficient data", "reasons": [], "reason_codes": [], "input_grade": "missing", "input_reasons": [],
            "forecast_allowed": False, "caution": True, "source": "No qualification record for this point."}


def habitat_keys(point_ids, location_ids, kinds) -> list:
    """ui_status habitat keys for many points at once (map colouring). Louisiana/Texas cells: 'qualified' by their record;
    external points: the Session 2 category; an external point absent from the inventory: 'missing'."""
    from . import ui_status as S
    d = _qualified()
    cat = d["habitat_category"].to_dict() if not d.empty else {}
    out = []
    for pid, kind in zip(point_ids, kinds):
        if pid in cat:
            out.append(S.habitat_key(cat[pid]))
        else:
            out.append("qualified" if kind in RECORD_SOURCES else "missing")
    return out
