"""HQ-1.1 human habitat annotation: schema, storage, presentation order, agreement and adjudication (V8.1 W81-2).

Pure logic for `apps/hq11_annotation_app.py`. It follows the frozen annotation guide
(`docs/V6_3_HQ_1_1_ANNOTATION_GUIDE.md`) and the frozen sample (`data/external/hq11_sample/`, hashes in
`results/v8_1_hq11/protocol_freeze.txt`). It never creates a label: every label row comes from a person using the app.

Storage is append-only. Each save appends a row to the reviewer's own CSV (`<label_dir>/raw/<reviewer_id>.csv`), so
earlier answers are kept as history; a reviewer's current label for a chip is their latest row. Adjudications are
appended to `<label_dir>/adjudication/<adjudicator_id>.csv` and never change a raw label.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
SAMPLE_DIR = ROOT / "data" / "external" / "hq11_sample"
FREEZE = ROOT / "results" / "v8_1_hq11" / "protocol_freeze.txt"

PRIMARY = ("EDGE", "MARSH_POND_EDGE", "MARSH_INTERIOR", "WATER_FRINGE", "NOT_MARSH", "UNCLEAR")
PRIMARY_HELP = {
    "EDGE": "Vegetated marsh and open tidal water (or a channel >= 10 m) meet inside the cell, contact length >= 25 m",
    "MARSH_POND_EDGE": "Marsh meets only isolated ponds or channels < 10 m wide",
    "MARSH_INTERIOR": "Vegetated marsh, no water contact",
    "WATER_FRINGE": "The cell is mostly water and the marsh fringe inside it is < 25 m long",
    "NOT_MARSH": "No vegetated tidal marsh (upland, built, forest, beach, mangrove, managed ponds, engineered)",
    "UNCLEAR": "Imagery cannot support a label (cloud, resolution, glare)",
}
SECONDARY = {
    "contact_length": ("0", "<25 m", "25-100 m", ">100 m"),
    "continuity": ("continuous", "fragmented", "not applicable"),
    "connectivity": ("connected", "not connected", "cannot tell"),
    "engineered": ("no", "yes"),
    "managed": ("no", "yes"),
    "tidal_stage": ("high", "mid", "low", "cannot tell"),
    "confidence": ("high", "medium", "low"),
}
LABEL_COLUMNS = ["reviewer_id", "chip_id", "primary_label", *SECONDARY, "image_source", "image_date", "note",
                 "saved_utc", "app_version"]
REVIEWER_COLUMNS = ["reviewer_id", "name_or_role", "field_experience", "human_declaration", "registered_utc"]
ADJ_COLUMNS = ["adjudicator_id", "chip_id", "label_a", "label_b", "reviewer_a", "reviewer_b", "adjudicated_label",
               "note", "saved_utc"]
APP_VERSION = "hq11-annotation-1.0"
ID_RE = re.compile(r"^[A-Za-z0-9_-]{2,32}$")


class AnnotationError(ValueError):
    """Invalid annotation input; the message says what to fix."""


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ------------------------------------------------------------------ frozen sample

def frozen_hashes(freeze: Path = FREEZE) -> dict:
    out = {}
    for line in freeze.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 2 and len(parts[0]) == 64:
            out[parts[1]] = parts[0]
    return out


def verify_sample(sample_dir: Path = SAMPLE_DIR, freeze: Path = FREEZE) -> list:
    """Paths whose bytes differ from the freeze (empty list = sample intact)."""
    bad = []
    for rel, digest in frozen_hashes(freeze).items():
        p = ROOT / rel
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            bad.append(rel)
    return bad


def evaluation_chips(sample_dir: Path = SAMPLE_DIR) -> pd.DataFrame:
    """The chips reviewers label: chip id, image file, source and date. Location, coordinates and cell keys are left
    out on purpose (blinding)."""
    m = pd.read_csv(sample_dir / "chips_manifest.csv", keep_default_na=False)
    m = m[m.ok.astype(str).str.lower() == "true"].copy()
    m["path"] = [str(sample_dir / "chips" / f"{c}.png") for c in m.chip_id]
    return m[["chip_id", "path", "image_source", "image_date", "chip_m"]].sort_values("chip_id").reset_index(drop=True)


def presentation_order(chip_ids: list, reviewer_id: str) -> list:
    """A reviewer-specific shuffle: deterministic for one reviewer (so progress resumes), different between reviewers."""
    seed = int(hashlib.sha256(f"hq11:{reviewer_id}".encode()).hexdigest()[:16], 16)
    import numpy as np
    ids = sorted(chip_ids)
    return [ids[i] for i in np.random.default_rng(seed).permutation(len(ids))]


# ------------------------------------------------------------------ validation and storage

def validate_reviewer_id(reviewer_id: str) -> str:
    rid = (reviewer_id or "").strip()
    if not ID_RE.match(rid):
        raise AnnotationError("Reviewer id: 2-32 letters, digits, '-' or '_' (no names or e-mail addresses needed).")
    return rid


def validate_label(row: dict) -> dict:
    out = {k: (row.get(k) if row.get(k) is not None else "") for k in LABEL_COLUMNS}
    out["reviewer_id"] = validate_reviewer_id(out["reviewer_id"])
    if out["primary_label"] not in PRIMARY:
        raise AnnotationError(f"Primary label must be one of {', '.join(PRIMARY)}.")
    for k, opts in SECONDARY.items():
        if out[k] not in opts:
            raise AnnotationError(f"'{k}' must be one of {', '.join(opts)}.")
    if not out["chip_id"]:
        raise AnnotationError("chip_id missing.")
    out["note"] = str(out["note"]).replace("\r", " ").replace("\n", " ")[:1000]
    out["saved_utc"] = out["saved_utc"] or _now()
    out["app_version"] = APP_VERSION
    return out


def _append(path: Path, columns: list, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, lineterminator="\n")
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in columns})


def register_reviewer(label_dir: Path, reviewer_id: str, name_or_role: str, field_experience: str,
                      human_declaration: bool) -> dict:
    rid = validate_reviewer_id(reviewer_id)
    if not human_declaration:
        raise AnnotationError("Labels must be entered by a person. Tick the declaration that no label is AI-generated.")
    if field_experience not in ("yes", "no"):
        raise AnnotationError("Coastal-wetland field experience: yes or no.")
    if not (name_or_role or "").strip():
        raise AnnotationError("Give a name or role (guide section 4).")
    row = {"reviewer_id": rid, "name_or_role": name_or_role.strip()[:120], "field_experience": field_experience,
           "human_declaration": "yes", "registered_utc": _now()}
    _append(Path(label_dir) / "reviewers.csv", REVIEWER_COLUMNS, row)
    return row


def save_label(label_dir: Path, row: dict) -> dict:
    """Append one label (a later save for the same chip supersedes it; the earlier row is kept)."""
    v = validate_label(row)
    _append(Path(label_dir) / "raw" / f"{v['reviewer_id']}.csv", LABEL_COLUMNS, v)
    return v


def load_history(label_dir: Path, reviewer_id: str) -> pd.DataFrame:
    p = Path(label_dir) / "raw" / f"{validate_reviewer_id(reviewer_id)}.csv"
    if not p.exists():
        return pd.DataFrame(columns=LABEL_COLUMNS)
    return pd.read_csv(p, dtype=str, keep_default_na=False)


def current_labels(history: pd.DataFrame) -> pd.DataFrame:
    """Latest saved row per (reviewer, chip)."""
    if history.empty:
        return history
    h = history.reset_index(drop=True)
    h["_order"] = range(len(h))
    return (h.sort_values("_order").groupby(["reviewer_id", "chip_id"], as_index=False).tail(1)
            .drop(columns="_order").sort_values("chip_id").reset_index(drop=True))


def import_history(label_dir: Path, reviewer_id: str, uploaded_csv: bytes) -> int:
    """Restore a reviewer's own exported CSV (e.g. after a restart of a hosted app). Only rows of this reviewer are
    accepted; rows already stored are not duplicated. Returns the number of rows added."""
    rid = validate_reviewer_id(reviewer_id)
    up = pd.read_csv(io.BytesIO(uploaded_csv), dtype=str, keep_default_na=False)
    missing = [c for c in LABEL_COLUMNS if c not in up.columns]
    if missing:
        raise AnnotationError("Not an HQ-1.1 label export (missing columns: " + ", ".join(missing) + ").")
    if set(up.reviewer_id) - {rid}:
        raise AnnotationError("The file holds labels of another reviewer id; import only your own export.")
    have = load_history(label_dir, rid)
    key = set(zip(have.chip_id, have.saved_utc))
    n = 0
    for r in up.to_dict("records"):
        if (r["chip_id"], r["saved_utc"]) in key:
            continue
        v = validate_label(r)
        _append(Path(label_dir) / "raw" / f"{rid}.csv", LABEL_COLUMNS, v)
        n += 1
    return n


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False, lineterminator="\n").encode("utf-8")


# ------------------------------------------------------------------ agreement and adjudication

@dataclass
class Agreement:
    reviewer_a: str
    reviewer_b: str
    n_common: int
    observed: float | None
    expected: float | None
    kappa: float | None
    confusion: pd.DataFrame
    disagreements: pd.DataFrame


def cohens_kappa(a: list, b: list, categories=PRIMARY) -> tuple:
    """(observed agreement, chance agreement, Cohen's kappa) for two equal-length label lists."""
    if len(a) != len(b):
        raise AnnotationError("label lists differ in length")
    n = len(a)
    if n == 0:
        return None, None, None
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in categories)
    kappa = None if pe == 1 else (po - pe) / (1 - pe)
    return po, pe, kappa


