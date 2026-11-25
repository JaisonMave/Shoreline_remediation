"""Fetch and verify the Grand Bay NERR GPS marsh-shoreline files for protocol GB-1.0 (docs/GRAND_BAY_GPS_PROTOCOL.md).

Source : USGS data release doi:10.5066/P9W8TNQM (Terrano and others, 2021), edition 1.0
         https://coastal.er.usgs.gov/data-release/doi-P9W8TNQM/
         Shorelines_GPS_2013_2020.zip           GPS-derived marsh shorelines (polylines, NAD83 UTM 16N), the observations
         GPS_pts_with_near_dist_2013_2020.zip   GPS points with Site_Code and Date; used only for line-to-site assignment
         Site_descriptions.zip                  2021 plot descriptions; only the non-coordinate CSV is extracted
         Terms: "The U.S. Geological Survey requests to be acknowledged as originator of the data in future products or
         derivative research" (metadata Use_Constraints). Access constraints: none. Fees: none.
Habitat: USFWS National Wetlands Inventory MapServer layer 0, polygons whose ATTRIBUTE begins with E2EM, over the
         publisher's bounding box (padded), returned in EPSG:26916 (protocol sections 4-5). Fetched with --nwi.

Raw zips stay in data/raw/grand_bay_gps/ (gitignored) and are verified by SHA-256 on every run. The metadata extracts written
here contain no coordinate, geometry, distance, elevation or NEAR_DIST value.

Run    : python scripts/fetch_grand_bay_gps.py          (download if missing, verify, write metadata extracts)
         python scripts/fetch_grand_bay_gps.py --nwi    (also query NWI E2EM polygons; done after the GB-1.0 freeze)
Writes : data/external/grand_bay_gps/{line_records.csv, point_site_dates.csv, site_descriptions.csv}
         and with --nwi nwi_e2em_grand_bay.json. SOURCE.md there is written by hand.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import io
import json
import sys
import urllib.parse
import urllib.request
import zipfile
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.fetch_ma_shoreline_change import read_dbf  # noqa: E402

RAW = ROOT / "data" / "raw" / "grand_bay_gps"
OUT = ROOT / "data" / "external" / "grand_bay_gps"
BASE = "https://coastal.er.usgs.gov/data-release/doi-P9W8TNQM/data/"
# file -> (bytes, SHA-256) recorded at first retrieval, 25 Nov 2026 (data/raw/grand_bay_gps/retrieval_log.json)
FILES = {"Shorelines_GPS_2013_2020.zip": (228058, "e4ada4c30675e2ff51e4a3612e56cfad3cedfb472bae0127adc95a792fd5161d"),
         "GPS_pts_with_near_dist_2013_2020.zip": (292469, "74629384985feb3fbc43be5ac9b344af7a82b31d59c86a888ff6e036b81260ad"),
         "Site_descriptions.zip": (18934, "1864e659c176297904bcea0e681fa306455ec56283c48f313894f9a1c066fd4d")}
LINES = ("Shorelines_GPS_2013_2020.zip", "Shorelines_GPS_2013_2020")
POINTS = ("GPS_pts_with_near_dist_2013_2020.zip", "GPS_pts_with_near_dist_2013_2020")
NWI_URL = "https://fwspublicservices.wim.usgs.gov/wetlandsmapservice/rest/services/Wetlands/MapServer/0/query"
UA = {"User-Agent": "shoreline-remediation-research/1.0"}
# Publisher bounding box of the GPS lines (metadata Spatial_Domain), padded by NWI_PAD_DEG on each side.
BBOX = (-88.471897, 30.321685, -88.391891, 30.387815)
NWI_PAD_DEG = 0.005
LINE_FIELDS = ("Id", "Date_", "Year", "Accuracy", "Source", "Notes", "Type")   # never Shape_Leng or geometry
POINT_FIELDS = ("Site_Code", "Date")                                           # never Northing/Easting/Elevation/NEAR_DIST
SITE_DESC_FIELDS = ("Date", "Site", "Plot", "Species 1", "Percent cover 1", "Species 2", "Percent cover 2", "Scarp/slope",
                    "Nearshore vegetation present", "Vegetation notes", "Tidal wrack present", "Shoreline sediment type")


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fetch(name: str) -> bytes:
    """Download once into RAW if missing; always verify size, SHA-256 and ZIP CRCs before use."""
    p = RAW / name
    if not p.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(BASE + name, headers=UA), timeout=300) as r:
            p.write_bytes(r.read())
    b = p.read_bytes()
    size, digest = FILES[name]
    if len(b) != size or sha256(b) != digest:
        raise SystemExit(f"{p}: {len(b)} bytes, SHA-256 {sha256(b)}; recorded {size} bytes, {digest}. Not used")
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        bad = z.testzip()
    if bad:
        raise SystemExit(f"{p}: CRC failure in member {bad}")
    return b


def member(zbytes: bytes, name: str) -> bytes:
    with zipfile.ZipFile(io.BytesIO(zbytes)) as z:
        return z.read(name)


def iso_from_date_(s: str) -> str:
    """'MM/DD/YYYY 3:00:00 PM' -> 'YYYY-MM-DD'. The time is a publisher placeholder and is dropped."""
    return datetime.strptime(s.split()[0], "%m/%d/%Y").date().isoformat()


def iso_from_yyyymmdd(s: str) -> str:
    v = str(int(float(s)))
    return f"{v[:4]}-{v[4:6]}-{v[6:8]}"


def line_records(zbytes: bytes) -> list[dict]:
    rows = read_dbf(member(zbytes, LINES[1] + ".dbf"))
    out = []
    for i, r in enumerate(rows):
        rec = {"record_index": i, **{k: r[k] for k in LINE_FIELDS}}
        rec["date"] = iso_from_date_(r["Date_"])
        out.append(rec)
    return out


def point_site_dates(zbytes: bytes) -> list[dict]:
    rows = read_dbf(member(zbytes, POINTS[1] + ".dbf"))
    c = collections.Counter((r["Site_Code"], iso_from_yyyymmdd(r["Date"])) for r in rows)
    return [{"site": s, "date": d, "n_points": n} for (s, d), n in sorted(c.items())]


def site_descriptions(zbytes: bytes) -> list[dict]:
    text = member(zbytes, "Site_descriptions.csv").decode("utf-8-sig", errors="replace")
    return [{k: (r.get(k) or "").strip() for k in SITE_DESC_FIELDS} for r in csv.DictReader(io.StringIO(text))]


def nwi_e2em() -> dict:
    """E2EM polygons over the padded publisher bounding box, as Esri JSON rings in EPSG:26916 (UTM 16N metres). Paginated."""
    w, s, e, n = BBOX
    q = {"geometry": f"{w - NWI_PAD_DEG},{s - NWI_PAD_DEG},{e + NWI_PAD_DEG},{n + NWI_PAD_DEG}",
         "geometryType": "esriGeometryEnvelope", "inSR": "4326", "spatialRel": "esriSpatialRelIntersects",
         "where": "ATTRIBUTE LIKE 'E2EM%'", "outFields": "ATTRIBUTE,WETLAND_TYPE", "returnGeometry": "true",
         "outSR": "26916", "f": "json", "orderByFields": "OBJECTID"}
    feats, offset = [], 0
    while True:
        qq = {**q, "resultOffset": offset}
        with urllib.request.urlopen(urllib.request.Request(NWI_URL + "?" + urllib.parse.urlencode(qq), headers=UA),
                                    timeout=300) as r:
            d = json.loads(r.read().decode())
        if "error" in d:
            raise SystemExit(f"NWI query failed: {d['error']}")
        page = d.get("features", [])
        feats.extend({"attributes": f["attributes"], "rings": f["geometry"]["rings"]} for f in page)
        if not d.get("exceededTransferLimit") or not page:
            break
        offset += len(page)
    return {"query": q, "retrieved": date.today().isoformat(), "url": NWI_URL, "n_features": len(feats), "features": feats}


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--nwi", action="store_true", help="also query NWI E2EM polygons (after the GB-1.0 freeze)")
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    lines, points, sites = (fetch(n) for n in FILES)
    write_csv(OUT / "line_records.csv", line_records(lines))
    write_csv(OUT / "point_site_dates.csv", point_site_dates(points))
    write_csv(OUT / "site_descriptions.csv", site_descriptions(sites))
    print(f"verified {len(FILES)} zips; wrote metadata extracts to {OUT.relative_to(ROOT)}")
    if a.nwi:
        rec = nwi_e2em()
        (OUT / "nwi_e2em_grand_bay.json").write_text(json.dumps(rec), encoding="utf-8")
        print(f"NWI E2EM polygons: {rec['n_features']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
