"""Independence audit for the international cases (docs/INTERNATIONAL_VALIDATION_PLAN.md, Stage 1.1).

Searches incident names, aliases and DOIs in the repository's training records, knowledge tables (literature effects, priors,
conditions), model cards, model and validation code, and historical replay outputs. Every hit is classified by the model or use
it can affect. A case that informed a coefficient, prior, rule or training row can still illustrate it but cannot
independently validate it.

Run    : python -m validation.intl_independence_audit
Writes : results/intl_validation/independence_audit.csv  (one row per hit)
         results/intl_validation/independence_summary.csv (one row per case x affected model/use)
The new case files themselves (data/external/intl_cases, the B-120 PDFs, this audit and the benchmark) are excluded.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "intl_validation"

ALIASES = {
    "INTL-B120-RAMISLAND": [r"Bouchard\s*(?:B-?)?120", r"\bB-?120\b", r"Ram Island", r"Leisure Shores", r"Buzzards?'? Bay"],
    # IV-2 (25 Nov 2026): the 1969 barge Florida spill at West Falmouth / Wild Harbor, Massachusetts.
    "INTL-FLORIDA-WILDHARBOR": [r"West Falmouth", r"Wild Harbo(u)?r", r"(barge|T/B)\s+Florida", r"\bFlorida\b"],
    "INTL-AMOCO-ILEGRANDE": [r"Amoco Cadiz", r"[IÎ]le[ -]Grande", r"Brittany", r"\bBaca\b", r"1987-1-459"],
    "INTL-HEBEI-TAEAN": [r"Hebei", r"Taean", r"s00244-017-0365-1", r"kiost", r"Yellow Sea"],
}
# Aliases that also name other incidents; their hits are kept but classified as possibly a different spill.
AMBIGUOUS = {r"Buzzards?'? Bay": "same waterbody; check whether the row is a different spill (T/B Florida 1969, Bouchard 65 1974)",
             r"Brittany": "same region; check whether the row is a different spill (e.g. Tanio, Erika)",
             r"\bBaca\b": "author surname of the primary study; other hits are unrelated field values (e.g. EVTHD)",
             r"\bFlorida\b": "also the US state (Deepwater Horizon beaches, Gulf records); check whether the row is the 1969 barge"}

# Path pattern -> (role, model or use it can affect). First match wins.
ROLES = [
    (r"^data/marsh_recovery_cases\.csv$", "training_data", "marsh_recovery_model (AFT recovery-time model) and validation/recovery_validation"),
    (r"^data/knowledge/literature_effects(\.csv|/)", "evidence_or_prior", "literature evidence grades used by decision_pipeline; F8 pooling"),
    (r"^data/knowledge/pooled_effects\.csv$", "evidence_or_prior", "pooled literature effects (literature_priors, decision_pipeline)"),
    (r"^data/knowledge/elicited_priors\.csv$", "evidence_or_prior", "elicited priors (literature_priors)"),
    (r"^data/knowledge/treatment_conditions\.csv$", "evidence_or_prior", "treatment conditions shown by decision_pipeline (advisory)"),
    (r"^data/knowledge/mangrove_screening\.csv$", "evidence_or_prior", "mangrove screening table (by analogy)"),
    (r"^data/knowledge/", "evidence_or_prior", "evidence catalogue and notes"),
    (r"^data/oil_properties\.csv$", "reference_table", "oil library (name match only)"),
    (r"^data/meta/", "catalogue", "data catalogue"),
    (r"^scripts/build_catalogue\.py$", "catalogue", "data catalogue metadata"),
    (r"^data/(external|raw)/map_points_v6_1(_[a-z]+)*/", "display_inputs",
     "V6.1 comprehensive-map point inputs (WorldCover/Landsat around each study location; read only by atlas_points for display, no model fit)"),
    (r"^data/(external|raw)/(map_points_v6_2(_[a-z]+)*|v6_2_habitat_reference|v6_2_input_quality)/", "quality_check_inputs",
     "V6.2 habitat-qualification evidence, qualified inventory and HQ-1.0 reference labels and input-quality logs (satellite, NWI, OSM, "
     "visual) at the map points; location tag only, no case outcome, no model fit"),
    (r"^data/external/hq11_sample/", "quality_check_inputs",
     "V8.1 HQ-1.1 annotation sample and chips (location tag only; no label, no case outcome, no model fit)"),
    (r"^data/raw/map_point_external_check_v1/", "external_check_inputs",
     "MPX-1.0 scorer inputs (pre-window Landsat and observation-unit structure); scored against, never fitted"),
    (r"^data/", "training_data", "other data file"),
    (r"^models/", "model_card", "model card / registry"),
    (r"^src/", "code", "production or model code"),
    (r"^validation/", "code", "validation code"),
    (r"^scripts/", "code", "scripts"),
    (r"^results/(historical|historical_v3|f11_validation|f11_validation_v5)/", "replay_output", "historical / F11 replay reports"),
    (r"^results/", "derived_output", "derived results (text echoed from evidence tables)"),
    (r"^docs/", "documentation", "documentation"),
]
SCAN_SUFFIXES = {".csv", ".json", ".md", ".py", ".txt"}
EXCLUDE = (r"^data/external/intl_cases/", r"^data/external/bouchard_120/", r"^results/intl_validation/",
           r"^validation/intl_", r"^src/shoreline_remediation/(intl_cases|ui_intl_cases)\.py$", r"^tests/test_intl",
           r"^docs/INTERNATIONAL_", r"^docs/reference/", r"^scripts/transcribe_b120_stakes\.py$", r"^results/projection_baseline",
           r"^data/external/ma_shoreline_change/", r"^results/intl_validation_iv2/", r"^validation/external_retreat",
           r"^docs/EXTERNAL_RETREAT", r"^scripts/fetch_ma_shoreline_change\.py$", r"^tests/test_external_retreat")


def role_of(rel: str) -> tuple:
    for pat, role, use in ROLES:
        if re.search(pat, rel):
            return role, use
    return "other", "other"


def files() -> list:
    out = []
    for top in ("data", "models", "src", "validation", "scripts", "results", "docs"):
        for p in sorted((ROOT / top).rglob("*")):
            rel = p.relative_to(ROOT).as_posix()
            if p.is_file() and p.suffix.lower() in SCAN_SUFFIXES and "__pycache__" not in rel \
                    and not any(re.search(x, rel) for x in EXCLUDE):
                out.append(p)
    return out


def audit() -> list:
    hits = []
    for p in files():
        rel = p.relative_to(ROOT).as_posix()
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        role, use = role_of(rel)
        for case_id, pats in ALIASES.items():
            for pat in pats:
                rx = re.compile(pat, re.IGNORECASE)
                for i, line in enumerate(lines, 1):
                    m = rx.search(line)
                    if m:
                        a, b = max(0, m.start() - 70), m.end() + 90
                        hits.append({"case_id": case_id, "alias": pat, "file": rel, "line": i, "role": role,
                                     "model_or_use": use, "ambiguity": AMBIGUOUS.get(pat, ""),
                                     "excerpt": re.sub(r"\s+", " ", line[a:b]).strip()})
    # one hit per (case, file, line): keep the first alias that matched
    seen, unique = set(), []
    for h in hits:
        k = (h["case_id"], h["file"], h["line"])
        if k not in seen:
            seen.add(k)
            unique.append(h)
    return unique


CONSEQUENCE = {
    "training_data": "cannot independently validate this model; may illustrate it",
    "evidence_or_prior": "cannot independently validate this evidence, prior or rule; may illustrate it",
    "model_card": "check the card's training data before using the case as a test",
    "code": "check whether the code uses the case (model selection, thresholds)",
    "replay_output": "the case text appears in replay outputs; not a model input",
    "derived_output": "text echoed from evidence tables; not a model input",
    "display_inputs": "location tag on satellite-derived map points; no case outcome, not a model input",
    "external_check_inputs": "inputs of the MPX-1.0 external check; the case is a test location, not training data",
    "quality_check_inputs": "location tag on V6.2 habitat-quality inputs and reference labels; no case outcome, not a model input",
    "reference_table": "name collision only (oil library product names)",
    "catalogue": "catalogue entry only",
    "documentation": "documentation mention",
    "other": "review",
}


def summary(hits: list) -> list:
    rows = {}
    for h in hits:
        if h["ambiguity"]:
            continue
        k = (h["case_id"], h["role"], h["model_or_use"])
        r = rows.setdefault(k, {"case_id": k[0], "role": k[1], "model_or_use": k[2], "n_hits": 0, "files": set(),
                                "consequence": CONSEQUENCE.get(k[1], "review")})
        r["n_hits"] += 1
        r["files"].add(h["file"])
    for h in hits:
        if h["ambiguity"]:
            k = (h["case_id"], "ambiguous_alias", h["alias"])
            r = rows.setdefault(k, {"case_id": k[0], "role": k[1], "model_or_use": h["ambiguity"], "n_hits": 0,
                                    "files": set(), "consequence": "manual check: likely a different spill"})
            r["n_hits"] += 1
            r["files"].add(h["file"])
    out = []
    for r in rows.values():
        out.append({**r, "files": "; ".join(sorted(r["files"])[:8]) + (" ..." if len(r["files"]) > 8 else "")})
    return sorted(out, key=lambda r: (r["case_id"], r["role"], r["model_or_use"]))


def _write(path: Path, rows: list, fields: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    hits = audit()
    _write(OUT / "independence_audit.csv", hits, ["case_id", "alias", "file", "line", "role", "model_or_use", "ambiguity", "excerpt"])
    s = summary(hits)
    _write(OUT / "independence_summary.csv", s, ["case_id", "role", "model_or_use", "n_hits", "consequence", "files"])
    for r in s:
        if r["role"] in ("training_data", "evidence_or_prior", "model_card", "code", "ambiguous_alias"):
            print(f"{r['case_id']:22s} {r['role']:18s} {r['n_hits']:4d}  {r['model_or_use'][:80]}")
    print(f"{len(hits)} hits -> {(OUT / 'independence_audit.csv').relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