def compare(current: pd.DataFrame, reviewer_a: str, reviewer_b: str) -> Agreement:
    """Agreement on the primary label between two reviewers, before adjudication (guide section 4)."""
    a = current[current.reviewer_id == reviewer_a].set_index("chip_id")["primary_label"]
    b = current[current.reviewer_id == reviewer_b].set_index("chip_id")["primary_label"]
    common = sorted(set(a.index) & set(b.index))
    la, lb = [a[c] for c in common], [b[c] for c in common]
    po, pe, k = cohens_kappa(la, lb)
    conf = pd.crosstab(pd.Series(la, name=f"A: {reviewer_a}"), pd.Series(lb, name=f"B: {reviewer_b}")) \
        if common else pd.DataFrame()
    dis = pd.DataFrame([{"chip_id": c, "label_a": x, "label_b": y} for c, x, y in zip(common, la, lb) if x != y])
    return Agreement(reviewer_a, reviewer_b, len(common), po, pe, k, conf, dis)


def save_adjudication(label_dir: Path, adjudicator_id: str, agreement: Agreement, chip_id: str, label: str,
                      note: str = "") -> dict:
    aid = validate_reviewer_id(adjudicator_id)
    if aid in (agreement.reviewer_a, agreement.reviewer_b):
        raise AnnotationError("The adjudicator must be a third person, not one of the two reviewers.")
    if label not in PRIMARY:
        raise AnnotationError(f"Adjudicated label must be one of {', '.join(PRIMARY)}.")
    d = agreement.disagreements
    if d.empty or chip_id not in set(d.chip_id):
        raise AnnotationError("Only chips on which the two reviewers disagree are adjudicated.")
    r = d[d.chip_id == chip_id].iloc[0]
    row = {"adjudicator_id": aid, "chip_id": chip_id, "label_a": r.label_a, "label_b": r.label_b,
           "reviewer_a": agreement.reviewer_a, "reviewer_b": agreement.reviewer_b, "adjudicated_label": label,
           "note": (note or "").replace("\n", " ")[:1000], "saved_utc": _now()}
    _append(Path(label_dir) / "adjudication" / f"{aid}.csv", ADJ_COLUMNS, row)
    return row


