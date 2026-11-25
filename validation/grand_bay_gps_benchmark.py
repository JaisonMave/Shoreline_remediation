"""Grand Bay GPS marsh-edge transfer benchmark, protocol GB-1.0 (docs/GRAND_BAY_GPS_PROTOCOL.md).

Dataset : USGS data release doi:10.5066/P9W8TNQM, Shorelines_GPS_2013_2020 (RTK-GPS vegetation-water boundary lines at the
          Grand Bay NERR, Mississippi; GBNERR programme only). A regional mapped-edge test: not the edge_loss_v1 cell model,
          not spill-specific, not a treatment effect.
Method  : lines assigned to the 11 labelled sites by geometry at the 100 m scale; fixed transects cast once from each site's
          origin survey (10 m spacing, +/-50 m, landward side from NWI E2EM probes at 30 m); positions = signed crossings.
Rules   : A persistence; B frozen Bay Jimmy B1 rate x lead (freeze-checked); C local B1 rate from the pair's units at surveys
          <= cutoff. B and C reuse validation.external_retreat_benchmark (bay_jimmy_rate, local_rate) unchanged.
Pairs   : 1.0 <= t - c <= 4.0 years; >= 3 transects with values at c and t. Identical set (A, B, C) when c > origin;
          two-survey set (A, B) when c is the origin or C does not fit.
No pass criterion exists (operational tolerance pending). Nothing here changes any model status.

Run     : python -m validation.grand_bay_gps_benchmark
Writes  : results/grand_bay_gps/{surveys.csv, site_assignment.csv, transects.csv, pairs.csv, site_summary.csv,
          attrition.csv, evaluation_record.json, summary.txt}
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import struct
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from validation.external_retreat_benchmark import (bay_jimmy_rate, local_rate, versus_persistence,  # noqa: E402
                                                   years_between)
from validation.remediation_benchmark import scores  # noqa: E402

PROTOCOL = "GB-1.0 (docs/GRAND_BAY_GPS_PROTOCOL.md)"
PROTOCOL_DOC = ROOT / "docs" / "GRAND_BAY_GPS_PROTOCOL.md"
FREEZE = ROOT / "results" / "grand_bay_gps" / "protocol_freeze.txt"
RAW = ROOT / "data" / "raw" / "grand_bay_gps"
EXT = ROOT / "data" / "external" / "grand_bay_gps"
OUT = ROOT / "results" / "grand_bay_gps"

# ---- frozen settings (protocol sections 4-9); any change needs a new protocol version
SOURCE_SCORED = "GBNERR"
ASSIGN_MAX_MEDIAN_M, ASSIGN_MIN_RUNNER_UP_M = 100.0, 200.0
CHECK_VERTEX_TOL_M = 0.5
SPACING_M, END_MARGIN_M, CHORD_HALF_M = 10.0, 5.0, 5.0
HALF_LENGTH_M, PROBE_M = 50.0, 30.0
HABITAT_TOL_M = 20.0
CROSS_TOL_M = 1.0
LEAD_MIN, LEAD_MAX = 1.0, 4.0
MIN_UNITS = 3
SURVEY_UNCY_M = 5.0
PRECISION_FACTOR = 2.0
FEATURE_MIXED_SCARP = frozenset({"GBE", "BSI", "PACM", "PACS"})
LEAD_BINS = ((1.0, 2.0, "1-2 yr"), (2.0, 3.0, "2-3 yr"), (3.0, 4.0 + 1e-9, "3-4 yr"))
SHIFT_GRID_M = 50.0
RULES = {"A": "persistence (zero additional displacement)", "B": "frozen Bay Jimmy B1 rate x elapsed time",
         "C": "local B1 rate (rates_at on the pair's transects, surveys <= cutoff) x elapsed time"}


# ================================================================== freeze

def protocol_sha256(path: Path = PROTOCOL_DOC) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def recorded_freeze_sha256(path: Path = FREEZE) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("SHA-256:"):
            return line.split(":", 1)[1].strip()
    raise RuntimeError(f"{path}: no SHA-256 line")


def check_freeze() -> str:
    live, rec = protocol_sha256(), recorded_freeze_sha256()
    if live != rec:
        raise RuntimeError(f"GB-1.0 protocol changed since the freeze: {live} != {rec}")
    return live


# ================================================================== pure geometry (tested)

def arc_lengths(xy: np.ndarray) -> np.ndarray:
    return np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])


def point_at(xy: np.ndarray, cum: np.ndarray, s: float) -> np.ndarray:
    return np.array([np.interp(s, cum, xy[:, 0]), np.interp(s, cum, xy[:, 1])])


def anchors(xy: np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
    """(anchor point, unit normal) every SPACING_M of arc length, END_MARGIN_M from each end; normal from the chord between
    the points CHORD_HALF_M before and after the anchor. The normal's sign is arbitrary here (oriented later)."""
    xy = np.asarray(xy, dtype=float)
    if len(xy) < 2:
        return []
    cum = arc_lengths(xy)
    total, out, s = cum[-1], [], END_MARGIN_M
    while s <= total - END_MARGIN_M + 1e-9:
        a, b = point_at(xy, cum, s - CHORD_HALF_M), point_at(xy, cum, s + CHORD_HALF_M)
        tang = b - a
        L = math.hypot(*tang)
        if L > 0:
            out.append((point_at(xy, cum, s), np.array([-tang[1], tang[0]]) / L))
        s += SPACING_M
    return out


