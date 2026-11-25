"""Protocol IV-2.1 qualification (docs/EXTERNAL_RETREAT_PROTOCOL.md, Addendum B): is there a matched 1-4-year interval?

Reads survey dates, feature definitions, coverage and transect membership only. No shoreline distance is read here, so the
qualification cannot depend on an outcome. A candidate interval must pass all four frozen rules:
  E1 lead     : the whole possible lead (earliest to latest possible acquisition dates) lies within 1.0-4.0 years
  E2 feature  : both editions map the same physical feature (proxy HWL / vegetated edge, or both lidar MHW elevation)
  E3 coverage : both editions are present at the site's Addendum A salt-marsh transects, on shared transects
  E4 transects: both positions are measured on the same fixed transect set
Only intervals that pass would be extracted and scored (rules A, B, C as in IV-2.0, plus Addendum B.5 reporting).

Run    : python -m validation.external_retreat_qualification
Inputs : data/external/ma_shoreline_change/{shoreline_dates.csv, site_intersects.csv (dates and transect ids only),
         later_editions.csv, site_edition_coverage.csv}; results/intl_validation_iv2/membership.csv
Writes : results/intl_validation_iv2_1/{candidates.csv, qualification_record.json, summary.txt}
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "external" / "ma_shoreline_change"
OUT = ROOT / "results" / "intl_validation_iv2_1"
FREEZE = OUT / "addendum_B_freeze.txt"
PROTOCOL = "IV-2.1 (docs/EXTERNAL_RETREAT_PROTOCOL.md, Addendum B)"
LEAD_LO, LEAD_HI = 1.0, 4.0
SITES = ("WILD_HARBOR", "LEISURE_SHORES", "LONG_ISLAND", "RAM_ISLAND")
SPILL = {"WILD_HARBOR": "1969-09-16", "LEISURE_SHORES": "2003-04-27", "LONG_ISLAND": "2003-04-27", "RAM_ISLAND": "2003-04-27"}
IV20_TRANSECTS = "DSAS v4.3 (2013 update)"
# Later editions as labelled at the sites: (edition id, label year) -> the possible acquisition window within that year.
LATER_YEAR_LABEL = {("MHW_LIDAR_2013_2014", 2013): ("2013-11-16", "2013-12-31"),
                    ("MHW_LIDAR_2013_2014", 2014): ("2014-01-01", "2014-12-27"),
                    ("MHW_LIDAR_2018", 2018): ("2018-05-09", "2018-09-05")}


# ------------------------------------------------------------------ small pure rules (tested)

def date_bounds(iso_date: str, year_only: bool) -> tuple[str, str]:
    """Earliest and latest possible acquisition date. A year-only date (07/01 default) spans the whole calendar year."""
    if year_only:
        y = iso_date[:4]
        return f"{y}-01-01", f"{y}-12-31"
    return iso_date, iso_date


def years(d0: str, d1: str) -> float:
    return (date.fromisoformat(d1) - date.fromisoformat(d0)).days / 365.25


def lead_bounds(c: tuple[str, str], t: tuple[str, str]) -> tuple[float, float]:
    """Shortest and longest possible lead between two surveys given their (earliest, latest) date bounds."""
    return years(c[1], t[0]), years(c[0], t[1])


def lead_status(lo: float, hi: float) -> str:
    if lo >= LEAD_LO and hi <= LEAD_HI:
        return "OK"
    if hi < LEAD_LO or lo > LEAD_HI:
        return "LEAD_OUTSIDE_1_4"
    return "LEAD_UNRESOLVED"


def feature_status(fc: str, ft: str) -> str:
    return "OK" if fc == ft else "FEATURE_CHANGE"


def coverage_status(present_c: bool, present_t: bool, shared: int | None) -> str:
    """shared: transects carrying both editions, or None when not knowable without extracting positions."""
    if not (present_c and present_t):
        return "NOT_COVERED"
    if shared == 0:
        return "NO_SHARED_TRANSECTS"
    return "OK" if shared else "OK_PENDING_EXTRACTION"


def transect_status(set_c: str, set_t: str) -> str:
    return "OK" if set_c == set_t else "TRANSECT_MISMATCH_REINTERSECT"


def qualify(row: dict) -> tuple[bool, list]:
    """Eligible only if every rule passes. TRANSECT_MISMATCH_REINTERSECT is remediable (Addendum B.5 re-intersection on the
    IV-2.0 transects) and OK_PENDING_EXTRACTION is not an exclusion; every other non-OK status excludes the interval."""
    reasons = [row[k] for k in ("E1_lead", "E2_feature", "E3_coverage", "E4_transects")
               if row[k] not in ("OK", "OK_PENDING_EXTRACTION", "TRANSECT_MISMATCH_REINTERSECT")]
    return (not reasons), reasons


# ------------------------------------------------------------------ editions available per site

def iv20_editions() -> pd.DataFrame:
    """The IV-2.0 (2013 update) surveys present on each site's salt-marsh transects, with feature code and transect ids."""
    s = pd.read_csv(DATA / "shoreline_dates.csv", dtype=str)
    d = pd.read_csv(DATA / "site_intersects.csv", usecols=["site", "transect_id", "shoreline_date_original"], dtype=str)
    m = pd.read_csv(ROOT / "results" / "intl_validation_iv2" / "membership.csv", dtype={"transect_id": str})
    d = d.merge(m.loc[m.salt_marsh, ["site", "transect_id"]], on=["site", "transect_id"])
    rows = []
    for (site, orig), g in d.groupby(["site", "shoreline_date_original"]):
        mm, dd, yy = orig.split("/")
        iso = f"{yy}-{mm}-{dd}"
        info = s[s.shoreline_date_original == orig].iloc[0]
        year_only = "1" in str(info.default_date)
        lidar = "lidar" in str(info.sources).lower()
        lo, hi = date_bounds(iso, year_only)
        rows.append({"site": site, "edition": f"{iso} ({'lidar MHW' if lidar else 'HWL'})", "label_date": iso,
                     "earliest": lo, "latest": hi, "year_only": year_only,
                     "feature_code": "MHW_ELEVATION" if lidar else "HWL_PROXY", "transect_set": IV20_TRANSECTS,
                     "present": True, "transects": frozenset(g.transect_id), "source": "OFR 2012-1183 (2013 update)"})
    return pd.DataFrame(rows)