def reference_labels(current: pd.DataFrame, agreement: Agreement, adjudications: pd.DataFrame) -> pd.DataFrame:
    """Final reference per chip: the agreed label, else the latest adjudication, else 'PENDING'. Raw labels untouched."""
    a = current[current.reviewer_id == agreement.reviewer_a].set_index("chip_id")["primary_label"]
    b = current[current.reviewer_id == agreement.reviewer_b].set_index("chip_id")["primary_label"]
    adj = {} if adjudications is None or adjudications.empty else \
        adjudications.groupby("chip_id")["adjudicated_label"].last().to_dict()
    rows = []
    for c in sorted(set(a.index) & set(b.index)):
        if a[c] == b[c]:
            rows.append({"chip_id": c, "reference_label": a[c], "basis": "agreement"})
        elif c in adj:
            rows.append({"chip_id": c, "reference_label": adj[c], "basis": "adjudication"})
        else:
            rows.append({"chip_id": c, "reference_label": "PENDING", "basis": "disagreement not yet adjudicated"})
    return pd.DataFrame(rows)


def load_all(label_dir: Path) -> tuple:
    """(all raw history, all adjudications, reviewers) under label_dir — coordinator use only."""
    d = Path(label_dir)
    raws = [pd.read_csv(p, dtype=str, keep_default_na=False) for p in sorted((d / "raw").glob("*.csv"))]
    adjs = [pd.read_csv(p, dtype=str, keep_default_na=False) for p in sorted((d / "adjudication").glob("*.csv"))]
    rev = pd.read_csv(d / "reviewers.csv", dtype=str, keep_default_na=False) if (d / "reviewers.csv").exists() \
        else pd.DataFrame(columns=REVIEWER_COLUMNS)
    return (pd.concat(raws, ignore_index=True) if raws else pd.DataFrame(columns=LABEL_COLUMNS),
            pd.concat(adjs, ignore_index=True) if adjs else pd.DataFrame(columns=ADJ_COLUMNS), rev)
