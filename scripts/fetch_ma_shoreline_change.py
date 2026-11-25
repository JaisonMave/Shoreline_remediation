"""Fetch and extract the Massachusetts Shoreline Change Project (Buzzards Bay) data for protocol IV-2 (feature-proxy class P).

Source : USGS Open-File Report 2012-1183 (2013 update; DSAS v4.3), https://pubs.usgs.gov/of/2012/1183/
         BuzzardsBay_intersects_LTw.zip (one point per transect x shoreline date; along-transect Distance, m, offshore baseline)
         BuzzardsBay_shorelines.zip     (shoreline features: Source, Date_, Uncy +/- m)
         Licence: "Public domain data from the U.S. Government are freely redistributable with proper metadata and source
         attribution" (dataset metadata, Use_Constraints). Please acknowledge USGS and Massachusetts CZM.
Habitat: USFWS National Wetlands Inventory MapServer layer 0, polygons whose ATTRIBUTE begins with E2EM (estuarine
         intertidal emergent = salt marsh), queried per site bounding box (protocol Addendum A).

Raw zips are kept locally in data/raw/ma_shoreline_change/ (gitignored, verified by SHA-256). The committed extract holds only
the transects within SITE_RADIUS_M of the four site centres, with every original field kept.

Run    : python scripts/fetch_ma_shoreline_change.py            (downloads if missing; re-queries NWI with --refresh-nwi)
         python scripts/fetch_ma_shoreline_change.py --later-editions
                  (IV-2.1: USGS FGDC metadata of the 2013-2014 and 2018 lidar shorelines, and the shoreline years present at
                   each site in the MassCZM Shoreline Change service; metadata and years only, no positions)
Writes : data/external/ma_shoreline_change/{site_intersects.csv, shoreline_dates.csv, site_transect_rates.csv,
         nwi_e2em_<site>.json}; with --later-editions {later_editions.csv, site_edition_coverage.csv};
         SOURCE.md there is written by hand
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import struct
import sys
import urllib.parse
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "ma_shoreline_change"
OUT = ROOT / "data" / "external" / "ma_shoreline_change"
BASE = "https://pubs.usgs.gov/of/2012/1183/data/BuzzardsBay/"
FILES = {"BuzzardsBay_intersects_LTw.zip": "5a959d6d54e358232cf9480f58b97f40cce4a1ba02b017140d84a2a7a1a25255",
         "BuzzardsBay_shorelines.zip": "ffaf8d7e4c0403e3d692c46ff3f55bc655a951ee85d6f105e088e84d2d3b2fcd",
         "BuzzardsBay_transects_rates_LTw.zip": "207ca3b62ed29a04b9c8422ccdb0196259f9e4b17e1b383f2c5017138b368376"}
NWI_URL = "https://fwspublicservices.wim.usgs.gov/wetlandsmapservice/rest/services/Wetlands/MapServer/0/query"
UA = {"User-Agent": "shoreline-remediation-research/1.0"}
SITE_RADIUS_M = 1000.0          # protocol Addendum A
NWI_BOX_DEG = 0.02              # half-width of the NWI query box around each centre (covers the 1,000 m radius)

# Protocol Addendum A: site centres and their sources (lat, lon in WGS84 degrees).
SITES = {
    "WILD_HARBOR": {"name": "Wild Harbor River marsh, North Falmouth", "spill": "barge Florida", "spill_date": "1969-09-16",
                    "class": "D2-proxy", "lat": 41.634972, "lon": -70.644028,
                    "point_source": "MassDEP Buzzards Bay Geographic Response Plan site BB-30 (41°38'05.9\"N 70°38'38.5\"W)"},
    "LEISURE_SHORES": {"name": "Leisure Shores, Mattapoisett", "spill": "Bouchard B-120", "spill_date": "2003-04-27",
                       "class": "S1-proxy", "lat": 41.62926, "lon": -70.8214,
                       "point_source": "Brandt Cove Marina, formerly Leisure Shores Marina (PredictWind listing); low confidence"},
    "LONG_ISLAND": {"name": "Long Island, Fairhaven", "spill": "Bouchard B-120", "spill_date": "2003-04-27",
                    "class": "S1-proxy", "lat": 41.5973, "lon": -70.8453,
                    "point_source": "GNIS feature 614839 via HometownLocator"},
    "RAM_ISLAND": {"name": "Ram Island, Mattapoisett", "spill": "Bouchard B-120", "spill_date": "2003-04-27",
                   "class": "T1-proxy", "lat": 41.6181611, "lon": -70.8022568,
                   "point_source": "GNIS feature 614860 via HometownLocator"},
}


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fetch_zip(name: str) -> bytes:
    p = RAW / name
    if not p.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(BASE + name, headers=UA), timeout=300) as r:
            p.write_bytes(r.read())
    b = p.read_bytes()
    if sha256(b) != FILES[name]:
        raise SystemExit(f"{p}: SHA-256 {sha256(b)} differs from the recorded {FILES[name]}; not used")
    return b


def read_dbf(raw: bytes) -> list[dict]:
    """Minimal dBASE III reader (C, N, F, D, L fields). Deleted records are skipped. Values are returned as stripped strings."""
    n, hlen, rlen = struct.unpack("<xxxxIHH", raw[:12])
    fields, off = [], 32
    while raw[off] != 0x0D:
        name = raw[off:off + 11].split(b"\x00")[0].decode("ascii")
        fields.append((name, chr(raw[off + 11]), raw[off + 16]))
        off += 32
    rows = []
    for i in range(n):
        rec = raw[hlen + i * rlen: hlen + (i + 1) * rlen]
        if rec[:1] == b"*":
            continue
        pos, row = 1, {}
        for name, _typ, size in fields:
            row[name] = rec[pos:pos + size].decode("latin-1").strip()
            pos += size
        rows.append(row)
    return rows


def dbf_from_zip(zbytes: bytes, member: str) -> list[dict]:
    with zipfile.ZipFile(io.BytesIO(zbytes)) as z:
        return read_dbf(z.read(member))


def to_state_plane(lat: float, lon: float) -> tuple[float, float]:
    from pyproj import Transformer
    return Transformer.from_crs("EPSG:4326", "EPSG:26986", always_xy=True).transform(lon, lat)


def nwi_e2em(site: dict) -> dict:
    """E2EM polygons around a site, as Esri JSON rings in EPSG:26986 (MA State Plane metres)."""
    q = {"geometry": f"{site['lon'] - NWI_BOX_DEG},{site['lat'] - NWI_BOX_DEG},{site['lon'] + NWI_BOX_DEG},{site['lat'] + NWI_BOX_DEG}",
         "geometryType": "esriGeometryEnvelope", "inSR": "4326", "spatialRel": "esriSpatialRelIntersects",
         "where": "ATTRIBUTE LIKE 'E2EM%'", "outFields": "ATTRIBUTE,WETLAND_TYPE", "returnGeometry": "true",
         "outSR": "26986", "f": "json"}
    with urllib.request.urlopen(urllib.request.Request(NWI_URL + "?" + urllib.parse.urlencode(q), headers=UA), timeout=180) as r:
        d = json.loads(r.read().decode())
    if "error" in d:
        raise SystemExit(f"NWI query failed: {d['error']}")
    return {"query": q, "retrieved": date.today().isoformat(), "url": NWI_URL,
            "features": [{"attributes": f["attributes"], "rings": f["geometry"]["rings"]} for f in d.get("features", [])]}


# ------------------------------------------------------------------ later editions (protocol IV-2.1, Addendum B)
# Metadata only: no shoreline geometry, intersect distance or transect rate is requested here.
META_URL = "https://data.usgs.gov/datacatalog/metadata/USGS.{}.xml"
MASSCZM_SHORELINES = ("https://services1.arcgis.com/7iJyYTjCtKsZS1LR/arcgis/rest/services/"
                      "MA_Shoreline_Change_Project__2018_Update__WFL1/FeatureServer/12/query")
# edition id -> (ScienceBase item whose FGDC metadata documents it, survey-date precision, feature code, method, published
# horizontal uncertainty, transect set that carries its intersects). Feature/method/uncertainty are quoted from that metadata.
LATER_EDITIONS = {
    "MHW_LIDAR_2013_2014": ("5bd8656fe4b0b3fc5ce9d9c2", "range", "MHW_ELEVATION",
                            "lidar MHW (0.6 m for all of Buzzards Bay); profile method on open coast, contour method on "
                            "crenulated sheltered coast; no proxy-datum bias for sheltered profiles",
                            "contour +/-2 m average; profile +/-1.84 m (south coast)", "DSAS v5.0 (2018 update)"),
    "MHW_LIDAR_2018": ("6102e0aad34ef8d7055eb3bf", "range", "MHW_ELEVATION",
                       "lidar MHW, profile or contour method", "per point, four components in quadrature",
                       "DSAS v5.1 (2021 update)"),
}
SUPPORTING_METADATA = {"5c65ba61e4b0fe48cb39018c": "2018-update Buzzards Bay intersects (DSAS v5.0)",
                       "61081a9bd34ef8d70565b9da": "2021-update Buzzards Bay intersects (DSAS v5.1)",
                       "6102d53ed34ef8d7055e79dc": "2021 compilation of historical shorelines 1844-2014",
                       "5bd86598e4b0b3fc5ce9d9de": "Martha's Vineyard 2012 shoreline (USACE Nov 2012 lidar source)"}
COVERAGE_YEARS_OF_INTEREST = (2009, 2010, 2012, 2013, 2014, 2018)


def fetch_metadata(item: str) -> tuple[bytes, str]:
    p = RAW / "metadata" / f"USGS.{item}.xml"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(META_URL.format(item), headers=UA), timeout=120) as r:
            p.write_bytes(r.read())
    b = p.read_bytes()
    return b, sha256(b)


def metadata_summary(xml: bytes) -> dict:
    import xml.etree.ElementTree as ET
    r = ET.fromstring(xml)
    first = lambda tag: next((e.text.strip() for e in r.iter(tag) if e.text and e.text.strip()), "")  # noqa: E731
    src = [(s.findtext(".//title") or "").strip() for s in r.iter("srcinfo")]
    return {"title": first("title"), "survey_begin": first("begdate"), "survey_end": first("enddate"),
            "bounds_wesn": ",".join(first(t) for t in ("westbc", "eastbc", "southbc", "northbc")),
            "lidar_source": "; ".join(s for s in src if "lidar" in s.lower()), "use_constraints": first("useconst")}


def site_years(site: dict) -> list[int]:
    """Shoreline years present within the site's 1 km envelope (attribute statistics only; returnGeometry=false)."""
    dl = SITE_RADIUS_M / 111320.0
    dn = SITE_RADIUS_M / (111320.0 * math.cos(math.radians(site["lat"])))
    q = {"geometry": f"{site['lon'] - dn},{site['lat'] - dl},{site['lon'] + dn},{site['lat'] + dl}",
         "geometryType": "esriGeometryEnvelope", "inSR": "4326", "spatialRel": "esriSpatialRelIntersects",
         "outFields": "Year_", "returnGeometry": "false", "returnDistinctValues": "true", "f": "json"}
    with urllib.request.urlopen(urllib.request.Request(MASSCZM_SHORELINES + "?" + urllib.parse.urlencode(q), headers=UA),
                                timeout=120) as r:
        d = json.loads(r.read().decode())
    if "error" in d:
        raise SystemExit(f"MassCZM query failed: {d['error']}")
    return sorted({int(f["attributes"]["Year_"]) for f in d.get("features", [])})


