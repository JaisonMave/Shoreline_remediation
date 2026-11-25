"""External benchmark IV-1 for the international cases (docs/INTERNATIONAL_VALIDATION_PROTOCOL.md; plan Stage 2).

Scores only the admissible endpoint/model pairs fixed in the protocol: P-RET-1 B1 refitted on untrampled Ram Island stakes
and the Bay Jimmy full-record B1 rate transferred unchanged, each against persistence (B0), on the identical forecast pair.
Every other external endpoint is recorded with its abstention reason. No acceptance criterion was agreed, so no verdict can be
"passed"; every model keeps its registry state.

Reuses projections.evaluation.rates_at (the frozen P-RET-1 rules) and validation.remediation_benchmark.scores (R9 MAE/bias).

Run    : python -m validation.intl_benchmark
Writes : results/intl_validation/{evaluation_record.json, predictions.csv, attrition.csv, summary.txt}
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import intl_cases as I  # noqa: E402
from src.shoreline_remediation.projections import evaluation as E  # noqa: E402
from validation.remediation_benchmark import scores  # noqa: E402

BENCHMARK_VERSION = "IV-1"
PROTOCOL = "docs/INTERNATIONAL_VALIDATION_PROTOCOL.md"
OUT = ROOT / "results" / "intl_validation"
BJ_FINAL_CUTOFF = "2016-10-05"
SCORED = ("B120-RETREAT-B1-REFIT", "B120-RETREAT-BJRATE")
RULE_TEXT = {"B0": "persistence: zero further retreat (P-RET-1 B0)",
             "B1_refit": "P-RET-1 B1 refitted on the Ram Island stakes surveyed on or before the cutoff",
             "BJ_rate": "P-RET-1 B1 fitted to all seven Bay Jimmy untreated surveys, transferred unchanged"}
MISSING = {  # what exactly is missing for each unscored endpoint (shown in the UI and the export)
    "B120-TRAMPLING-CONTRAST": "a documented cleanup technique per stake and a matched oiled untreated arm",
    "B120-VEG-STEMS": "total vegetation cover with a reference marsh (only planted-transect stem counts exist)",
    "AC-RECOVERY-TIME": "an independent recovery-time record (the published windows are training rows B03/B04 and evidence A014)",
    "AC-COVER": "survey dates, transect/quadrat IDs and total cover by marsh and treatment (primary study blocked, HTTP 403)",
    "HS-PAH-STATION": "station-by-date PAH records with sediment type, depth, compound list and first-value anchors",
    "HS-PAH-REGIONAL": "station counts and station identity per campaign (regional summaries only)",
    "BJ-RETREAT": "an independent site (Bay Jimmy is the development site)",
    "BJ-CONTRAST": "an independent site (Bay Jimmy is the development site)",
    "WH-RETREAT-FIELD": "field marsh-edge records (stake or transect IDs, dates, reference points, units) for the oiled Wild Harbor marsh",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bay_jimmy_rate() -> float:
    rate, why = E.rates_at(E.untreated_plots(), BJ_FINAL_CUTOFF)["B1"]
    if rate is None:
        raise RuntimeError(f"Bay Jimmy B1 rate unavailable: {why}")
    return float(rate)


def pairs(g: pd.DataFrame, bj_rate: float) -> list:
    """Every (cutoff, later target) pair of the panel, with the forecasts of each rule that can score it."""
    means = g.groupby(["d", "t"]).inc.mean().reset_index().sort_values("t").set_index("d")
    per_stake = g.pivot_table(index="pid", columns="d", values="inc")
    dates = list(means.index)
    out = []
    for i, c in enumerate(dates[:-1]):
        refit = None
        if i >= 1:                                   # B1 needs at least one survey after the origin, on or before c
            r = E.rates_at(g, c)["B1"]
            refit = r[0]
        for tgt in dates[i + 1:]:
            lead = float(means.loc[tgt, "t"] - means.loc[c, "t"])
            obs = float(means.loc[tgt, "inc"] - means.loc[c, "inc"])
            stake_obs = (per_stake[tgt] - per_stake[c]).to_numpy()
            rates = {"B0": 0.0, "BJ_rate": bj_rate}
            if refit is not None:
                rates["B1_refit"] = float(refit)
            preds = {k: v * lead for k, v in rates.items()}
            out.append({"cutoff": c, "target": tgt, "lead_years": lead, "n_stakes": int(len(stake_obs)), "n_forecasts": 1,
                        "observed_increment_m": obs, "observed_increment_ft": obs / I.FT_TO_M,
                        "rates_m_per_yr": rates, "predictions": preds,
                        "errors": {k: p - obs for k, p in preds.items()},
                        "stake_mae_m": {k: float(np.mean(np.abs(p - stake_obs))) for k, p in preds.items()},
                        "identical_pair": refit is not None})
    return out


def endpoint_result(endpoint_id: str, rows: list, candidate: str) -> dict:
    same = [r for r in rows if r["identical_pair"] and candidate in r["errors"]]
    extra = [r for r in rows if not r["identical_pair"] and candidate in r["errors"]]
    s = scores(same, ("B0", candidate))
    beats = bool(s) and s[candidate]["mae"] < s["B0"]["mae"]
    return {
        "endpoint_id": endpoint_id, "status": "evaluated_exploratory", "candidate_rule": candidate,
        "rule_text": {k: RULE_TEXT[k] for k in ("B0", candidate)}, "unit": "m",
        "n_forecast_pairs": len(same), "n_stakes": same[0]["n_stakes"] if same else 0,
        "pairs": same, "scores_identical_pairs": s,
        "supplementary_pairs": extra, "scores_supplementary_pairs": scores(extra, ("B0", candidate)),
        "beats_persistence_on_identical_pairs": beats,
        "verdict": ("evaluated_exploratory: no agreed error criterion, so the rule cannot pass; "
                    + ("lower MAE than persistence on one pair" if beats else "does not beat persistence")
                    + "; registry state unchanged"),
    }


def evaluate() -> dict:
    stakes, attrition = I.stake_panel("RI", "C")
    bj = bay_jimmy_rate()
    rows = pairs(stakes, bj)
    obs = I.stake_observations()
    dist = obs[obs.variable == "scarp_edge_distance_to_stake"]
    scored_ids = set(stakes.pid)
    exclusions = []
    for sid, grp in dist.groupby("station_id"):
        if sid in scored_ids:
            continue
        r0 = grp.iloc[0]
        reason = ("LOCATION_DIFFERENT_MARSH" if r0.location_code != "RI" else
                  "TREATMENT_DISTURBED" if r0.category_code != "C" else "MISSING_SURVEY")
        exclusions.append({"station_id": sid, "location": r0.location_code, "category": r0.category_code, "reason": reason,
                           "quality_flags": "; ".join(sorted(set(grp.quality_flag) - {""}))})
    endpoints = {"B120-RETREAT-B1-REFIT": endpoint_result("B120-RETREAT-B1-REFIT", rows, "B1_refit"),
                 "B120-RETREAT-BJRATE": endpoint_result("B120-RETREAT-BJRATE", rows, "BJ_rate")}
    for e in I.load_endpoints().itertuples():
        if e.endpoint_id in I.IV2_ENDPOINT_GROUPS:       # scored under protocol IV-2 (validation/external_retreat_benchmark.py)
            continue
        if e.endpoint_id not in endpoints:
            endpoints[e.endpoint_id] = {"endpoint_id": e.endpoint_id, "status": e.evidence_status, "reason_code": e.reason_code,
                                        "n_forecast_pairs": 0, "missing": MISSING.get(e.endpoint_id, e.reason),
                                        "verdict": f"not scored: {e.reason_code}"}
    files = [I.DATA / n for n in ("b120_stakes.csv", "cases.csv", "endpoints.csv")] + [
        ROOT / "data/external/zengel2022/zengel2022_griidc_erosion.xlsx"]
    # The B-120 PDF is not redistributed (kept local, data/raw/); its checksum travels with every transcribed row.
    source_pdf = sorted(set(obs.source_sha256))
    code = [Path(__file__), ROOT / "src/shoreline_remediation/projections/evaluation.py",
            ROOT / "src/shoreline_remediation/intl_cases.py"]
    return {
        "benchmark_version": BENCHMARK_VERSION, "protocol": PROTOCOL,
        "data_sha256": {p.relative_to(ROOT).as_posix(): sha256(p) for p in files},
        "source_pdf": {"url": sorted(set(obs.source_file)), "sha256": source_pdf,
                       "note": "not redistributed; fetch with python scripts/transcribe_b120_stakes.py --download"},
        "code_sha256": {p.relative_to(ROOT).as_posix(): sha256(p) for p in code},
        "frozen_settings": {"ft_to_m": I.FT_TO_M, "survey_time": "midpoint of the survey month; elapsed days / 365.25",
                            "bay_jimmy_rate_m_per_yr": bj, "bay_jimmy_rate_cutoff": BJ_FINAL_CUTOFF,
                            "panel": "Ram Island (RI), category C, value at every survey",
                            "acceptance_criteria": "none agreed (protocol section 5)"},
        "attrition": attrition.to_dict("records"), "exclusions": exclusions, "endpoints": endpoints,
    }


def write(record: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "evaluation_record.json").write_text(json.dumps(record, indent=2, default=float) + "\n", encoding="utf-8", newline="\n")
    with open(OUT / "attrition.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["step", "n_stakes", "exclusion_reason"], lineterminator="\n")
        w.writeheader()
        w.writerows(record["attrition"])
    with open(OUT / "predictions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["endpoint_id", "set", "cutoff", "target", "lead_years", "n_stakes", "rule", "rate_m_per_yr",
                    "prediction_m", "observed_m", "error_m", "stake_mae_m"])
        for eid in SCORED:
            e = record["endpoints"][eid]
            for label, rows in (("identical", e["pairs"]), ("supplementary", e["supplementary_pairs"])):
                for r in rows:
                    for rule in e["rule_text"]:
                        if rule in r["predictions"]:
                            w.writerow([eid, label, r["cutoff"], r["target"], f"{r['lead_years']:.6f}", r["n_stakes"], rule,
                                        f"{r['rates_m_per_yr'][rule]:.6f}", f"{r['predictions'][rule]:.6f}",
                                        f"{r['observed_increment_m']:.6f}", f"{r['errors'][rule]:.6f}",
                                        f"{r['stake_mae_m'][rule]:.6f}"])
    lines = [f"International external benchmark {BENCHMARK_VERSION} ({PROTOCOL})", ""]
    for step in record["attrition"]:
        lines.append(f"  {step['step']:28s} {step['n_stakes']:3d}  {step['exclusion_reason']}".rstrip())
    lines.append("")
    for eid, e in record["endpoints"].items():
        if eid in SCORED:
            lines.append(f"{eid}: {e['n_forecast_pairs']} identical pair(s), {e['n_stakes']} stakes")
            for rule, s in e["scores_identical_pairs"].items():
                lines.append(f"    {rule:9s} MAE {s['mae']:.4f} m  bias {s['bias']:+.4f} m")
            for rule, s in e["scores_supplementary_pairs"].items():
                lines.append(f"    supplementary {rule:9s} MAE {s['mae']:.4f} m  bias {s['bias']:+.4f} m "
                             f"({len(e['supplementary_pairs'])} pairs)")
            lines.append(f"    verdict: {e['verdict']}")
        else:
            lines.append(f"{eid}: {e['verdict']}; missing: {e['missing']}")
    (OUT / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))


def main() -> int:
    write(evaluate())
    return 0


if __name__ == "__main__":
    sys.exit(main())