def later_editions() -> pd.DataFrame:
    e = pd.read_csv(DATA / "later_editions.csv", dtype=str).set_index("edition_id")
    cov = pd.read_csv(DATA / "site_edition_coverage.csv", dtype=str)
    rows = []
    for (eid, year), (lo, hi) in LATER_YEAR_LABEL.items():
        rec = e.loc[eid]
        for site in SITES:
            c = cov[(cov.site == site) & (cov.shoreline_year == str(year))]
            present = bool(len(c)) and c.present_within_1km_envelope.iloc[0] == "True"
            rows.append({"site": site, "edition": f"{year} label ({eid})", "label_date": f"{year}-07-01", "earliest": lo,
                         "latest": hi, "year_only": True, "feature_code": rec.feature_code, "transect_set": rec.transect_set,
                         "present": present, "transects": None,
                         "source": f"{rec.title} [{rec.lidar_source if isinstance(rec.lidar_source, str) else ''}]"})
    return pd.DataFrame(rows)


def candidates(old: pd.DataFrame, new: pd.DataFrame) -> list:
    """Every (cutoff, target) pair at a site whose possible lead overlaps 1-4 years, plus each later edition (present or
    not) paired with the site's last IV-2.0 survey, so that the post-2009 options are always listed with their reasons."""
    rows = []
    for site in SITES:
        o = old[old.site == site].sort_values("earliest")
        n = new[new.site == site]
        last = o.iloc[-1]
        pairs = [(a, b) for i, a in enumerate(o.to_dict("records")) for b in o.to_dict("records")[i + 1:]]
        pairs = [(a, b) for a, b in pairs if lead_bounds((a["earliest"], a["latest"]), (b["earliest"], b["latest"]))[1] >= LEAD_LO
                 and lead_bounds((a["earliest"], a["latest"]), (b["earliest"], b["latest"]))[0] <= LEAD_HI]
        pairs += [(last.to_dict(), b) for b in n.to_dict("records")]
        for a, b in pairs:
            lo, hi = lead_bounds((a["earliest"], a["latest"]), (b["earliest"], b["latest"]))
            shared = len(a["transects"] & b["transects"]) if a["transects"] is not None and b["transects"] is not None else None
            r = {"site": site, "cutoff_edition": a["edition"], "target_edition": b["edition"],
                 "cutoff_earliest": a["earliest"], "cutoff_latest": a["latest"],
                 "target_earliest": b["earliest"], "target_latest": b["latest"],
                 "lead_min_years": round(lo, 3), "lead_max_years": round(hi, 3),
                 "cutoff_feature": a["feature_code"], "target_feature": b["feature_code"],
                 "cutoff_transects": len(a["transects"]) if a["transects"] is not None else "",
                 "target_present_at_site": b["present"],
                 "shared_transects": "" if shared is None else shared,
                 "spill_relation": ("post_spill" if a["earliest"] >= SPILL[site] else
                                    "pre_spill" if b["latest"] <= SPILL[site] else "spans_spill"),
                 "E1_lead": lead_status(lo, hi), "E2_feature": feature_status(a["feature_code"], b["feature_code"]),
                 "E3_coverage": coverage_status(a["present"], b["present"], shared),
                 "E4_transects": transect_status(a["transect_set"], b["transect_set"]),
                 "target_source": b["source"]}
            ok, reasons = qualify(r)
            r["eligible"] = ok
            r["exclusions"] = ";".join(reasons)
            rows.append(r)
    return rows


