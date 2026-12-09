"""HQ-1.0 metrics: P0 (V6.1 marsh-edge flag) vs P1 (V6.2 habitat qualification) against R1 (NWI-derived reference).

Protocol: docs/V6_2_HABITAT_EVALUATION_PROTOCOL.md, sections 7-8. Deviations: docs/V6_2_HABITAT_QUALITY_REPORT.md.

--set evaluation reads data/external/map_points_v6_2_reference/reference_eval.csv; it refuses to run unless the rule
freeze verifies and the reference file's digest matches results/v6_2_habitat_eval/reference_eval_digest.txt.
--set development computes the same tables on the development labels (a dry run of the code, not a result).
Outputs: results/v6_2_habitat_eval/metrics_{set}.json and per_point_{set}.csv.

Usage: python -m validation.v6_2_habitat_evaluation --set {development,evaluation}
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.shoreline_remediation import habitat_qualification as hq  # noqa: E402
from src.shoreline_remediation.integrity import file_sha256  # noqa: E402

EVAL_DIR = ROOT / "results" / "v6_2_habitat_eval"
REF_DIR = ROOT / "data" / "external" / "map_points_v6_2_reference"
POINTS = ROOT / "data" / "external" / "map_points_v6_1_tm" / "points_inputs.csv"
VISUAL = REF_DIR / "visual_check_r4.csv"
US = ("GB-1.0", "INTL-B120-RAMISLAND", "INTL-FLORIDA-WILDHARBOR")
HAS_REF = ("REF_EDGE", "REF_MARSH_NO_EDGE", "REF_NOT_MARSH")
N_BOOT, SEED, Z = 2000, 20261209, 1.959963984540054
TARGET, R4_MIN, MIN_POS, MIN_BLOCKS, MIN_LOC_N = 0.80, 0.70, 20, 8, 10


# ---------------------------------------------------------------- statistics

def wilson(k: int, n: int) -> list:
    """Wilson score 95% interval for k successes of n; [nan, nan] when n == 0."""
    if n == 0:
        return [math.nan, math.nan]
    p = k / n
    den = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / den
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / den
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def block_bootstrap(d: pd.DataFrame, stat, n_boot: int = N_BOOT, seed: int = SEED) -> dict:
    """Percentile 95% interval of stat(resample), resampling blocks with replacement within each location.
    stat returns None for an undefined resample (e.g. zero positives); those are dropped and counted."""
    rng = np.random.default_rng(seed)
    groups = {loc: [g for _, g in gl.groupby("block")] for loc, gl in d.groupby("location_id")}
    vals, dropped = [], 0
    for _ in range(n_boot):
        parts = []
        for blocks in groups.values():
            parts += [blocks[i] for i in rng.integers(0, len(blocks), len(blocks))]
        v = stat(pd.concat(parts)) if parts else None
        if v is None:
            dropped += 1
        else:
            vals.append(v)
    if not vals:
        return {"ci": [math.nan, math.nan], "dropped": dropped, "n_boot": n_boot}
    return {"ci": [round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)],
            "dropped": dropped, "n_boot": n_boot}


def _prec(d: pd.DataFrame, col: str, ok=("REF_EDGE",)):
    pos = d[d[col]]
    return None if len(pos) == 0 else float(pos.ref_label.isin(ok).mean())


# ---------------------------------------------------------------- pipelines

def p1_notm(e: pd.DataFrame) -> pd.DataFrame:
    """Exploratory lineage probe: tidal-marsh-map inputs replaced by WorldCover herbaceous wetland (class 90) and
    land-water contact, so marsh rests on WorldCover and Sentinel-2 alone."""
    x = e.copy()
    x["gtm_share_land"] = x["wc_wetland"]
    x["marsh_water_contact_px"] = x["land_water_contact_px"]
    x["marsh_s2water_contact_px"] = np.nan
    x["s2_ndvi_marsh_median"] = np.nan
    return x


def pipelines(rules: hq.Rules = hq.RULES) -> pd.DataFrame:
    e = hq.load_evidence()
    p0 = pd.read_csv(POINTS, usecols=["point_id", "location_id", "marsh_edge"])
    q = hq.qualify_frame(e, "external", rules)[["point_id", "habitat_category", "reason_codes"]]
    qn = hq.qualify_frame(p1_notm(e), "external", rules)[["point_id", "habitat_category"]]
    d = p0.merge(q, on="point_id").merge(qn.rename(columns={"habitat_category": "category_notm"}), on="point_id")
    d["P0"] = d.marsh_edge.astype(bool)
    d["P1"] = d.habitat_category == hq.QUALIFIED
    d["P1_secondary"] = d.habitat_category.isin([hq.QUALIFIED, hq.PROBABLE])
    d["P1_notm"] = d.category_notm == hq.QUALIFIED
    return d


# ---------------------------------------------------------------- metrics

def summarise(d: pd.DataFrame, col: str, boot: bool = True) -> dict:
    """Precision, recall and counts of positives in col against ref_label (rows with a reference only)."""
    pos = d[d[col]]
    k, n = int((pos.ref_label == "REF_EDGE").sum()), len(pos)
    km = int(pos.ref_label.isin(["REF_EDGE", "REF_MARSH_NO_EDGE"]).sum())
    edges = d[d.ref_label == "REF_EDGE"]
    out = {"n_points": len(d), "n_positives": n, "n_positive_blocks": int(pos.block.nunique()),
           "edge_precision": round(k / n, 4) if n else None, "edge_precision_wilson": wilson(k, n),
           "marsh_precision": round(km / n, 4) if n else None, "marsh_precision_wilson": wilson(km, n),
           "recall": round(int(edges[col].sum()) / len(edges), 4) if len(edges) else None,
           "recall_wilson": wilson(int(edges[col].sum()), len(edges)),
           "false_positives": pos[pos.ref_label != "REF_EDGE"].ref_label.value_counts().to_dict(),
           "false_positive_types": pos[pos.ref_label == "REF_NOT_MARSH"].ref_not_marsh_type.value_counts().to_dict()
           if "ref_not_marsh_type" in pos else {}}
    if boot:
        out["edge_precision_block_bootstrap"] = block_bootstrap(d, lambda s: _prec(s, col))
    return out


def verdict(m: dict, r4: dict | None) -> str:
    """Protocol section 8, fixed before evaluation."""
    if m["n_positives"] < MIN_POS or m["n_positive_blocks"] < MIN_BLOCKS:
        return "too few to judge"
    if m["edge_precision"] < TARGET:
        return "not met"
    lows = [m["edge_precision_wilson"][0], m["edge_precision_block_bootstrap"]["ci"][0]]
    r4_ok = r4 is not None and r4.get("precision") is not None and r4["precision"] >= R4_MIN
    if all(x >= TARGET for x in lows) and r4_ok:
        return "target met against the NWI-derived reference"
    return "consistent with the target, not demonstrated"


def compare(d: pd.DataFrame) -> dict:
    """P0 vs P1: 2x2 of positives, edge rate per cell, and the block-bootstrap difference in edge precision."""
    cells = {}
    for name, m in {"P0_and_P1": d.P0 & d.P1, "P1_only": ~d.P0 & d.P1, "P0_only": d.P0 & ~d.P1,
                    "neither": ~d.P0 & ~d.P1}.items():
        s = d[m]
        cells[name] = {"n": int(m.sum()), "edge_rate": round(float((s.ref_label == "REF_EDGE").mean()), 4) if len(s) else None}

    def diff(s):
        a, b = _prec(s, "P1"), _prec(s, "P0")
        return None if a is None or b is None else a - b
    bb = block_bootstrap(d, diff)
    a, b = _prec(d, "P1"), _prec(d, "P0")
    classified = d[d.habitat_category != hq.INSUFFICIENT]
    res = {"table": cells, "difference_P1_minus_P0": None if a is None or b is None else round(a - b, 4),
           "difference_block_bootstrap": bb,
           "P0_precision_where_P1_classifies": _prec(classified, "P0")}
    if bb["dropped"] > 0.05 * bb["n_boot"]:
        res["difference_statement"] = "not assessed (more than 5% of resamples dropped)"
    elif bb["ci"][0] > 0 or bb["ci"][1] < 0:
        res["difference_statement"] = "improvement" if bb["ci"][0] > 0 else "P1 worse than P0"
    else:
        res["difference_statement"] = "no demonstrated difference"
    return res


def r4_summary(d: pd.DataFrame) -> dict:
    """Visual precision (R4) of positives: marsh_edge / (marsh_edge + other labels), unclear excluded."""
    if not VISUAL.exists():
        return {"status": "not available"}
    v = pd.read_csv(VISUAL)[["point_id", "label"]]
    x = d.merge(v, on="point_id")
    out = {}
    for col in ("P0", "P1", "P1_secondary"):
        s = x[x[col] & (x.label != "unclear")]
        k = int((s.label == "marsh_edge").sum())
        out[col] = {"n": len(s), "n_unclear": int((x[x[col]].label == "unclear").sum()),
                    "precision": round(k / len(s), 4) if len(s) else None, "wilson": wilson(k, len(s))}
    return out


def evaluate(ref: pd.DataFrame, which: str) -> tuple[dict, pd.DataFrame]:
    d = pipelines().merge(ref, on="point_id")
    us = d[d.location_id.isin(US)]
    usr = us[us.ref_label.isin(HAS_REF)].copy()
    res = {"set": which, "rules_digest": hq.RULES.digest(), "rules": hq.RULES.as_dict(),
           "counts": {"n_us_points": len(us), "n_with_reference": len(usr),
                      "n_ref_unavailable": int((us.ref_label == "REF_UNAVAILABLE").sum()),
                      "p1_coverage": round(float((d.habitat_category != hq.INSUFFICIENT).mean()), 4),
                      "categories": us.habitat_category.value_counts().to_dict()},
           "base_rate": round(float((usr.ref_label == "REF_EDGE").mean()), 4) if len(usr) else None,
           "base_rate_wilson": wilson(int((usr.ref_label == "REF_EDGE").sum()), len(usr))}
    res["primary"] = {c: summarise(usr, c) for c in ("P0", "P1", "P1_secondary", "P1_notm")}
    res["unavailable_flag"] = res["counts"]["n_ref_unavailable"] > 0.10 * max(1, res["primary"]["P1"]["n_positives"])
    res["by_location"] = {}
    for loc, g in usr.groupby("location_id"):
        res["by_location"][loc] = {c: summarise(g, c, boot=False) for c in ("P0", "P1", "P1_secondary")}
        for c in res["by_location"][loc].values():
            if c["n_positives"] < MIN_LOC_N:
                c["edge_precision_wilson"] = "not reported (n < 10)"
    res["comparison"] = compare(usr)
    sens = {}
    for v in ("_strict", "_lenient"):
        if "ref_label" + v in usr:
            s = usr.assign(ref_label=usr["ref_label" + v])
            sens[v.strip("_")] = {c: summarise(s, c, boot=False) for c in ("P0", "P1", "P1_secondary")}
    res["sensitivity"] = sens
    res["r4"] = r4_summary(usr)
    res["verdict_P1_primary"] = verdict(res["primary"]["P1"], res["r4"].get("P1") if "P1" in res["r4"] else None)
    res["verdict_P0"] = verdict(res["primary"]["P0"], res["r4"].get("P0") if "P0" in res["r4"] else None)
    nonus = d[~d.location_id.isin(US)]
    if "ref2_marsh_present" in nonus:
        r2 = {}
        for loc, g in nonus.groupby("location_id"):
            u = g[g.ref2_usable == True]  # noqa: E712 - NaN-safe
            if not len(u):
                r2[loc] = "not assessed (R2 unusable)"
                continue
            pres = u.ref2_marsh_present.astype(bool)
            r2[loc] = {c: {"n_positives": int(u[c].sum()), "osm_saltmarsh_present": int((u[c] & pres).sum())}
                       for c in ("P0", "P1", "P1_secondary")}
        res["r2_non_us"] = r2
    res["r3"] = "not assessed (NOAA C-CAP not retrieved in Session 2)"
    res["non_us_precision"] = "not assessed (no authoritative independent reference)"
    keep = ["point_id", "location_id", "block", "ref_label", "P0", "P1", "P1_secondary", "P1_notm",
            "habitat_category", "reason_codes"]
    return res, d[[c for c in keep if c in d]]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, choices=["development", "evaluation"])
    a = ap.parse_args()
    if a.set == "evaluation":
        from validation.v6_2_habitat_reference import verify_rules_freeze
        verify_rules_freeze()
        rec = dict(l.split(": ", 1) for l in (EVAL_DIR / "reference_eval_digest.txt").read_text().splitlines() if ": " in l)
        path = REF_DIR / "reference_eval.csv"
        if file_sha256(path, policy="raw-bytes") != rec.get("sha256"):
            sys.exit("Refusing: reference_eval.csv does not match its recorded digest.")
    else:
        path = REF_DIR / "reference_dev.csv"
    ref = pd.read_csv(path).drop(columns=["location_id"], errors="ignore")
    res, per = evaluate(ref, a.set)
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    (EVAL_DIR / f"metrics_{a.set}.json").write_text(json.dumps(res, indent=2, default=str) + "\n")
    per.to_csv(EVAL_DIR / f"per_point_{a.set}.csv", index=False)
    p = res["primary"]
    print(json.dumps({"base_rate": res["base_rate"], "P0": [p["P0"]["n_positives"], p["P0"]["edge_precision"]],
                      "P1": [p["P1"]["n_positives"], p["P1"]["edge_precision"]],
                      "P1_secondary": [p["P1_secondary"]["n_positives"], p["P1_secondary"]["edge_precision"]],
                      "verdict_P1": res["verdict_P1_primary"], "verdict_P0": res["verdict_P0"],
                      "difference": res["comparison"]["difference_statement"]}, indent=1))


if __name__ == "__main__":
    main()
