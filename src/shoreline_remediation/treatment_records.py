"""Paired treatment records and the NOAA OR&R 42 digitisation contract (V6 Session 3).

Schema and validators only. Nothing here fits, scores or ranks a treatment, and nothing reads an outcome table.

Treatment status (`STATUSES`):
- `untreated`: a documented set-aside, control plot or no-treatment decision. It needs a stated basis.
- `treated`: a recorded treatment. It needs a technique code and the start and end dates, intensity, equipment, repeat
  visits and trampling mitigation. Each detail may be the explicit `not_recorded`, but never blank.
- `treatment_unknown`: no treatment record. It needs a reason. A missing record is never coded `untreated`
  (`status_from_label`).

The NOAA Technical Memorandum NOS OR&R 42 contract (docs/F6_TREATMENT_RECORDS.md section 5) covers the following:
- Figures: 35 (p58) and 36 (p62) for STR S3-045 treatment and potential zones; 39 (p68) for set-aside locations; 40 (p70)
  for planting plots, used as an overlay only.
- `validate_zone`: each digitised zone line has str_id, zone_id, map_class, figure, page, tool_code and evidence =
  LITERATURE. Its tool code must agree with its map class. A manual or mechanical code needs the memorandum page that
  names the method; otherwise the code is `treated_unspecified`.
- `validate_georef`: each figure needs 8 to 12 control points and an RMSE of at most 100 m, or a stated reason.
- `join_cells`: zone lines are joined to 100 m NAIP edge cells (EPSG:32615, cell `ix_iy` covers [100 ix, 100 ix + 100) x
  [100 iy, 100 iy + 100)) with a 50 m buffer, a majority rule and a conflict flag. A cell no zone reaches is
  `treatment_unknown`, never `untreated`.
- `qa_result`: 20 treated and 20 set-aside cells, compared with Figures 36 and 39. The check passes when at least 18 of 20
  match in each group.
- `overlap_audit`: SCAT segments, NAIP cells and DIVER stations within the buffer of each map class, before any treatment
  model.

Geometry is plain Python, in metres in one projected CRS. Line length near a cell is measured by densifying each line to at
most `STEP_M`, so it is exact to within that step.
"""
from __future__ import annotations

import datetime as dt
import math
import random
import re
from dataclasses import dataclass, field

SCHEMA_VERSION = "treatment-records/1"
STATUSES = ("untreated", "treated", "treatment_unknown")
NOT_RECORDED = "not_recorded"
UNIT_KINDS = ("plot", "plot_group", "segment", "zone", "cell")
EVIDENCE_KINDS = ("FIELD_RECORD", "LITERATURE", "MAP_FIGURE")
UNTREATED_BASES = ("documented_set_aside", "documented_control_plot", "documented_no_treatment")
TRAMPLING = ("boards", "walkways", "none", NOT_RECORDED)
TREATED_UNSPECIFIED = "treated_unspecified"
ID_PATTERN = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")

# OR&R 42 (Zengel and Michel 2013), from the PDF list of figures (docs/F6_TREATMENT_RECORDS.md section 1)
ORR42_FIGURES = {35: 58, 36: 62, 39: 68, 40: 70}
ORR42_STR = re.compile(r"^S\d-\d{3}$")
MAP_CLASSES = ("treated", "potential", "set_aside", "planting_plot")
CLASS_FIGURES = {"treated": (35, 36), "potential": (35, 36), "set_aside": (39,), "planting_plot": (40,)}
CLASS_TOOLS = {"treated": ("manual_removal", "mechanical_removal", TREATED_UNSPECIFIED), "potential": ("",),
               "set_aside": ("natural_attenuation",), "planting_plot": ("mechanical_removal", TREATED_UNSPECIFIED)}
CLASS_STATUS = {"treated": "treated", "planting_plot": "treated", "set_aside": "untreated",
                "potential": "treatment_unknown"}            # a potential zone is not a documented set-aside
GEOREF_CONTROL_POINTS = (8, 12)
GEOREF_MAX_RMSE_M = 100.0
JOIN_BUFFER_M = 50.0
CELL_SIZE_M = 100.0
NAIP_CRS = "EPSG:32615"
QA_SAMPLE = 20
QA_PASS = 18
STEP_M = 1.0

