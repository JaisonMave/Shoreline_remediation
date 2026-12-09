"""Draw the HQ-1.1 sample and evaluation chips (V8.1 W81-2), as fixed in docs/V8_1_HQ_1_1_SAMPLE_CLARIFICATION.md.

Usage:
  python scripts/draw_hq11_sample.py sample   # candidate cells, 400-cell sample, block split -> data/external/hq11_sample/
  python scripts/draw_hq11_sample.py chips    # evaluation chips (NAIP / Sentinel-2) -> data/external/hq11_sample/chips/
  python scripts/draw_hq11_sample.py freeze   # SHA-256 of sample, manifest and chips -> results/v8_1_hq11/protocol_freeze.txt

No label is read or written here. Raster windows are cached under data/raw/ (gitignored) by build_map_points.py.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_map_points as BM  # noqa: E402  (LOCATIONS, grid rules, WorldCover and tidal-marsh caches)
import build_map_point_image_check as IC  # noqa: E402  (NAIP / Sentinel-2 chip readers)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "external" / "hq11_sample"
CHIPS = OUT / "chips"
FREEZE = ROOT / "results" / "v8_1_hq11" / "protocol_freeze.txt"
HQ10_SPLIT = ROOT / "results" / "v6_2_habitat_eval" / "split.csv"
SEED = 20261209
TARGET = 400
BLOCK = 20                       # 2 km blocks of 100 m cells
RADIUS_EXTENSION_M = 5000       # Amendment A1 of docs/V8_1_HQ_1_1_SAMPLE_CLARIFICATION.md (feasibility, before any label)
LOCATIONS = {**BM.LOCATIONS,
             "LA-BARATARIA": dict(label="Bay Jimmy, Barataria Bay, Louisiana", lat=29.445, lon=-89.895, radius_m=5000)}
US = IC.US | {"LA-BARATARIA"}
CHIP_PX = 480


def candidates(loc_id: str, cat) -> pd.DataFrame:
    loc = LOCATIONS[loc_id]
    cls, land16, crs, centre, t8, t16 = BM.worldcover(loc_id, loc, cat)
    tm8 = BM.tidal_marsh8(loc_id, loc)
    cx, cy = centre
    r = loc["radius_m"] + RADIUS_EXTENSION_M
    ix = np.arange(int((cx - r) // BM.CELL), int((cx + r) // BM.CELL) + 1)
    iy = np.arange(int((cy - r) // BM.CELL), int((cy + r) // BM.CELL) + 1)
    IX, IY = np.meshgrid(ix, iy)
    d = np.hypot(IX * BM.CELL + BM.CELL / 2 - cx, IY * BM.CELL + BM.CELL / 2 - cy)
    cand = pd.DataFrame({"ix": IX[d <= r], "iy": IY[d <= r]})
    cand["cell_id"] = cand.ix.astype(str) + "_" + cand.iy.astype(str)
    lf = BM.TXY.cell_land_fraction(cand, land16, t16).rename(columns={"land_fraction_2012": "land_fraction_wc2021"})
    cand = cand.merge(lf[["cell_id", "land_fraction_wc2021"]], on="cell_id")
    cand = cand[(cand.land_fraction_wc2021 >= BM.EDGE_LO) & (cand.land_fraction_wc2021 <= BM.EDGE_HI)].copy()
    tms = []
    for c in cand.itertuples():
        c0 = int((c.ix * BM.CELL - t8.c) / BM.RES8)
        r0 = int((t8.f - (c.iy + 1) * BM.CELL) / BM.RES8)
        sl = (slice(r0, r0 + int(BM.CELL / BM.RES8) + 1), slice(c0, c0 + int(BM.CELL / BM.RES8) + 1))
        block = cls[sl].ravel()
        land = (block != 80) & (block != 0)
        tms.append(float((tm8[sl].ravel()[land] == 1).mean()) if land.any() else 0.0)
    cand["tm_share_land"] = tms
    cand = cand[cand.tm_share_land > 0].copy()
    cand["block"] = (cand.ix // BLOCK).astype(str) + "_" + (cand.iy // BLOCK).astype(str)
    cand["location_id"] = loc_id
    cand["crs"] = crs
    return cand.reset_index(drop=True)


def draw(cands: dict) -> pd.DataFrame:
    hq10 = pd.read_csv(HQ10_SPLIT)
    rng = np.random.default_rng(SEED)
    locs = sorted(cands)
    out = []
    for k, loc_id in enumerate(locs):
        n = TARGET // len(locs) + (1 if k < TARGET % len(locs) else 0)
        c = cands[loc_id]
        used = set(hq10.loc[hq10.location_id == loc_id, "block"])
        c = c[~c.block.isin(used)].sort_values("cell_id").reset_index(drop=True)
        take = rng.choice(len(c), size=min(n, len(c)), replace=False)
        s = c.iloc[np.sort(take)].copy()
        s["n_target"], s["n_eligible"], s["n_excluded_hq10_blocks"] = n, len(c), len(used)
        blocks = sorted(s.block.unique())
        order = rng.permutation(len(blocks))
        nb = len(blocks)
        n_dev, n_cal = round(0.4 * nb), round(0.2 * nb)
        sets = {}
        for rank, bi in enumerate(order):
            sets[blocks[bi]] = "development" if rank < n_dev else "calibration" if rank < n_dev + n_cal else "evaluation"
        s["set"] = s.block.map(sets)
        out.append(s)
    s = pd.concat(out, ignore_index=True)
    from pyproj import Transformer
    lat, lon = np.empty(len(s)), np.empty(len(s))
    for crs, g in s.groupby("crs"):
        x, y = g.ix * BM.CELL + BM.CELL / 2, g.iy * BM.CELL + BM.CELL / 2
        lo, la = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform(x.values, y.values)
        lat[g.index], lon[g.index] = la, lo
    s["lat"], s["lon"] = np.round(lat, 6), np.round(lon, 6)
    s["cell_key"] = s.location_id + ":" + s.cell_id
    ev = s[s.set == "evaluation"].sort_values("cell_key").index
    perm = rng.permutation(len(ev))
    s["chip_id"] = ""
    s.loc[ev, "chip_id"] = [f"H-{p + 1:03d}" for p in perm]
    return s[["cell_key", "location_id", "cell_id", "ix", "iy", "crs", "lat", "lon", "block", "set", "chip_id",
              "land_fraction_wc2021", "tm_share_land", "n_target", "n_eligible", "n_excluded_hq10_blocks"]]


def render(arr, chip_id: str, chip_m: float, source: str, date: str):
    from PIL import Image, ImageDraw
    img = Image.fromarray(arr).resize((CHIP_PX, CHIP_PX), Image.BILINEAR)
    d = ImageDraw.Draw(img)
    c, half = CHIP_PX / 2, CHIP_PX * (BM.CELL / chip_m) / 2
    d.rectangle([c - half, c - half, c + half, c + half], outline=(255, 255, 0), width=2)
    d.rectangle([0, 0, CHIP_PX, 18], fill=(0, 0, 0))
    d.text((5, 4), f"{chip_id}   {source}   {date}   chip {int(chip_m)} m, cell 100 m", fill=(255, 255, 255))
    return img


def chips(sample: pd.DataFrame) -> pd.DataFrame:
    CHIPS.mkdir(parents=True, exist_ok=True)
    cat = IC._catalog()
    recs = []
    for r in sample[sample.set == "evaluation"].sort_values("chip_id").itertuples(index=False):
        us = r.location_id in US
        arr, src, date, item = (IC._naip if us else IC._s2)(cat, r.lat, r.lon)
        chip_m = IC.CHIP_M if us else IC.CHIP_M_S2
        fn = CHIPS / f"{r.chip_id}.png"
        if arr is not None:
            render(arr, r.chip_id, chip_m, src, date).save(fn, optimize=True)
        recs.append(dict(chip_id=r.chip_id, image_source=src, image_date=date, item_id=item, chip_m=chip_m,
                         ok=arr is not None))
        print(r.chip_id, src, date, "ok" if arr is not None else "MISSING", flush=True)
    m = pd.DataFrame(recs)
    m.to_csv(OUT / "chips_manifest.csv", index=False)
    return m


def freeze() -> None:
    files = [OUT / "sample.csv", OUT / "chips_manifest.csv"] + sorted(CHIPS.glob("*.png"))
    lines = [f"frozen_utc {dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')}",
             "labels_existing_at_freeze none"]
    lines += [f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(ROOT).as_posix()}" for f in files]
    FREEZE.parent.mkdir(parents=True, exist_ok=True)
    FREEZE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"frozen {len(files)} files -> {FREEZE.relative_to(ROOT)}")


def main(argv) -> int:
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "sample":
        if (OUT / "sample.csv").exists():
            raise SystemExit("sample.csv exists: the sample is drawn once (frozen)")
        cat = BM.catalog()
        cands = {}
        for loc_id in sorted(LOCATIONS):
            cands[loc_id] = candidates(loc_id, cat)
            print(loc_id, len(cands[loc_id]), "candidate cells", flush=True)
        s = draw(cands)
        OUT.mkdir(parents=True, exist_ok=True)
        s.to_csv(OUT / "sample.csv", index=False)
        print(s.groupby(["location_id", "set"]).size().unstack(fill_value=0))
    elif cmd == "chips":
        chips(pd.read_csv(OUT / "sample.csv", keep_default_na=False))
    elif cmd == "freeze":
        freeze()
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
