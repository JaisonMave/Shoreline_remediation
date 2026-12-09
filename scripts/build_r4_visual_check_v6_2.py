"""Blind R4 aerial-image chips (NAIP 1 m) for 46 map points; reuses helpers of build_map_point_image_check.py.

Usage: python scripts/build_r4_visual_check_v6_2.py POINT_LIST_CSV   (columns point_id, location_id)
Writes shuffled, neutrally numbered chips (seed 20261209) to data/raw/v6_2_habitat_reference/r4_chips/ and
chips_map.csv beside them. Labels are written separately by hand.
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_map_point_image_check as b

ROOT = Path(__file__).resolve().parents[1]
PTS = ROOT / "data" / "external" / "map_points_v6_1_tm" / "points_inputs.csv"
OUT = ROOT / "data" / "raw" / "v6_2_habitat_reference" / "r4_chips"
SEED = 20261209
CHIP_PX = 480


def main(argv):
    lst = pd.read_csv(argv[1])
    inp = pd.read_csv(PTS, usecols=["point_id", "location_id", "lat", "lon", "crs", "ix", "iy"])
    d = lst[["point_id"]].merge(inp, on="point_id", how="left")
    assert d.lat.notna().all(), "unknown point_id"
    d = d.iloc[np.random.default_rng(SEED).permutation(len(d))].reset_index(drop=True)
    d["chip_id"] = [f"R4-{i + 1:03d}" for i in range(len(d))]
    OUT.mkdir(parents=True, exist_ok=True)
    b.CHIP_PX = CHIP_PX
    cat = b._catalog()
    recs = []
    for r in d.itertuples(index=False):
        arr, src, date, item = b._naip(cat, r.lat, r.lon)
        if arr is not None:
            b._render_chip(arr, r.chip_id).save(OUT / f"{r.chip_id}.png")
        recs.append(dict(chip_id=r.chip_id, point_id=r.point_id, location_id=r.location_id, lat=r.lat, lon=r.lon,
                         image_source=src, image_date=date, item_id=item, ok=arr is not None))
        print(recs[-1]["chip_id"], r.location_id, date, "ok" if arr is not None else "MISSING", flush=True)
    pd.DataFrame(recs).to_csv(OUT / "chips_map.csv", index=False)


if __name__ == "__main__":
    main(sys.argv)
