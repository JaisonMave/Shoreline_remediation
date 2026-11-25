"""Guadalete mapped marsh-edge transfer test, protocol GV-1.0 (docs/GUADALETE_GV_1_0_PROTOCOL.md).

Data    : Zenodo 10.5281/zenodo.24279815, Geodatabase_north_GuadaleteRiver.gpkg (habitat polygons, EPSG:25829), extracted
          from the verified 02_Processed_GIS_Layers.zip in gitignored data/raw/guadalete/.
Feature : outer, river-facing boundary of combined low + medium marsh (M) against mapped mudflat/channel (N), measured by
          classifying points every 0.25 m along transects (no polygon union, no new dependency).
Transects: cast per pair from the CUTOFF-year marsh rings only (10 m spacing, +/-50 m, landward = marsh side).
Rules   : A persistence; B frozen Bay Jimmy B1 rate x elapsed years; C local B1 rate from positions at polygon years <=
          cutoff. B and C reuse validation.external_retreat_benchmark unchanged.
Dates   : YEAR_ONLY; nominal 1 July; sensitivity over 1 Jan-31 Dec per survey (shared years consistent).
Descriptive only: operational tolerance unset; nothing changes any model status.

Run     : python -m validation.guadalete_gv_benchmark
Writes  : results/guadalete_gv/{transects.csv, positions.csv, attrition.csv, pairs.csv, date_sensitivity.csv,
          combined_date_sensitivity.csv, evaluation_record.json, summary.txt}
"""
from __future__ import annotations

import csv
import hashlib
import itertools
import json
import math
import sqlite3
import struct
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from validation.external_retreat_benchmark import bay_jimmy_rate, local_rate, versus_persistence, years_between  # noqa: E402
from validation.external_retreat_qualification import date_bounds, lead_bounds  # noqa: E402
from validation.grand_bay_gps_benchmark import anchors, protocol_sha256, recorded_freeze_sha256  # noqa: E402
from validation.guadalete_qualification import verify  # noqa: E402

PROTOCOL = "GV-1.0 (docs/GUADALETE_GV_1_0_PROTOCOL.md)"
PROTOCOL_DOC = ROOT / "docs" / "GUADALETE_GV_1_0_PROTOCOL.md"
FREEZE = ROOT / "results" / "guadalete_gv" / "protocol_freeze.txt"
RAW = ROOT / "data" / "raw" / "guadalete"
OUT = ROOT / "results" / "guadalete_gv"
INPUTS = {"02_Processed_GIS_Layers.zip": (233254481, "eac59584ddcc9ac685cd360ce0bcb8767e04134c753105098b512acb96753585"),
          "Geodatabase_north_GuadaleteRiver.gpkg": (219664384, "08492a488c50534d7c4209393ecbe010eff413c8fab8965f9a1c2c200bdf9845"),
          "04_Data_Tables_Scripts.zip": (477699, "801f0fb143c71b8b505f559a54db9edbfc7a840db1b4b6ca1f767d6ad414b05f")}
GPKG = "Geodatabase_north_GuadaleteRiver.gpkg"

# ---- frozen settings (protocol sections 3-9)
YEARS = (1956, 1978, 1990, 2004, 2008, 2010, 2013, 2016, 2019, 2022)
PAIRS = ((2008, 2010), (2010, 2013), (2013, 2016), (2016, 2019), (2019, 2022))
M_LABELS, N_LABELS = frozenset({"Marisma.baja", "Marisma.media"}), frozenset({"Suelo.desnudo", "Cauce.natural"})
STEP_M, HALF_M, SEAM_M, PROBE_M, CLEAR_FROM_M, CONFLICT_M, DUP_M = 0.25, 50.0, 1.0, 2.0, 2.0, 2.0, 5.0
MIN_UNITS = 5
NOMINAL_MMDD = "07-01"
PUBLISHED_UNCY_M = {1956: 3.19, 1978: 3.07, 2022: 5.03}       # publisher table; 1990-2019 unknown
OFFSETS = np.round(np.arange(-HALF_M, HALF_M + STEP_M / 2, STEP_M), 6)   # index 0 = seaward end; positive = landward
RULES = {"A": "persistence (zero additional displacement)", "B": "frozen Bay Jimmy B1 rate x elapsed years",
         "C": "local B1 rate (rates_at on the pair's transects, polygon years <= cutoff) x elapsed years"}


