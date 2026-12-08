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