def crossings(anchor: np.ndarray, normal: np.ndarray, parts: list, half: float = HALF_LENGTH_M) -> list[float]:
    """Signed offsets (along `normal`, metres) where the transect anchor +/- half*normal crosses any segment of `parts`."""
    p0 = anchor - half * normal
    d = 2 * half * normal
    out = []
    for xy in parts:
        xy = np.asarray(xy, dtype=float)
        if len(xy) < 2:
            continue
        q0, e = xy[:-1], np.diff(xy, axis=0)
        den = d[0] * e[:, 1] - d[1] * e[:, 0]
        ok = np.abs(den) > 1e-12
        w = q0 - p0
        with np.errstate(divide="ignore", invalid="ignore"):
            u = (w[:, 0] * e[:, 1] - w[:, 1] * e[:, 0]) / den
            v = (w[:, 0] * d[1] - w[:, 1] * d[0]) / den
        hit = ok & (u >= 0) & (u <= 1) & (v >= 0) & (v <= 1)
        out.extend((u[hit] * 2 * half - half).tolist())
    return out


def resolve_crossing(offsets: list[float], tol: float = CROSS_TOL_M) -> tuple[float | None, str]:
    """Protocol section 6: one value, or the mean of crossings all within `tol` of each other; otherwise no value."""
    if not offsets:
        return None, "MISSING_CROSSING"
    if max(offsets) - min(offsets) <= tol:
        return float(np.mean(offsets)), ""
    return None, "AMBIGUOUS_CROSSING"


