"""Transcribe the Ram Island / Long Island stake survey (Bouchard B-120, Appendix H, Table H-3) into a long CSV.

Source : NOAA DIVER administrative record 6406, "B-120_ShorelineInjury Report_06_23_08 Draft Final.pdf" (SOURCE_URL),
         Appendix H "Ram Island Erosion Study", Table H-3 (report page H-9). The PDF is a joint federal/state Trustee draft
         with contractor authors and no licence statement, so it is NOT committed: it is kept locally at
         data/raw/bouchard_120/ (gitignored) and fetched with --download, which verifies SOURCE_SHA256.
Method : `pdftotext -layout` (xpdf, as shipped with Git for Windows), then one regular expression per table row. Values are
         copied as printed, in feet. "MS" (missing stake) and "NA" (not assessed) become blank values with a quality flag.
Check  : the transcription must reproduce the report's own summary of the one-year change in distance to stake (Table H-1:
         N, minimum, median, maximum and mean per category) and the category counts in the Appendix H text (TU 18, TR 10, C 13).
         If any check fails, nothing is written.
Output : data/external/intl_cases/b120_stakes.csv (LF line endings). Original values only; conversions to metres and
         increments are made by validation/intl_benchmark.py and stored with its results, not here.

Run    : python scripts/transcribe_b120_stakes.py --download     (fetch the PDF if missing, verify it, transcribe)
         python scripts/transcribe_b120_stakes.py --download --pdf <path> --check-only   (fetch and verify only)
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import shutil
import statistics
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF_REL = "data/raw/bouchard_120/b120_shoreline_injury_report_2008.pdf"     # local, gitignored (redistribution unclear)
PDF = ROOT / PDF_REL
SOURCE_URL = ("https://pub-data.diver.orr.noaa.gov/admin-record/6406/"
              "B-120_ShorelineInjury%20Report_06_23_08%20Draft%20Final.pdf")
SOURCE_SHA256 = "4236f3b838b02dcde278cd308bed1b45f87d595995b8a2f315936e8f415f97b2"
SOURCE_BYTES = 5387591
OUT = ROOT / "data" / "external" / "intl_cases" / "b120_stakes.csv"
GIT_XPDF = Path(r"C:\Program Files\Git\ucrt64\bin\pdftotext.exe")

CASE_ID = "INTL-B120-RAMISLAND"
SURVEYS = (("Oct05", "2005-10-01", "2005-10-31"), ("Apr06", "2006-04-01", "2006-04-30"), ("Oct06", "2006-10-01", "2006-10-31"))
VARIABLES = ("scarp_height", "undercut_depth", "scarp_edge_distance_to_stake")
LOCATIONS = {"RI": "Ram Island", "LI": "Long Island"}
CATEGORIES = {"C": "control: no trampling", "TR": "trampled, vegetation recovered", "TU": "trampled, vegetation unrecovered"}
FLAGS = {"MS": "MS: missing stake", "NA": "NA: not assessed"}
TREATMENT = ("unknown at stake level: shoreline cleanup in 2003 and emergency Spartina alterniflora planting on Ram Island in "
             "June 2003 and June 2004 (report pp. 72-74); categories record trampling status in October 2005, not a treatment")
SOURCE_LOCATION = "Appendix H, Table H-3, report page H-9"
EXTRACTION = "pdftotext -layout (xpdf 4.06) + regex; checked against Table H-1 summaries"

ROW = re.compile(r"^\s*(\d{1,2}) (RI|LI) (C|TR|TU) (NA|\d+\.\d+)((?: (?:NA|MS|\d+\.\d+)){9})\s*$")

# Table H-1, change in distance to stake (ft), October 2005 to October 2006, as printed: N, min, median, max, mean.
H1_DISTANCE = {"C": (13, 0.0, 0.15, 0.9, 0.25), "TR": (9, 0.0, 0.15, 0.97, 0.22), "TU": (17, 0.0, 0.15, 2.6, 0.69)}
TEXT_COUNTS = {"TU": 18, "TR": 10, "C": 13}
# Found on 25 Nov 2026: Table H-1 prints a TU median of 0.15 ft, but the report's own raw values (Table H-3) give 0.53 ft for the
# same 17 stakes; N, minimum, maximum and mean all agree. The Appendix H text ("Medians are similar for all categories") follows
# the printed value. Recorded as a source inconsistency; the raw table is transcribed as printed and the median is not checked.
SOURCE_DISCREPANCIES = {("TU", "median"): (0.15, 0.53)}


def sha256_of(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fetch(pdf: Path, download: bool) -> None:
    """Make sure `pdf` exists and matches SOURCE_SHA256. With `download`, fetch it from SOURCE_URL when missing. A file whose
    checksum differs is never used (and a freshly downloaded one is removed)."""
    if not pdf.exists():
        if not download:
            raise SystemExit(f"{pdf} not found. Run with --download to fetch it from {SOURCE_URL}")
        pdf.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "shoreline-remediation-research/1.0"})
        with urllib.request.urlopen(req, timeout=180) as r, open(pdf, "wb") as f:
            shutil.copyfileobj(r, f)
        if sha256_of(pdf) != SOURCE_SHA256:
            got = sha256_of(pdf)
            pdf.unlink()
            raise SystemExit(f"downloaded file has SHA-256 {got}, expected {SOURCE_SHA256}; removed")
    got = sha256_of(pdf)
    if got != SOURCE_SHA256:
        raise SystemExit(f"{pdf} has SHA-256 {got}, expected {SOURCE_SHA256}; not used")


def pdftotext(pdf: Path = PDF) -> str:
    exe = shutil.which("pdftotext") or (str(GIT_XPDF) if GIT_XPDF.exists() else None)
    if exe is None:
        raise SystemExit("pdftotext not found (install xpdf/poppler or run from Git Bash)")
    return subprocess.run([exe, "-layout", str(pdf), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def parse(text: str) -> list[dict]:
    start = text.index("TABLE H-3.")
    end = text.index("APPENDIX I", start)
    rows = []
    for line in text[start:end].splitlines():
        m = ROW.match(line)
        if not m:
            continue
        site, loc, cat, width, rest = m.groups()
        vals = rest.split()
        rows.append({"site": int(site), "location": loc, "category": cat, "width": width, "values": vals})
    return rows


def _num(v: str) -> float | None:
    return None if v in FLAGS else float(v)


def check(rows: list[dict]) -> list[str]:
    problems = []
    sites = [r["site"] for r in rows]
    if sites != list(range(1, 42)):
        problems.append(f"expected sites 1-41 once each, got {sites}")
    for cat, n in TEXT_COUNTS.items():
        got = sum(r["category"] == cat for r in rows)
        if got != n:
            problems.append(f"category {cat}: {got} sites, Appendix H text says {n}")
    for cat, (n, mn, med, mx, mean) in H1_DISTANCE.items():
        ch = [_num(r["values"][8]) - _num(r["values"][6]) for r in rows if r["category"] == cat
              and _num(r["values"][8]) is not None and _num(r["values"][6]) is not None]
        got = (len(ch), round(min(ch), 2), round(statistics.median(ch), 2), round(max(ch), 2), round(statistics.mean(ch), 2))
        want = (n, mn, med, mx, mean)
        known = SOURCE_DISCREPANCIES.get((cat, "median"))
        if known is not None:
            if got[2] != known[1]:
                problems.append(f"Table H-1 {cat} median: expected the documented raw-data value {known[1]}, got {got[2]}")
            got, want = got[:2] + got[3:], want[:2] + want[3:]
        if got != want:
            problems.append(f"Table H-1 distance {cat}: transcription gives {got}, report prints {want}")
    return problems


def long_rows(rows: list[dict], sha: str) -> list[dict]:
    out = []
    for r in rows:
        station = f"B120-{r['location']}-{r['site']:02d}"
        for vi, var in enumerate(VARIABLES):
            for si, (label, w0, w1) in enumerate(SURVEYS):
                raw = r["values"][vi * 3 + si]
                out.append({
                    "case_id": CASE_ID, "station_id": station, "original_site": r["site"], "location_code": r["location"],
                    "location": LOCATIONS[r["location"]], "category_code": r["category"], "category": CATEGORIES[r["category"]],
                    "bare_band_width_ft": "" if r["width"] == "NA" else r["width"],
                    "survey": label, "survey_window_start": w0, "survey_window_end": w1, "variable": var,
                    "value_original": "" if raw in FLAGS else raw, "unit_original": "ft",
                    "quality_flag": FLAGS.get(raw, ""), "oiling": "heavy (marsh level, Appendix I Table I-1)",
                    "treatment": TREATMENT, "source_file": SOURCE_URL, "source_sha256": sha,
                    "source_location": SOURCE_LOCATION, "extraction_method": EXTRACTION,
                })
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--download", action="store_true", help="fetch the PDF from the NOAA URL if it is missing")
    ap.add_argument("--pdf", type=Path, default=PDF, help=f"local PDF path (default {PDF_REL})")
    ap.add_argument("--out", type=Path, default=OUT, help="output CSV path")
    ap.add_argument("--check-only", action="store_true", help="fetch and verify the PDF, then stop")
    a = ap.parse_args(argv)
    fetch(a.pdf, a.download)
    print(f"PDF verified: {a.pdf} (SHA-256 {SOURCE_SHA256[:16]}...)")
    if a.check_only:
        return 0
    rows = parse(pdftotext(a.pdf))
    problems = check(rows)
    if problems:
        print("Transcription check FAILED; nothing written:", *problems, sep="\n  ")
        return 1
    data = long_rows(rows, SOURCE_SHA256)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)
    print(f"{len(rows)} stakes, {len(data)} values -> {a.out} (Table H-1 and counts reproduced)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
