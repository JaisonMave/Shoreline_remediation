"""Metadata-only qualification of the EVTHD (Exxon Valdez) files for an external test of the DWH soil PAH decline model.

Question: can data/external/evthd_goa support (A) a replay of the frozen DWH model `pah-decline-v1`, or (B) a frozen
class-rate forecast anchored at a first station measurement and compared with persistence? If neither, (C) which fields
prevent each test?

Reads   : Sample.csv (all columns; none is a concentration), CollectionMethods.csv, Non-EVOS_SINs.csv, metadata_EML.xml and,
          from PAH.csv, ONLY the columns in PAH_METADATA_COLUMNS (identifiers, matrix, unit, lab and replicate fields) plus
          its header names. No concentration, surrogate recovery, summary or trend is read.
Bytes   : each file is verified against the SHA-256 in data/external/evthd_goa/SOURCE.md. If the Windows working copy
          differs (CRLF conversion), the committed blob (`git cat-file blob HEAD:<path>`) is verified and used instead; the
          representation used is recorded.
Rules   : each attrition step classifies every remaining sample as compatible, incompatible or unknown. Only incompatible
          samples are removed; unknowns are carried and counted, and a strict count removes them too. A visit is one
          proxy station on one date: several samples (aliquots, SINs) or lab replicates at one visit count once.
          No oiling class is inferred from any concentration.
Writes  : results/evthd_qualification/{attrition.csv, panel_crosswalk.csv, field_audit.csv, qualification_record.json,
          summary.txt}
Run     : python -m validation.evthd_qualification
Nothing here fits or scores a model or changes a registry state.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DATA = ROOT / "data" / "external" / "evthd_goa"
OUT = ROOT / "results" / "evthd_qualification"
DWH_CARD = ROOT / "models" / "pah_decline_v1.json"
DWH_LOG = ROOT / "results" / "pah_decline" / "processing_log.txt"
DWH_CELLS = ROOT / "results" / "pah_decline" / "station_campaign.csv"
EVOS_DATE = date(1989, 3, 24)                       # Exxon Valdez grounding
DWH_T0 = date(2010, 4, 20)                          # validation/diver_soil.py T0
PAH_METADATA_COLUMNS = ["Funding", "Sin", "type", "Rep", "LAB", "strMAT", "AnalysisType", "Units"]
STATION_DP = 4                                      # proxy station = location code + coordinates rounded to 4 dp (~11 m)
STATION_DP_SENSITIVITY = 3                          # ~110 m, reported only
OIL_SUBMATRIX = {"OIL", "BULKOIL", "STOM OIL", "EXP."}

# EVTHD PAH.csv column code -> DWH compound name (validation/diver_soil.py final list of 58), decided from names only.
# "isomer_excluded": an individual alkyl isomer that the DWH sum removes to avoid double counting.
CROSSWALK = {
    "Naph": "Naphthalene", "Menap2": "isomer_excluded", "MENAP1": "isomer_excluded", "DIMETH": "isomer_excluded",
    "C2NAPH": "C2-Naphthalenes", "TRIMETH": "isomer_excluded", "C3NAPH": "C3-Naphthalenes", "C4NAPH": "C4-Naphthalenes",
    "BIPHENYL": "Biphenyl", "ACENTHY": "Acenaphthylene", "ACENTHE": "Acenaphthene", "FLUORENE": "Fluorene",
    "C1FLUOR": "C1-Fluorenes", "C2FLUOR": "C2-Fluorenes", "C3FLUOR": "C3-Fluorenes", "C4FLUOR": None,
    "DITHIO": "Dibenzothiophene", "C1DITHIO": "C1-Dibenzothiophenes", "C2DITHIO": "C2-Dibenzothiophenes",
    "C3DITHIO": "C3-Dibenzothiophenes", "C4DITHIO": "C4-Dibenzothiophenes", "PHENANTH": "Phenanthrene",
    "MEPHEN1": "isomer_excluded", "C1PHENAN": "C1-Phenanthrenes/anthracenes", "C2PHENAN": "C2-Phenanthrenes/anthracenes",
    "C3PHENAN": "C3-Phenanthrenes/anthracenes", "C4PHENAN": "C4-Phenanthrenes/anthracenes", "ANTHRA": "Anthracene",
    "FLUORANT": "Fluoranthene", "PYRENE": "Pyrene", "C1FLUORA": "C1-Fluoranthenes/pyrenes",
    "C2FLUORA": "C2-Fluoranthenes/pyrenes", "C3FLUORA": "C3-Fluoranthenes/pyrenes", "C4FLUORA": "C4-Fluoranthenes/pyrenes",
    "BENANTH": "Benzo(a)anthracene", "CHRYSENE": "Chrysene + Triphenylene", "C1CHRYS": "C1-Chrysenes",
    "C2CHRYS": "C2-Chrysenes", "C3CHRYS": "C3-Chrysenes", "C4CHRYS": "C4-Chrysenes",
    "BENZOBFL": "Benzo(b)fluoranthene", "BENZOKFL": "Benzo(j+k)fluoranthene", "BENEPY": "Benzo(e)pyrene",
    "BENAPY": "Benzo(a)pyrene", "PERYLENE": "Perylene", "INDENO": "Indeno(1,2,3-c,d)pyrene",
    "DIBENZ": "Dibenzo(a,h+a,c)anthracene", "BENZOP": "Benzo(g,h,i)perylene"}
# Name matches that are not exact analytical equivalents (co-elution or partial coverage).
CROSSWALK_CAVEAT = {"CHRYSENE": "DWH reports chrysene + triphenylene; EVTHD co-elution unknown",
                    "BENZOKFL": "DWH reports benzo(j+k); EVTHD benzo(k) only by name",
                    "DIBENZ": "DWH reports dibenzo(a,h+a,c); EVTHD dibenz(a,h) only by name",
                    "ANTHRA": "EML definition says 'benzo(a)anthracene'; code read as anthracene",
                    "FLUORANT": "EML definition says 'benzo(b)fluoranthene'; code read as fluoranthene",
                    "PYRENE": "EML definition says 'ideno(1,2,3-cd)pyrene'; code read as pyrene"}
SURROGATES = {"NaphD8", "Acend10", "Phend10", "Anthra10", "Banth12", "Chryd12", "Benad12", "Peryd12"}


# ================================================================== bytes

def manifest() -> dict:
    """{file: (bytes, sha256)} from SOURCE.md."""
    text = (DATA / "SOURCE.md").read_text(encoding="utf-8")
    return {n: (int(s.replace(",", "")), h)
            for n, s, h in re.findall(r"\| `([^`]+)` \| ([\d,]+) \| `([0-9a-f]{64})` \|", text)}


def verified_bytes(name: str, man: dict | None = None, git_blob=None) -> tuple[bytes, str]:
    """Bytes matching the manifest and which representation supplied them ('worktree' or 'git HEAD blob')."""
    man = man or manifest()
    size, digest = man[name]
    b = (DATA / name).read_bytes()
    if len(b) == size and hashlib.sha256(b).hexdigest() == digest:
        return b, "worktree"
    rel = (DATA / name).relative_to(ROOT).as_posix()
    blob = (git_blob or _git_blob)(rel)
    if len(blob) == size and hashlib.sha256(blob).hexdigest() == digest:
        return blob, "git HEAD blob"
    raise RuntimeError(f"{name}: neither the working copy nor the HEAD blob matches the manifest SHA-256 {digest}")


def _git_blob(rel: str) -> bytes:
    return subprocess.run(["git", "cat-file", "blob", f"HEAD:{rel}"], cwd=ROOT, capture_output=True, check=True).stdout


# ================================================================== pure helpers (tested)

def norm(s: pd.Series) -> pd.Series:
    return s.fillna("").astype(str).str.strip().str.upper()


def parse_dates(s: pd.Series) -> pd.Series:
    """'26-Mar-89' -> Timestamp; unparseable -> NaT."""
    return pd.to_datetime(s, format="%d-%b-%y", errors="coerce")


def exclude_non_evos(sample: pd.DataFrame, pah_sins: set, non_evos: set) -> tuple[pd.DataFrame, dict]:
    """Join samples to PAH records and remove non-EVOSTC SINs. Returns (kept, counts)."""
    has_pah = sample.Sin.isin(pah_sins)
    non = sample.Sin.isin(non_evos) | (norm(sample.FundingSource) != "EVOSTC")
    kept = sample[has_pah & ~non]
    return kept, {"no_pah_record": int((~has_pah).sum()), "non_evos": int((has_pah & non).sum()),
                  "non_evos_sins_listed": len(non_evos), "non_evos_sins_in_sample": int(sample.Sin.isin(non_evos).sum()),
                  "non_evos_sins_in_pah": len(non_evos & pah_sins)}


def station_key(d: pd.DataFrame, dp: int = STATION_DP) -> pd.Series:
    """Proxy station: location code + rounded coordinates. Missing coordinates -> '' (unresolvable)."""
    lat, lon = pd.to_numeric(d.LAT, errors="coerce"), pd.to_numeric(d.LONG, errors="coerce")
    ok = lat.notna() & lon.notna()
    key = norm(d.location) + "|" + lat.round(dp).astype(str) + "|" + lon.round(dp).astype(str)
    return key.where(ok, "")


def visits(d: pd.DataFrame, dp: int = STATION_DP) -> pd.DataFrame:
    """One row per (proxy station, date): aliquots and SINs at one visit collapse to one visit."""
    v = d.assign(station=station_key(d, dp), day=parse_dates(d.DateCollected))
    v = v[(v.station != "") & v.day.notna()]
    return v.groupby(["station", "day"]).agg(n_samples=("Sin", "nunique")).reset_index()


def repeat_summary(d: pd.DataFrame, dp: int = STATION_DP) -> dict:
    v = visits(d, dp)
    per = v.groupby("station").size()
    return {"samples": int(d.Sin.nunique()), "stations": int(len(per)), "visits": int(len(v)),
            "stations_2plus_visits": int((per >= 2).sum()), "repeat_visits": int((per[per >= 2] - 1).sum())}


def years_since(day: pd.Series, origin: date) -> pd.Series:
    return (day - pd.Timestamp(origin)).dt.days / 365.25


def classify(d: pd.DataFrame, rule: str, units: pd.Series | None = None, window: tuple | None = None) -> pd.Series:
    """Per-sample status for one rule: 'ok', 'incompatible' or 'unknown'."""
    s = pd.Series("unknown", index=d.index)
    if rule == "sample_type":
        t = norm(d.SampleType)
        s[t == "ENV"] = "ok"
        s[t.isin(["EXP", "BLANK", "OIL", "SPIKE"])] = "incompatible"
    elif rule == "qc":
        q = norm(d.QCERROR)
        s[q == "GOOD"] = "ok"
        s[q == "BIAS"] = "incompatible"
    elif rule == "matrix":
        m, sub = norm(d.matrix), norm(d.SubMatrix)
        s[:] = "incompatible"
        s[(m == "SEDIMENT") & ~sub.isin(OIL_SUBMATRIX)] = "ok"
    elif rule == "units":
        u = units.reindex(d.Sin).fillna("").to_numpy()
        s[:] = "unknown"                                    # blank unit or bare 'ng/g': basis not stated
        s[pd.Series(u, index=d.index).str.contains("wet|device|/L|oil", case=False) |
          pd.Series(u, index=d.index).isin(["ng"])] = "incompatible"
    elif rule == "time_support":
        t = years_since(parse_dates(d.DateCollected), EVOS_DATE)
        s[t.notna() & (t >= window[0]) & (t <= window[1])] = "ok"
        s[t.notna() & ~((t >= window[0]) & (t <= window[1]))] = "incompatible"
    elif rule == "station":
        s[:] = "unknown"
        s[station_key(d) != ""] = "ok"
    elif rule == "habitat_marsh":
        text = (d.reindex(columns=["Project", "invest", "comment", "location", "SubMatrix"]).fillna("")
                .astype(str).agg(" ".join, axis=1).str.lower())
        s[text.str.contains("marsh")] = "ok"                # textual indication only, unverified
    elif rule in ("soil_depth_interval", "oiling_class", "censoring", "toc_covariate"):
        pass                                                # no field exists in the files: unknown for every sample
    else:
        raise ValueError(rule)
    return s


def unit_by_sin(pah_meta: pd.DataFrame) -> pd.Series:
    """One unit string per SIN over its PAH rows; conflicting units -> 'conflict'."""
    u = pah_meta.assign(Units=pah_meta.Units.fillna("").str.strip()).groupby("Sin").Units.agg(
        lambda x: (sorted(set(x) - {""}) or [""])[0] if len(set(x) - {""}) <= 1 else "conflict")
    return u


def attrition(sample: pd.DataFrame, steps: list, summary=None,
              start_note: str = "Sample.csv records with a PAH record, EVOSTC-funded") -> pd.DataFrame:
    """Apply steps in order. Each step is (name, status Series over `sample` index, note). Incompatible removed; unknown
    carried. Counts per step for the lenient cohort (unknowns kept) and the strict cohort (unknowns removed too).
    `summary` maps a frame to {samples, stations, visits, stations_2plus_visits, repeat_visits} (default: EVTHD proxy)."""
    summary = summary or repeat_summary
    lenient = strict = sample
    rows = [{"step": "start", **_counts(lenient, "lenient", summary), **_counts(strict, "strict", summary),
             "removed_incompatible": 0, "unknown_flagged": 0, "note": start_note}]
    for name, status, note in steps:
        st = status.reindex(lenient.index)
        removed = int((st == "incompatible").sum())
        unknown = int((st == "unknown").sum())
        lenient = lenient[st != "incompatible"]
        sst = status.reindex(strict.index)
        strict = strict[sst == "ok"]
        rows.append({"step": name, **_counts(lenient, "lenient", summary), **_counts(strict, "strict", summary),
                     "removed_incompatible": removed, "unknown_flagged": unknown, "note": note})
    return pd.DataFrame(rows)


def _counts(d: pd.DataFrame, prefix: str, summary=None) -> dict:
    if len(d) == 0:
        return {f"{prefix}_{k}": 0 for k in ("samples", "stations", "visits", "stations_2plus_visits", "repeat_visits")}
    return {f"{prefix}_{k}": v for k, v in (summary or repeat_summary)(d).items()}


# ================================================================== DWH model requirements

def dwh_requirements() -> dict:
    card = json.loads(DWH_CARD.read_text(encoding="utf-8"))
    t = pd.read_csv(DWH_CELLS, usecols=["t"]).t                      # time since spill only; no concentration column
    comp = []
    for line in DWH_LOG.read_text(encoding="utf-8").splitlines():
        if line.startswith("[compounds] final list"):
            comp = [c.strip() for c in line.split(":", 1)[1].split(";")]
    return {
        "card_state": card["state"], "card_model_text": card["model"],
        "prediction_rule": "ln y(target) = ln y(anchor) - k[SCAT oiling class] x (t_target - t_anchor); same station and "
                           "depth class; pooled k if the class has < 3 multi-campaign training stations "
                           "(validation/pah_decline.py predict_m1)",
        "card_vs_code": "The card says 'with total organic carbon and campaign'. In code M1 has no TOC or campaign term; TOC "
                        "(ln) and campaign dummies enter only the per-compound Tobit imputation of non-detects "
                        "(src/shoreline_remediation/diver_soil.py impute).",
        "time_origin": DWH_T0.isoformat(), "time_support_years": [round(float(t.min()), 3), round(float(t.max()), 3)],
        "outcome": "sum of 58 named compounds (parent + C1-C4 alkyl groups), soil, dry weight, ppb (ug/kg), qualifier-R rows "
                   "dropped, station x campaign x depth-class median",
        "compounds": comp,
        "oiling_classes": card["training_range"]["oiling_classes"],
        "oiling_source": "SCAT maximum oiling class of the nearest surveyed DWH shoreline within 100 m (ASSUMED); 'unknown' "
                         "= no SCAT segment within 100 m",
        "censoring": "non-detects: Detection_Extent flag; proxy limit = 5th percentile of detects per compound x DWH "
                     "campaign; Tobit on ln TOC + DWH campaign dummies (+ depth); fallback half proxy limit",
        "depth": "depth class 0-2 cm grab vs deeper core (top 50 cm)",
        "frozen_parameters_available": {k: v.get("k_per_year") for k, v in card["half_life_years_by_class"].items()},
        "parameters_only_as_class_summaries": ["k per oiling class and pooled (card, results/pah_decline/by_oiling_class.csv)"],
        "parameters_not_persisted": ["mixed-model fixed effects other than k (class intercepts, depth effect)",
                                     "Tobit coefficients and sigma per compound", "proxy limits per compound x campaign",
                                     "pooled-residual 90% prediction-interval bounds are in summary outputs only"],
        "full_replay_at_unseen_campaign": "not possible as a frozen replay: the Tobit imputation has DWH-campaign dummies "
                                          "with no coefficient for a new campaign, and proxy limits are DWH-campaign "
                                          "quantiles; no serialized model object exists. The decline step itself needs "
                                          "only the anchor value, oiling class and k, which are available.",
        "original_baseline": "M0: each station keeps its first measured value (same depth class)",
    }


def panel_crosswalk(pah_header: list, dwh_compounds: list) -> pd.DataFrame:
    rows = []
    evthd_cols = [c for c in pah_header if c not in PAH_METADATA_COLUMNS + ["QCbatch", "LabSam", "Vol", "Proportion",
                                                                           "DryWt", "WetWt", "Catno", "comment"]
                  and c not in SURROGATES]
    mapped = {}
    for c in evthd_cols:
        tgt = CROSSWALK.get(c, "UNMAPPED")
        rows.append({"evthd_column": c, "dwh_compound": tgt or "", "status": (
            "isomer_excluded" if tgt == "isomer_excluded" else "no_dwh_counterpart" if tgt is None else
            "unmapped" if tgt == "UNMAPPED" else "caveat" if c in CROSSWALK_CAVEAT else "name_match"),
            "caveat": CROSSWALK_CAVEAT.get(c, "")})
        if tgt and tgt not in ("isomer_excluded", "UNMAPPED"):
            mapped[tgt] = c
    for comp in dwh_compounds:
        if comp not in mapped:
            rows.append({"evthd_column": "", "dwh_compound": comp, "status": "absent_in_evthd",
                         "caveat": "C1 homologue group not reported; only 1-/2-methyl isomers" if comp == "C1-Naphthalenes" else ""})
    return pd.DataFrame(rows)


def eml_summary(eml: bytes) -> dict:
    r = ET.fromstring(eml)
    ds = r.find("dataset")
    def txt(e):
        return " ".join(" ".join(e.itertext()).split()) if e is not None else ""
    ents = {}
    for e in ds:
        if e.tag in ("dataTable", "otherEntity"):
            ents[txt(e.find("entityName"))] = [txt(a.find("attributeName")) for a in e.iter("attribute")]
    abstract = txt(ds.find("abstract"))
    return {"title": txt(ds.find("title")), "coverage": txt(ds.find("coverage")), "entities": ents,
            "intellectual_rights": txt(ds.find("intellectualRights")) or "(empty in EML)",
            "mdl_in_csv_export": False,
            "abstract_notes": [s for s in ("dry or wet weight", "method detection limits", "source oil modeling")
                               if s.lower() in abstract.lower()]}


# ================================================================== run

def evaluate() -> dict:
    man = manifest()
    reps, raw = {}, {}
    for name in man:
        raw[name], reps[name] = verified_bytes(name, man)
    sample = pd.read_csv(io.BytesIO(raw["Sample.csv"]), dtype=str, encoding="latin-1")
    header = pd.read_csv(io.BytesIO(raw["PAH.csv"]), nrows=0, encoding="latin-1").columns.tolist()
    pah = pd.read_csv(io.BytesIO(raw["PAH.csv"]), dtype=str, encoding="latin-1", usecols=PAH_METADATA_COLUMNS)
    methods = pd.read_csv(io.BytesIO(raw["CollectionMethods.csv"]), header=None, names=["code", "description"], dtype=str)
    non_evos = set(pd.read_csv(io.BytesIO(raw["Non-EVOS_SINs.csv"]), dtype=str).Sin)
    eml = eml_summary(raw["metadata_EML.xml"])
    req = dwh_requirements()
    window = tuple(req["time_support_years"])

    keys = {"sample_sin_unique": bool(sample.Sin.is_unique), "sample_rows": len(sample),
            "pah_rows": len(pah), "pah_sins": int(pah.Sin.nunique()),
            "pah_rows_per_sin": pah.groupby("Sin").size().value_counts().sort_index().to_dict(),
            "pah_sins_without_sample": int((~pah.Sin.drop_duplicates().isin(sample.Sin)).sum()),
            "persistent_station_id_field": False,
            "station_fields_available": ["location (general area code, per EML not a coordinate)", "LAT", "LONG", "invest"],
            "collect_method_codes": int(len(methods)),
            "collect_methods_unmatched": sorted(set(norm(sample.CollectMethod)) - set(norm(methods.code)) - {""})}
    base, excl = exclude_non_evos(sample, set(pah.Sin), non_evos)
    units = unit_by_sin(pah)
    steps = [
        ("sample_type_ENV", classify(base, "sample_type"), "environmental samples; EXP/blank/oil/spike removed"),
        ("qc_GOOD", classify(base, "qc"), "QCERROR GOOD; BIAS removed; blank/NECD unknown"),
        ("matrix_sediment_not_oil", classify(base, "matrix"), "SEDIMENT; oil-type SubMatrix removed (DWH drops tarball/oil)"),
        ("units_basis", classify(base, "units", units=units), "PAH Units: wet/device/L/oil/ng incompatible; blank or 'ng/g' = basis unknown"),
        ("dates_in_dwh_support", classify(base, "time_support", window=window),
         f"years since 1989-03-24 within the DWH support {window[0]}-{window[1]}"),
        ("station_resolvable", classify(base, "station"), "location code and coordinates present (proxy station)"),
        ("habitat_salt_marsh", classify(base, "habitat_marsh"), "no habitat field; 'marsh' in text = indicated, else unknown"),
        ("soil_depth_interval", classify(base, "soil_depth_interval"), "depth is metres re MLLW, not a 0-2 cm / core interval"),
        ("oiling_class", classify(base, "oiling_class"), "no SCAT or oiling field; not inferred from concentrations"),
        ("censoring_detection_limits", classify(base, "censoring"), "no MDL or qualifier column in the CSV export"),
        ("toc_covariate", classify(base, "toc_covariate"), "no total organic carbon field (needed by the DWH Tobit step)"),
    ]
    att = attrition(base, steps)
    panel = panel_crosswalk(header, req["compounds"])
    n_dwh = len(req["compounds"])
    n_absent = int((panel.status == "absent_in_evthd").sum())
    lenient_final = att.iloc[-1]
    # provisional class-rate cohort: compatible-or-unknown on everything; report its repeats at the two proxy scales
    prov = base.copy()
    for _, st, _ in steps:
        prov = prov[st.reindex(prov.index) != "incompatible"]
    field_audit = pd.DataFrame([
        {"requirement": "spill attribution", "evthd_field": "FundingSource, Non-EVOS_SINs.csv", "status": "programme known; oil source per sample unknown",
         "detail": "all Sample.csv rows EVOSTC; 392 non-EVOS SINs exist only in PAH.csv and drop at the Sample join; EV-oil source modelling lives in the Access tool, not the CSV"},
        {"requirement": "persistent station", "evthd_field": "none (SIN is a sample id)", "status": "unknown (proxy only)",
         "detail": f"proxy = location + coordinates rounded to {STATION_DP} dp; unverified as a revisited station"},
        {"requirement": "habitat salt marsh", "evthd_field": "none", "status": "unknown",
         "detail": "text mentions of 'marsh' only at location DMARS (Death Marsh, 2008)"},
        {"requirement": "matrix soil", "evthd_field": "matrix, SubMatrix", "status": "sediment available", "detail": "intertidal/subtidal sediment; marsh soil not distinguished"},
        {"requirement": "depth class 0-2 cm / core", "evthd_field": "depth (m re MLLW), CollectMethod", "status": "unknown", "detail": "tidal elevation, not sample interval"},
        {"requirement": "dry-weight ppb", "evthd_field": "PAH.Units", "status": "mostly unknown; some incompatible (wet)", "detail": str(units.reindex(base.Sin).fillna("<none>").value_counts().to_dict())},
        {"requirement": "58-compound panel", "evthd_field": "PAH.csv column names", "status": "incompatible for the frozen sum",
         "detail": f"{n_absent} of {n_dwh} DWH compounds absent; see panel_crosswalk.csv"},
        {"requirement": "censoring / detection limits", "evthd_field": "none", "status": "unknown", "detail": "MDL filtering is an Access-tool feature; not in CSV"},
        {"requirement": "lab QA flags", "evthd_field": "QCERROR, Rep, LAB", "status": "available", "detail": "GOOD/BIAS per sample; replicate numbers per lab"},
        {"requirement": "oiling class (SCAT)", "evthd_field": "none", "status": "unknown", "detail": "would need an independent EVOS shoreline oiling survey joined by location"},
        {"requirement": "TOC covariate", "evthd_field": "none", "status": "unknown", "detail": "needed only by the DWH Tobit imputation"},
        {"requirement": "time since spill in support", "evthd_field": "DateCollected", "status": "available",
         "detail": f"DWH support {window[0]}-{window[1]} yr = {pd.Timestamp(EVOS_DATE) + pd.Timedelta(days=window[0]*365.25):%Y-%m-%d} to {pd.Timestamp(EVOS_DATE) + pd.Timedelta(days=window[1]*365.25):%Y-%m-%d} for EVOS"},
    ])
    decisions = {
        "A_full_model": {
            "eligible": False, "eligible_stations": 0, "repeat_visits": 0,
            "blocking": ["58-compound panel: " + f"{n_absent} of {n_dwh} compounds absent (benzothiophenes, naphthobenzothiophenes, "
                         "carbazole, dibenzofuran, retene, benzo(b)fluorene, benzo(a)fluoranthene, C1-naphthalene group)",
                         "no SCAT oiling class", "no detection limits or censoring flags", "no TOC",
                         "no soil depth interval", "no persistent station id",
                         "frozen Tobit/proxy-limit step cannot be replayed at an unseen campaign"],
            "supporting_fields": ["DateCollected", "matrix", "QCERROR", "LAT/LONG"],
        },
        "B_class_rate_vs_persistence": {
            "eligible": False, "eligible_stations_strict": int(lenient_final["strict_stations"]),
            "repeat_visits_strict": int(lenient_final["strict_repeat_visits"]),
            "provisional_if_unknowns_resolved": repeat_summary(prov) if len(prov) else {},
            "provisional_sensitivity_3dp": repeat_summary(prov, STATION_DP_SENSITIVITY) if len(prov) else {},
            "blocking": ["quantity: the frozen k is for the 58-compound sum; EVTHD can form only a subset sum, a different "
                         "quantity that needs its own protocol", "oiling class unknown (no defensible class k; the DWH "
                         "'unknown' class means no DWH SCAT segment within 100 m, not transferable)",
                         "salt-marsh habitat not established", "dry/wet basis unknown for most rows",
                         "detection limits unknown", "sample depth interval unknown", "station identity is a proxy"],
            "supporting_fields": ["DateCollected", "matrix", "QCERROR", "LAT/LONG", "location", "PAH.Units (where stated)"],
        },
    }
    reuse = {
        "model_development": "none: pah-decline-v1 uses only DIVER DWH files (src/shoreline_remediation/diver_soil.py, "
                             "validation/pah_decline.py); no EVTHD path in src/ or the model card",
        "literature_evidence": "Exxon Valdez publications appear in data/knowledge: 14 of 90 sources and 35 of 144 effects "
                               "(washing, bioremediation, natural attenuation; rocky, cobble and gravel shores). Two "
                               "natural-attenuation effects (D011, D012; Short et al., residual oil loss on gravel beaches) "
                               "come from the EVTHD originators' programme and may share samples with these files.",
        "independence_audit": "validation/intl_independence_audit.py mentions EVTHD only as an unrelated field value",
    }
    return {"question": "external test of pah-decline-v1 on EVTHD (metadata only)", "run_date": date.today().isoformat(),
            "representation": reps, "manifest_verified": True, "eml": eml, "keys": keys, "exclusion_join": excl,
            "dwh_requirements": req, "attrition": att.to_dict("records"), "panel_summary": panel.status.value_counts().to_dict(),
            "decisions": decisions, "reuse": reuse, "panel": panel, "field_audit": field_audit, "attrition_df": att}


def summary_text(rec: dict) -> str:
    a, b = rec["decisions"]["A_full_model"], rec["decisions"]["B_class_rate_vs_persistence"]
    att = pd.DataFrame(rec["attrition"])
    L = ["EVTHD qualification for an external test of pah-decline-v1 (metadata only; no concentration read)",
         f"Bytes: {rec['representation']}", f"Keys: {json.dumps(rec['keys'], default=str)}",
         f"Exclusion join: {rec['exclusion_join']}", "", "Attrition (lenient keeps unknowns; strict removes them):",
         att[["step", "lenient_samples", "lenient_stations", "lenient_stations_2plus_visits", "lenient_repeat_visits",
              "strict_samples", "strict_stations", "removed_incompatible", "unknown_flagged"]].to_string(index=False), "",
         f"Panel vs DWH 58: {rec['panel_summary']}", "",
         f"A full model: eligible={a['eligible']}; stations {a['eligible_stations']}; blocking: " + "; ".join(a["blocking"]),
         f"B class rate vs persistence: eligible={b['eligible']}; strict stations {b['eligible_stations_strict']}, repeat "
         f"visits {b['repeat_visits_strict']}; provisional if unknowns were resolved {b['provisional_if_unknowns_resolved']} "
         f"(3 dp: {b['provisional_sensitivity_3dp']})", "  blocking: " + "; ".join(b["blocking"]), "",
         "Reuse: " + json.dumps(rec["reuse"]), "Nothing fitted or scored; no registry change."]
    return "\n".join(L) + "\n"


def write(rec: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rec["attrition_df"].to_csv(OUT / "attrition.csv", index=False, lineterminator="\n")
    rec["panel"].to_csv(OUT / "panel_crosswalk.csv", index=False, lineterminator="\n")
    rec["field_audit"].to_csv(OUT / "field_audit.csv", index=False, lineterminator="\n")
    slim = {k: v for k, v in rec.items() if k not in ("panel", "field_audit", "attrition_df")}
    (OUT / "qualification_record.json").write_text(json.dumps(slim, indent=1, default=str), encoding="utf-8")
    (OUT / "summary.txt").write_text(summary_text(rec), encoding="utf-8")


def main() -> int:
    rec = evaluate()
    write(rec)
    print(summary_text(rec))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
