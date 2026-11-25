"""Metadata-only qualification of the Guadalete estuary release (Zenodo 10.5281/zenodo.24279815) for an independent
geographic test of the frozen Bay Jimmy retreat rule over 1-4-year intervals.

Inputs  : data/raw/guadalete/ (gitignored): 03_DSAS_Analysis_north_GuadaleteRiver.zip, 02_Processed_GIS_Layers.zip,
          04_Data_Tables_Scripts.zip, README.pdf and the Zenodo record JSON, each verified by size and SHA-256 against
          FILES (MD5 also matched Zenodo at download; see retrieval_log.json). The 3 GB 01_Raw_Data.zip is not used.
Reads   : GeoPackage catalogues and schemas; from the layers only year, tide-stage, reference-system, category and DSAS
          date/uncertainty/count fields; the DSAS uncertainty workbook (a metadata table); workbook sheet names and the
          surfaces CSV header. Never: geometry, coordinates, DSAS distances, intersect x/y, rates (LRR/EPR/NSM/SCE) or
          habitat areas.
Rule    : candidate pairs use the frozen IV-2.1 lead rule (validation.external_retreat_qualification): year-only dates span
          1 Jan-31 Dec and the whole possible lead must lie within 1.0-4.0 years.
Writes  : results/guadalete_qualification/{layer_inventory.csv, candidate_pairs.csv, qualification_record.json, summary.txt}
Run     : python -m validation.guadalete_qualification
Nothing is scored; whether a marsh edge can be derived on fixed transects from the habitat polygons is left to a
separately frozen protocol.
"""
from __future__ import annotations

import hashlib
import io
import itertools
import json
import sqlite3
import sys
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from validation.external_retreat_qualification import date_bounds, lead_bounds, lead_status  # noqa: E402

RAW = ROOT / "data" / "raw" / "guadalete"
OUT = ROOT / "results" / "guadalete_qualification"
RECORD = "https://zenodo.org/records/24279815"
FILES = {  # name -> (bytes, sha256); Zenodo MD5 matched at download (retrieval_log.json)
    "03_DSAS_Analysis_north_GuadaleteRiver.zip": (602458, "d700c66bbb31d3b0a22a083d3ea849a2f4cbea2e0643d1b14a0ff6146cf22489"),
    "02_Processed_GIS_Layers.zip": (233254481, "eac59584ddcc9ac685cd360ce0bcb8767e04134c753105098b512acb96753585"),
    "04_Data_Tables_Scripts.zip": (477699, "801f0fb143c71b8b505f559a54db9edbfc7a840db1b4b6ca1f767d6ad414b05f"),
    "README.pdf": (165817, "49c312dedb4ab1209bd9f272ffbecc41ded1606ece940e7f9bb1d412171ce9c1"),
}
DSAS_GPKG = "03_DSAS_Analysis_north_GuadaleteRiver/DSAS_Analysis_north_GuadaleteRiver.gpkg"
HABITAT_GPKG = "02_Processed_GIS_Layers/Geodatabase_north_GuadaleteRiver.gpkg"
UNCY_XLSX = "04_Data_Tables_Scripts/Uncertainties_DSAS_north_GuadaleteRiver.xlsx"
AREAS_XLSX = "04_Data_Tables_Scripts/Areas.intertidal.habitats.north_GuadaleteRiver.xlsx"
META_FIELDS = ("AÑO", "MAREA", "SIST", "CATEG")
PUBLISHED_OUTCOMES_SEEN = [
    "Companion technical report abstract (Zenodo 10.5281/zenodo.24278232): mean retreat 2.4 m/yr over 1956-2022; net "
    "contraction 78.4% (low marsh) and 44.3% (medium marsh); subzones Z1-Z6 differ (coastal squeeze vs local infilling)."]


# ================================================================== pure helpers (tested)

def verify(path: Path, size: int, sha: str) -> None:
    h, n = hashlib.sha256(), 0
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
            n += len(chunk)
    if n != size or h.hexdigest() != sha:
        raise RuntimeError(f"{path.name}: {n} bytes, SHA-256 {h.hexdigest()}; recorded {size}, {sha}")


