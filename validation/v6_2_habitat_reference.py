"""HQ-1.0 reference builder: spatial split and independent reference labels for the V6.2 habitat qualification.

Protocol: docs/V6_2_HABITAT_EVALUATION_PROTOCOL.md (frozen in results/v6_2_habitat_eval/protocol_freeze.txt).
This script refuses to fetch any reference label unless that freeze verifies.

Steps:
1. Spatial split (protocol section 5) of the 259 points in data/external/map_points_v6_1_tm/points_inputs.csv into
   development, evaluation and guard points -> results/v6_2_habitat_eval/split.csv (2 km blocks ranked by hash within
   each location, first third development; evaluation points closer than 500 m to a development point are guard).
2. R1 (US locations): USFWS National Wetlands Inventory polygons, per point cell plus a 30 m pad, read from the NWI
   state geodatabase downloads (deviation DV-1 in docs/V6_2_HABITAT_QUALITY_REPORT.md: the map service failed on
   every geometry query); labels REF_EDGE / REF_MARSH_NO_EDGE / REF_NOT_MARSH / REF_UNAVAILABLE (section 4).
3. R2 (all six locations): OpenStreetMap natural=wetland + wetland=saltmarsh polygons via the Overpass mirror
   overpass.private.coffee, or maps.mail.ru when it fails (deviation DV-2); saltmarsh share of each cell and the
   location usability rule (>= 1 ha within the radius).
4. --set development writes reference_dev.csv (data/external/map_points_v6_2_reference/). --set evaluation runs only
   after the rule freeze (results/v6_2_habitat_eval/rules_freeze.txt) verifies, writes reference_eval.csv once and
   records its SHA-256 in results/v6_2_habitat_eval/reference_eval_digest.txt. Guard points get no label. Only counts
   are printed for the evaluation set.
5. Section 9: R1 on a seeded sample of 200 Louisiana in-scope ESI 10A cells (cell = 100 m square centred on the cell's
   lat/lon in its UTM zone; an approximation of the NAIP cell) -> louisiana_nwi_sample.csv. Texas is never queried.

Raw responses are cached in data/raw/v6_2_habitat_reference/ (Git-ignored).
Usage: python -m validation.v6_2_habitat_reference --set {split,development,evaluation,louisiana}
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from pyproj import Transformer
from shapely.geometry import LineString, Polygon, box, shape
from shapely.ops import polygonize, unary_union

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.shoreline_remediation.integrity import file_sha256  # noqa: E402

PROTOCOL = ROOT / "docs" / "V6_2_HABITAT_EVALUATION_PROTOCOL.md"
EVAL_DIR = ROOT / "results" / "v6_2_habitat_eval"
FREEZE = EVAL_DIR / "protocol_freeze.txt"
POINTS = ROOT / "data" / "external" / "map_points_v6_1_tm" / "points_inputs.csv"
OUT = ROOT / "data" / "external" / "map_points_v6_2_reference"
RAW = ROOT / "data" / "raw" / "v6_2_habitat_reference"
LA_SITES = ROOT / "data" / "demo" / "p5_sites.csv"

CELL, BLOCK, GUARD_M, PAD = 100.0, 2000.0, 500.0, 30.0
RULES_FREEZE = EVAL_DIR / "rules_freeze.txt"
US = ("GB-1.0", "INTL-B120-RAMISLAND", "INTL-FLORIDA-WILDHARBOR")
NWI_DIR = RAW / "nwi_state"          # DV-1: USFWS NWI state geodatabases (MS, AL, MA, LA), unzipped
NWI_STATES = {"GB-1.0": ("MS", "AL"), "INTL-B120-RAMISLAND": ("MA",), "INTL-FLORIDA-WILDHARBOR": ("MA",)}
# DV-2: mirrors tried in order; the first answer that parses as Overpass JSON is used and its mirror recorded
OVERPASS_URLS = ("https://overpass.private.coffee/api/interpreter",
                 "https://maps.mail.ru/osm/tools/overpass/api/interpreter")
MARSH_PREFIX = ("E2EM",)
EXCLUDED_MODIFIERS = set("hfsxr")      # diked/impounded, farmed, spoil, excavated, artificial
TIDAL_PREFIX = ("E1", "M1", "M2", "E2UB", "E2US", "E2AB", "E2RF", "E2RS", "R1")
CONTACT_M = 5.0
VARIANTS = {"": (0.10, 0.05), "_strict": (0.25, 0.10), "_lenient": (0.05, 0.05)}   # (marsh_min, tidal_min)
OSM_MARSH_MIN, OSM_USABLE_HA = 0.10, 1.0
LA_N, LA_SEED = 200, 20261209
LOC_RADIUS = {"GB-1.0": 5000, "GV-1.0": 5000, "INTL-B120-RAMISLAND": 3000, "INTL-FLORIDA-WILDHARBOR": 3000,
              "INTL-AMOCO-ILEGRANDE": 4000, "INTL-HEBEI-TAEAN": 10000}
UA = {"User-Agent": "shoreline-remediation-research/1.0"}


# ---------------------------------------------------------------- freeze and split

def verify_protocol_freeze() -> str:
    """The recorded LF-normalised SHA-256 of the protocol must match the file now."""
    if not FREEZE.exists():
        sys.exit(f"Refusing: {FREEZE.relative_to(ROOT)} is missing; freeze the protocol before fetching references.")
    rec = dict(line.split(": ", 1) for line in FREEZE.read_text().splitlines() if ": " in line)
    now = file_sha256(PROTOCOL, policy="portable-text-v1")
    if rec.get("sha256") != now:
        sys.exit(f"Refusing: protocol digest {now} does not match the freeze record {rec.get('sha256')}.")
    return now


def block_hash(location_id: str, bx: int, by: int) -> str:
    return hashlib.sha256(f"{location_id}|{bx}|{by}|HQ-1.0".encode()).hexdigest()


def make_split(points: pd.DataFrame) -> pd.DataFrame:
    """Protocol section 5: per location, blocks ranked by hash; the first ceil(n/3) are development; evaluation points
    closer than GUARD_M to a development point become guard."""
    d = points[["point_id", "location_id", "ix", "iy"]].copy()
    d["cx"], d["cy"] = d.ix * CELL + CELL / 2, d.iy * CELL + CELL / 2
    d["bx"], d["by"] = (d.cx // BLOCK).astype(int), (d.cy // BLOCK).astype(int)
    d["block"] = d.bx.astype(str) + "_" + d.by.astype(str)
    d["set"] = "evaluation"
    for loc, g in d.groupby("location_id"):
        blocks = sorted({(int(r.bx), int(r.by)) for r in g.itertuples()}, key=lambda b: block_hash(loc, *b))
        dev = set(blocks[:int(np.ceil(len(blocks) / 3))])
        d.loc[g.index[[(int(r.bx), int(r.by)) in dev for r in g.itertuples()]], "set"] = "development"
    for loc, g in d.groupby("location_id"):
        dv = g[g.set == "development"][["cx", "cy"]].to_numpy()
        if len(dv):
            for i, r in g[g.set == "evaluation"].iterrows():
                if np.min(np.hypot(dv[:, 0] - r.cx, dv[:, 1] - r.cy)) < GUARD_M:
                    d.at[i, "set"] = "guard"
    return d[["point_id", "location_id", "block", "set"]]


def cell_box(p) -> tuple:
    x0, y0 = float(p.ix) * CELL, float(p.iy) * CELL
    return box(x0, y0, x0 + CELL, y0 + CELL), p.crs


# ---------------------------------------------------------------- HTTP

def _get(url: str, params: dict | None = None, data: bytes | None = None, tries: int = 3, timeout: int = 90) -> bytes:
    full = url + ("?" + urllib.parse.urlencode(params) if params else "")
    err = None
    for k in range(tries):
        try:
            req = urllib.request.Request(full, data=data, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001 - network errors of every kind are retried and then reported
            err = e
            time.sleep(3 * (k + 1))
    raise RuntimeError(f"{type(err).__name__}: {err}")


# ---------------------------------------------------------------- R1: NWI

def _nwi_layer(state: str) -> tuple[Path, str]:
    gdb = NWI_DIR / f"unz_{state}" / f"{state}_geodatabase_wetlands.gdb"
    if not gdb.exists():
        raise RuntimeError(f"NWI state geodatabase missing: {gdb.relative_to(ROOT)} (download and unzip it; see DV-1)")
    import pyogrio
    names = [n for n, _ in pyogrio.list_layers(gdb) if n.lower() == f"{state.lower()}_wetlands"]
    if len(names) != 1:
        raise RuntimeError(f"NWI layer {state}_wetlands not found in {gdb.name}")
    return gdb, names[0]


def nwi_polygons(cell, crs: str, cache: Path, states: tuple) -> list:
    """[(ATTRIBUTE, shapely geometry in crs)] for NWI polygons intersecting the cell plus PAD (deviation DV-1: read from
    the USFWS NWI state geodatabases, not the map service, whose geometry queries failed)."""
    if not cache.exists():
        import geopandas as gpd
        import pyogrio
        area = gpd.GeoSeries([cell.buffer(PAD)], crs=crs)
        frames = []
        for st in states:
            gdb, layer = _nwi_layer(st)
            nwi_crs = pyogrio.read_info(gdb, layer=layer)["crs"]
            bb = tuple(area.to_crs(nwi_crs).total_bounds)
            g = pyogrio.read_dataframe(gdb, layer=layer, bbox=bb, columns=["ATTRIBUTE"])
            if len(g):
                g = g.to_crs(crs)
                g["geometry"] = g.geometry.make_valid().clip_by_rect(*cell.buffer(PAD).bounds)
                frames.append(g[~g.geometry.is_empty])
        gj = {"type": "FeatureCollection", "features": [], "states": list(states)}
        for g in frames:
            gj["features"] += json.loads(g.to_json())["features"]
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(gj))
    gj = json.loads(cache.read_text())
    out = []
    for f in gj.get("features", []):
        if f.get("geometry"):
            g = shape(f["geometry"])
            if not g.is_valid:
                g = g.buffer(0)
            out.append(((f.get("properties") or {}).get("ATTRIBUTE") or "", g))
    return out


def nwi_class(attribute: str) -> str:
    """'marsh', 'tidal' or 'other' for one NWI ATTRIBUTE (protocol section 4, R1 code mapping)."""
    first = (attribute or "").split("/")[0].strip()
    if first.startswith(MARSH_PREFIX):
        return "other" if EXCLUDED_MODIFIERS & set(c for c in first if c.islower()) else "marsh"
    if first.startswith(TIDAL_PREFIX):
        return "tidal"
    return "other"


def nwi_label(cell, polys: list) -> dict:
    area = cell.area
    parts = {k: unary_union([g for a, g in polys if nwi_class(a) == k] or [Polygon()]).intersection(cell)
             for k in ("marsh", "tidal", "other")}
    anyw = unary_union([g for _, g in polys] or [Polygon()]).intersection(cell)
    ms, ts = parts["marsh"].area / area, parts["tidal"].area / area
    other = max(0.0, anyw.area / area - ms - ts)
    unmapped = max(0.0, 1.0 - anyw.area / area)
    contact = (not parts["marsh"].is_empty and not parts["tidal"].is_empty
               and parts["marsh"].distance(parts["tidal"]) <= CONTACT_M)
    out = {"ref_marsh_share": round(ms, 4), "ref_tidal_share": round(ts, 4), "ref_other_wetland_share": round(other, 4),
           "ref_unmapped_share": round(unmapped, 4), "ref_contact": bool(contact),
           "nwi_codes": " ".join(sorted({a for a, g in polys if not g.intersection(cell).is_empty}))}
    for suffix, (m_min, t_min) in VARIANTS.items():
        if ms >= m_min and ts >= t_min and contact:
            out["ref_label" + suffix] = "REF_EDGE"
        elif ms >= m_min:
            out["ref_label" + suffix] = "REF_MARSH_NO_EDGE"
        else:
            out["ref_label" + suffix] = "REF_NOT_MARSH"
    out["ref_not_marsh_type"] = "" if out["ref_label"] != "REF_NOT_MARSH" else max(
        (("unmapped", unmapped), ("tidal_open_or_unvegetated", ts), ("other_wetland", other)), key=lambda t: t[1])[0]
    return out


# ---------------------------------------------------------------- R2: OSM

def osm_saltmarsh(location_id: str, lat: float, lon: float, radius: float, crs: str):
    cache = RAW / "osm" / f"{location_id}.json"
    if cache.exists():
        data = json.loads(cache.read_text())
    else:
        r = radius + 600
        q = (f'[out:json][timeout:120];(way["natural"="wetland"]["wetland"="saltmarsh"](around:{r},{lat},{lon});'
             f'relation["natural"="wetland"]["wetland"="saltmarsh"](around:{r},{lat},{lon}););out geom;')
        data, errors = None, []
        for url in OVERPASS_URLS:
            try:
                data = json.loads(_get(url, data=urllib.parse.urlencode({"data": q}).encode(), timeout=180))
                data["mirror"] = url
                break
            except (RuntimeError, ValueError) as e:
                errors.append(f"{url.split('/')[2]}: {type(e).__name__}")
        if data is None:
            raise RuntimeError("Overpass unavailable: " + "; ".join(errors))
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(data))
    tr = Transformer.from_crs("EPSG:4326", crs, always_xy=True)

    def line(geom):
        return LineString([tr.transform(n["lon"], n["lat"]) for n in geom]) if len(geom) >= 2 else None

    polys = []
    for el in data.get("elements", []):
        if el["type"] == "way" and el.get("geometry"):
            ln = line(el["geometry"])
            if ln is not None and ln.is_closed and len(ln.coords) >= 4:
                polys.append(Polygon(ln.coords).buffer(0))
        elif el["type"] == "relation":
            outer = [line(m["geometry"]) for m in el.get("members", []) if m.get("role") == "outer" and m.get("geometry")]
            inner = [line(m["geometry"]) for m in el.get("members", []) if m.get("role") == "inner" and m.get("geometry")]
            o = unary_union(list(polygonize([g for g in outer if g is not None])))
            i = unary_union(list(polygonize([g for g in inner if g is not None])))
            if not o.is_empty:
                polys.append(o.difference(i).buffer(0) if not i.is_empty else o.buffer(0))
    return unary_union(polys) if polys else Polygon(), len(data.get("elements", []))


# ---------------------------------------------------------------- main

def verify_rules_freeze() -> None:
    """Protocol section 6 step 3: every digest in rules_freeze.txt must match the file now."""
    if not RULES_FREEZE.exists():
        sys.exit(f"Refusing: {RULES_FREEZE.relative_to(ROOT)} is missing; freeze the rules before evaluation labels.")
    for line in RULES_FREEZE.read_text().splitlines():
        if line.startswith("file "):
            _, rel, digest = line.split()
            policy = "raw-bytes" if rel.endswith(".csv") else "portable-text-v1"
            if file_sha256(ROOT / rel, policy=policy) != digest:
                sys.exit(f"Refusing: {rel} changed after the rule freeze.")


def label_points(pts: pd.DataFrame, split: pd.DataFrame, which: str, use_osm: bool = True) -> pd.DataFrame:
    labelled = pts.merge(split, on=["point_id", "location_id"])
    labelled = labelled[labelled.set == which]
    rows = []
    for p in labelled.itertuples():
        cell, crs = cell_box(p)
        r = {"point_id": p.point_id, "location_id": p.location_id, "set": p.set, "block": p.block}
        if p.location_id in US:
            try:
                r.update(nwi_label(cell, nwi_polygons(cell, crs, RAW / "nwi" / f"{p.point_id}.json", NWI_STATES[p.location_id])))
            except RuntimeError as e:
                r.update({"ref_label": "REF_UNAVAILABLE", "ref_error": str(e)[:200]})
        else:
            r["ref_label"] = "REF_NOT_ASSESSED_NON_US"
        rows.append(r)
    ref = pd.DataFrame(rows)
    osm_rows = []
    if use_osm:
        for loc, g in labelled[~labelled.location_id.isin(US)].groupby("location_id"):
            crs = g.crs.iloc[0]
            centre = pts[pts.location_id == loc][["lat", "lon"]].mean()
            try:
                marsh, n_el = osm_saltmarsh(loc, float(centre.lat), float(centre.lon), LOC_RADIUS[loc], crs)
                usable = marsh.area / 1e4 >= OSM_USABLE_HA
                for p in g.itertuples():
                    cell, _ = cell_box(p)
                    share = marsh.intersection(cell).area / cell.area
                    osm_rows.append({"point_id": p.point_id, "ref2_usable": usable,
                                     "ref2_saltmarsh_share": round(share, 4) if usable else np.nan,
                                     "ref2_marsh_present": bool(share >= OSM_MARSH_MIN) if usable else np.nan})
            except RuntimeError as e:
                for p in g.itertuples():
                    osm_rows.append({"point_id": p.point_id, "ref2_usable": False, "ref2_error": str(e)[:200]})
    if osm_rows:
        ref = ref.merge(pd.DataFrame(osm_rows), on="point_id", how="left")
    return ref


def osm_coverage(pts: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for loc, g in pts[~pts.location_id.isin(US)].groupby("location_id"):
        try:
            marsh, n_el = osm_saltmarsh(loc, float(g.lat.mean()), float(g.lon.mean()), LOC_RADIUS[loc], g.crs.iloc[0])
            rows.append({"location_id": loc, "osm_elements": n_el, "osm_saltmarsh_ha": round(marsh.area / 1e4, 2),
                         "r2_usable": marsh.area / 1e4 >= OSM_USABLE_HA, "retrieved_utc": time.strftime("%Y-%m-%d"),
                         "osm_error": ""})
        except RuntimeError as e:
            rows.append({"location_id": loc, "osm_elements": 0, "osm_saltmarsh_ha": np.nan, "r2_usable": False,
                         "retrieved_utc": time.strftime("%Y-%m-%d"), "osm_error": str(e)[:200]})
    return pd.DataFrame(rows)


def louisiana_sample() -> pd.DataFrame:
    la = pd.read_csv(LA_SITES, usecols=["cell", "lat", "lon", "basin", "esi_main", "status"])
    la = la[(la.status == "in_scope") & la.esi_main.astype(str).str.upper().str.startswith("10A")]
    la = la.sample(n=min(LA_N, len(la)), random_state=LA_SEED)
    out = []
    for c in la.itertuples():
        zone = int((c.lon + 180) // 6) + 1
        crs = f"EPSG:{32600 + zone}"
        x, y = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform(c.lon, c.lat)
        cell = box(x - CELL / 2, y - CELL / 2, x + CELL / 2, y + CELL / 2)
        r = {"cell": c.cell, "basin": c.basin, "crs": crs}
        try:
            r.update(nwi_label(cell, nwi_polygons(cell, crs, RAW / "nwi_louisiana" / f"{c.cell}.json", ("LA",))))
        except RuntimeError as e:
            r.update({"ref_label": "REF_UNAVAILABLE", "ref_error": str(e)[:200]})
        out.append(r)
    return pd.DataFrame(out)


def write_sums() -> None:
    sums = [f"{file_sha256(p, policy='raw-bytes')}  {p.name}" for p in sorted(OUT.glob("*.csv"))]
    (OUT / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, choices=["split", "development", "evaluation", "louisiana"])
    a = ap.parse_args()
    pts = pd.read_csv(POINTS, dtype={"point_id": str, "location_id": str, "cell_id": str})
    split_path = EVAL_DIR / "split.csv"
    if a.set == "split":
        if split_path.exists():
            sys.exit("Refusing: split.csv exists; the split is made once.")
        EVAL_DIR.mkdir(parents=True, exist_ok=True)
        split = make_split(pts)
        split.to_csv(split_path, index=False)
        print(split.groupby(["location_id", "set"]).size().unstack(fill_value=0).to_string())
        return
    digest = verify_protocol_freeze()
    print("protocol freeze verified:", digest[:16])
    split = pd.read_csv(split_path, dtype={"point_id": str, "location_id": str})
    OUT.mkdir(parents=True, exist_ok=True)
    if a.set == "development":
        ref = label_points(pts, split, "development")
        ref.to_csv(OUT / "reference_dev.csv", index=False)
        osm_coverage(pts).to_csv(OUT / "osm_location_coverage.csv", index=False)
        print("development labels written:", len(ref))
    elif a.set == "louisiana":
        la = louisiana_sample()
        la.to_csv(OUT / "louisiana_nwi_sample.csv", index=False)
        print("Louisiana sample labels:", la.ref_label.value_counts().to_dict())
    else:
        verify_rules_freeze()
        rec = EVAL_DIR / "reference_eval_digest.txt"
        if rec.exists():
            sys.exit("Refusing: reference_eval.csv was already created (digest recorded); one build only.")
        ref = label_points(pts, split, "evaluation")
        ref.to_csv(OUT / "reference_eval.csv", index=False)
        d = file_sha256(OUT / "reference_eval.csv", policy="raw-bytes")
        rec.write_text(f"file: data/external/map_points_v6_2_reference/reference_eval.csv\nsha256: {d}\n"
                       f"created: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\nprotocol_sha256: {digest}\n")
        avail = ~ref.ref_label.isin(["REF_UNAVAILABLE", "REF_NOT_ASSESSED_NON_US"])
        print("evaluation labels written (availability counts only):",
              ref.assign(available=avail).groupby("location_id").available.agg(["size", "sum"]).to_dict())
    write_sums()


if __name__ == "__main__":
    main()