_UNKNOWN_LABELS = {"", "na", "n/a", "nan", "none recorded", "unknown", "not recorded", "missing", "?", "-"}
_UNTREATED_LABELS = {"untreated", "no treatment", "set-aside", "set aside", "set_aside", "control", "no-treatment"}
_TREATED_LABELS = {"treated", "treatment"}


def treated_codes() -> tuple:
    """Technique codes a `treated` record may carry: the 15 Scenario Studio screening codes and `treated_unspecified`.
    `natural_attenuation` is not a treatment."""
    from src.shoreline_remediation.scenario_studio import screening as SC
    return tuple(SC.technique_codes()) + (TREATED_UNSPECIFIED,)


def status_from_label(label) -> str:
    """Map a source's treatment label to a status. A blank, missing or unknown label is `treatment_unknown`, never
    `untreated`. A label that names a technique is `treated`. Anything else raises ValueError, so a new label is reviewed
    rather than guessed."""
    text = "" if label is None or (isinstance(label, float) and math.isnan(label)) else str(label).strip().lower()
    if text in _UNKNOWN_LABELS:
        return "treatment_unknown"
    if text in _UNTREATED_LABELS:
        return "untreated"
    if text in _TREATED_LABELS or text.replace(" ", "_") in treated_codes() or text.endswith(" treatment"):
        return "treated"
    raise ValueError(f"unrecognised treatment label {label!r}: map it explicitly")


@dataclass(frozen=True)
class TreatmentRecord:
    record_id: str
    unit_kind: str
    unit_id: str
    site: str
    status: str
    source_ref: str
    evidence: str
    technique_code: str = ""
    start_date: str = ""
    end_date: str = ""
    intensity: str = ""
    equipment: str = ""
    repeat_visits: int | str = ""
    trampling_mitigation: str = ""
    planting: bool = False
    untreated_basis: str = ""
    unknown_reason: str = ""
    oiling_class: str = ""
    note: str = ""

    def as_dict(self) -> dict:
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


def _date_or_nr(v, what: str, out: list) -> dt.date | None:
    if v == NOT_RECORDED:
        return None
    try:
        return dt.date.fromisoformat(str(v))
    except ValueError:
        out.append(f"{what} must be an ISO date or '{NOT_RECORDED}' (got {v!r})")
        return None


def validate_record(rec) -> list:
    """Problems with one treatment record (a TreatmentRecord or a dict with its fields); [] when valid."""
    r = rec.as_dict() if isinstance(rec, TreatmentRecord) else dict(rec)
    g = lambda k: r.get(k, "")                                                      # noqa: E731
    out = []
    for k in ("record_id", "unit_id"):
        if not ID_PATTERN.match(str(g(k))):
            out.append(f"{k} must be 1-80 letters, digits or _ . : - (got {g(k)!r})")
    if g("unit_kind") not in UNIT_KINDS:
        out.append(f"unit_kind must be one of {UNIT_KINDS}")
    if not str(g("site")).strip():
        out.append("site is required")
    if not str(g("source_ref")).strip():
        out.append("source_ref is required: every status, including untreated, needs a source")
    if g("evidence") not in EVIDENCE_KINDS:
        out.append(f"evidence must be one of {EVIDENCE_KINDS}")
    status = g("status")
    if status not in STATUSES:
        out.append(f"status must be one of {STATUSES}; a missing treatment record is 'treatment_unknown', never "
                   "'untreated'")
        return out
    code = g("technique_code")
    details = ("start_date", "end_date", "intensity", "equipment", "repeat_visits", "trampling_mitigation")
    if status == "treated":
        if code not in treated_codes():
            out.append(f"a treated record needs a technique_code from the screening catalogue or "
                       f"'{TREATED_UNSPECIFIED}' (got {code!r})")
        for k in details:
            if g(k) in ("", None):
                out.append(f"a treated record needs {k} (use '{NOT_RECORDED}' when the source does not say)")
        a, b = _date_or_nr(g("start_date"), "start_date", out), _date_or_nr(g("end_date"), "end_date", out)
        if a and b and b < a:
            out.append("end_date is before start_date")
        rv = g("repeat_visits")
        if rv not in ("", None, NOT_RECORDED) and not (isinstance(rv, int) and not isinstance(rv, bool) and rv >= 1):
            out.append(f"repeat_visits must be an integer >= 1 or '{NOT_RECORDED}'")
        if g("trampling_mitigation") not in ("", None) and g("trampling_mitigation") not in TRAMPLING:
            out.append(f"trampling_mitigation must be one of {TRAMPLING}")
        if g("untreated_basis") or g("unknown_reason"):
            out.append("a treated record cannot carry an untreated_basis or unknown_reason")
    elif status == "untreated":
        if code not in ("", "natural_attenuation"):
            out.append("an untreated record carries no technique (at most 'natural_attenuation')")
        if g("untreated_basis") not in UNTREATED_BASES:
            out.append(f"an untreated record needs untreated_basis in {UNTREATED_BASES}; without one it is "
                       "'treatment_unknown'")
        if any(g(k) not in ("", None) for k in details[2:]) or g("planting") or g("unknown_reason"):
            out.append("an untreated record cannot carry treatment details, planting or an unknown_reason")
    else:
        if code or g("planting") or g("untreated_basis"):
            out.append("a treatment_unknown record carries no technique, planting or untreated_basis")
        if not str(g("unknown_reason")).strip():
            out.append("a treatment_unknown record needs unknown_reason")
    return out