class Marsh:
    """NWI E2EM polygons (Esri rings) with vectorised even-odd point-in-polygon and edge distance. Same semantics as
    validation.external_retreat_benchmark.marsh_distance (0 inside, else distance to the nearest ring edge)."""

    def __init__(self, polygons: list):
        self.polys = []
        for p in polygons:
            rings = [np.asarray(r, dtype=float)[:, :2] for r in p["rings"]]
            allxy = np.vstack(rings)
            self.polys.append((rings, allxy.min(axis=0), allxy.max(axis=0)))

    @staticmethod
    def _inside_ring(x, y, r) -> bool:
        x1, y1, x2, y2 = r[:-1, 0], r[:-1, 1], r[1:, 0], r[1:, 1]
        crosses = (y1 > y) != (y2 > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            xi = (x2 - x1) * (y - y1) / (y2 - y1) + x1
        return bool(np.count_nonzero(crosses & (x < xi)) % 2)

    @staticmethod
    def _ring_dist(x, y, r) -> float:
        a, e = r[:-1], np.diff(r, axis=0)
        L = (e ** 2).sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            u = np.where(L > 0, ((x - a[:, 0]) * e[:, 0] + (y - a[:, 1]) * e[:, 1]) / L, 0.0)
        u = np.clip(u, 0, 1)
        return float(np.min(np.hypot(x - (a[:, 0] + u * e[:, 0]), y - (a[:, 1] + u * e[:, 1])))) if len(a) else math.inf

    def distance(self, x: float, y: float, within: float = math.inf) -> float:
        best = math.inf
        for rings, lo, hi in self.polys:
            if not (lo[0] - within <= x <= hi[0] + within and lo[1] - within <= y <= hi[1] + within):
                continue
            if sum(self._inside_ring(x, y, r) for r in rings) % 2 == 1:
                return 0.0
            best = min(best, min(self._ring_dist(x, y, r) for r in rings))
        return best

    def inside(self, x: float, y: float) -> bool:
        return self.distance(x, y, within=0.0) == 0.0


def orient(anchor: np.ndarray, normal: np.ndarray, marsh: Marsh) -> tuple[np.ndarray | None, str]:
    """Landward = the side whose probe at PROBE_M lies in E2EM while the other does not (protocol section 5)."""
    plus = marsh.inside(*(anchor + PROBE_M * normal))
    minus = marsh.inside(*(anchor - PROBE_M * normal))
    if plus and not minus:
        return normal, ""
    if minus and not plus:
        return -normal, ""
    return None, "ORIENTATION_AMBIGUOUS"


# ================================================================== site assignment (protocol section 4)

def assign_line(vertices: np.ndarray, site_points: dict) -> tuple[str | None, dict, str]:
    """Median over the line's vertices of the distance to each site's nearest labelled point; nearest site if its median is
    <= ASSIGN_MAX_MEDIAN_M and the runner-up's is >= ASSIGN_MIN_RUNNER_UP_M."""
    med = {}
    for s, pts in site_points.items():
        d = np.sqrt(((vertices[:, None, :] - pts[None, :, :]) ** 2).sum(axis=2)).min(axis=1)
        med[s] = float(np.median(d))
    order = sorted(med, key=med.get)
    best = order[0]
    runner = med[order[1]] if len(order) > 1 else math.inf
    if med[best] <= ASSIGN_MAX_MEDIAN_M and runner >= ASSIGN_MIN_RUNNER_UP_M:
        return best, med, ""
    return None, med, "SITE_UNRESOLVED"


# ================================================================== pairs and scoring (tested)

def lead_bin(lead: float) -> str:
    return next(n for lo, hi, n in LEAD_BINS if lo <= lead < hi)


def site_frame(positions: dict, origin: str) -> pd.DataFrame:
    """positions: {transect_id: {date: offset_m}} -> rate frame (pid, d, t, t0, inc), inc = landward displacement since the
    origin survey. Transects without an origin value are dropped (they cannot exist by construction)."""
    rows = []
    for pid, by_date in positions.items():
        if origin not in by_date:
            continue
        o = by_date[origin]
        for d, v in sorted(by_date.items()):
            rows.append({"pid": pid, "d": d, "t": years_between(origin, d), "t0": 0.0, "inc": v - o})
    return pd.DataFrame(rows, columns=["pid", "d", "t", "t0", "inc"])


def site_pairs(site: str, frame: pd.DataFrame, dates: list, origin: str, bj_rate: float,
               fit_local=local_rate) -> tuple[list, Counter]:
    """All (cutoff, target) pairs of one site under protocol section 7. Returns (rows, attrition counter)."""
    rows, lost = [], Counter()
    wide = frame.pivot_table(index="pid", columns="d", values="inc") if len(frame) else pd.DataFrame()
    dates = sorted(dates)
    for i, c in enumerate(dates):
        for tgt in dates[i + 1:]:
            lead = years_between(c, tgt)
            if not (LEAD_MIN <= lead <= LEAD_MAX):
                lost["LEAD_OUTSIDE_1_4"] += 1
                continue
            if c not in wide.columns or tgt not in wide.columns:
                lost["TOO_FEW_UNITS"] += 1
                continue
            ids = list(wide.index[wide[[c, tgt]].notna().all(axis=1)])
            if len(ids) < MIN_UNITS:
                lost["TOO_FEW_UNITS"] += 1
                continue
            obs_units = (wide.loc[ids, tgt] - wide.loc[ids, c]).to_numpy(dtype=float)
            rates = {"A": 0.0, "B": bj_rate}
            kind, reason, history = "two_survey", "C_ORIGIN_CUTOFF", {}
            if c > origin:
                sub = frame[frame.pid.isin(ids) & (frame.d <= c)]          # no information after the cutoff
                r = fit_local(sub, c)
                if r is None:
                    reason = "C_UNFIT"
                else:
                    kind, reason = "identical", ""
                    rates["C"] = float(r)
                    prior = sorted(sub.d.unique())
                    history = {"c_surveys_used": len(prior), "c_history_years": years_between(prior[0], c)}
            obs = float(np.mean(obs_units))
            preds = {k: v * lead for k, v in rates.items()}
            rows.append({"site": site, "set": kind, "set_reason": reason, "cutoff": c, "target": tgt, "lead_years": lead,
                         "lead_bin": lead_bin(lead), "n_units": len(ids), **history, "observed_m": obs,
                         "rates_m_per_yr": rates, "predictions": preds,
                         "errors": {k: p - obs for k, p in preds.items()},
                         "unit_mae_m": {k: float(np.mean(np.abs(p - obs_units))) for k, p in preds.items()},
                         "versus_persistence": versus_persistence(preds, obs, SURVEY_UNCY_M, SURVEY_UNCY_M)})
    return rows, lost


def reversal_uniform_shift(obs: np.ndarray, pred_r: np.ndarray, pred_a: np.ndarray,
                           grid: float = SHIFT_GRID_M, step: float = 0.01) -> float | None:
    """Smallest |delta| (signed) such that adding delta to every observed value flips the sign of MAE_R - MAE_A at the site
    (protocol section 9). None if no flip within +/-grid."""
    obs, pred_r, pred_a = (np.asarray(v, dtype=float) for v in (obs, pred_r, pred_a))
    def gap(dl):
        return np.mean(np.abs(pred_r - obs - dl)) - np.mean(np.abs(pred_a - obs - dl))
    g0 = gap(0.0)
    if g0 == 0:
        return 0.0
    for k in range(1, int(round(grid / step)) + 1):
        for dl in (k * step, -k * step):
            if np.sign(gap(dl)) != np.sign(g0):
                return round(dl, 2)
    return None


def summarise(rows: list, rules: tuple) -> dict:
    s = scores(rows, rules)
    if not s:
        return {}
    out = {"n_pairs": len(rows), "n_dates": len({r["cutoff"] for r in rows} | {r["target"] for r in rows}),
           "max_units": int(max(r["n_units"] for r in rows)), "scores": s}
    obs = np.array([r["observed_m"] for r in rows])
    pa = np.array([r["predictions"]["A"] for r in rows])
    out["uniform_reversal_shift_m"] = {k: reversal_uniform_shift(obs, np.array([r["predictions"][k] for r in rows]), pa)
                                       for k in rules if k != "A"}
    out["within_precision"] = {k: abs(s[k]["mae"] - s["A"]["mae"]) < PRECISION_FACTOR * SURVEY_UNCY_M
                               for k in rules if k != "A"}
    return out


def site_balanced(site_summaries: dict, rules: tuple, sites: list) -> dict:
    have = [s for s in sites if site_summaries.get(s)]
    if not have:
        return {}
    return {"n_sites": len(have), "sites": have,
            **{k: {"mae": float(np.mean([site_summaries[s]["scores"][k]["mae"] for s in have])),
                   "bias": float(np.mean([site_summaries[s]["scores"][k]["bias"] for s in have]))} for k in rules}}


# ================================================================== data readers

def read_polylines(shp: bytes) -> list[list[np.ndarray]]:
    """Minimal ESRI shapefile PolyLine reader (types 3, 13, 23): list of records, each a list of parts (N x 2 arrays)."""
    out, off = [], 100
    while off < len(shp):
        _num, clen = struct.unpack(">ii", shp[off:off + 8])
        rec = shp[off + 8: off + 8 + 2 * clen]
        off += 8 + 2 * clen
        st = struct.unpack("<i", rec[:4])[0]
        if st == 0:
            out.append([])
            continue
        if st not in (3, 13, 23):
            raise ValueError(f"shape type {st} is not a polyline")
        nparts, npts = struct.unpack("<ii", rec[36:44])
        idx = list(struct.unpack(f"<{nparts}i", rec[44:44 + 4 * nparts])) + [npts]
        pts = np.frombuffer(rec[44 + 4 * nparts: 44 + 4 * nparts + 16 * npts], dtype="<f8").reshape(npts, 2)
        out.append([pts[idx[k]:idx[k + 1]].copy() for k in range(nparts)])
    return out


def read_points(shp: bytes) -> np.ndarray:
    """Minimal ESRI shapefile Point reader (types 1, 11, 21): N x 2 array of (x, y) in file order."""
    out, off = [], 100
    while off < len(shp):
        _num, clen = struct.unpack(">ii", shp[off:off + 8])
        rec = shp[off + 8: off + 8 + 2 * clen]
        off += 8 + 2 * clen
        st = struct.unpack("<i", rec[:4])[0]
        if st not in (1, 11, 21):
            raise ValueError(f"shape type {st} is not a point")
        out.append(struct.unpack("<2d", rec[4:20]))
    return np.array(out, dtype=float)


# Implementation note recorded before scoring (25 Nov 2026): the publisher's point DBF labels are swapped. Its "Northing"
# field holds UTM eastings (359,247-366,185) and "Easting" holds northings (3,355,813-3,362,583), while the point shapefile
# geometry and the line shapefile bounding box agree. Positions are therefore taken from the point geometry, and the run
# stops unless the geometry equals (DBF Northing, DBF Easting) for every point.
POINT_LABEL_NOTE = ("publisher point DBF 'Northing'/'Easting' labels are swapped; positions taken from the point shapefile "
                    "geometry, verified equal to (Northing, Easting) as (x, y) for every point; found and fixed before scoring")


def _zip_member(name: str, member: str) -> bytes:
    with zipfile.ZipFile(RAW / name) as z:
        return z.read(member)


def load_inputs() -> dict:
    from scripts import fetch_grand_bay_gps as F
    for n in F.FILES:
        F.fetch(n)                                           # verifies size, SHA-256 and CRCs; downloads only if missing
    lines_dbf = F.line_records((RAW / F.LINES[0]).read_bytes())
    geoms = read_polylines(_zip_member(F.LINES[0], F.LINES[1] + ".shp"))
    if len(geoms) != len(lines_dbf):
        raise RuntimeError(f"{len(geoms)} shapes but {len(lines_dbf)} attribute rows")
    prow = F.read_dbf(_zip_member(F.POINTS[0], F.POINTS[1] + ".dbf"))
    xy = read_points(_zip_member(F.POINTS[0], F.POINTS[1] + ".shp"))
    labelled = np.array([[float(r["Northing"]), float(r["Easting"])] for r in prow])
    if xy.shape != labelled.shape or np.max(np.abs(xy - labelled)) > 0.01:
        raise RuntimeError("point geometry does not equal the (swapped) DBF Northing/Easting fields; check the source")
    pts = pd.DataFrame({"site": [r["Site_Code"] for r in prow],
                        "date": [F.iso_from_yyyymmdd(r["Date"]) for r in prow],
                        "x": xy[:, 0], "y": xy[:, 1]})
    nwi = json.loads((EXT / "nwi_e2em_grand_bay.json").read_text(encoding="utf-8"))
    return {"lines": lines_dbf, "geoms": geoms, "points": pts, "nwi": nwi}


# ================================================================== pipeline

def build_surveys(lines: list, geoms: list, points: pd.DataFrame) -> tuple[pd.DataFrame, dict, dict]:
    """Assign every line to a site, drop duplicates and other sources, merge per (site, date).
    Returns (assignment table, surveys {(site, date): [parts]}, assignment check)."""
    site_pts = {s: g[["x", "y"]].to_numpy() for s, g in points.groupby("site")}
    rows, seen, surveys = [], set(), defaultdict(list)
    for rec, parts in zip(lines, geoms):
        verts = np.vstack(parts) if parts else np.empty((0, 2))
        row = {"record_index": rec["record_index"], "date": rec["date"], "source": rec["Source"],
               "n_parts": len(parts), "n_vertices": len(verts), "site": "", "median_m_best": None,
               "median_m_runner_up": None, "status": ""}
        if len(verts) == 0:
            row["status"] = "EMPTY_GEOMETRY"
            rows.append(row)
            continue
        site, med, why = assign_line(verts, site_pts)
        o = sorted(med.values())
        row.update(site=site or "", median_m_best=round(o[0], 3), median_m_runner_up=round(o[1], 3) if len(o) > 1 else None)
        key = (rec["date"], tuple(np.round(verts, 4).ravel()))
        if why:
            row["status"] = why
        elif rec["Source"] != SOURCE_SCORED:
            row["status"] = "SOURCE_DIFFERENT"
        elif key in seen:
            row["status"] = "DUPLICATE_RECORD"
        else:
            seen.add(key)
            row["status"] = "USED"
            surveys[(site, rec["date"])].extend(parts)
        rows.append(row)
    table = pd.DataFrame(rows)
    # check on the point-file dates: share of vertices within CHECK_VERTEX_TOL_M of a same-date, same-site point
    chk = {"n_vertices": 0, "n_within_tol": 0}
    for (s, d), g in points.groupby(["site", "date"]):
        parts = surveys.get((s, d))
        if not parts:
            continue
        v = np.vstack(parts)
        p = g[["x", "y"]].to_numpy()
        dist = np.sqrt(((v[:, None, :] - p[None, :, :]) ** 2).sum(axis=2)).min(axis=1)
        chk["n_vertices"] += len(v)
        chk["n_within_tol"] += int((dist <= CHECK_VERTEX_TOL_M).sum())
    chk["share_within_tol"] = chk["n_within_tol"] / chk["n_vertices"] if chk["n_vertices"] else None
    return table, dict(surveys), chk


def build_transects(site: str, origin_parts: list, marsh: Marsh) -> list[dict]:
    out, k = [], 0
    for pi, xy in enumerate(origin_parts):
        for anchor, normal in anchors(xy):
            k += 1
            tid = f"{site}-{k:04d}"
            row = {"transect_id": tid, "site": site, "part": pi, "anchor_x": anchor[0], "anchor_y": anchor[1],
                   "landward_dx": None, "landward_dy": None, "status": ""}
            if marsh.distance(*anchor, within=HABITAT_TOL_M) > HABITAT_TOL_M:
                row["status"] = "HABITAT_INELIGIBLE"
            else:
                n, why = orient(anchor, normal, marsh)
                if n is None:
                    row["status"] = why
                else:
                    off = crossings(anchor, n, origin_parts)
                    if any(abs(o) > CROSS_TOL_M for o in off):
                        row["status"] = "AMBIGUOUS_CROSSING_ORIGIN"
                    else:
                        row.update(landward_dx=n[0], landward_dy=n[1], status="USED")
            out.append(row)
    return out


def evaluate(inputs: dict | None = None) -> dict:
    freeze = check_freeze()
    bj = bay_jimmy_rate()                                     # stops if the live value differs from 2.193348 by > 1e-6
    inp = inputs or load_inputs()
    marsh = Marsh(inp["nwi"]["features"])
    assign, surveys, chk = build_surveys(inp["lines"], inp["geoms"], inp["points"])
    sites = sorted(inp["points"].site.unique())
    transects, pairs, attrition, pos_rows = [], [], [], []
    site_summary = {}
    for site in sites:
        dates = sorted(d for (s, d) in surveys if s == site)
        if not dates:
            attrition.append({"site": site, "step": "GBNERR surveys assigned", "n": 0, "reason": "NO_SURVEYS"})
            continue
        origin = dates[0]
        tr = build_transects(site, surveys[(site, origin)], marsh)
        transects.extend(tr)
        used = [t for t in tr if t["status"] == "USED"]
        tc = Counter(t["status"] for t in tr)
        attrition.append({"site": site, "step": "GBNERR surveys assigned", "n": len(dates), "reason": ""})
        attrition.append({"site": site, "step": "transects cast from origin survey", "n": len(tr), "reason": ""})
        for st in ("HABITAT_INELIGIBLE", "ORIENTATION_AMBIGUOUS", "AMBIGUOUS_CROSSING_ORIGIN"):
            attrition.append({"site": site, "step": "transects dropped", "n": tc.get(st, 0), "reason": st})
        attrition.append({"site": site, "step": "transects used", "n": len(used), "reason": ""})
        positions = defaultdict(dict)
        cross_lost = Counter()
        for t in used:
            a, n = np.array([t["anchor_x"], t["anchor_y"]]), np.array([t["landward_dx"], t["landward_dy"]])
            for d in dates:
                v, why = resolve_crossing(crossings(a, n, surveys[(site, d)]))
                if v is None:
                    cross_lost[why] += 1
                else:
                    positions[t["transect_id"]][d] = v
                pos_rows.append({"transect_id": t["transect_id"], "site": site, "date": d,
                                 "offset_landward_m": None if v is None else round(v, 4), "status": why or "USED"})
        for st in ("MISSING_CROSSING", "AMBIGUOUS_CROSSING"):
            attrition.append({"site": site, "step": "transect x survey values lost", "n": cross_lost.get(st, 0), "reason": st})
        frame = site_frame(positions, origin)
        rows, lost = site_pairs(site, frame, dates, origin, bj)
        n_candidates = len(dates) * (len(dates) - 1) // 2
        attrition.append({"site": site, "step": "candidate survey pairs", "n": n_candidates, "reason": ""})
        for st in ("LEAD_OUTSIDE_1_4", "TOO_FEW_UNITS"):
            attrition.append({"site": site, "step": "pairs dropped", "n": lost.get(st, 0), "reason": st})
        for kind in ("identical", "two_survey"):
            attrition.append({"site": site, "step": f"pairs scored ({kind})", "n": sum(r["set"] == kind for r in rows),
                              "reason": ""})
        attrition.append({"site": site, "step": "pairs moved to two-survey set", "n":
                          sum(r["set_reason"] == "C_UNFIT" for r in rows), "reason": "C_UNFIT"})
        for r in rows:
            r["feature_mixed_scarp"] = site in FEATURE_MIXED_SCARP
        pairs.extend(rows)
        site_summary[site] = {
            "origin": origin, "n_dates": len(dates), "n_transects_used": len(used),
            "feature_mixed_scarp": site in FEATURE_MIXED_SCARP,
            "identical_ABC": summarise([r for r in rows if r["set"] == "identical"], ("A", "B", "C")),
            "two_survey_AB": summarise([r for r in rows if r["set"] == "two_survey"], ("A", "B"))}
    pure = [s for s in sites if s not in FEATURE_MIXED_SCARP]
    balanced = {}
    for key, rules in (("identical_ABC", ("A", "B", "C")), ("two_survey_AB", ("A", "B"))):
        per = {s: v[key] for s, v in site_summary.items()}
        balanced[key] = {"all_sites": site_balanced(per, rules, sites), "scarp_sites_only": site_balanced(per, rules, pure)}
    bins = {}
    for _lo, _hi, b in LEAD_BINS:
        sel = [r for r in pairs if r["set"] == "identical" and r["lead_bin"] == b]
        per = {s: summarise([r for r in sel if r["site"] == s], ("A", "B", "C")) for s in sites}
        bins[b] = {"n_pairs": len(sel), "site_balanced": site_balanced(per, ("A", "B", "C"), sites)}
    files = [RAW / n for n in ("Shorelines_GPS_2013_2020.zip", "GPS_pts_with_near_dist_2013_2020.zip")] + \
            [EXT / "nwi_e2em_grand_bay.json"]
    code = [Path(__file__), ROOT / "validation/external_retreat_benchmark.py",
            ROOT / "src/shoreline_remediation/projections/evaluation.py", ROOT / "scripts/fetch_grand_bay_gps.py"]
    used_tr = [t for t in transects if t["status"] == "USED"]
    return {"protocol": PROTOCOL, "protocol_sha256": freeze, "bay_jimmy_rate_m_per_yr": bj, "rules": RULES,
            "claim_class": "regional mapped-edge test (GBNERR RTK-GPS vegetation-water boundary); descriptive only",
            "operational_tolerance": "pending (no owner-agreed error or bias limit); descriptive scoring only",
            "data_sha256": {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
            "code_sha256": {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                            for p in code},
            "assignment_check": chk, "implementation_notes_before_scoring": [POINT_LABEL_NOTE],
            "counts": {"sites_labelled": len(sites), "sites_scored": len({r["site"] for r in pairs}),
                       "line_records": len(assign), "line_status": dict(Counter(assign.status)),
                       "surveys_used": len(surveys), "transects_cast": len(transects), "transects_used": len(used_tr),
                       "pairs_identical": sum(r["set"] == "identical" for r in pairs),
                       "pairs_two_survey": sum(r["set"] == "two_survey" for r in pairs)},
            "site_summary": site_summary, "site_balanced": balanced, "lead_bins_identical": bins,
            "attrition": attrition, "pairs": pairs, "assignment": assign.to_dict("records"),
            "transects": transects, "positions": pos_rows}


# ================================================================== outputs

def _w(path: Path, rows: list, fields: list | None = None) -> None:
    fields = fields or (list(rows[0]) if rows else ["empty"])
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def pair_table(pairs: list) -> list:
    out = []
    for p in pairs:
        r = {k: p[k] for k in ("site", "set", "set_reason", "cutoff", "target", "lead_bin", "n_units")}
        r["feature_mixed_scarp"] = p.get("feature_mixed_scarp", False)
        r["lead_years"] = round(p["lead_years"], 4)
        r["observed_m"] = round(p["observed_m"], 4)
        for k in ("A", "B", "C"):
            if k in p["predictions"]:
                r[f"{k}_rate_m_per_yr"] = round(p["rates_m_per_yr"][k], 6)
                r[f"{k}_forecast_m"] = round(p["predictions"][k], 4)
                r[f"{k}_error_m"] = round(p["errors"][k], 4)
                r[f"{k}_abs_error_m"] = round(abs(p["errors"][k]), 4)
                r[f"{k}_unit_mae_m"] = round(p["unit_mae_m"][k], 4)
            else:
                for c in ("rate_m_per_yr", "forecast_m", "error_m", "abs_error_m", "unit_mae_m"):
                    r[f"{k}_{c}"] = ""
        for k in ("B", "C"):
            v = p["versus_persistence"].get(k)
            r[f"{k}_abs_error_change_vs_A_m"] = "" if v is None else round(v["abs_error_change_m"], 4)
            r[f"{k}_reversal_shift_m"] = "" if v is None else round(v["reversal_shift_m"], 4)
        r["change_uncertainty_indep_m"] = round(math.hypot(SURVEY_UNCY_M, SURVEY_UNCY_M), 4)
        r["C_surveys_used"] = p.get("c_surveys_used", "")
        r["C_history_years"] = round(p["c_history_years"], 3) if "c_history_years" in p else ""
        out.append(r)
    return out


def site_table(rec: dict) -> list:
    out = []
    for s, v in rec["site_summary"].items():
        for key, rules in (("identical_ABC", ("A", "B", "C")), ("two_survey_AB", ("A", "B"))):
            g = v[key]
            row = {"site": s, "set": key, "origin": v["origin"], "n_dates": v["n_dates"],
                   "n_transects_used": v["n_transects_used"], "feature_mixed_scarp": v["feature_mixed_scarp"],
                   "n_pairs": g.get("n_pairs", 0)}
            for k in ("A", "B", "C"):
                ok = g and k in rules
                row[f"{k}_mae_m"] = round(g["scores"][k]["mae"], 4) if ok else ""
                row[f"{k}_bias_m"] = round(g["scores"][k]["bias"], 4) if ok else ""
            for k in ("B", "C"):
                ok = g and k in rules
                row[f"{k}_mae_minus_A_m"] = round(g["scores"][k]["mae"] - g["scores"]["A"]["mae"], 4) if ok else ""
                row[f"{k}_uniform_reversal_shift_m"] = g["uniform_reversal_shift_m"].get(k, "") if ok else ""
                row[f"{k}_within_2x5m"] = g["within_precision"].get(k, "") if ok else ""
            out.append(row)
    return out


def summary_text(rec: dict) -> str:
    c = rec["counts"]
    L = [f"Grand Bay GPS marsh-edge transfer benchmark, {rec['protocol']}",
         f"Protocol SHA-256 {rec['protocol_sha256']} (matches freeze). Bay Jimmy B1 rate read live: "
         f"{rec['bay_jimmy_rate_m_per_yr']:.6f} m/yr.",
         f"Claim class: {rec['claim_class']}.", f"Operational tolerance: {rec['operational_tolerance']}.", "",
         f"Lines {c['line_records']} {c['line_status']}; surveys used {c['surveys_used']}; transects {c['transects_used']} of "
         f"{c['transects_cast']} cast; sites scored {c['sites_scored']} of {c['sites_labelled']}; pairs identical "
         f"{c['pairs_identical']}, two-survey {c['pairs_two_survey']}.",
         f"Assignment check (point-file dates): {rec['assignment_check']}", ""]
    if not rec["pairs"]:
        L.append("ZERO eligible pairs. Reasons are in attrition.csv. No score was produced and no rule was relaxed.")
        return "\n".join(L) + "\n"
    L.append("Site-level MAE / bias (m), signed error = forecast - observed:")
    for row in site_table(rec):
        if not row["n_pairs"]:
            continue
        rules = ("A", "B", "C") if row["set"] == "identical_ABC" else ("A", "B")
        parts = ", ".join(f"{k} {row[f'{k}_mae_m']:.2f}/{row[f'{k}_bias_m']:+.2f}" for k in rules)
        L.append(f"  {row['site']:5s} {row['set']:13s} pairs {row['n_pairs']:4d}  {parts}"
                 f"{'  [FEATURE_MIXED_SCARP]' if row['feature_mixed_scarp'] else ''}")
    L.append("")
    for key, v in rec["site_balanced"].items():
        for scope, g in v.items():
            if g:
                rules = [k for k in ("A", "B", "C") if k in g]
                L.append(f"Site-balanced {key} ({scope}, {g['n_sites']} sites): " +
                         ", ".join(f"{k} MAE {g[k]['mae']:.2f} bias {g[k]['bias']:+.2f}" for k in rules))
    L += ["", "Pairs overlap and share surveys; sites are the independent unit and are spatially correlated within one "
          "reserve. No interval is presented as forecast skill. 'Within 2 x 5 m' is a reporting convention, not a "
          "detectability test.", "No model changed status."]
    return "\n".join(L) + "\n"


def write(rec: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    _w(OUT / "site_assignment.csv", rec["assignment"])
    _w(OUT / "transects.csv", [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in t.items()}
                               for t in rec["transects"]])
    _w(OUT / "positions.csv", rec["positions"])
    _w(OUT / "pairs.csv", pair_table(rec["pairs"]))
    _w(OUT / "site_summary.csv", site_table(rec))
    _w(OUT / "attrition.csv", rec["attrition"])
    slim = {k: v for k, v in rec.items() if k not in ("assignment", "transects", "positions", "pairs")}
    slim["n_pairs_written"] = len(rec["pairs"])
    (OUT / "evaluation_record.json").write_text(json.dumps(slim, indent=1, default=str), encoding="utf-8")
    (OUT / "summary.txt").write_text(summary_text(rec), encoding="utf-8")


def main() -> int:
    rec = evaluate()
    write(rec)
    print(summary_text(rec))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