def check_freeze() -> str:
    live, rec = protocol_sha256(PROTOCOL_DOC), recorded_freeze_sha256(FREEZE)
    if live != rec:
        raise RuntimeError(f"GV-1.0 protocol changed since the freeze: {live} != {rec}")
    return live


# ================================================================== geometry reading

def parse_gpkg_geometry(blob: bytes) -> list[list[np.ndarray]]:
    """GeoPackage binary -> list of polygons, each a list of rings (N x 2 arrays). Polygon/MultiPolygon, 2D/Z/M/ZM."""
    if blob[:2] != b"GP":
        raise ValueError("not a GeoPackage geometry")
    flags = blob[3]
    env = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(flags >> 1) & 7]
    return _wkb(memoryview(blob)[8 + env:])[0]


def _wkb(b, pos=0):
    bo = "<" if b[pos] == 1 else ">"
    gtype = struct.unpack_from(bo + "I", b, pos + 1)[0]
    pos += 5
    flag_z, flag_m = bool(gtype & 0x80000000), bool(gtype & 0x40000000)
    gtype &= 0x0FFFFFFF
    base, mod = gtype % 1000, gtype // 1000
    dims = 2 + (mod in (1, 3) or flag_z) + (mod in (2, 3) or flag_m)
    if base == 3:
        nr = struct.unpack_from(bo + "I", b, pos)[0]
        pos += 4
        rings = []
        for _ in range(nr):
            n = struct.unpack_from(bo + "I", b, pos)[0]
            pos += 4
            a = np.frombuffer(b, dtype=bo + "f8", count=n * dims, offset=pos).reshape(n, dims)[:, :2].copy()
            pos += 8 * n * dims
            rings.append(a)
        return [rings], pos
    if base == 6:
        n = struct.unpack_from(bo + "I", b, pos)[0]
        pos += 4
        polys = []
        for _ in range(n):
            p, pos = _wkb(b, pos)
            polys.extend(p)
        return polys, pos
    raise ValueError(f"unsupported WKB type {gtype}")


class Layer:
    """One year's habitat polygons with vectorised point classification: 'M', 'N', 'U' (unmapped) or 'X' (conflict)."""

    def __init__(self, polygons: list[tuple[str, list[np.ndarray]]]):
        self.polys = []
        self.segs = []                                   # per polygon: list of per-ring segment arrays (x1, y1, x2, y2)
        for label, rings in polygons:
            cls = "M" if label in M_LABELS else "N" if label in N_LABELS else None
            if cls is None:
                raise ValueError(f"unexpected category {label}")
            allxy = np.vstack(rings)
            self.polys.append((cls, rings, allxy.min(axis=0), allxy.max(axis=0)))
            self.segs.append([np.column_stack([r[:-1, 0], r[:-1, 1], r[1:, 0], r[1:, 1]]) for r in rings])
        self.lo = np.array([p[2] for p in self.polys]).reshape(-1, 2)
        self.hi = np.array([p[3] for p in self.polys]).reshape(-1, 2)
        self.rings_in_order = [rings for cls, rings, _, _ in self.polys if cls == "M"]   # table order (protocol s.5)

    def classify(self, pts: np.ndarray) -> np.ndarray:
        pts = np.atleast_2d(pts)
        inm = np.zeros(len(pts), bool)
        inn = np.zeros(len(pts), bool)
        if len(self.polys):
            plo, phi = pts.min(axis=0), pts.max(axis=0)
            cand = np.nonzero((self.lo[:, 0] <= phi[0]) & (self.hi[:, 0] >= plo[0]) &
                              (self.lo[:, 1] <= phi[1]) & (self.hi[:, 1] >= plo[1]))[0]
            ylo, yhi = plo[1], phi[1]
            for k in cand:
                cls = self.polys[k][0]
                inside = np.zeros(len(pts), bool)
                for s in self.segs[k]:
                    # only segments spanning some point's y can change the even-odd count (exactly equivalent)
                    keep = (np.maximum(s[:, 1], s[:, 3]) > ylo) & (np.minimum(s[:, 1], s[:, 3]) <= yhi)
                    if keep.any():
                        inside ^= _inside_segs(pts, s[keep])
                if cls == "M":
                    inm |= inside
                else:
                    inn |= inside
        out = np.full(len(pts), "U")
        out[inm] = "M"
        out[inn] = "N"
        out[inm & inn] = "X"
        return out


