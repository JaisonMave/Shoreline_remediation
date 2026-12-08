"""Independent habitat and shoreline-edge check of the V6.1 external map points (read-only loader).

Built by scripts/check_map_point_habitat.py into data/external/map_points_v6_1_habitat/:
- NOAA C-CAP 2016 (30 m) majority land class per 100 m point cell, at the three US locations only; class 18
  "Estuarine Emergent Wetland" is salt marsh. `agreement` compares it with the WorldCover 2021 marsh assignment.
- JRC Global Surface Water 1984-2020 occurrence; `gsw_edge` says whether a 200 m box around the cell holds both land
  and water.

This is a data-quality check of where a point sits. It never changes a point, an input, a forecast or a grade.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "data" / "external" / "map_points_v6_1_habitat"
PATH = DIR / "habitat_crosscheck.csv"
SUMMARY_PATH = DIR / "location_summary.csv"
AGREEMENT_TEXT = {
    "agree": "NOAA C-CAP 2016 agrees with the WorldCover habitat at this point.",
    "disagree": "NOAA C-CAP 2016 disagrees with the WorldCover habitat at this point.",
    "no_independent_source": "No independent saltmarsh map was reachable for this location; the WorldCover habitat is unchecked.",
}
SOURCE_LINE = ("Habitat check: NOAA C-CAP 2016 land cover (US locations only) and JRC Global Surface Water 1984-2020 "
               "(Pekel et al. 2016). A data-quality check, not a validation of any forecast.")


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
    for c in ("worldcover_marsh", "ccap_marsh", "gsw_edge"):
        d[c] = d[c].map(_bool)
    for c in ("gsw_occurrence", "gsw_water_share", "ccap_marsh_share"):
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
# Combines the two data-quality checks into one warning per external location, plus point-level notes:
# - the blind visual image check (data/external/map_points_v6_1_imagecheck/labels.csv; AI visual interpretation of
#   NAIP 1 m / Sentinel-2 10 m chips, not expert review), and
# - the NOAA C-CAP 2016 confirmation (US locations only).
# The thresholds below are a declared display convention, not a validation rule. They change no point, input,
# forecast, grade or scope tier.
LABELS_PATH = ROOT / "data" / "external" / "map_points_v6_1_imagecheck" / "labels.csv"
STRONG_BELOW = 0.5      # visual share of sampled WorldCover marsh-edge points that look like marsh edge
CAUTION_BELOW = 0.8     # same share, or the C-CAP confirmation share, below which a caution is shown
VISUAL_LABELS = {"marsh_edge": "a vegetated marsh edge", "marsh_interior": "marsh interior",
                 "open_water": "open water", "tidal_flat_or_beach": "a tidal flat or beach",
                 "upland_or_built": "upland or built land", "unclear": "an unclear surface"}
WARNING_NOTE = ("Habitat warnings combine a blind visual check of sampled points (AI visual interpretation of 1 m NAIP "
                "or 10 m Sentinel-2 imagery, not expert review) and NOAA C-CAP 2016 where available. They are a display "
                "convention: forecasts are still computed, and every forecast outside Louisiana stays an extrapolation.")


@lru_cache(maxsize=1)
def _labels() -> pd.DataFrame:
    if not LABELS_PATH.exists():
        return pd.DataFrame()
    d = pd.read_csv(LABELS_PATH, dtype=str, keep_default_na=False)
    d["worldcover_marsh_edge"] = d["worldcover_marsh_edge"].map(_bool)
    return d


def visual_confirmation(location_id: str) -> tuple:
    """(confirmed, checked): sampled WorldCover marsh-edge points that look like a marsh edge, unclear chips excluded."""
    d = _labels()
    if d.empty:
        return 0, 0
    s = d[(d.location_id == str(location_id)) & (d.worldcover_marsh_edge == True) & (d.label != "unclear")]  # noqa: E712
    return int((s.label == "marsh_edge").sum()), int(len(s))


def ccap_confirmation(location_id: str) -> tuple:
    """(confirmed, worldcover_marsh) from the C-CAP check, or (None, None) where no C-CAP was available."""
    s = location_agreement()
    if s.empty:
        return None, None
    r = s[s.location_id == str(location_id)]
    if r.empty or str(r.iloc[0]["n_worldcover_marsh_confirmed_by_ccap"]) in ("", "nan"):
        return None, None
    return int(float(r.iloc[0]["n_worldcover_marsh_confirmed_by_ccap"])), int(float(r.iloc[0]["n_worldcover_marsh"]))


@lru_cache(maxsize=None)
def location_warning(location_id: str) -> dict | None:
    """{level: strong|caution|checked, title, text} for an external location, or None where no check exists."""
    vc, vn = visual_confirmation(location_id)
    cc, cn = ccap_confirmation(location_id)
    if not vn and cc is None:
        return None
    vshare = vc / vn if vn else None
    cshare = cc / cn if cn else None
    parts = []
    if vn:
        parts.append(f"A blind visual check found a marsh edge at {vc} of {vn} sampled points that WorldCover marks as "
                     f"marsh edge.")
    if cn:
        parts.append(f"NOAA C-CAP 2016 confirms salt marsh at {cc} of {cn} WorldCover marsh points.")
    else:
        parts.append("No independent saltmarsh map was reachable for this location.")
    if vshare is not None and vshare < STRONG_BELOW:
        level, title = "strong", "Habitat unreliable here"
        parts.append("Most forecasts at this location probably sit on land that is not a marsh edge (for example "
                     "paddies, salt pans, aquaculture ponds, tidal flats or water). Treat them as illustrations only.")
    elif (vshare is not None and vshare < CAUTION_BELOW) or (cshare is not None and cshare < CAUTION_BELOW):
        level, title = "caution", "Habitat partly confirmed"
        parts.append("Some points marked as marsh edge are not; check the imagery before relying on a point.")
    else:
        level, title = "checked", "Habitat largely confirmed"
        parts.append("The habitat check supports the marsh-edge assignment here; the forecasts remain extrapolations.")
    return {"level": level, "title": title, "text": " ".join(parts), "visual": (vc, vn), "ccap": (cc, cn)}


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
        notes.append(h["summary"])
    return notes


def warnings_table() -> pd.DataFrame:
    """One row per external location with the warning level, for the location table."""
    rows = []
    for loc in sorted(set(location_agreement().get("location_id", pd.Series(dtype=str)))):
        w = location_warning(loc)
        if w:
            rows.append({"location_id": loc, "habitat_warning": w["title"], "level": w["level"],
                         "visual_confirmed": f"{w['visual'][0]}/{w['visual'][1]}" if w["visual"][1] else "",
                         "ccap_confirmed": f"{w['ccap'][0]}/{w['ccap'][1]}" if w["ccap"][1] else ""})
    return pd.DataFrame(rows)
