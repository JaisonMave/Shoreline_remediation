"""Versioned V6.2 shoreline inventory: the V6.1 map points with habitat category, reason codes and input-quality grade.

Reads (unchanged): data/external/map_points_v6_1_tm/points_inputs.csv (V6.1 inventory),
data/external/map_points_v6_2/habitat_evidence.csv (P1 evidence), results/v6_2_input_quality/trend_comparison.csv
(location-level NAIP vs Landsat trend gap, US locations only).
Writes: data/external/map_points_v6_2/qualified_inventory.csv and updates SHA256SUMS.txt in that folder.

The V6.1 inventory is not modified. No reference label (NWI, OSM, visual) is read: the categories come only from the
frozen rules in src/shoreline_remediation/habitat_qualification.py. No probability score is produced.
Usage: python scripts/build_qualified_inventory_v6_2.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.shoreline_remediation import habitat_qualification as hq  # noqa: E402
from src.shoreline_remediation.integrity import file_sha256  # noqa: E402

V61 = ROOT / "data" / "external" / "map_points_v6_1_tm" / "points_inputs.csv"
OUT_DIR = ROOT / "data" / "external" / "map_points_v6_2"
TREND = ROOT / "results" / "v6_2_input_quality" / "trend_comparison.csv"


def trend_gaps() -> dict:
    """Median |NAIP - Landsat| trend difference (m/yr) per US location, all points; empty if not available."""
    if not TREND.exists():
        return {}
    t = pd.read_csv(TREND)
    t = t[t.subset == "all points"]
    return dict(zip(t.location_id, t.median_abs_diff))


def build() -> pd.DataFrame:
    pts = pd.read_csv(V61, dtype={"point_id": str, "location_id": str, "cell_id": str})
    ev = hq.load_evidence()
    q = hq.qualify_frame(ev, "external")[["point_id", "habitat_category", "habitat_label", "reason_codes", "sources"]]
    d = pts.merge(q, on="point_id", how="left", validate="one_to_one")
    gaps = trend_gaps()
    rows = []
    for r in d.itertuples(index=False):
        row = r._asdict()
        iq = hq.input_quality(row, "external", trend_gap=gaps.get(r.location_id))
        hab = hq.Qualification(r.habitat_category, r.reason_codes.split(";") if r.reason_codes else [], [])
        gate = hq.applicability(hab, iq)
        rows.append({**iq, "forecast_allowed": gate["forecast_allowed"], "caution": gate["caution"]})
    d = pd.concat([d, pd.DataFrame(rows, index=d.index)], axis=1)
    d = d.rename(columns={"habitat": "v6_1_habitat", "marsh_edge": "v6_1_marsh_edge"})
    d["rules_digest"] = hq.RULES.digest()
    keep = ["point_id", "location_id", "location_label", "cell_id", "lat", "lon", "crs", "ix", "iy",
            "v6_1_habitat", "v6_1_marsh_edge", "habitat_category", "habitat_label", "reason_codes", "sources",
            "input_grade", "input_reasons", "forecast_allowed", "caution", "rules_digest"]
    return d[keep]


def main() -> None:
    inv = build()
    out = OUT_DIR / "qualified_inventory.csv"
    inv.to_csv(out, index=False)
    files = sorted([*OUT_DIR.glob("*.csv"), OUT_DIR / "SOURCE.md"])
    sums = [f"{file_sha256(p, policy='raw-bytes')}  {p.name}" for p in files]
    (OUT_DIR / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n")
    print(pd.crosstab(inv.location_id, inv.habitat_category, margins=True).to_string())
    print(pd.crosstab(inv.v6_1_marsh_edge, inv.habitat_category).to_string())
    print(inv.input_grade.value_counts().to_dict(), "forecast_allowed:", int(inv.forecast_allowed.sum()))


if __name__ == "__main__":
    main()