# ---------------------------------------------------------------------------------------------------------------------
# OR&R 42 zones, georeferencing, cell join, QA and overlap audit

@dataclass(frozen=True)
class Zone:
    zone_uid: str
    str_id: str
    zone_id: str
    map_class: str
    figure: int
    page: int
    tool_code: str
    evidence: str
    coords: tuple                                      # ((x, y), ...) in metres, NAIP_CRS
    method_page: int | None = None                     # memorandum page whose text names the method
    planting: bool = False
    note: str = ""


def _int_or_raw(v):
    return int(v) if isinstance(v, str) and v.strip().isdigit() else v


def zone_from_dict(d: dict) -> Zone:
    """A Zone from a dict (for example a GeoPackage attribute row with coords added). Digit strings become integers;
    nothing else is coerced, so validate_zone reports bad values."""
    coords = tuple((float(x), float(y)) for x, y in d.get("coords") or ())
    mp = _int_or_raw(d.get("method_page"))
    return Zone(str(d.get("zone_uid", "")), str(d.get("str_id", "")), str(d.get("zone_id", "") or ""),
                str(d.get("map_class", "")), _int_or_raw(d.get("figure")), _int_or_raw(d.get("page")),
                str(d.get("tool_code", "") or ""), str(d.get("evidence", "")), coords,
                mp if mp not in ("", None) else None, bool(d.get("planting", False)), str(d.get("note", "") or ""))


def validate_zone(z: Zone) -> list:
    out = []
    if not ID_PATTERN.match(z.zone_uid):
        out.append(f"zone_uid must be 1-80 letters, digits or _ . : - (got {z.zone_uid!r})")
    if not ORR42_STR.match(z.str_id):
        out.append(f"str_id must look like S3-045 (got {z.str_id!r})")
    if z.zone_id and not re.fullmatch(r"[A-Z]{1,3}\d{0,2}", z.zone_id):
        out.append(f"zone_id must be the figure's zone letter(s) (got {z.zone_id!r})")
    if z.map_class not in MAP_CLASSES:
        out.append(f"map_class must be one of {MAP_CLASSES}")
        return out
    if z.figure not in ORR42_FIGURES:
        out.append(f"figure must be one of {sorted(ORR42_FIGURES)} (Figures 37 and 38 are photographs, not maps)")
    elif z.page != ORR42_FIGURES[z.figure]:
        out.append(f"Figure {z.figure} is on page {ORR42_FIGURES[z.figure]}, not {z.page}")
    if z.figure in ORR42_FIGURES and z.figure not in CLASS_FIGURES[z.map_class]:
        out.append(f"map_class {z.map_class!r} is digitised from Figure(s) {CLASS_FIGURES[z.map_class]}, not "
                   f"{z.figure}")
    if z.tool_code not in CLASS_TOOLS[z.map_class]:
        out.append(f"tool_code {z.tool_code!r} does not fit map_class {z.map_class!r} (allowed: "
                   f"{CLASS_TOOLS[z.map_class]})")
    if z.tool_code in ("manual_removal", "mechanical_removal") and not isinstance(z.method_page, int):
        out.append(f"{z.tool_code} needs method_page, the memorandum page whose text names the method; otherwise use "
                   f"'{TREATED_UNSPECIFIED}' (do not guess)")
    if z.planting != (z.map_class == "planting_plot"):
        out.append("the planting flag is set for planting_plot zones (Figure 40) only")
    if z.evidence != "LITERATURE":
        out.append("evidence must be LITERATURE (a map figure)")
    if len(z.coords) < 2 or not all(math.isfinite(v) for p in z.coords for v in p):
        out.append("a zone is a polyline of at least two finite vertices")
    elif _length(z.coords) <= 0:
        out.append("a zone line has zero length")
    return out


