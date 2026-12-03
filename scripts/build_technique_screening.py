"""Build the Scenario Studio technique-screening catalogue (V6 Session 2) from the Evidence Assessment, read-only.

Scenario Studio must not import the Evidence Assessment (decision_pipeline, site_view, ...): its calculations stay independent
of the screening. So that an explicitly mapped technique can still show the Assessment's exclusions and harm warnings, this script
runs decision_pipeline.run_decision() over every habitat-level input combination that the Assessment's habitat pages offer and
writes the per-technique outcome to a deterministic JSON catalogue that Scenario Studio reads as data:

    src/shoreline_remediation/scenario_studio/technique_screening.json

The run requests mirror site_view exactly (screening_run_request for beaches and rocky shores, marsh_run_request on its new-site
path, mangrove_run_request), with the dashboard's Monte Carlo draws (ui_pipeline.UI_DRAWS) and the pipeline's default seed. The
season is the site default (None) in every run. Nothing here changes the pipeline, its tables or its results; the catalogue
records the pipeline version and knowledge-table checksums it was built from, and tests/test_scenario_screening.py re-runs a
sample of combinations to detect drift.

Usage:
    python scripts/build_technique_screening.py            # (re)write the catalogue
    python scripts/build_technique_screening.py --check    # exit 1 if the catalogue differs from a fresh build
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import warnings
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT = ROOT / "src" / "shoreline_remediation" / "scenario_studio" / "technique_screening.json"
CATALOGUE_VERSION = "shoreline-technique-screening/1"
GENERATOR = "scripts/build_technique_screening.py"
OIL_CATEGORIES = ("light", "medium", "heavy", "solid")                     # site_view.OIL_CATEGORIES
OILING_CLASSES = ("Heavy", "Moderate", "Light", "Very_Light", "NOO")        # ui_theme.OILING_LABELS
EXPOSURES = ("low", "moderate", "high", "very_high")                       # site_view.EXPOSURES
# ESI code -> (shoreline_type passed to the Scenario, Assessment page key), as in site_view.HABITATS.
SCREENED = {"3A": ("sand_beach", "beach_fine"), "4": ("sand_beach", "beach_coarse"), "5": ("mixed_sediment", "beach_mixed"),
            "6A": ("mixed_sediment", "beach_gravel"), "1A": ("rocky_shore", "esi_1A"), "8A": ("rocky_shore", "esi_8A")}
CODES = {"excluded": "E", "flagged": "F", "neither": ".", "missing": "?"}
STATUS_MEANING = {"E": "excluded by the Evidence Assessment for this input combination",
                  "F": "not excluded, but the do-no-harm step flagged a harm warning",
                  ".": "neither excluded nor harm-flagged (this is not a recommendation or an efficacy claim)",
                  "?": "no screening row returned for this combination"}


def _quiet() -> None:
    logging.disable(logging.CRITICAL)
    warnings.filterwarnings("ignore")


def habitat_grid() -> dict:
    """{esi: {"page", "dimensions", "combinations"}} in a fixed order."""
    grid = {"10A": {"page": "marsh", "dimensions": ["oil_category", "oiling_class"],
                    "combinations": [list(c) for c in product(OIL_CATEGORIES, OILING_CLASSES)]},
            "10D": {"page": "mangrove", "dimensions": [], "combinations": [[]]}}
    for esi, (_shore, page) in SCREENED.items():
        grid[esi] = {"page": page, "dimensions": ["oil_category", "oiling_class", "wave_exposure"],
                     "combinations": [list(c) for c in product(OIL_CATEGORIES, OILING_CLASSES, EXPOSURES)]}
    return grid


def run_combination(esi: str, combo: list):
    """The DecisionReport the Assessment page would compute for this habitat-level combination (season: site default)."""
    from src.shoreline_remediation.data_model import Scenario
    from src.shoreline_remediation.decision_pipeline import run_decision
    from src.shoreline_remediation.ui_pipeline import UI_DRAWS
    if esi == "10D":
        return run_decision(Scenario(shoreline_type="mangrove"), habitat="mangrove", oiling_class=None, oil=None, season=None,
                            n_draws=UI_DRAWS)
    if esi == "10A":
        oil, oiling = combo
        return run_decision(Scenario(shoreline_type="salt_marsh", oil_category=oil), habitat="salt_marsh",
                            oiling_class=oiling, oil=oil, season=None, n_draws=UI_DRAWS)
    oil, oiling, exposure = combo
    return run_decision(Scenario(shoreline_type=SCREENED[esi][0], wave_exposure=exposure, oil_category=oil), habitat=esi,
                        oiling_class=oiling, oil=oil, season=None, n_draws=UI_DRAWS)


def status_of(row: dict | None) -> str:
    if row is None:
        return CODES["missing"]
    if row.get("recommendation_category") == "excluded":
        return CODES["excluded"]
    if row.get("do_no_harm") == "flagged":
        return CODES["flagged"]
    return CODES["neither"]


def statuses(report) -> dict:
    """{technique code: status character} of one report."""
    rows = {r["option"]: r for r in report.options}
    return {code: status_of(rows.get(code)) for code in technique_codes()}


def technique_codes() -> list:
    from src.shoreline_remediation.decision_pipeline import DEFAULT_OPTIONS, NATURAL
    return [o for o in DEFAULT_OPTIONS if o != NATURAL]


def _reason(kind: str, item: dict) -> tuple:
    return (kind, str(item.get("rule_id") or ""), str(item.get("source") or ""), str(item.get("detail") or ""))


def build() -> dict:
    _quiet()
    from src.shoreline_remediation import decision_pipeline as dp, habitat as H
    codes = technique_codes()
    labels = _labels(codes)
    grid = habitat_grid()
    table = H.table()
    habitats, version = {}, None
    for esi, g in grid.items():
        per = {c: {"status": [], "reasons": {}, "advisory": set(), "removed": 0} for c in codes}
        tiers: dict = {}
        for combo in g["combinations"]:
            rep = run_combination(esi, combo)
            version = version or rep.version
            tiers[rep.scope_tier] = tiers.get(rep.scope_tier, 0) + 1
            rows = {r["option"]: r for r in rep.options}
            for c in codes:
                row = rows.get(c)
                per[c]["status"].append(status_of(row))
                if row is None:
                    continue
                if row.get("do_no_harm") == "removed":
                    per[c]["removed"] += 1
                items = [_reason("exclusion", x) for x in row.get("exclusion_reasons") or []]
                items += [_reason("harm_flag", x) for x in row.get("harm_flags") or []]
                for k in dict.fromkeys(items):
                    per[c]["reasons"][k] = per[c]["reasons"].get(k, 0) + 1
                per[c]["advisory"] |= set(row.get("advisory_notes") or [])
        techniques = {}
        for c in codes:
            s = "".join(per[c]["status"])
            techniques[c] = {
                "status": s, "excluded": s.count("E"), "harm_flagged": s.count("F"), "harm_removed": per[c]["removed"],
                "reasons": [{"kind": k, "rule_id": r, "source": src, "detail": det, "combinations": n}
                            for (k, r, src, det), n in sorted(per[c]["reasons"].items())],
                "advisory_notes": sorted(per[c]["advisory"]),
            }
        habitats[esi] = {"label": table[esi].name, "assessment_page": g["page"], "dimensions": g["dimensions"],
                         "combinations": g["combinations"], "scope_tiers": dict(sorted(tiers.items())),
                         "techniques": techniques}
    return {
        "catalogue_version": CATALOGUE_VERSION, "generator": GENERATOR,
        "source": "decision_pipeline.run_decision() (Evidence Assessment), read-only; requests mirror site_view",
        "pipeline_version": version["pipeline_version"], "knowledge_checksums": version["knowledge_checksums"],
        "seed": dp.DEFAULT_SEED, "n_draws": version["n_draws"], "season": None,
        "season_note": "Every combination uses the site-default season; season-specific screening is not catalogued.",
        "status_codes": STATUS_MEANING,
        "advisory_note": ("Advisory notes are AI-proposed context from the Evidence Assessment; they never set an exclusion or "
                          "a harm flag."),
        "techniques": labels, "habitats": habitats,
    }


def _labels(codes: list) -> dict:
    import pandas as pd
    t = pd.read_csv(ROOT / "data" / "knowledge" / "tables" / "technology.csv", dtype=str).fillna("")
    names = dict(zip(t["code"], t["name"]))
    out = {}
    for c in codes:
        base = c.split(" ")[0]
        if c in names:
            out[c] = names[c]
        elif base in names:
            out[c] = names[base] + c[len(base):]
        else:
            out[c] = c[:1].upper() + c[1:].replace("_", " ")
    return out


def dumps(cat: dict) -> str:
    return json.dumps(cat, indent=1, ensure_ascii=False, allow_nan=False) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="compare a fresh build with the committed catalogue")
    args = ap.parse_args(argv)
    text = dumps(build())
    if args.check:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("catalogue up to date" if same else "catalogue differs from a fresh build")
        return 0 if same else 1
    OUT.write_bytes(text.encode("utf-8"))
    print(f"wrote {OUT.relative_to(ROOT)} ({len(text.encode('utf-8'))} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