def _inside_ring(pts: np.ndarray, r: np.ndarray) -> np.ndarray:
    return _inside_segs(pts, np.column_stack([r[:-1, 0], r[:-1, 1], r[1:, 0], r[1:, 1]]))


def _inside_segs(pts: np.ndarray, s: np.ndarray) -> np.ndarray:
    """Even-odd ray-casting parity of each point against ring segments (x1, y1, x2, y2)."""
    x, y = pts[:, 0:1], pts[:, 1:2]
    x1, y1, x2, y2 = s[:, 0], s[:, 1], s[:, 2], s[:, 3]
    crosses = (y1 > y) != (y2 > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        xi = (x2 - x1) * (y - y1) / (y2 - y1) + x1
    return (np.count_nonzero(crosses & (x < xi), axis=1) % 2).astype(bool)


def load_layers(gpkg: Path) -> tuple[dict, dict]:
    """{year: Layer} and {year: label set}. Reads fid, geometry and the category field only."""
    con = sqlite3.connect(f"file:{gpkg.as_posix()}?mode=ro", uri=True)
    layers, labels = {}, {}
    for y in YEARS:
        t = f"Intertidal_habitats_{y}"
        cols = [r[1] for r in con.execute(f'pragma table_info("{t}")')]
        cat = next(c for c in cols if c.upper().startswith("CATEG"))
        rows = con.execute(f'select fid, geom, "{cat}" from "{t}" order by fid').fetchall()
        labels[y] = frozenset(r[2] for r in rows)
        polys = []
        for _fid, g, lab in rows:
            for rings in parse_gpkg_geometry(g):
                polys.append((lab, rings))
        layers[y] = Layer(polys) if labels[y] == M_LABELS | N_LABELS else None
    return layers, labels


# ================================================================== measurement (tested)

def smooth(is_m: np.ndarray, min_run: float = SEAM_M, step: float = STEP_M) -> np.ndarray:
    """Seam smoothing: non-M runs < min_run between M become M; then M runs < min_run between non-M become non-M."""
    m = is_m.copy()
    for target in (False, True):                      # first fill short non-M gaps, then drop short M fragments
        runs, i = [], 0
        while i < len(m):
            j = i
            while j < len(m) and m[j] == m[i]:
                j += 1
            runs.append((i, j, m[i]))
            i = j
        for k, (a, b, v) in enumerate(runs):
            if v == target and 0 < k < len(runs) - 1 and (b - a) * step < min_run - 1e-9:
                m[a:b] = not target
    return m


def edge_position(classes: np.ndarray, offsets: np.ndarray = OFFSETS) -> tuple[float | None, str]:
    """Protocol section 4. classes ordered seaward (index 0) to landward."""
    is_m = smooth(classes == "M")
    if not is_m.any():
        return None, "NO_MARSH"
    if is_m[0]:
        return None, "EDGE_BEYOND_SEAWARD_END"
    trans = np.nonzero(is_m[1:] & ~is_m[:-1])[0] + 1           # index j: M at j, non-M at j-1 (M -> non-M going seaward)
    if len(trans) != 1:
        return None, "AMBIGUOUS_CROSSING"
    j = int(trans[0])
    if classes[j - 1] != "N":
        return None, "CLIP_OR_UNMAPPED"
    near = np.abs(offsets - offsets[j]) <= CONFLICT_M
    if (classes[near] == "X").any():
        return None, "TOPOLOGY_CONFLICT"
    return float((offsets[j] + offsets[j - 1]) / 2.0), ""


def transect_points(anchor: np.ndarray, landward: np.ndarray, offsets: np.ndarray = OFFSETS) -> np.ndarray:
    return anchor[None, :] + offsets[:, None] * landward[None, :]


def build_transects(cutoff_layer: Layer, pair: str) -> list[dict]:
    """Protocol section 5: uses the cutoff-year layer only."""
    out, accepted = [], []
    k = 0
    for ri, rings in enumerate(cutoff_layer.rings_in_order):
        for rj, ring in enumerate(rings):
            for anchor, normal in anchors(ring):
                k += 1
                row = {"pair": pair, "transect_id": f"{pair}-{k:05d}", "ring": f"{ri}.{rj}", "anchor_x": anchor[0],
                       "anchor_y": anchor[1], "landward_dx": None, "landward_dy": None, "cutoff_offset_m": None, "status": ""}
                cp, cm = cutoff_layer.classify(np.vstack([anchor + PROBE_M * normal, anchor - PROBE_M * normal]))
                if cp == "M" and cm == "M":
                    row["status"] = "INTERNAL_BOUNDARY"
                elif {cp, cm} == {"M", "N"}:
                    lw = normal if cp == "M" else -normal
                    cls = cutoff_layer.classify(transect_points(anchor, lw))
                    sm = smooth(cls == "M")
                    sea = (OFFSETS >= -HALF_M) & (OFFSETS <= -CLEAR_FROM_M)
                    if sm[sea].any():
                        row["status"] = "NOT_OUTER_EDGE"
                    else:
                        pos, why = edge_position(cls)
                        if pos is None:
                            row["status"] = "INVALID_AT_CUTOFF:" + why
                        elif accepted and np.min(np.hypot(*(np.array(accepted) - anchor).T)) < DUP_M:
                            row["status"] = "DUPLICATE_ANCHOR"
                        else:
                            accepted.append(anchor)
                            row.update(landward_dx=lw[0], landward_dy=lw[1], cutoff_offset_m=pos, status="USED")
                elif "M" in (cp, cm):
                    row["status"] = "CLIP_OR_UNMAPPED"
                else:
                    row["status"] = "ORIENTATION_AMBIGUOUS"
                out.append(row)
    return out


def nominal_date(year: int) -> str:
    return f"{year}-{NOMINAL_MMDD}"


def pair_frame(positions: dict, cutoff: int) -> pd.DataFrame:
    """positions {tid: {year: offset}} -> rate frame for rule C using years <= cutoff; per-transect origin = earliest."""
    rows = []
    for tid, by in positions.items():
        ys = sorted(y for y in by if y <= cutoff)
        if not ys:
            continue
        o = ys[0]
        for y in ys:
            rows.append({"pid": tid, "d": nominal_date(y), "t": years_between(nominal_date(o), nominal_date(y)), "t0": 0.0,
                         "inc": by[y] - by[o], "origin_year": o})
    return pd.DataFrame(rows, columns=["pid", "d", "t", "t0", "inc", "origin_year"])


def score_pair(positions: dict, cutoff: int, target: int, bj: float, fit_local=local_rate) -> dict:
    """Protocol sections 6-9 for one pair. positions {tid: {year: offset_m}} (valid positions only)."""
    lead = years_between(nominal_date(cutoff), nominal_date(target))
    lo, hi = lead_bounds(date_bounds(nominal_date(cutoff), True), date_bounds(nominal_date(target), True))
    units = sorted(t for t, by in positions.items() if cutoff in by and target in by)
    res = {"cutoff": cutoff, "target": target, "lead_nominal": lead, "lead_min": lo, "lead_max": hi,
           "n_units": len(units), "status": "", "flags": "YEAR_ONLY"}
    if len(units) < MIN_UNITS:
        res["status"] = "TOO_FEW_UNITS"
        return res
    obs_u = np.array([positions[t][target] - positions[t][cutoff] for t in units])
    res["AB"] = _score(obs_u, {"A": 0.0, "B": bj}, lead, lo, hi, cutoff, target)
    frame = pair_frame({t: positions[t] for t in units}, cutoff)
    origin = frame.groupby("pid").origin_year.min() if len(frame) else pd.Series(dtype=int)
    hist = sorted(t for t in units if origin.get(t, cutoff) < cutoff)
    res["n_units_C"] = len(hist)
    if len(hist) < MIN_UNITS:
        res["C_status"] = "C_INSUFFICIENT_HISTORY"
        return res
    sub = frame[frame.pid.isin(hist) & (frame.d <= nominal_date(cutoff))]
    r = fit_local(sub[["pid", "d", "t", "t0", "inc"]], nominal_date(cutoff))
    if r is None:
        res["C_status"] = "C_UNFIT"
        return res
    obs_h = np.array([positions[t][target] - positions[t][cutoff] for t in hist])
    res["C_status"] = ""
    res["C_history"] = {"years": sorted({int(d[:4]) for d in sub.d}), "rows": int(len(sub))}
    res["ABC"] = _score(obs_h, {"A": 0.0, "B": bj, "C": float(r)}, lead, lo, hi, cutoff, target)
    return res


def _score(obs_u: np.ndarray, rates: dict, lead: float, lo: float, hi: float, cutoff: int, target: int) -> dict:
    obs = float(obs_u.mean())
    preds = {k: v * lead for k, v in rates.items()}
    err = {k: p - obs for k, p in preds.items()}
    unc = uncertainty_note(cutoff, target)
    vp = versus_persistence(preds, obs, 0.0, 0.0)
    out = {"n_units": int(len(obs_u)), "observed_m": obs, "observed_unit_sd_m": float(obs_u.std(ddof=1)) if len(obs_u) > 1 else None,
           "rates_m_per_yr": rates, "predictions_m": preds, "errors_m": err, "abs_errors_m": {k: abs(v) for k, v in err.items()},
           "unit_mae_m": {k: float(np.mean(np.abs(p - obs_u))) for k, p in preds.items()},
           "abs_error_change_vs_A_m": {k: v["abs_error_change_m"] for k, v in vp.items()},
           "reversal_shift_m": {k: v["reversal_shift_m"] for k, v in vp.items()}, "uncertainty": unc}
    sens = {}
    for k in rates:
        if k == "A":
            continue
        order = {}
        for name, L in (("nominal", lead), ("min_lead", lo), ("max_lead", hi)):
            order[name] = "R_closer" if abs(rates[k] * L - obs) < abs(obs) else ("tie" if abs(rates[k] * L - obs) == abs(obs) else "A_closer")
        sens[k] = {"ordering": order, "changes_with_date": len(set(order.values())) > 1,
                   "abs_error_min_lead": abs(rates[k] * lo - obs), "abs_error_max_lead": abs(rates[k] * hi - obs)}
        if unc["lower_bound_m"] is not None:
            out.setdefault("within_known_error", {})[k] = out["reversal_shift_m"][k] < unc["lower_bound_m"]
    out["date_sensitivity"] = sens
    return out


def uncertainty_note(cutoff: int, target: int) -> dict:
    """Protocol section 9."""
    known = [PUBLISHED_UNCY_M[y] for y in (cutoff, target) if y in PUBLISHED_UNCY_M]
    if cutoff in PUBLISHED_UNCY_M and target in PUBLISHED_UNCY_M:
        return {"combined_m": math.hypot(*known), "lower_bound_m": math.hypot(*known), "note": "both published"}
    if known:
        return {"combined_m": None, "lower_bound_m": max(known),
                "note": f"cutoff or target unpublished; combined change uncertainty is at least {max(known):.2f} m"}
    return {"combined_m": None, "lower_bound_m": None,
            "note": "survey error unknown: the ranking cannot be compared with positional uncertainty"}


def combined_date_sensitivity(pairs: list, bj: float) -> pd.DataFrame:
    """Every 1 Jan / 31 Dec assignment of the six survey years, shared years consistent across adjacent pairs."""
    scored = [p for p in pairs if "AB" in p]
    if not scored:
        return pd.DataFrame()
    years = sorted({p["cutoff"] for p in scored} | {p["target"] for p in scored})
    rows = []
    for combo in itertools.product(("01-01", "12-31"), repeat=len(years)):
        d = {y: f"{y}-{m}" for y, m in zip(years, combo)}
        eB, eA = [], []
        for p in scored:
            L = years_between(d[p["cutoff"]], d[p["target"]])
            obs = p["AB"]["observed_m"]
            eB.append(bj * L - obs)
            eA.append(-obs)
        rows.append({"dates": ";".join(f"{y}:{m}" for y, m in zip(years, combo)),
                     "pooled_A_mae_m": float(np.mean(np.abs(eA))), "pooled_B_mae_m": float(np.mean(np.abs(eB))),
                     "pooled_B_bias_m": float(np.mean(eB)),
                     "pairs_B_closer": int(sum(abs(b) < abs(a) for a, b in zip(eA, eB)))})
    return pd.DataFrame(rows)


# ================================================================== run

def evaluate() -> dict:
    freeze = check_freeze()                                   # before any geometry is read
    for n, (size, sha) in INPUTS.items():
        verify(RAW / n, size, sha)
    bj = bay_jimmy_rate()
    layers, labels = load_layers(RAW / GPKG)
    label_ok = {y: labels[y] == M_LABELS | N_LABELS for y in YEARS}
    transects, pos_rows, attrition, pairs = [], [], [], []
    for c, t in PAIRS:
        pid = f"{c}-{t}"
        if not (label_ok[c] and label_ok[t]):
            pairs.append({"cutoff": c, "target": t, "status": "CATEGORY_MISMATCH", "n_units": 0})
            continue
        tr = build_transects(layers[c], pid)
        transects.extend(tr)
        used = [x for x in tr if x["status"] == "USED"]
        st = Counter(x["status"].split(":")[0] for x in tr)
        attrition.append({"pair": pid, "step": "anchors (cutoff-year marsh rings, 10 m)", "n": len(tr), "reason": ""})
        for k in ("INTERNAL_BOUNDARY", "CLIP_OR_UNMAPPED", "ORIENTATION_AMBIGUOUS", "NOT_OUTER_EDGE", "INVALID_AT_CUTOFF",
                  "DUPLICATE_ANCHOR"):
            attrition.append({"pair": pid, "step": "anchors dropped", "n": st.get(k, 0), "reason": k})
        attrition.append({"pair": pid, "step": "transects retained at cutoff", "n": len(used), "reason": ""})
        positions = defaultdict(dict)
        lost = Counter()
        for x in used:
            a, lw = np.array([x["anchor_x"], x["anchor_y"]]), np.array([x["landward_dx"], x["landward_dy"]])
            for y in [y for y in YEARS if y <= c] + [t]:
                if not label_ok[y]:
                    continue
                v, why = (x["cutoff_offset_m"], "") if y == c else edge_position(layers[y].classify(transect_points(a, lw)))
                if v is None:
                    if y == t:
                        lost[why] += 1
                else:
                    positions[x["transect_id"]][y] = v
                pos_rows.append({"pair": pid, "transect_id": x["transect_id"], "year": y,
                                 "role": "cutoff" if y == c else "target" if y == t else "history",
                                 "offset_landward_m": None if v is None else round(v, 3), "status": why or "VALID"})
        for k in ("NO_MARSH", "EDGE_BEYOND_SEAWARD_END", "AMBIGUOUS_CROSSING", "CLIP_OR_UNMAPPED", "TOPOLOGY_CONFLICT"):
            attrition.append({"pair": pid, "step": "target-year positions lost", "n": lost.get(k, 0), "reason": k})
        p = score_pair(dict(positions), c, t, bj)
        attrition.append({"pair": pid, "step": "units (valid at cutoff and target)", "n": p["n_units"], "reason": p["status"]})
        attrition.append({"pair": pid, "step": "units with history for C", "n": p.get("n_units_C", 0), "reason": p.get("C_status", "")})
        pairs.append(p)
    scored = [p for p in pairs if "AB" in p]
    pooled = {}
    if scored:
        for k in ("A", "B"):
            pooled[k] = {"mae_m": float(np.mean([p["AB"]["abs_errors_m"][k] for p in scored])),
                         "bias_m": float(np.mean([p["AB"]["errors_m"][k] for p in scored]))}
        pooled["n_pairs"] = len(scored)
    comb = combined_date_sensitivity(pairs, bj) if scored else pd.DataFrame()
    return {"protocol": PROTOCOL, "protocol_sha256": freeze, "bay_jimmy_rate_m_per_yr": bj, "rules": RULES,
            "claim_class": "descriptive geographic transfer test, one estuary, mapped habitat-polygon edge; unoiled",
            "operational_tolerance": "unset; descriptive only",
            "inputs": {n: {"bytes": s, "sha256": h} for n, (s, h) in INPUTS.items()},
            "category_labels_ok": label_ok, "pairs": pairs, "pooled_AB_equal_pair_weight": pooled,
            "n_scored_pairs": len(scored), "transects": transects, "positions": pos_rows, "attrition": attrition,
            "combined_date_sensitivity": comb,
            "independence": "one estuary; transects and shared survey years are not independent geographic replicates"}


# ================================================================== outputs

def pair_rows(pairs: list) -> list:
    rows = []
    for p in pairs:
        base = {"pair": f"{p['cutoff']}-{p['target']}", "status": p.get("status", ""), "lead_nominal_yr": round(p.get("lead_nominal", 0), 4),
                "lead_min_yr": round(p.get("lead_min", 0), 3), "lead_max_yr": round(p.get("lead_max", 0), 3), "flags": p.get("flags", ""),
                "C_status": p.get("C_status", "")}
        for setname in ("AB", "ABC"):
            s = p.get(setname)
            if not s:
                continue
            r = {**base, "set": setname, "n_units": s["n_units"], "observed_m": round(s["observed_m"], 4),
                 "uncertainty_note": s["uncertainty"]["note"]}
            for k in ("A", "B", "C"):
                if k in s["predictions_m"]:
                    r[f"{k}_rate_m_per_yr"] = round(s["rates_m_per_yr"][k], 6)
                    r[f"{k}_forecast_m"] = round(s["predictions_m"][k], 4)
                    r[f"{k}_error_m"] = round(s["errors_m"][k], 4)
                    r[f"{k}_abs_error_m"] = round(s["abs_errors_m"][k], 4)
                    r[f"{k}_unit_mae_m"] = round(s["unit_mae_m"][k], 4)
                if k != "A" and k in s["abs_error_change_vs_A_m"]:
                    r[f"{k}_abs_error_change_vs_A_m"] = round(s["abs_error_change_vs_A_m"][k], 4)
                    r[f"{k}_reversal_shift_m"] = round(s["reversal_shift_m"][k], 4)
                    d = s["date_sensitivity"][k]
                    r[f"{k}_ordering_nominal/min/max"] = "/".join(d["ordering"][n] for n in ("nominal", "min_lead", "max_lead"))
                    r[f"{k}_ordering_changes_with_date"] = d["changes_with_date"]
            rows.append(r)
        if "AB" not in p:
            rows.append({**base, "set": "", "n_units": p.get("n_units", 0)})
    return rows


def summary_text(rec: dict) -> str:
    L = [f"Guadalete marsh-edge transfer test, {rec['protocol']}",
         f"Protocol SHA-256 {rec['protocol_sha256']} (matches freeze). Bay Jimmy rate {rec['bay_jimmy_rate_m_per_yr']:.6f} m/yr.",
         f"Claim: {rec['claim_class']}. Tolerance: {rec['operational_tolerance']}.",
         f"Category labels OK by year: {rec['category_labels_ok']}", ""]
    for r in pair_rows(rec["pairs"]):
        if not r.get("set"):
            L.append(f"  {r['pair']}: NOT SCORED ({r['status']}); units {r['n_units']}")
            continue
        rules = [k for k in ("A", "B", "C") if f"{k}_forecast_m" in r]
        L.append(f"  {r['pair']} [{r['set']}] units {r['n_units']} observed {r['observed_m']:+.2f} m | " +
                 ", ".join(f"{k} fc {r[f'{k}_forecast_m']:+.2f} err {r[f'{k}_error_m']:+.2f}" for k in rules) +
                 " | " + ", ".join(f"{k} vs A {r[f'{k}_abs_error_change_vs_A_m']:+.2f} (ordering {r[f'{k}_ordering_nominal/min/max']})"
                                   for k in rules if k != "A") + f" | C: {r['C_status'] or 'ok'} | {r['uncertainty_note']}")
    if rec["n_scored_pairs"] == 0:
        L.append("ZERO usable pairs: nothing scored; no rule relaxed.")
    else:
        pa = rec["pooled_AB_equal_pair_weight"]
        L.append(f"\nPooled AB over {pa['n_pairs']} pairs (equal weight, descriptive): A MAE {pa['A']['mae_m']:.2f} bias "
                 f"{pa['A']['bias_m']:+.2f}; B MAE {pa['B']['mae_m']:.2f} bias {pa['B']['bias_m']:+.2f}")
        cd = rec["combined_date_sensitivity"]
        L.append(f"Combined date uncertainty (64 assignments): B pooled MAE {cd.pooled_B_mae_m.min():.2f}-{cd.pooled_B_mae_m.max():.2f} m; "
                 f"pairs with B closer than A {cd.pairs_B_closer.min()}-{cd.pairs_B_closer.max()} of {pa['n_pairs']}")
    L += ["One estuary; transects and shared survey years are not independent geographic replicates. No model changed status."]
    return "\n".join(L) + "\n"


def _w(path: Path, rows: list) -> None:
    fields = list(dict.fromkeys(k for r in rows for k in r)) or ["empty"]      # first-appearance order
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def write(rec: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    _w(OUT / "transects.csv", [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in t.items()} for t in rec["transects"]])
    _w(OUT / "positions.csv", rec["positions"])
    _w(OUT / "attrition.csv", rec["attrition"])
    _w(OUT / "pairs.csv", pair_rows(rec["pairs"]))
    sens = []
    for p in rec["pairs"]:
        for setname in ("AB", "ABC"):
            for k, d in p.get(setname, {}).get("date_sensitivity", {}).items():
                sens.append({"pair": f"{p['cutoff']}-{p['target']}", "set": setname, "rule": k,
                             "lead_min_yr": round(p["lead_min"], 3), "lead_nominal_yr": round(p["lead_nominal"], 3),
                             "lead_max_yr": round(p["lead_max"], 3), **{f"ordering_{n}": v for n, v in d["ordering"].items()},
                             "abs_error_min_lead_m": round(d["abs_error_min_lead"], 4),
                             "abs_error_max_lead_m": round(d["abs_error_max_lead"], 4), "label": "date uncertainty"})
    _w(OUT / "date_sensitivity.csv", sens)
    if len(rec["combined_date_sensitivity"]):
        rec["combined_date_sensitivity"].round(4).to_csv(OUT / "combined_date_sensitivity.csv", index=False, lineterminator="\n")
    slim = {k: v for k, v in rec.items() if k not in ("transects", "positions", "combined_date_sensitivity")}
    (OUT / "evaluation_record.json").write_text(json.dumps(slim, indent=1, default=str), encoding="utf-8")
    (OUT / "summary.txt").write_text(summary_text(rec), encoding="utf-8")


def displacement_distribution(positions: pd.DataFrame, still_m: float = STEP_M) -> pd.DataFrame:
    """POST-SCORING DESCRIPTIVE DIAGNOSTIC (not a GV-1.0 rule; changes no score): per pair, the distribution of per-transect
    displacement and the share of transects whose mapped edge did not move at the 0.25 m sampling step."""
    rows = []
    v = positions[positions.status == "VALID"]
    for pair, g in v.groupby("pair"):
        c, t = map(int, pair.split("-"))
        piv = g.pivot_table(index="transect_id", columns="year", values="offset_landward_m")
        if c not in piv or t not in piv:
            continue
        d = (piv[t] - piv[c]).dropna()
        rows.append({"pair": pair, "n_units": len(d), "share_unchanged_le_0.25m": round(float((d.abs() <= still_m).mean()), 4),
                     "share_le_1m": round(float((d.abs() <= 1.0).mean()), 4), "median_m": float(d.median()),
                     "p10_m": float(d.quantile(0.1)), "p90_m": float(d.quantile(0.9)), "sd_m": round(float(d.std()), 4),
                     "max_abs_m": float(d.abs().max()), "label": "post-scoring descriptive diagnostic"})
    return pd.DataFrame(rows)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--diagnostics-only" in argv:                  # reads the saved positions; no geometry, no re-scoring
        dist = displacement_distribution(pd.read_csv(OUT / "positions.csv"))
        dist.to_csv(OUT / "displacement_distribution.csv", index=False, lineterminator="\n")
        print(dist.to_string(index=False))
        return 0
    rec = evaluate()
    write(rec)
    write_diag = displacement_distribution(pd.DataFrame(rec["positions"]))
    write_diag.to_csv(OUT / "displacement_distribution.csv", index=False, lineterminator="\n")
    print(summary_text(rec))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