def later_editions() -> None:
    """Write later_editions.csv (from USGS FGDC metadata) and site_edition_coverage.csv (MassCZM service, years only)."""
    rows = []
    for eid, (item, prec, feat, method, uncy, tset) in LATER_EDITIONS.items():
        xml, h = fetch_metadata(item)
        m = metadata_summary(xml)
        rows.append({"edition_id": eid, **m, "date_precision": prec, "feature_code": feat, "method": method,
                     "horizontal_uncertainty": uncy, "transect_set": tset, "metadata_url": META_URL.format(item),
                     "metadata_sha256": h, "retrieved": date.today().isoformat()})
    for item, what in SUPPORTING_METADATA.items():
        xml, h = fetch_metadata(item)
        m = metadata_summary(xml)
        rows.append({"edition_id": f"SUPPORTING: {what}", **m, "date_precision": "", "feature_code": "", "method": "",
                     "horizontal_uncertainty": "", "transect_set": "", "metadata_url": META_URL.format(item),
                     "metadata_sha256": h, "retrieved": date.today().isoformat()})
    with open(OUT / "later_editions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    cov = []
    for site, s in SITES.items():
        years = site_years(s)
        for y in COVERAGE_YEARS_OF_INTEREST:
            cov.append({"site": site, "shoreline_year": y, "present_within_1km_envelope": y in years,
                        "all_years_present": " ".join(map(str, years)), "service": MASSCZM_SHORELINES,
                        "query": "envelope +/-1,000 m around the Addendum A centre; Year_ distinct values; no geometry",
                        "retrieved": date.today().isoformat()})
    with open(OUT / "site_edition_coverage.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(cov[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(cov)
    print(f"later editions: {len(rows)} metadata records; coverage rows: {len(cov)}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--refresh-nwi", action="store_true", help="re-query NWI even if the site JSON exists")
    ap.add_argument("--later-editions", action="store_true",
                    help="only document the 2013-2014 and 2018 editions (USGS metadata, MassCZM year coverage); IV-2.1")
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    if a.later_editions:
        later_editions()
        return 0
    inter = dbf_from_zip(fetch_zip("BuzzardsBay_intersects_LTw.zip"), "BuzzardsBay_intersects_LTw.dbf")
    shore = dbf_from_zip(fetch_zip("BuzzardsBay_shorelines.zip"), "BuzzardsBay_shorelines.dbf")

    centres = {k: to_state_plane(s["lat"], s["lon"]) for k, s in SITES.items()}
    latest = {}
    for r in inter:
        tid = r["TransectId"]
        d = r["ShorelineI"]
        key = (d[6:10], d[0:2], d[3:5])
        if tid not in latest or key > latest[tid][0]:
            latest[tid] = (key, float(r["IntersectX"]), float(r["IntersectY"]))
    keep = {}
    for tid, (_k, x, y) in latest.items():
        for site, (cx, cy) in centres.items():
            dist = math.hypot(x - cx, y - cy)
            if dist <= SITE_RADIUS_M:
                keep.setdefault(tid, []).append((site, dist))
    rows = []
    for r in inter:
        for site, dist in keep.get(r["TransectId"], []):
            rows.append({"site": site, "transect_id": r["TransectId"], "baseline_id": r["BaselineId"],
                         "shoreline_date_original": r["ShorelineI"], "distance_m_original": r["Distance"],
                         "intersect_x": r["IntersectX"], "intersect_y": r["IntersectY"],
                         "latest_point_to_centre_m": f"{dist:.1f}", "crs": "EPSG:26986 (NAD83 Massachusetts Mainland, m)",
                         "source_file": BASE + "BuzzardsBay_intersects_LTw.zip",
                         "source_sha256": FILES["BuzzardsBay_intersects_LTw.zip"]})
    rows.sort(key=lambda r: (r["site"], int(r["transect_id"]), r["shoreline_date_original"][6:10] + r["shoreline_date_original"][:5]))
    with open(OUT / "site_intersects.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    by_date: dict = {}
    for s in shore:
        by_date.setdefault(s["Date_"], []).append(s)
    dates = []
    for d, ss in sorted(by_date.items(), key=lambda kv: kv[0][6:10] + kv[0][:5]):
        unc = sorted(float(s["Uncy"]) for s in ss if s.get("Uncy") not in ("", None))
        dates.append({"shoreline_date_original": d, "sources": "; ".join(sorted({s["Source"] for s in ss})),
                      "n_features": len(ss), "default_date": "; ".join(sorted({s.get("Default_D", "") for s in ss})),
                      "uncy_m_median": f"{unc[len(unc) // 2]:.2f}" if unc else "",
                      "uncy_m_min": f"{unc[0]:.2f}" if unc else "", "uncy_m_max": f"{unc[-1]:.2f}" if unc else "",
                      "source_file": BASE + "BuzzardsBay_shorelines.zip", "source_sha256": FILES["BuzzardsBay_shorelines.zip"]})
    with open(OUT / "shoreline_dates.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(dates[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(dates)

    rates = dbf_from_zip(fetch_zip("BuzzardsBay_transects_rates_LTw.zip"), "BuzzardsBay_transects_rates_LTw.dbf")
    site_tids = {r["transect_id"] for r in rows}
    rrows = [{"transect_id": r["TransectId"], "NSM_m": r["NSM"], "LRR_m_per_yr": r["LRR"], "SCE_m": r["SCE"],
              "note": "publisher DSAS statistics (negative = erosion); used only to verify the sign convention",
              "source_file": BASE + "BuzzardsBay_transects_rates_LTw.zip",
              "source_sha256": FILES["BuzzardsBay_transects_rates_LTw.zip"]} for r in rates if r["TransectId"] in site_tids]
    rrows.sort(key=lambda r: int(r["transect_id"]))
    with open(OUT / "site_transect_rates.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rrows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rrows)

    for site, s in SITES.items():
        p = OUT / f"nwi_e2em_{site.lower()}.json"
        if a.refresh_nwi or not p.exists():
            p.write_text(json.dumps(nwi_e2em(s), indent=1) + "\n", encoding="utf-8", newline="\n")
    n_by_site = {s: len({r["transect_id"] for r in rows if r["site"] == s}) for s in SITES}
    print(f"{len(inter)} intersects, {len(shore)} shoreline features, {len(dates)} shoreline dates; "
          f"transects within {SITE_RADIUS_M:.0f} m: {n_by_site}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