def candidate_pairs(surveys: list[dict]) -> pd.DataFrame:
    """surveys: [{'year': int, 'source': str, 'feature': str}]. Every ordered pair with the IV-2.1 lead status and whether
    both surveys share a source/feature (else FEATURE_OR_SOURCE_MIX)."""
    rows = []
    for a, b in itertools.combinations(sorted(surveys, key=lambda s: s["year"]), 2):
        lo, hi = lead_bounds(date_bounds(f"{a['year']}-07-01", True), date_bounds(f"{b['year']}-07-01", True))
        lead = lead_status(lo, hi)
        same = a["feature"] == b["feature"] and a["source"] == b["source"]
        reasons = [r for r, bad in ((lead, lead != "OK"), ("FEATURE_OR_SOURCE_MIX", not same)) if bad]
        rows.append({"cutoff_year": a["year"], "target_year": b["year"], "lead_min_years": round(lo, 3),
                     "lead_max_years": round(hi, 3), "lead_status": lead, "cutoff_source": a["source"],
                     "target_source": b["source"], "candidate": not reasons, "reasons": ";".join(reasons)})
    return pd.DataFrame(rows)


# ================================================================== metadata readers

def _gpkg(zip_path: Path, member: str, tmp: Path) -> sqlite3.Connection:
    p = tmp / Path(member).name
    if not p.exists():
        with zipfile.ZipFile(zip_path) as z:
            p.write_bytes(z.read(member))
    return sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)


def habitat_inventory(con: sqlite3.Connection) -> pd.DataFrame:
    rows = []
    for (t,) in con.execute("select table_name from gpkg_contents order by table_name"):
        cols = [r[1] for r in con.execute(f'pragma table_info("{t}")')]
        sel = [c for c in cols if c.upper().startswith(META_FIELDS)]
        d = pd.read_sql("select " + ",".join(f'"{c}"' for c in sel) + f' from "{t}"', con).astype(str)
        get = lambda pfx: ";".join(sorted(set(d[[c for c in sel if c.upper().startswith(pfx)][0]])))  # noqa: E731
        cat = [c for c in sel if c.upper().startswith("CATEG")][0]
        rows.append({"layer": t, "year": int(get("AÑO")), "tide": get("MAREA"), "crs": get("SIST"),
                     "polygons": len(d), "categories": json.dumps(d[cat].value_counts().to_dict(), ensure_ascii=False)})
    return pd.DataFrame(rows)


def dsas_inventory(con: sqlite3.Connection) -> dict:
    out = {}
    for run in ("1956_2022", "1978_2022"):
        pts = pd.read_sql(f'select transorder, shoredate, uncy from "points_between_linesend_point_rate{run}north_guadaleteriver"', con)
        rates = pd.read_sql(f'select shrcount, start_date, end_date from "transectsend_point_rate{run}north_guadaleteriver"', con)
        out[run] = {"transects": int(pts.transorder.nunique()), "shoredates": sorted(pts.shoredate.unique().tolist()),
                    "uncy_m": sorted(pts.uncy.unique().tolist()),
                    "positions_per_transect": pts.groupby("transorder").shoredate.nunique().value_counts().to_dict(),
                    "shrcount": rates.shrcount.value_counts().to_dict()}
    return out


def uncertainty_table(xlsx: bytes) -> dict:
    import openpyxl
    ws = openpyxl.load_workbook(io.BytesIO(xlsx), read_only=True, data_only=True)["Uncertainties"]
    rows = [r for r in ws.iter_rows(values_only=True) if any(v is not None for v in r)]
    years = [int(y) for y in rows[0][1:4]]
    return {str(r[0]): dict(zip(years, r[1:4])) for r in rows[1:]}


