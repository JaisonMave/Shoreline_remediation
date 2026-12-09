"""HQ-1.0 section 9: descriptive NWI check of the Louisiana ESI 10A definition (no tuning, no outcome column).

The sample, cell construction and label function are those of validation/v6_2_habitat_reference.py
(`louisiana_sample` logic, `nwi_label`); only the NWI retrieval differs (deviation DV-3 in
docs/V6_2_HABITAT_QUALITY_REPORT.md). Per-cell bounding-box reads of the Louisiana NWI geodatabase re-parse
coast-scale estuarine polygons (up to 53 MB each) for every cell, about 15-45 s per cell. This script reads the
sample's region once, then clips per cell. The reference script is not changed because it is part of the rule freeze.

Writes data/external/map_points_v6_2_reference/louisiana_nwi_sample.csv and refreshes SHA256SUMS.txt there.
Usage: python -m validation.v6_2_louisiana_nwi_sample
"""
from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyogrio
from pyproj import Transformer
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation import v6_2_habitat_reference as ref  # noqa: E402


def sample() -> pd.DataFrame:
    """Identical to ref.louisiana_sample's selection: in-scope ESI 10A rows, seeded sample of LA_N."""
    la = pd.read_csv(ref.LA_SITES, usecols=["cell", "lat", "lon", "basin", "esi_main", "status"])
    la = la[(la.status == "in_scope") & la.esi_main.astype(str).str.upper().str.startswith("10A")]
    return la.sample(n=min(ref.LA_N, len(la)), random_state=ref.LA_SEED)


def main() -> None:
    digest = ref.verify_protocol_freeze()
    print("protocol freeze verified:", digest[:16])
    la = sample()
    gdb, layer = ref._nwi_layer("LA")
    nwi_crs = pyogrio.read_info(gdb, layer=layer)["crs"]
    cells = []
    for c in la.itertuples():
        zone = int((c.lon + 180) // 6) + 1
        crs = f"EPSG:{32600 + zone}"
        x, y = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform(c.lon, c.lat)
        cell = box(x - ref.CELL / 2, y - ref.CELL / 2, x + ref.CELL / 2, y + ref.CELL / 2)
        alb = gpd.GeoSeries([cell.buffer(ref.PAD + 20)], crs=crs).to_crs(nwi_crs).total_bounds
        cells.append((c, crs, cell, tuple(alb)))
    x0 = min(a[3][0] for a in cells); y0 = min(a[3][1] for a in cells)
    x1 = max(a[3][2] for a in cells); y1 = max(a[3][3] for a in cells)
    print("reading the NWI region once ...", flush=True)
    region = pyogrio.read_dataframe(gdb, layer=layer, bbox=(x0, y0, x1, y1), columns=["ATTRIBUTE"])
    region["geometry"] = region.geometry.make_valid()
    sidx = region.sindex
    print("features in region:", len(region), flush=True)
    out = []
    for c, crs, cell, alb in cells:
        r = {"cell": c.cell, "basin": c.basin, "crs": crs}
        try:
            hit = region.iloc[sidx.query(box(*alb))].copy()
            hit["geometry"] = hit.geometry.clip_by_rect(*alb)
            hit = hit[~hit.geometry.is_empty].to_crs(crs)
            hit["geometry"] = hit.geometry.clip_by_rect(*cell.buffer(ref.PAD).bounds)
            hit = hit[~hit.geometry.is_empty]
            r.update(ref.nwi_label(cell, list(zip(hit.ATTRIBUTE.fillna(""), hit.geometry))))
        except Exception as e:  # noqa: BLE001 - recorded per cell as unavailable
            r.update({"ref_label": "REF_UNAVAILABLE", "ref_error": f"{type(e).__name__}: {e}"[:200]})
        out.append(r)
    res = pd.DataFrame(out)
    ref.OUT.mkdir(parents=True, exist_ok=True)
    res.to_csv(ref.OUT / "louisiana_nwi_sample.csv", index=False)
    ref.write_sums()
    print("Louisiana sample labels:", res.ref_label.value_counts().to_dict())


if __name__ == "__main__":
    main()
