"""Metadata-only qualification of the Refugio (Plains Line 901, 2015) DIVER chemistry export for an external test of the
DWH soil PAH decline model `pah-decline-v1`. Same questions as validation/evthd_qualification.py: (A) full frozen model,
(B) frozen class-rate forecast anchored at a first station measurement against persistence, (C) blocking fields.

Source  : NOAA DIVER Explorer export DIVER_Explorer_Refugio_DARP_All_NRDA_Chemistry_Analysis_Results_2020_04.zip, kept in
          gitignored data/raw/refugio_diver/ and verified by size, SHA-256 and ZIP CRCs (retrieval_log.json beside it).
Reads   : every column EXCEPT Analysis_Result. Detection_Limit and Total_Organic_Carbon_(pct) are checked only for presence
          (numeric and positive), never summarised. Analyte names are read to test the 58-compound panel.
Unit    : sample = Sample_ID; station = Station-Site (a persistent DIVER station id); visit = station x date. Lab
          duplicates (Sample_Type LD/LT) and several samples at one visit count once.
Writes  : results/refugio_qualification/{attrition.csv, panel_by_sample.csv, field_audit.csv, qualification_record.json,
          summary.txt}
Run     : python -m validation.refugio_qualification
Nothing here fits or scores a model or changes a registry state.
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import zipfile
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from validation.evthd_qualification import attrition, dwh_requirements  # noqa: E402

RAW = ROOT / "data" / "raw" / "refugio_diver"
OUT = ROOT / "results" / "refugio_qualification"
ZIP = "DIVER_Explorer_Refugio_DARP_All_NRDA_Chemistry_Analysis_Results_2020_04.zip"
CSV = "DIVER_Explorer_Refugio_DARP_All_NRDA_Chemistry_Analysis_Results_2020_04.csv"
URL = ("https://www.diver.orr.noaa.gov/documents/20233/228209/"
       "DIVER_Explorer_Refugio_DARP_All_NRDA_Chemistry_Analysis_Results_2020_04.zip/df1a4d25-ff33-26da-2d2d-5ca1a845faa3")
ZIP_BYTES, ZIP_SHA256 = 959957, "96e3628231ae08f70ceaf33bf98dca09e043dc5f4ef18bc60a7301d540f0834c"
SPILL_DATE = date(2015, 5, 19)                          # Refugio / Plains All American Line 901 release
PAH_TYPE = "Polycyclic aromatic hydrocarbons"
OUTCOME_COLUMN = "Analysis_Result"                       # never read
DRY_UNITS = {"ppb", "ug/kg", "µg/kg", "ng/g"}
NOT_DEFINED = {"", "NOT DEFINED", "NAN", "NONE"}


# ================================================================== bytes

def verified_zip(path: Path | None = None) -> bytes:
    b = (path or RAW / ZIP).read_bytes()
    if len(b) != ZIP_BYTES or hashlib.sha256(b).hexdigest() != ZIP_SHA256:
        raise RuntimeError(f"{ZIP}: {len(b)} bytes, SHA-256 {hashlib.sha256(b).hexdigest()}; recorded {ZIP_BYTES}, {ZIP_SHA256}")
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        bad = z.testzip()
    if bad:
        raise RuntimeError(f"{ZIP}: CRC failure in {bad}")
    return b


def read_rows(zbytes: bytes) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(zbytes)) as z:
        cols = pd.read_csv(z.open(CSV), nrows=0, encoding="latin-1").columns.tolist()
        keep = [c for c in cols if c != OUTCOME_COLUMN]
        return pd.read_csv(z.open(CSV), usecols=keep, dtype=str, encoding="latin-1")


# ================================================================== pure helpers (tested)

def defined(s: pd.Series) -> pd.Series:
    return ~s.fillna("").astype(str).str.strip().str.upper().isin(NOT_DEFINED)


def positive_number(s: pd.Series) -> pd.Series:
    x = pd.to_numeric(s, errors="coerce")
    return x.notna() & (x > 0)


def sample_table(rows: pd.DataFrame) -> pd.DataFrame:
    """One row per Sample_ID with PAH results: metadata needed by the attrition rules (no result values)."""
    p = rows[rows.Analysis_Type == PAH_TYPE].copy()
    if p.empty:
        return pd.DataFrame(columns=["Sample_ID", "station", "day", "matrix", "lab_matrix", "habitat", "basis_ok",
                                     "basis_wet", "upper", "lower", "dl_present", "toc_present", "analytes"])
    unit = p.Analysis_Result_Unit.fillna("").str.strip().str.lower()
    basis = p.Measurement_Basis.fillna("").str.strip().str.upper()
    p = p.assign(_ok=basis.eq("DRY") & unit.isin(DRY_UNITS), _wet=basis.isin(["WET", "WET WEIGHT"]),
                 _dl=positive_number(p.Detection_Limit), _toc=positive_number(p["Total_Organic_Carbon_(pct)"]))
    g = p.groupby("Sample_ID")
    t = pd.DataFrame({
        "station": g["Station-Site"].first().where(g["Station-Site"].first().pipe(defined), ""),
        "day": pd.to_datetime(g.Date.first(), errors="coerce"),
        "matrix": g.Collection_Matrix.first(), "lab_matrix": g["Lab-Result_Matrix"].agg(lambda s: ";".join(sorted(set(s)))),
        "habitat": g.Habitat_Type.first(), "basis_ok": g._ok.all(), "basis_wet": g._wet.any(),
        "upper": pd.to_numeric(g.Sample_Upper_Depth.first(), errors="coerce"),
        "lower": pd.to_numeric(g.Sample_Lower_Depth.first(), errors="coerce"),
        "dl_present": g._dl.all(), "toc_present": g._toc.any(), "analytes": g.Analysis.agg(lambda s: frozenset(s))})
    return t.reset_index()


def repeat_summary(d: pd.DataFrame) -> dict:
    v = d[(d.station != "") & d.day.notna()].groupby(["station", "day"]).size()
    per = v.groupby(level=0).size()
    return {"samples": int(d.Sample_ID.nunique()), "stations": int(len(per)), "visits": int(len(v)),
            "stations_2plus_visits": int((per >= 2).sum()), "repeat_visits": int((per[per >= 2] - 1).sum())}


def classify(t: pd.DataFrame, rule: str, window=None, compounds=None) -> pd.Series:
    s = pd.Series("unknown", index=t.index)
    if rule == "matrix":
        s[:] = "incompatible"
        s[(t.matrix == "Sediment") & ~t.lab_matrix.str.contains("Oil")] = "ok"
    elif rule == "habitat_marsh":
        h = t.habitat.fillna("").str.lower()
        s[:] = "incompatible"
        s[h.str.contains("marsh")] = "ok"
        s[~defined(t.habitat)] = "unknown"
    elif rule == "basis_units":
        s[t.basis_ok] = "ok"
        s[t.basis_wet] = "incompatible"
    elif rule == "time_support":
        yrs = (t.day - pd.Timestamp(SPILL_DATE)).dt.days / 365.25
        s[yrs.notna()] = "incompatible"
        s[yrs.notna() & (yrs >= window[0]) & (yrs <= window[1])] = "ok"
    elif rule == "station":
        s[t.station != ""] = "ok"
    elif rule == "depth_interval":
        s[t.upper.notna() & t.lower.notna() & (t.lower > t.upper)] = "ok"
    elif rule == "censoring":
        s[t.dl_present] = "ok"
    elif rule == "toc_covariate":
        s[t.toc_present] = "ok"
    elif rule == "oiling_class":
        pass                                             # no SCAT or oiling field in the export
    elif rule == "panel_58":
        need = frozenset(compounds)
        s[:] = "incompatible"
        s[t.analytes.map(lambda a: need <= a)] = "ok"
    else:
        raise ValueError(rule)
    return s


# ================================================================== run

def evaluate() -> dict:
    zb = verified_zip()
    rows = read_rows(zb)
    req = dwh_requirements()
    window = tuple(req["time_support_years"])
    t = sample_table(rows)
    missing_by_sample = t.analytes.map(lambda a: len(set(req["compounds"]) - a))
    steps = [
        ("matrix_sediment_not_oil", classify(t, "matrix"), "Collection_Matrix Sediment; tissue, water and oil removed"),
        ("habitat_salt_marsh", classify(t, "habitat_marsh"), "Habitat_Type contains 'marsh'; other named habitats incompatible; 'Not Defined' unknown"),
        ("basis_dry_ppb", classify(t, "basis_units"), "Measurement_Basis DRY and unit ppb/ug/kg/ng/g"),
        ("dates_in_dwh_support", classify(t, "time_support", window=window),
         f"years since 2015-05-19 within the DWH support {window[0]}-{window[1]}"),
        ("station_id", classify(t, "station"), "Station-Site defined (persistent DIVER station id)"),
        ("depth_interval", classify(t, "depth_interval"), "upper and lower depth present"),
        ("censoring_detection_limits", classify(t, "censoring"), "positive Detection_Limit on every PAH row (presence only)"),
        ("toc_covariate", classify(t, "toc_covariate"), "positive TOC present (presence only)"),
        ("panel_58_compounds", classify(t, "panel_58", compounds=req["compounds"]), "all 58 DWH compounds reported for the sample"),
        ("oiling_class", classify(t, "oiling_class"), "no SCAT or oiling field; not inferred from concentrations"),
    ]
    att = attrition(t, steps, summary=repeat_summary, start_note="samples with PAH results (Analysis_Type PAH)")
    hab = t.groupby(t.matrix + " | " + t.habitat.fillna("")).Sample_ID.nunique().to_dict()
    prov = t
    for name, st, _ in steps:
        if name in ("habitat_salt_marsh", "oiling_class"):
            continue                                      # provisional: ignore the habitat and class blockers only
        prov = prov[st.reindex(prov.index) != "incompatible"]
    sed = t[t.matrix == "Sediment"]
    field_audit = pd.DataFrame([
        {"requirement": "salt-marsh soil", "status": "incompatible", "detail": f"habitats with PAH samples: {hab}; no marsh, no Soil collection matrix"},
        {"requirement": "persistent station", "status": "available", "detail": "Station-Site"},
        {"requirement": "dry-weight ppb", "status": "available for sediment", "detail": "sediment PAH rows DRY, ug/Kg"},
        {"requirement": "58-compound panel", "status": "see attrition", "detail": f"sediment samples missing 0 compounds: {int((missing_by_sample[sed.index] == 0).sum())} of {len(sed)}"},
        {"requirement": "censoring / detection limits", "status": "available", "detail": "Qualifier_Code (U etc.) and Detection_Limit"},
        {"requirement": "TOC covariate", "status": "column present", "detail": "Total_Organic_Carbon_(pct), presence only"},
        {"requirement": "depth interval", "status": "available", "detail": "Sample_Upper_Depth / Sample_Lower_Depth (cm)"},
        {"requirement": "oiling class (SCAT)", "status": "unknown", "detail": "no oiling field in the export"},
        {"requirement": "time since spill in support", "status": "available", "detail": f"DWH support {window[0]}-{window[1]} yr = 2016-05-08 to 2019-01-08 for Refugio; sampling ended 2017-06-28"},
        {"requirement": "repeat visits", "status": "insufficient", "detail": "see attrition: stations with two or more visits"},
    ])
    final = att.iloc[-1]
    decisions = {
        "A_full_model": {"eligible": False, "eligible_stations": int(final.strict_stations),
                         "repeat_visits": int(final.strict_repeat_visits),
                         "blocking": ["no salt-marsh soil: PAH samples are beach, subtidal, rocky intertidal, surf-zone or "
                                      "undefined sediment, tissue, water and oil", "no SCAT oiling class",
                                      "no station with two in-support sediment visits",
                                      "frozen Tobit/proxy-limit step cannot be replayed at an unseen campaign"]},
        "B_class_rate_vs_persistence": {"eligible": False, "eligible_stations_strict": int(final.strict_stations),
                                        "repeat_visits_strict": int(final.strict_repeat_visits),
                                        "provisional_ignoring_habitat_and_class": repeat_summary(prov) if len(prov) else {},
                                        "blocking": ["habitat outside the model's salt-marsh scope",
                                                     "oiling class unknown (no defensible class k)",
                                                     "no station with an anchor and a later visit inside the DWH time support"]},
    }
    return {"question": "external test of pah-decline-v1 on Refugio DIVER chemistry (metadata only)",
            "run_date": date.today().isoformat(), "source": {"url": URL, "zip": ZIP, "bytes": ZIP_BYTES, "sha256": ZIP_SHA256,
                                                             "crc_ok": True, "outcome_column_not_read": OUTCOME_COLUMN},
            "rows": len(rows), "samples_with_pah": int(len(t)),
            "sediment_pah": repeat_summary(sed) if len(sed) else {}, "habitats_with_pah": hab,
            "attrition": att.to_dict("records"), "decisions": decisions,
            "reuse": {"model_development": "none: pah-decline-v1 uses only DWH DIVER files",
                      "literature_evidence": "no Refugio source in data/knowledge (searched 'Refugio', 'Plains', 'Line 901')"},
            "attrition_df": att, "field_audit": field_audit,
            "panel_by_sample": t.assign(missing_dwh_compounds=missing_by_sample)[
                ["Sample_ID", "station", "day", "matrix", "habitat", "missing_dwh_compounds"]]}


def summary_text(rec: dict) -> str:
    att = pd.DataFrame(rec["attrition"])
    a, b = rec["decisions"]["A_full_model"], rec["decisions"]["B_class_rate_vs_persistence"]
    return "\n".join([
        "Refugio DIVER qualification for an external test of pah-decline-v1 (metadata only; Analysis_Result not read)",
        f"Source: {rec['source']['zip']} {rec['source']['bytes']} bytes SHA-256 {rec['source']['sha256']} (CRC ok)",
        f"Rows {rec['rows']}; samples with PAH {rec['samples_with_pah']}; sediment PAH {rec['sediment_pah']}",
        f"Habitats with PAH samples: {rec['habitats_with_pah']}", "",
        att[["step", "lenient_samples", "lenient_stations", "lenient_stations_2plus_visits", "lenient_repeat_visits",
             "strict_samples", "strict_stations", "removed_incompatible", "unknown_flagged"]].to_string(index=False), "",
        f"A full model: eligible={a['eligible']}; stations {a['eligible_stations']}; blocking: " + "; ".join(a["blocking"]),
        f"B class rate vs persistence: eligible={b['eligible']}; strict stations {b['eligible_stations_strict']}; provisional "
        f"ignoring habitat and class {b['provisional_ignoring_habitat_and_class']}; blocking: " + "; ".join(b["blocking"]),
        f"Reuse: {rec['reuse']}", "Nothing fitted or scored; no registry change."]) + "\n"


def write(rec: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rec["attrition_df"].to_csv(OUT / "attrition.csv", index=False, lineterminator="\n")
    rec["field_audit"].to_csv(OUT / "field_audit.csv", index=False, lineterminator="\n")
    rec["panel_by_sample"].to_csv(OUT / "panel_by_sample.csv", index=False, lineterminator="\n")
    slim = {k: v for k, v in rec.items() if k not in ("attrition_df", "field_audit", "panel_by_sample")}
    (OUT / "qualification_record.json").write_text(json.dumps(slim, indent=1, default=str), encoding="utf-8")
    (OUT / "summary.txt").write_text(summary_text(rec), encoding="utf-8")


def main() -> int:
    rec = evaluate()
    write(rec)
    print(summary_text(rec))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