def evaluate() -> dict:
    for n, (size, sha) in FILES.items():
        verify(RAW / n, size, sha)
    rec = json.loads((RAW / "zenodo_record_24279815.json").read_text(encoding="utf-8"))
    hab = habitat_inventory(_gpkg(RAW / "02_Processed_GIS_Layers.zip", HABITAT_GPKG, RAW))
    dsas = dsas_inventory(_gpkg(RAW / "03_DSAS_Analysis_north_GuadaleteRiver.zip", DSAS_GPKG, RAW))
    with zipfile.ZipFile(RAW / "04_Data_Tables_Scripts.zip") as z:
        unc = uncertainty_table(z.read(UNCY_XLSX))
        import openpyxl
        area_sheets = openpyxl.load_workbook(io.BytesIO(z.read(AREAS_XLSX)), read_only=True).sheetnames
    surveys = [{"year": int(y), "source": "habitat polygons (Geodatabase_north_GuadaleteRiver.gpkg)",
                "feature": "marsh edge to be derived from low/medium-marsh polygon boundaries"} for y in hab.year]
    pairs = candidate_pairs(surveys)
    dsas_pairs = candidate_pairs([{"year": int(d[-4:]), "source": "DSAS marsh lines", "feature": "DSAS marsh edge"}
                                  for d in dsas["1956_2022"]["shoredates"] + dsas["1978_2022"]["shoredates"][:1]])
    m = rec["metadata"]
    return {
        "source": {"record": RECORD, "doi": rec.get("doi"), "concept_doi": rec.get("conceptdoi"), "title": m["title"],
                   "creators": [c["name"] for c in m["creators"]], "published": m.get("publication_date"),
                   "version": m.get("version") or "(no version string)", "licence": m["license"]["id"],
                   "related": [(r["relation"], r["identifier"]) for r in m.get("related_identifiers", [])],
                   "files_used": {n: {"bytes": s, "sha256": h} for n, (s, h) in FILES.items()},
                   "not_downloaded": "01_Raw_Data.zip (3,042,242,283 bytes; raw orthophotos)"},
        "dsas": dsas, "habitat_years": hab.year.tolist(), "habitat_tide": sorted(set(hab.tide)), "crs": sorted(set(hab.crs)),
        "area_workbook_sheets": area_sheets, "uncertainty_m": unc,
        "uncertainty_years_missing": [y for y in hab.year if y not in next(iter(unc.values()))],
        "pair_counts": {"habitat_all": len(pairs), "habitat_candidates": int(pairs.candidate.sum()),
                        "habitat_by_status": pairs.lead_status.value_counts().to_dict(),
                        "dsas_all": len(dsas_pairs), "dsas_candidates": int(dsas_pairs.candidate.sum())},
        "candidate_pairs": pairs[pairs.candidate][["cutoff_year", "target_year", "lead_min_years", "lead_max_years"]].to_dict("records"),
        "published_outcomes_seen": PUBLISHED_OUTCOMES_SEEN,
        "independence": {"geography": "Cadiz Bay, SW Spain (EPSG:25829): distinct from Bay Jimmy (LA), Grand Bay (MS) and "
                                      "Buzzards Bay (MA) benchmarks",
                         "source": "no Guadalete record, DOI or author in src/, validation/, models/, data/knowledge/ or "
                                   "results/ ('Cadiz' hits there are the Amoco Cadiz spill)",
                         "spill": "no documented oil spill: a geography-only (unoiled) test; out of r_BJ's oiled population"},
        "decision": "PENDING_SPECIFIC_CHECK",
        "pending_checks": [
            "geometry (needs a frozen protocol): whether low/medium-marsh polygon boundaries give one marsh-edge crossing on "
            "fixed, cutoff-safe transects in each candidate year, and whether category definitions are stable across years",
            "acquisition dates: only years are recorded (PNOA flight dates would turn year-only bounds into exact leads)",
            "positional uncertainty for 1990-2019 (the publisher's table covers only 1956, 1978 and 2022)"],
        "habitat_inventory": hab, "pairs_df": pairs, "dsas_pairs_df": dsas_pairs}


def summary_text(r: dict) -> str:
    c = r["pair_counts"]
    return "\n".join([
        "Guadalete qualification for a 1-4-year test of the frozen Bay Jimmy retreat rule (metadata only)",
        f"Source: {r['source']['record']} ({r['source']['doi']}), {r['source']['licence']}, published {r['source']['published']}",
        f"DSAS package: {json.dumps(r['dsas'])}",
        f"Habitat polygon years: {r['habitat_years']}; tide {r['habitat_tide']}; CRS {r['crs']}",
        f"Uncertainty (m, publisher table) for {list(next(iter(r['uncertainty_m'].values())).keys())}; missing for {r['uncertainty_years_missing']}",
        f"Pairs: DSAS {c['dsas_candidates']} of {c['dsas_all']} candidates; habitat polygons {c['habitat_candidates']} of "
        f"{c['habitat_all']} ({c['habitat_by_status']})",
        f"Candidate pairs: {r['candidate_pairs']}",
        f"Published outcomes seen: {r['published_outcomes_seen']}",
        f"Decision: {r['decision']}", "Pending: " + " | ".join(r["pending_checks"]), "Nothing scored."]) + "\n"


def write(r: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    r["habitat_inventory"].to_csv(OUT / "layer_inventory.csv", index=False, lineterminator="\n")
    pd.concat([r["dsas_pairs_df"].assign(set="DSAS"), r["pairs_df"].assign(set="habitat_polygons")]).to_csv(
        OUT / "candidate_pairs.csv", index=False, lineterminator="\n")
    slim = {k: v for k, v in r.items() if k not in ("habitat_inventory", "pairs_df", "dsas_pairs_df")}
    (OUT / "qualification_record.json").write_text(json.dumps(slim, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
    (OUT / "summary.txt").write_text(summary_text(r), encoding="utf-8")


def main() -> int:
    r = evaluate()
    write(r)
    print(summary_text(r))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
