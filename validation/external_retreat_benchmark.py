"""External marsh-edge retreat benchmark, protocol IV-2 (docs/EXTERNAL_RETREAT_PROTOCOL.md, incl. Addendum A).

Dataset : Massachusetts Shoreline Change Project, Buzzards Bay (USGS OFR 2012-1183): proxy high-water / lidar MHW shoreline
          positions on fixed DSAS transects. Class P (feature proxy) under IV-2; never pooled with field stake data.
Sites   : Wild Harbor River marsh (barge Florida, 1969; different spill), Leisure Shores and Long Island (Bouchard B-120, 2003;
          new sites, same spill), Ram Island (B-120; known site). Salt-marsh transects only (NWI E2EM test, Addendum A).
Rules   : A persistence (0); B frozen Bay Jimmy B1 rate x lead; C local B1 rate from the site's own surveys <= cutoff.
          B and C both use projections.evaluation.rates_at, unchanged. Scores via validation.remediation_benchmark.scores.
Pairs   : per (cutoff c, target t) with 0.25 <= t - c <= 15 yr. Units = transects with values at c and t.
            identical set (A, B, C): units whose first survey (origin) precedes c, so C is fitted on >= 2 dated positions;
            two-survey set (A, B):   units whose origin is c (C cannot be fitted), reported separately.
          Group-mean increment over the units of each set (P-RET-1 aggregation); per-unit MAE as secondary.
No pass criterion exists (operational tolerance pending). Nothing here changes any model status.

Run     : python -m validation.external_retreat_benchmark
Writes  : results/intl_validation_iv2/{pairs.csv, attrition.csv, membership.csv, evaluation_record.json, summary.txt}
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.shoreline_remediation.projections import evaluation as E  # noqa: E402
from validation.remediation_benchmark import scores  # noqa: E402

PROTOCOL = "IV-2.0 + Addendum A (docs/EXTERNAL_RETREAT_PROTOCOL.md)"
DATA = ROOT / "data" / "external" / "ma_shoreline_change"
OUT = ROOT / "results" / "intl_validation_iv2"
FROZEN_BJ_RATE = 2.1933480670967462         # m/yr at freeze; the run stops if the live value differs by > 1e-6
BJ_FINAL_CUTOFF = "2016-10-05"
LEAD_MIN, LEAD_MAX, PRET1_MAX_LEAD = 0.25, 15.0, 4.05
MARSH_TOL_M = 20.0
LIDAR_DATE = "2000-09-25"
LIDAR_UNCY_M = 2.3                           # metadata: "The lidar shoreline from 2000 has an average positional uncertainty of +/- 2.3 m"
SITES = {"WILD_HARBOR": ("Wild Harbor River marsh, North Falmouth", "barge Florida", "1969-09-16", "D2-proxy"),
         "LEISURE_SHORES": ("Leisure Shores, Mattapoisett", "Bouchard B-120", "2003-04-27", "S1-proxy"),
         "LONG_ISLAND": ("Long Island, Fairhaven", "Bouchard B-120", "2003-04-27", "S1-proxy"),
         "RAM_ISLAND": ("Ram Island, Mattapoisett", "Bouchard B-120", "2003-04-27", "T1-proxy")}
RULES = {"A": "persistence (zero additional retreat)", "B": "frozen Bay Jimmy B1 rate x elapsed time",
         "C": "local B1 rate (LS through origin of per-transect increments, surveys <= cutoff) x elapsed time"}


# ------------------------------------------------------------------ small pure helpers (tested)

def iso(mmddyyyy: str) -> str:
    m, d, y = mmddyyyy.split("/")
    return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"


def retreat_from_distance(distance_m: np.ndarray, origin_distance_m: float) -> np.ndarray:
    """Offshore baseline: Distance < 0 and grows more negative as the shore moves landward. Retreat (positive = landward)
    since the origin is therefore -(Distance - Distance_origin)."""
    return -(np.asarray(distance_m, dtype=float) - float(origin_distance_m))


def years_between(d0: str, d1: str) -> float:
    return (date.fromisoformat(d1) - date.fromisoformat(d0)).days / 365.25


def versus_persistence(predictions: dict, observed: float, u_cutoff: float, u_target: float) -> dict:
    """Addendum B.5 reporting for each rule other than A (persistence), all in metres:
    abs_error_change_m  |error_R| - |error_A| (negative = the rule was closer to the mapped change than persistence);
    reversal_shift_m    how far the true change would have to differ from the mapped change for that ranking to reverse,
                        |observed - (forecast_A + forecast_R) / 2|;
    change_uncertainty_indep_m  sqrt(u_c^2 + u_t^2) from the published per-survey uncertainties, assuming independent errors
                        (an upper bound if georeferencing errors are shared). Not a significance test; no threshold."""
    a = predictions["A"]
    unc = math.hypot(u_cutoff, u_target)
    return {k: {"abs_error_change_m": abs(p - observed) - abs(a - observed),
                "reversal_shift_m": abs(observed - (a + p) / 2.0), "change_uncertainty_indep_m": unc}
            for k, p in predictions.items() if k != "A"}


def spill_relation(cutoff: str, target: str, spill: str) -> str:
    if target <= spill:
        return "pre_spill"
    if cutoff >= spill:
        return "post_spill"
    return "spans_spill"


def _point_in_ring(x: float, y: float, ring) -> bool:
    inside = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i][:2]
        x2, y2 = ring[(i + 1) % n][:2]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def _dist_to_ring(x: float, y: float, ring) -> float:
    best = math.inf
    for i in range(len(ring) - 1):
        (x1, y1), (x2, y2) = ring[i][:2], ring[i + 1][:2]
        dx, dy = x2 - x1, y2 - y1
        L = dx * dx + dy * dy
        u = 0.0 if L == 0 else max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L))
        best = min(best, math.hypot(x - (x1 + u * dx), y - (y1 + u * dy)))
    return best


def marsh_distance(x: float, y: float, polygons: list) -> float:
    """0 if (x, y) lies inside an E2EM polygon (even-odd over all its rings), else the distance (m) to the nearest ring edge."""
    best = math.inf
    for p in polygons:
        rings = p["rings"]
        if sum(_point_in_ring(x, y, r) for r in rings) % 2 == 1:
            return 0.0
        best = min(best, min(_dist_to_ring(x, y, r) for r in rings))
    return best


# ------------------------------------------------------------------ data

def load_intersects() -> pd.DataFrame:
    d = pd.read_csv(DATA / "site_intersects.csv", dtype={"transect_id": str, "shoreline_date_original": str})
    d["date"] = d.shoreline_date_original.map(iso)
    dup = d[d.duplicated(["site", "transect_id", "date"], keep=False)]
    if not dup.empty:
        raise ValueError(f"DUPLICATE transect/date rows: {dup[['site', 'transect_id', 'date']].head().to_dict('records')}")
    return d


def survey_info() -> pd.DataFrame:
    s = pd.read_csv(DATA / "shoreline_dates.csv", dtype=str)
    s["date"] = s.shoreline_date_original.map(iso)
    s["uncy_m"] = pd.to_numeric(s.uncy_m_median, errors="coerce")
    s.loc[s.date == LIDAR_DATE, "uncy_m"] = LIDAR_UNCY_M
    s["uncy_max_m"] = pd.to_numeric(s.uncy_m_max, errors="coerce")
    s.loc[s.date == LIDAR_DATE, "uncy_max_m"] = LIDAR_UNCY_M
    s["year_only"] = s.default_date.str.contains("1")
    s["datum"] = np.where(s.date == LIDAR_DATE, "MHW (lidar)", "HWL (proxy)")
    return s.set_index("date")


def membership(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for site in SITES:
        polys = json.loads((DATA / f"nwi_e2em_{site.lower()}.json").read_text(encoding="utf-8"))["features"]
        s = d[d.site == site]
        last = s.sort_values("date").groupby("transect_id").tail(1)
        for r in last.itertuples():
            m = marsh_distance(r.intersect_x, r.intersect_y, polys)
            rows.append({"site": site, "transect_id": r.transect_id, "latest_date": r.date,
                         "distance_to_e2em_m": round(m, 2), "salt_marsh": m <= MARSH_TOL_M,
                         "exclusion": "" if m <= MARSH_TOL_M else "HABITAT_INELIGIBLE"})
    return pd.DataFrame(rows)


def site_frame(d: pd.DataFrame, site: str, marsh_ids: set) -> pd.DataFrame:
    """Evaluation frame (pid, d, t, t0, inc, origin) with per-transect origin = its first survey; inc in metres, landward +."""
    s = d[(d.site == site) & d.transect_id.isin(marsh_ids)].sort_values(["transect_id", "date"])
    if (s.distance_m_original >= 0).any():
        raise ValueError("a Distance >= 0 means an onshore baseline; the sign rule (offshore baseline) would be wrong")
    out = []
    for tid, g in s.groupby("transect_id"):
        o = g.iloc[0]
        inc = retreat_from_distance(g.distance_m_original.to_numpy(), o.distance_m_original)
        out.append(pd.DataFrame({"pid": tid, "d": g.date.to_numpy(), "t": [years_between(o.date, x) for x in g.date],
                                 "t0": 0.0, "inc": inc, "origin": o.date}))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["pid", "d", "t", "t0", "inc", "origin"])


# ------------------------------------------------------------------ rules and pairs

def bay_jimmy_rate() -> float:
    r, why = E.rates_at(E.untreated_plots(), BJ_FINAL_CUTOFF)["B1"]
    if r is None or abs(r - FROZEN_BJ_RATE) > 1e-6:
        raise RuntimeError(f"Bay Jimmy rate {r} differs from the frozen {FROZEN_BJ_RATE} ({why})")
    return float(r)


def local_rate(frame: pd.DataFrame, cutoff: str) -> float | None:
    """Rule C: P-RET-1 B1 through the unchanged rates_at, on surveys <= cutoff only (no later information)."""
    sub = frame[frame.d <= cutoff]
    if sub.d.nunique() < 2 or (sub.t > 0).sum() == 0:
        return None
    r, _why = E.rates_at(sub[["pid", "d", "t", "t0", "inc"]], cutoff)["B1"]
    return None if r is None else float(r)


def site_pairs(frame: pd.DataFrame, site: str, bj_rate: float, surveys: pd.DataFrame) -> list:
    name, spill, spill_date, klass = SITES[site]
    dates = sorted(frame.d.unique())
    wide = frame.pivot_table(index="pid", columns="d", values="inc")
    origin = frame.groupby("pid").origin.first()
    ucol = "uncy_max_m" if "uncy_max_m" in surveys.columns else "uncy_m"   # largest published value per survey when available
    rows = []
    for i, c in enumerate(dates):
        for tgt in dates[i + 1:]:
            lead = years_between(c, tgt)
            if lead < LEAD_MIN or lead > LEAD_MAX:
                continue
            has = wide[[c, tgt]].notna().all(axis=1)
            for kind, units in (("identical", has & (origin.reindex(wide.index) < c)),
                                ("two_survey", has & (origin.reindex(wide.index) == c))):
                ids = list(wide.index[units])
                if not ids:
                    continue
                obs_units = (wide.loc[ids, tgt] - wide.loc[ids, c]).to_numpy()
                rates = {"A": 0.0, "B": bj_rate}
                history = {}
                if kind == "identical":
                    sub = frame[frame.pid.isin(ids)]
                    r = local_rate(sub, c)
                    if r is None:
                        continue
                    rates["C"] = r
                    prior = sorted(sub.d[sub.d <= c].unique())
                    history = {"c_surveys_used": len(prior), "c_first_survey": prior[0],
                               "c_history_years": years_between(prior[0], c)}
                obs = float(np.mean(obs_units))
                preds = {k: v * lead for k, v in rates.items()}
                precision = float(max(surveys.at[c, "uncy_m"], surveys.at[tgt, "uncy_m"]))
                flags = [f for f, on in (("BEYOND_PRET1_LEADS", lead > PRET1_MAX_LEAD),
                                         ("YEAR_ONLY", bool(surveys.at[c, "year_only"] or surveys.at[tgt, "year_only"])),
                                         ("DATUM_MIX", surveys.at[c, "datum"] != surveys.at[tgt, "datum"])) if on]
                rows.append({"site": site, "site_name": name, "spill": spill, "class": klass, "set": kind,
                             "cutoff": c, "target": tgt, "lead_years": lead, "n_units": len(ids),
                             "spill_relation": spill_relation(c, tgt, spill_date), "precision_m": precision,
                             "flags": ";".join(flags), **history, "observed_m": obs, "rates_m_per_yr": rates, "predictions": preds,
                             "errors": {k: p - obs for k, p in preds.items()},
                             "unit_mae_m": {k: float(np.mean(np.abs(p - obs_units))) for k, p in preds.items()},
                             "versus_persistence": versus_persistence(preds, obs, float(surveys.at[c, ucol]),
                                                                      float(surveys.at[tgt, ucol]))})
    return rows


def summarise(rows: list, rules: tuple) -> dict:
    s = scores(rows, rules)
    if not s:
        return {}
    prec = float(np.mean([r["precision_m"] for r in rows]))
    return {"n_intervals": len(rows), "n_unit_intervals": int(sum(r["n_units"] for r in rows)),
            "mean_precision_m": prec, "scores": s,
            "units": "m (signed error = prediction - observation)"}


def interpret(summary: dict) -> str:
    if not summary:
        return "not scored"
    s, prec = summary["scores"], summary["mean_precision_m"]
    parts = []
    for rule in [k for k in ("B", "C") if k in s]:
        diff = s[rule]["mae"] - s["A"]["mae"]
        if abs(diff) < 2 * prec:
            parts.append(f"{rule} vs persistence: difference {diff:+.2f} m, within measurement precision (2 x {prec:.1f} m)")
        else:
            parts.append(f"{rule} vs persistence: {'worse' if diff > 0 else 'better'} by {abs(diff):.2f} m (beyond 2 x {prec:.1f} m precision)")
    return "; ".join(parts)


# ------------------------------------------------------------------ run

def evaluate() -> dict:
    bj = bay_jimmy_rate()
    d = load_intersects()
    surveys = survey_info()
    mem = membership(d)
    attrition, pairs = [], []
    for site in SITES:
        m = mem[mem.site == site]
        marsh = set(m.transect_id[m.salt_marsh])
        attrition.append({"site": site, "step": f"transects within 1,000 m", "n": len(m), "reason": ""})
        attrition.append({"site": site, "step": "salt marsh (NWI E2EM within 20 m)", "n": len(marsh), "reason": "HABITAT_INELIGIBLE"})
        f = site_frame(d, site, marsh)
        pairs.extend(site_pairs(f, site, bj, surveys))
        attrition.append({"site": site, "step": "transects in at least one scored pair",
                          "n": int(f.pid.nunique()) if len(f) else 0, "reason": "MISSING_SURVEY or lead outside 0.25-15 yr per pair"})
    groups = {}
    for site in SITES:
        for rel in ("post_spill", "spans_spill", "pre_spill"):
            ident = [r for r in pairs if r["site"] == site and r["spill_relation"] == rel and r["set"] == "identical"]
            two = [r for r in pairs if r["site"] == site and r["spill_relation"] == rel and r["set"] == "two_survey"]
            g = {"identical_ABC": summarise(ident, ("A", "B", "C")), "two_survey_AB": summarise(two, ("A", "B"))}
            g["interpretation_identical"] = interpret(g["identical_ABC"])
            g["interpretation_two_survey"] = interpret(g["two_survey_AB"])
            groups[f"{site}|{rel}"] = g
    files = [DATA / n for n in ("site_intersects.csv", "shoreline_dates.csv")] + sorted(DATA.glob("nwi_e2em_*.json"))
    code = [Path(__file__), ROOT / "src/shoreline_remediation/projections/evaluation.py"]
    return {"protocol": PROTOCOL, "bay_jimmy_rate_m_per_yr": bj, "rules": RULES,
            "data_sha256": {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
            "code_sha256": {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in code},
            "counts": {"spills": len({SITES[r['site']][1] for r in pairs}), "sites": len({r["site"] for r in pairs}),
                       "units": int(sum(mem.salt_marsh)), "forecast_intervals": len(pairs)},
            "operational_tolerance": "pending (no owner-agreed error or bias limit); descriptive scoring only",
            "attrition": attrition, "groups": groups, "pairs": pairs, "membership": mem.to_dict("records")}


def interval_table(pairs: list) -> list:
    """One row per site and forecast interval (identical A/B/C set): survey dates, lead, matched transects, observed change,
    each rule's forecast, signed and absolute error, and its change in absolute error against persistence (metres)."""
    rows = []
    for p in pairs:
        if p["set"] != "identical":
            continue
        r = {"site": p["site"], "spill": p["spill"], "class": p["class"], "spill_relation": p["spill_relation"],
             "cutoff": p["cutoff"], "target": p["target"], "lead_years": round(p["lead_years"], 2), "n_transects": p["n_units"],
             "flags": p["flags"], "observed_m": round(p["observed_m"], 2)}
        for k in ("A", "B", "C"):
            r[f"{k}_forecast_m"] = round(p["predictions"][k], 2)
            r[f"{k}_error_m"] = round(p["errors"][k], 2)
            r[f"{k}_abs_error_m"] = round(abs(p["errors"][k]), 2)
        for k in ("B", "C"):
            v = p["versus_persistence"][k]
            r[f"{k}_abs_error_change_vs_A_m"] = round(v["abs_error_change_m"], 2)
            r[f"{k}_reversal_shift_m"] = round(v["reversal_shift_m"], 2)
        r["change_uncertainty_indep_m"] = round(p["versus_persistence"]["B"]["change_uncertainty_indep_m"], 2)
        r["C_surveys_used"] = p.get("c_surveys_used", "")
        r["C_first_survey"] = p.get("c_first_survey", "")
        r["C_history_years"] = round(p["c_history_years"], 1) if "c_history_years" in p else ""
        rows.append(r)
    return rows