def addendum_b_text(protocol: str) -> str:
    """The frozen Addendum B block: from its heading up to (not including) the blank line before the next level-2 heading,
    or to the end of the file. Section 10 (results) follows it and is outside the checksum."""
    start = protocol.index("## Addendum B (")
    end = protocol.find("\n## ", start + 5)
    return protocol[start:] if end < 0 else protocol[start:end]


def evaluate() -> dict:
    if not FREEZE.exists():
        raise SystemExit(f"{FREEZE} is missing: Addendum B must be frozen before qualification")
    frozen = FREEZE.read_text(encoding="utf-8").split("SHA-256: ")[1].split()[0]
    block = addendum_b_text((ROOT / "docs" / "EXTERNAL_RETREAT_PROTOCOL.md").read_text(encoding="utf-8"))
    if hashlib.sha256(block.encode("utf-8")).hexdigest() != frozen:
        raise SystemExit("Addendum B text differs from its frozen checksum; record a new version before qualifying")
    rows = candidates(iv20_editions(), later_editions())
    elig = [r for r in rows if r["eligible"]]
    files = [DATA / n for n in ("shoreline_dates.csv", "later_editions.csv", "site_edition_coverage.csv")]
    return {"protocol": PROTOCOL, "addendum_B_sha256": frozen, "lead_window_years": [LEAD_LO, LEAD_HI],
            "operational_tolerance": "pending (no owner-approved error or bias tolerance); descriptive scoring only",
            "n_candidates": len(rows), "n_eligible": len(elig),
            "eligible_sites": sorted({r["site"] for r in elig}),
            "determination": ("no eligible interval: nothing extracted or scored under IV-2.1" if not elig else
                              f"{len(elig)} eligible interval(s): extract and score under Addendum B.5"),
            "data_sha256": {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
            "candidates": rows}


def write(rec: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "qualification_record.json").write_text(json.dumps(rec, indent=1, default=str) + "\n", encoding="utf-8", newline="\n")
    with open(OUT / "candidates.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rec["candidates"][0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rec["candidates"])
    lines = [f"External retreat qualification {PROTOCOL}", f"Addendum B SHA-256: {rec['addendum_B_sha256']}",
             f"Lead window: {LEAD_LO}-{LEAD_HI} years (whole possible lead)", f"Operational tolerance: {rec['operational_tolerance']}",
             f"Candidates: {rec['n_candidates']}; eligible: {rec['n_eligible']}", f"Determination: {rec['determination']}", ""]
    for r in rec["candidates"]:
        lines.append(f"{r['site']:15s} {r['cutoff_edition']:24s} -> {r['target_edition']:36s} lead {r['lead_min_years']:5.2f}-"
                     f"{r['lead_max_years']:5.2f} yr  {'ELIGIBLE' if r['eligible'] else 'excluded: ' + r['exclusions']}")
    (OUT / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))


def main() -> int:
    write(evaluate())
    return 0


if __name__ == "__main__":
    sys.exit(main())
