"""Second, 1 m NAIP edge-retreat trend at the US external map points (V6.1 comprehensive map).

Reads data/external/map_points_v6_1_tm_naip/naip_trend.csv (built by scripts/build_map_points_naip.py --inventory
tidal_marsh, for the rebuilt points). The NAIP trend is
an input-uncertainty check on the 30 m Landsat trend (pre_rate) used by the point forecasts: it is shown beside the
Landsat value, never substituted for it, and feeds no model fit. Only Grand Bay, Ram Island and Wild Harbor have NAIP.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "data" / "external" / "map_points_v6_1_tm_naip" / "naip_trend.csv"
SOURCE = ("USDA FPAC-BC National Agriculture Imagery Program (NAIP), public domain, via Microsoft Planetary Computer; "
          "1 m land fractions classified as in scripts/naip_edge_extract.py")
NOTE = ("Second trend estimate from 1 m NAIP aerial imagery, on the same 100 m cell as the Landsat trend. It shows how "
        "much the trend input depends on the imagery; the forecasts still use the Landsat value.")


@lru_cache(maxsize=1)
def load() -> pd.DataFrame:
    if not PATH.exists():
        return pd.DataFrame()
    return pd.read_csv(PATH, dtype={"point_id": str, "location_id": str})


def _clean(v):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return None if not np.isfinite(v) else float(v)
    return v


def naip_trend(point_id: str) -> dict | None:
    """The NAIP trend record of one map point, or None where the point has no NAIP comparison."""
    df = load()
    if df.empty:
        return None
    hit = df[df.point_id == point_id]
    if hit.empty:
        return None
    rec = {k: _clean(v) for k, v in hit.iloc[0].items()}
    for k in ("naip_year_A", "naip_year_B"):
        if rec.get(k) is not None:
            rec[k] = int(rec[k])
    rec["source"] = SOURCE
    rec["note_text"] = NOTE
    return rec


def location_summary() -> pd.DataFrame:
    """Per location: points, points with both trends, NAIP years, median of each trend, median absolute difference,
    and the Spearman rank correlation between the two trends."""
    df = load()
    if df.empty:
        return pd.DataFrame()
    rows = []
    for loc, g in df.groupby("location_id", sort=False):
        both = g.dropna(subset=["pre_rate_naip", "pre_rate_landsat"])
        years = sorted({f"{s.upper()} {int(a)}-{int(b)}" for s, a, b in
                        g.dropna(subset=["naip_year_A"])[["state", "naip_year_A", "naip_year_B"]].itertuples(index=False)})
        rho = float(both.pre_rate_naip.corr(both.pre_rate_landsat, method="spearman")) if len(both) >= 5 else np.nan
        rows.append({"location_id": loc, "points": len(g), "with_both_trends": len(both), "naip_years": ", ".join(years),
                     "median_pre_rate_naip": both.pre_rate_naip.median(), "median_pre_rate_landsat": both.pre_rate_landsat.median(),
                     "median_abs_difference": both.difference.abs().median(), "spearman": rho})
    return pd.DataFrame(rows)
