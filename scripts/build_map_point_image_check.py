"""Blind visual image check of the V6.1 external map points (item 2 of the V6.1 limitations plan).

A stratified random sample of the derived points around the six external study locations
(``data/external/map_points_v6_1/points_inputs.csv``) is drawn, and a true-colour chip about 300 m across is made
around each point. The chips are shown on contact sheets in anonymous chip-id order, so the labeller does not see the
WorldCover-based ``marsh_edge`` flag. The labels are written by hand to ``labels_input.csv`` (an input file of this
script); ``join`` then scores them against the WorldCover flag.

The labels are an AI visual interpretation by a Claude subagent at chip resolution, not expert or field review.

Steps (each writes to ``data/external/map_points_v6_1_imagecheck/`` unless noted):

    python scripts/build_map_point_image_check.py sample   # sample.csv
    python scripts/build_map_point_image_check.py chips    # raw chips + chips.csv; sheets in results/.../sheets/
    python scripts/build_map_point_image_check.py join     # labels.csv, agreement.json, SHA256SUMS.txt

Imagery (Planetary Computer):
- US locations (Grand Bay, Wild Harbor, Ram Island): NAIP 1 m, the acquisition nearest mid-2021 (WorldCover year).
- Spain, France, Korea: Sentinel-2 L2A 10 m ``visual`` (TCI) asset, the least-cloudy scene of May-September 2021
  that covers the point with valid pixels. These chips are 900 m across (300 m is only 30 pixels at 10 m).
Every chip shows the point's 100 m cell as a yellow square and a red crosshair at its centre.

Scoring rule (fixed before labelling): the visual call "on a vegetated salt-marsh edge" is ``label == marsh_edge``.
Chips labelled ``unclear`` are excluded from agreement and counted separately. Agreement = share of the remaining
chips where the visual call equals the WorldCover ``marsh_edge`` flag; 95% interval by the Wilson score method.
A secondary "marsh present" call (``marsh_edge`` or ``marsh_interior``) is reported alongside.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
POINTS = ROOT / "data" / "external" / "map_points_v6_1" / "points_inputs.csv"
OUT = ROOT / "data" / "external" / "map_points_v6_1_imagecheck"
RAW = ROOT / "data" / "raw" / "map_points_v6_1_imagecheck"
SHEETS = ROOT / "results" / "map_points_v6_1_imagecheck" / "sheets"
FLAG_COL = "worldcover_marsh_edge"   # the inventory's marsh flag, as named in labels.csv


def use_inventory(name: str) -> None:
    """worldcover: the first build (default). tidal_marsh: the rebuilt inventory (marsh from the tidal-marsh map),
    checked into its own folders with the flag column `inventory_marsh_edge`."""
    global POINTS, OUT, RAW, SHEETS, FLAG_COL
    if name == "tidal_marsh":
        POINTS = ROOT / "data" / "external" / "map_points_v6_1_tm" / "points_inputs.csv"
        OUT = ROOT / "data" / "external" / "map_points_v6_1_tm_imagecheck"
        RAW = ROOT / "data" / "raw" / "map_points_v6_1_tm_imagecheck"
        SHEETS = ROOT / "results" / "map_points_v6_1_tm_imagecheck" / "sheets"
        FLAG_COL = "inventory_marsh_edge"
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"

SEED = 20261208
N_MARSH, N_OTHER = 7, 3
CHIP_M = 300.0            # NAIP chip width on the ground
CHIP_M_S2 = 900.0         # Sentinel-2 chip width (300 m is only 30 pixels at 10 m; widened before any label was joined)
CELL_M = 100.0            # the map point is a 100 m cell; its outline is drawn on the chip
CHIP_PX = 240
SHEET_COLS, SHEET_ROWS = 4, 3
US = {"GB-1.0", "INTL-B120-RAMISLAND", "INTL-FLORIDA-WILDHARBOR"}
LABELS = ("marsh_edge", "marsh_interior", "open_water", "tidal_flat_or_beach", "upland_or_built", "unclear")
CONFIDENCE = ("high", "medium", "low")


# ------------------------------------------------------------------ sample

def draw_sample(points: pd.DataFrame | None = None) -> pd.DataFrame:
    """Stratified random sample: per location up to N_MARSH marsh-edge and N_OTHER other points; anonymous ids."""
    p = pd.read_csv(POINTS) if points is None else points
    p = p.sort_values("point_id").reset_index(drop=True)
    rng = np.random.default_rng(SEED)
    rows = []
    for loc in sorted(p.location_id.unique()):
        sub = p[p.location_id == loc]
        for flag, n in ((True, N_MARSH), (False, N_OTHER)):
            pool = sub[sub.marsh_edge.astype(bool) == flag].point_id.tolist()
            take = rng.choice(len(pool), size=min(n, len(pool)), replace=False) if pool else []
            rows += [pool[i] for i in sorted(take)]
    s = p.set_index("point_id").loc[rows, ["location_id", "lat", "lon"]].reset_index()
    order = rng.permutation(len(s))
    s["chip_id"] = [f"C{k + 1:02d}" for k in order]
    return s.sort_values("chip_id").reset_index(drop=True)[["chip_id", "point_id", "location_id", "lat", "lon"]]


# ------------------------------------------------------------------ chips

def _catalog():
    import planetary_computer as pc
    import pystac_client
    return pystac_client.Client.open(STAC, modifier=pc.sign_inplace)


def _read_window(href: str, lat: float, lon: float, bands=(1, 2, 3), chip_m: float = CHIP_M):
    """Read a chip_m square centred on (lat, lon) from a UTM raster; returns (H, W, 3) uint8 or None."""
    import rasterio
    from pyproj import Transformer
    from rasterio.windows import from_bounds
    with rasterio.open(href) as src:
        x, y = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True).transform(lon, lat)
        h = chip_m / 2
        win = from_bounds(x - h, y - h, x + h, y + h, src.transform)
        arr = src.read(list(bands), window=win, boundless=True, fill_value=0)
    arr = np.moveaxis(arr, 0, -1).astype("uint8")
    if arr.size == 0 or (arr.max(axis=-1) == 0).mean() > 0.05:
        return None
    return arr


def _naip(cat, lat, lon):
    items = list(cat.search(collections=["naip"], intersects={"type": "Point", "coordinates": [lon, lat]},
                            datetime="2018-01-01/2024-12-31").items())
    items.sort(key=lambda i: abs((i.datetime.year + i.datetime.timetuple().tm_yday / 365.0) - 2021.5))
    for it in items:
        arr = _read_window(it.assets["image"].href, lat, lon)
        if arr is not None:
            return arr, "NAIP 1 m", it.datetime.date().isoformat(), it.id
    return None, "NAIP 1 m", "", ""


def _s2(cat, lat, lon):
    items = list(cat.search(collections=["sentinel-2-l2a"], intersects={"type": "Point", "coordinates": [lon, lat]},
                            datetime="2021-05-01/2021-09-30", query={"eo:cloud_cover": {"lt": 20}}).items())
    items.sort(key=lambda i: i.properties.get("eo:cloud_cover", 100))
    for it in items[:8]:
        arr = _read_window(it.assets["visual"].href, lat, lon, chip_m=CHIP_M_S2)
        if arr is not None:
            return arr, "Sentinel-2 L2A 10 m (TCI)", it.datetime.date().isoformat(), it.id
    return None, "Sentinel-2 L2A 10 m (TCI)", "", ""


def _render_chip(arr, chip_id: str, chip_m: float = CHIP_M):
    from PIL import Image, ImageDraw
    img = Image.fromarray(arr).resize((CHIP_PX, CHIP_PX), Image.BILINEAR)
    d = ImageDraw.Draw(img)
    c, half = CHIP_PX / 2, CHIP_PX * (CELL_M / chip_m) / 2
    d.rectangle([c - half, c - half, c + half, c + half], outline=(255, 255, 0), width=1)
    for a, b in (((c - 18, c), (c - 6, c)), ((c + 6, c), (c + 18, c)), ((c, c - 18), (c, c - 6)), ((c, c + 6), (c, c + 18))):
        d.line([a, b], fill=(255, 0, 0), width=2)
    d.rectangle([0, 0, 92, 16], fill=(0, 0, 0))
    d.text((4, 3), f"{chip_id} {int(chip_m)} m", fill=(255, 255, 255))
    return img


def make_chips(sample: pd.DataFrame, reuse: pd.DataFrame | None = None, refetch=lambda src: True) -> pd.DataFrame:
    from PIL import Image
    (RAW / "chips").mkdir(parents=True, exist_ok=True)
    cat = _catalog()
    recs = []
    old = {} if reuse is None else reuse.set_index("chip_id").to_dict("index")
    for r in sample.itertuples(index=False):
        fn = RAW / "chips" / f"{r.chip_id}.png"
        o = old.get(r.chip_id)
        if o is not None and o["ok"] and fn.exists() and not refetch(o["image_source"]):
            recs.append({"chip_id": r.chip_id, **{k: o[k] for k in ("image_source", "image_date", "item_id", "ok")}})
            continue
        arr, src, date, item = (_naip if r.location_id in US else _s2)(cat, r.lat, r.lon)
        if arr is not None:
            Image.fromarray(arr).save(fn)
        recs.append({"chip_id": r.chip_id, "image_source": src, "image_date": date, "item_id": item,
                     "ok": arr is not None})
        print(r.chip_id, r.location_id, src, date, "ok" if arr is not None else "MISSING", flush=True)
    return pd.DataFrame(recs)


def make_sheets(chips: pd.DataFrame) -> list:
    from PIL import Image
    SHEETS.mkdir(parents=True, exist_ok=True)
    ids = chips[chips.ok].chip_id.sort_values().tolist()
    per = SHEET_COLS * SHEET_ROWS
    out = []
    for s in range(0, len(ids), per):
        sheet = Image.new("RGB", (SHEET_COLS * (CHIP_PX + 6), SHEET_ROWS * (CHIP_PX + 6)), (30, 30, 30))
        for k, cid in enumerate(ids[s:s + per]):
            arr = np.asarray(Image.open(RAW / "chips" / f"{cid}.png").convert("RGB"))
            src = chips.set_index("chip_id").at[cid, "image_source"]
            tile = _render_chip(arr, cid, CHIP_M if src.startswith("NAIP") else CHIP_M_S2)
            sheet.paste(tile, ((k % SHEET_COLS) * (CHIP_PX + 6) + 3, (k // SHEET_COLS) * (CHIP_PX + 6) + 3))
        fn = SHEETS / f"sheet_{s // per + 1:02d}.jpg"
        sheet.save(fn, quality=82)
        out.append(fn)
    return out


# ------------------------------------------------------------------ join and score

def wilson(k: int, n: int, z: float = 1.959964) -> tuple:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def score(labels: pd.DataFrame) -> dict:
    """Agreement of the visual marsh-edge call with the WorldCover flag (unclear chips excluded)."""
    clear = labels[labels.label != "unclear"]
    vis = clear.label == "marsh_edge"
    wc = clear[FLAG_COL].astype(bool)
    k, n = int((vis == wc).sum()), int(len(clear))

    def block(sub):
        v = sub.label == "marsh_edge"
        w = sub[FLAG_COL].astype(bool)
        kk, nn = int((v == w).sum()), int(len(sub))
        lo, hi = wilson(kk, nn)
        return {"n": nn, "agree": kk, "agreement": kk / nn if nn else float("nan"), "wilson95": [lo, hi]}

    per = {loc: dict(block(clear[clear.location_id == loc]),
                     n_unclear=int(((labels.location_id == loc) & (labels.label == "unclear")).sum()))
           for loc in sorted(labels.location_id.unique())}
    present = clear.label.isin(["marsh_edge", "marsh_interior"])
    kp = int((present == wc).sum())
    lo, hi = wilson(k, n)
    plo, phi = wilson(kp, n)
    return {
        "rule": "visual marsh edge = label marsh_edge; unclear excluded; Wilson score 95% interval",
        "n_sampled": int(len(labels)), "n_unclear": int((labels.label == "unclear").sum()),
        "overall": {"n": n, "agree": k, "agreement": k / n if n else float("nan"), "wilson95": [lo, hi]},
        "table_2x2": {"wc_edge_vis_edge": int((wc & vis).sum()), "wc_edge_vis_not": int((wc & ~vis).sum()),
                      "wc_not_vis_edge": int((~wc & vis).sum()), "wc_not_vis_not": int((~wc & ~vis).sum())},
        "precision_wc_edge": (int((wc & vis).sum()) / int(wc.sum())) if int(wc.sum()) else float("nan"),
        "secondary_marsh_present": {"agree": kp, "n": n, "agreement": kp / n if n else float("nan"),
                                    "wilson95": [plo, phi]},
        "per_location": per,
    }


def join() -> dict:
    sample = pd.read_csv(OUT / "sample.csv")
    chips = pd.read_csv(OUT / "chips.csv")
    lab = pd.read_csv(OUT / "labels_input.csv", dtype=str)
    bad = set(lab.label) - set(LABELS) | set(lab.confidence) - set(CONFIDENCE)
    if bad:
        raise SystemExit(f"labels_input.csv has values outside the vocabulary: {sorted(bad)}")
    pts = pd.read_csv(POINTS)[["point_id", "marsh_edge"]].rename(columns={"marsh_edge": FLAG_COL})
    out = (sample.merge(chips[["chip_id", "image_source", "image_date"]], on="chip_id")
           .merge(lab[["chip_id", "label", "confidence", "reason"]], on="chip_id")
           .merge(pts, on="point_id"))
    vis = out.label == "marsh_edge"
    out["agree"] = np.where(out.label == "unclear", "", np.where(vis == out[FLAG_COL].astype(bool),
                                                                 "yes", "no"))
    out = out[["point_id", "chip_id", "location_id", "image_source", "image_date", "label", "confidence", "reason",
               FLAG_COL, "agree"]].sort_values(["location_id", "point_id"])
    out.to_csv(OUT / "labels.csv", index=False)
    res = score(out)
    (OUT / "agreement.json").write_text(json.dumps(res, indent=2) + "\n")
    write_sums()
    return res


def write_sums():
    files = sorted(p for p in OUT.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt")
    files += sorted(SHEETS.glob("*.jpg"))
    lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}" for p in files]
    (OUT / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["sample", "chips", "join"])
    ap.add_argument("--inventory", choices=("worldcover", "tidal_marsh"), default="worldcover")
    a = ap.parse_args(argv)
    use_inventory(a.inventory)
    OUT.mkdir(parents=True, exist_ok=True)
    if a.step == "sample":
        s = draw_sample()
        s.to_csv(OUT / "sample.csv", index=False)
        print(s.groupby("location_id").size().to_string())
    elif a.step == "chips":
        s = pd.read_csv(OUT / "sample.csv")
        prev = pd.read_csv(OUT / "chips.csv") if (OUT / "chips.csv").exists() else None
        c = make_chips(s, prev, refetch=lambda src: src.startswith("Sentinel"))
        c.to_csv(OUT / "chips.csv", index=False)
        for f in make_sheets(c):
            print(f.relative_to(ROOT), f.stat().st_size)
    else:
        print(json.dumps(join(), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