def write(rec: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "evaluation_record.json").write_text(json.dumps(rec, indent=1, default=float) + "\n", encoding="utf-8", newline="\n")
    pd.DataFrame(rec["attrition"]).to_csv(OUT / "attrition.csv", index=False, lineterminator="\n")
    pd.DataFrame(rec["membership"]).to_csv(OUT / "membership.csv", index=False, lineterminator="\n")
    with open(OUT / "pairs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["site", "spill", "class", "set", "spill_relation", "cutoff", "target", "lead_years", "n_units", "flags",
                    "precision_m", "c_surveys_used", "c_first_survey", "c_history_years", "rule", "rate_m_per_yr", "prediction_m",
                    "observed_m", "error_m", "abs_error_m", "unit_mae_m"])
        for r in rec["pairs"]:
            for k in r["predictions"]:
                w.writerow([r["site"], r["spill"], r["class"], r["set"], r["spill_relation"], r["cutoff"], r["target"],
                            f"{r['lead_years']:.4f}", r["n_units"], r["flags"], f"{r['precision_m']:.2f}",
                            r.get("c_surveys_used", ""), r.get("c_first_survey", ""),
                            f"{r['c_history_years']:.1f}" if "c_history_years" in r else "", k,
                            f"{r['rates_m_per_yr'][k]:.4f}", f"{r['predictions'][k]:.4f}", f"{r['observed_m']:.4f}",
                            f"{r['errors'][k]:.4f}", f"{abs(r['errors'][k]):.4f}", f"{r['unit_mae_m'][k]:.4f}"])
    interval_rows = interval_table(rec["pairs"])
    with open(OUT / "interval_table.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(interval_rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(interval_rows)
    lines = [f"External retreat benchmark {PROTOCOL}", f"Bay Jimmy rate (frozen, live-checked): {rec['bay_jimmy_rate_m_per_yr']:.6f} m/yr",
             f"Counts: {rec['counts']}", f"Operational tolerance: {rec['operational_tolerance']}", ""]
    for a in rec["attrition"]:
        lines.append(f"  {a['site']:15s} {a['step']:38s} {a['n']:4d}")
    lines.append("")
    for key, g in rec["groups"].items():
        for label, s, interp in (("A,B,C identical", g["identical_ABC"], g["interpretation_identical"]),
                                 ("A,B two-survey", g["two_survey_AB"], g["interpretation_two_survey"])):
            if not s:
                lines.append(f"{key:28s} {label:16s} not scored: no eligible interval")
                continue
            sc = "  ".join(f"{k}: MAE {v['mae']:.2f} bias {v['bias']:+.2f}" for k, v in s["scores"].items())
            lines.append(f"{key:28s} {label:16s} intervals {s['n_intervals']:3d} unit-intervals {s['n_unit_intervals']:5d} "
                         f"precision {s['mean_precision_m']:.1f} m | {sc}")
            lines.append(f"{'':45s}{interp}")
    lines += ["", "Note: 'within measurement precision' is the frozen section 5 label (difference below twice the larger published",
              "survey uncertainty). It is a reporting convention, not a detectability test: rules are scored against the same",
              "mapped change, so see interval_table.csv for each rule's change in absolute error, the shift in the true change",
              "that would reverse its ranking against persistence, and the combined change uncertainty (independent errors).", "",
              "One row per interval (interval_table.csv):"]
    for r in interval_rows:
        lines.append(f"  {r['site']:15s} {r['cutoff']} to {r['target']} ({r['spill_relation']}, {r['lead_years']} yr, "
                     f"{r['n_transects']} transects) obs {r['observed_m']:+.2f} | B {r['B_forecast_m']:.2f} "
                     f"({r['B_abs_error_change_vs_A_m']:+.2f} vs A, reversal {r['B_reversal_shift_m']:.2f}) | C {r['C_forecast_m']:.2f} "
                     f"({r['C_abs_error_change_vs_A_m']:+.2f} vs A, reversal {r['C_reversal_shift_m']:.2f}) | change uncertainty "
                     f"{r['change_uncertainty_indep_m']:.2f}")
    (OUT / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))


def main() -> int:
    write(evaluate())
    return 0


if __name__ == "__main__":
    sys.exit(main())