def zone_status(z: Zone) -> str:
    return CLASS_STATUS[z.map_class]


def validate_georef(report: dict) -> dict:
    """{'figure', 'accepted', 'problems'} for one figure's georeferencing report (figure, control_points, rmse_m and an
    optional rmse_reason)."""
    out = []
    fig, n, rmse = report.get("figure"), report.get("control_points"), report.get("rmse_m")
    lo, hi = GEOREF_CONTROL_POINTS
    if fig not in ORR42_FIGURES:
        out.append(f"figure must be one of {sorted(ORR42_FIGURES)}")
    if not isinstance(n, int) or isinstance(n, bool) or not lo <= n <= hi:
        out.append(f"use {lo} to {hi} control points (got {n!r})")
    if not isinstance(rmse, (int, float)) or isinstance(rmse, bool) or not math.isfinite(rmse) or rmse < 0:
        out.append("rmse_m must be a finite number >= 0")
    elif rmse > GEOREF_MAX_RMSE_M and not str(report.get("rmse_reason") or "").strip():
        out.append(f"RMSE {rmse:g} m is worse than {GEOREF_MAX_RMSE_M:g} m without a stated reason: reject the figure")
    return {"figure": fig, "accepted": not out, "problems": out}


def naip_cell_box(cell_id: str) -> tuple:
    """(xmin, ymin, xmax, ymax) in NAIP_CRS of a 100 m NAIP edge cell 'ix_iy'."""
    m = re.fullmatch(r"(\d+)_(\d+)", str(cell_id))
    if not m:
        raise ValueError(f"not a NAIP cell id: {cell_id!r}")
    x0, y0 = int(m.group(1)) * CELL_SIZE_M, int(m.group(2)) * CELL_SIZE_M
    return x0, y0, x0 + CELL_SIZE_M, y0 + CELL_SIZE_M


def _length(coords) -> float:
    return sum(math.dist(a, b) for a, b in zip(coords, coords[1:]))


def _box_distance(x: float, y: float, box: tuple) -> float:
    xmin, ymin, xmax, ymax = box
    return math.hypot(max(xmin - x, 0.0, x - xmax), max(ymin - y, 0.0, y - ymax))


def length_near(coords, box: tuple, buffer_m: float = JOIN_BUFFER_M, step_m: float = STEP_M) -> float:
    """Length (m) of the polyline within `buffer_m` of the box, densified to at most `step_m`."""
    total = 0.0
    for (x1, y1), (x2, y2) in zip(coords, coords[1:]):
        seg = math.dist((x1, y1), (x2, y2))
        if seg == 0:
            continue
        xmin, ymin, xmax, ymax = box
        if (max(x1, x2) < xmin - buffer_m or min(x1, x2) > xmax + buffer_m or max(y1, y2) < ymin - buffer_m
                or min(y1, y2) > ymax + buffer_m):
            continue
        n = max(1, math.ceil(seg / step_m))
        for i in range(n):                                        # midpoint rule on n equal pieces
            t = (i + 0.5) / n
            if _box_distance(x1 + t * (x2 - x1), y1 + t * (y2 - y1), box) <= buffer_m:
                total += seg / n
    return total


@dataclass(frozen=True)
class CellJoin:
    cell_id: str
    lengths: dict = field(default_factory=dict)       # map_class -> metres of zone line within the buffer
    majority_class: str = ""
    status: str = "treatment_unknown"
    tool_codes: tuple = ()
    conflict: bool = False

    def as_row(self) -> dict:
        return {"cell_id": self.cell_id, "majority_class": self.majority_class, "status": self.status,
                "tool_codes": ";".join(self.tool_codes), "conflict": self.conflict,
                **{f"m_{c}": round(self.lengths.get(c, 0.0), 3) for c in MAP_CLASSES}}


def join_cells(zones, cell_ids, buffer_m: float = JOIN_BUFFER_M, step_m: float = STEP_M) -> list:
    """Join valid zone lines to NAIP cells. Majority = the map class with the most line length within the buffer; any
    second class sets `conflict`; a tie has no majority and stays `treatment_unknown`. Planting overlays (Figure 40) are
    recorded but never decide the majority over the treatment shoreline."""
    bad = {z.zone_uid: p for z in zones if (p := validate_zone(z))}
    if bad:
        raise ValueError(f"invalid zones: {bad}")
    out = []
    for cid in cell_ids:
        box = naip_cell_box(cid)
        lengths, tools = {}, set()
        for z in zones:
            L = length_near(z.coords, box, buffer_m, step_m)
            if L > 0:
                lengths[z.map_class] = lengths.get(z.map_class, 0.0) + L
                if z.tool_code:
                    tools.add(z.tool_code)
        deciding = {c: v for c, v in lengths.items() if c != "planting_plot"} or lengths
        if not deciding:
            out.append(CellJoin(cid))
            continue
        top = max(deciding.values())
        leaders = sorted(c for c, v in deciding.items() if math.isclose(v, top, rel_tol=0, abs_tol=step_m / 2))
        conflict = len(deciding) > 1
        if len(leaders) > 1:
            out.append(CellJoin(cid, lengths, "", "treatment_unknown", tuple(sorted(tools)), True))
            continue
        out.append(CellJoin(cid, lengths, leaders[0], CLASS_STATUS[leaders[0]], tuple(sorted(tools)), conflict))
    return out


def qa_sample(joins, n: int = QA_SAMPLE, seed: int = 42) -> dict:
    """The QA draw: up to `n` cells at random (fixed seed) from treated and from set-aside majority cells."""
    rng = random.Random(seed)
    out = {}
    for cls in ("treated", "set_aside"):
        ids = sorted(j.cell_id for j in joins if j.majority_class == cls)
        out[cls] = sorted(rng.sample(ids, min(n, len(ids))))
    return out


def qa_result(sheet: dict) -> dict:
    """sheet: {'treated': {cell_id: matches_figure_bool}, 'set_aside': {...}} from the owner's on-screen check. Passes
    when each group has QA_SAMPLE cells and at least QA_PASS match. Failures stay documented, never silently edited."""
    groups = {}
    for cls in ("treated", "set_aside"):
        marks = sheet.get(cls) or {}
        good = sum(1 for v in marks.values() if v is True)
        groups[cls] = {"checked": len(marks), "matched": good,
                       "passed": len(marks) == QA_SAMPLE and good >= QA_PASS,
                       "error_rate": None if not marks else round(1 - good / len(marks), 4)}
    return {"groups": groups, "passed": all(g["passed"] for g in groups.values())}


def _point_segment_distance(p, a, b) -> float:
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _point_line_distance(p, coords) -> float:
    return min(_point_segment_distance(p, a, b) for a, b in zip(coords, coords[1:]))


def _lines_within(c1, c2, d: float, step_m: float = STEP_M) -> bool:
    for (x1, y1), (x2, y2) in zip(c1, c1[1:]):
        n = max(1, math.ceil(math.dist((x1, y1), (x2, y2)) / step_m))
        for i in range(n + 1):
            t = i / n
            if _point_line_distance((x1 + t * (x2 - x1), y1 + t * (y2 - y1)), c2) <= d:
                return True
    return False


def overlap_audit(zones, *, scat_segments: dict | None = None, naip_cells=(), diver_stations: dict | None = None,
                  buffer_m: float = JOIN_BUFFER_M) -> dict:
    """Per map class: SCAT segments (id -> polyline), NAIP cells (ids) and DIVER stations (id -> (x, y)) within
    `buffer_m` of the class's zone lines. Inputs must already be in NAIP_CRS. Counts only, no outcomes."""
    out = {}
    for cls in MAP_CLASSES:
        zs = [z for z in zones if z.map_class == cls]
        if not zs:
            continue
        scat = sorted(sid for sid, line in (scat_segments or {}).items()
                      if any(_lines_within(line, z.coords, buffer_m) for z in zs))
        cells = sorted(c for c in naip_cells if any(length_near(z.coords, naip_cell_box(c), buffer_m) > 0 for z in zs))
        stations = sorted(s for s, p in (diver_stations or {}).items()
                          if any(_point_line_distance(p, z.coords) <= buffer_m for z in zs))
        out[cls] = {"zones": len(zs), "line_m": round(sum(_length(z.coords) for z in zs), 3), "scat_segments": scat,
                    "naip_cells": cells, "diver_stations": stations}
    return out
