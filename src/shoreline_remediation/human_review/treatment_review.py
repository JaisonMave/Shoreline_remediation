"""Human verification of the 318-row treatment review package (V8.1 W81-3).

Pure logic for `apps/treatment_review_app.py`. The package (`results/v6_3/treatment_audit/human_review_package.csv`,
protected V6.3 output, read only) lists every treatment-response row that was not parsed from a source file or that
overlaps other rows. The 100 AI-extracted literature rows are reviewed first.

Decisions are appended per reviewer to `<review_dir>/decisions/<reviewer_id>.csv`; nothing in the package or in the
source tables is changed. A decision records the reviewer's verdict (`accept`, `correct`, `reject`), the location in
the source document that was checked, the reason and, for `correct`, the corrected values next to the originals.

Status vocabulary (never mixed):
- `human_row_verified` — a person checked this row against the cited source and recorded a decision in this tool.
- `automated_check_only` — software consistency checks (`automated_checks`) ran; this is **not** human verification.
- The package's own `verification_status` (e.g. `owner_verified_blanket_2026-12-09`) is shown unchanged; a blanket
  attestation is not a row-level check.
"""
from __future__ import annotations

import csv
import datetime as dt
import math
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
PACKAGE = ROOT / "results" / "v6_3" / "treatment_audit" / "human_review_package.csv"
LITERATURE = ROOT / "data" / "knowledge" / "literature_effects.csv"

DECISIONS = ("accept", "correct", "reject")
REJECT_REASONS = ("value not in the cited source", "wrong study or duplicate", "wrong treatment or arm",
                  "wrong comparator", "wrong unit or endpoint", "source not accessible", "other")
CORRECTABLE = ("value", "unit", "technique_code", "arm", "endpoint", "comparator", "sampling_duration",
               "study_identity", "site", "spill")
DECISION_COLUMNS = ["reviewer_id", "row_id", "decision", "source_checked", "reason",
                    *[f"corrected_{k}" for k in CORRECTABLE], "original_value", "original_unit",
                    "package_verification_status", "saved_utc", "tool_version"]
TOOL_VERSION = "treatment-review-1.0"
ID_RE = re.compile(r"^[A-Za-z0-9_-]{2,32}$")
PRIORITY = {"ai_extracted": 0, "literature_summary": 1, "primary_measurement": 2}
LIT_FIELDS = ("citation", "doi", "source_location", "design", "untreated_oiled_control", "assignment",
              "treatment_detail", "metric", "unit", "time_since_treatment_days", "treated_mean", "treated_spread",
              "treated_spread_type", "n_treated", "control_mean", "control_spread", "control_spread_type", "n_control",
              "reported_effect", "value_origin", "extracted_by", "checked_by", "status")


class ReviewError(ValueError):
    """Invalid review input; the message says what to fix."""


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _clean(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ""
    return v


def load_package(package: Path = PACKAGE, literature: Path = LITERATURE) -> pd.DataFrame:
    """Package rows in review order (AI-extracted first), joined with the cited literature row where there is one.
    The package's own columns are kept unchanged; joined columns are prefixed `lit_`."""
    p = pd.read_csv(package, keep_default_na=False)
    lit = pd.read_csv(literature, keep_default_na=False)
    lit["source_row"] = range(2, len(lit) + 2)           # 1-based file line, header = line 1 (package convention)
    lit = lit[["source_row", *LIT_FIELDS]].rename(columns={c: f"lit_{c}" for c in LIT_FIELDS})
    is_lit = p.source_file == "data/knowledge/literature_effects.csv"
    p["source_row"] = pd.to_numeric(p.source_row, errors="coerce")
    p = p.merge(lit, how="left", left_on=p.source_row.where(is_lit), right_on="source_row",
                suffixes=("", "_lit")).drop(columns=["key_0", "source_row_lit"], errors="ignore")
    for c in p.columns:
        if c.startswith("lit_"):
            p[c] = p[c].fillna("")
    p["review_priority"] = p.evidence_kind.map(PRIORITY).fillna(9).astype(int)
    p["_pos"] = range(len(p))
    return p.sort_values(["review_priority", "_pos"]).drop(columns="_pos").reset_index(drop=True)


def automated_checks(row: dict) -> list:
    """Software consistency checks for one row. They are hints for the reviewer, never a verification."""
    out = []
    if str(row.get("evidence_kind")) == "ai_extracted":
        out.append("value extracted by an AI agent")
    if str(row.get("verification_status", "")).startswith("owner_verified_blanket"):
        out.append("covered only by a blanket owner attestation, not a row-level check")
    if row.get("lit_doi") in ("", None) and row.get("source_file") == "data/knowledge/literature_effects.csv":
        out.append("no DOI recorded")
    if row.get("lit_source_location") in ("",) and row.get("source_file") == "data/knowledge/literature_effects.csv":
        out.append("no page/table location recorded")
    if row.get("arm") == "treated" and str(row.get("lit_untreated_oiled_control", "")).lower() not in ("yes", "true"):
        out.append("no untreated oiled control recorded for this treated value")
    if str(row.get("lit_extracted_by", "")).strip() and "summar" in str(row.get("lit_citation", "")).lower():
        out.append("value read from a secondary summary, not the primary study")
    if str(row.get("has_overlap_ids")).lower() == "true":
        out.append("overlaps other rows (possible double counting)")
    return out


def validate_reviewer_id(reviewer_id: str) -> str:
    rid = (reviewer_id or "").strip()
    if not ID_RE.match(rid):
        raise ReviewError("Reviewer id: 2-32 letters, digits, '-' or '_'.")
    return rid


def validate_decision(row: dict, package_row: dict) -> dict:
    out = {k: _clean(row.get(k, "")) for k in DECISION_COLUMNS}
    out["reviewer_id"] = validate_reviewer_id(str(out["reviewer_id"]))
    if out["decision"] not in DECISIONS:
        raise ReviewError("Decision must be accept, correct or reject.")
    if not str(out["source_checked"]).strip():
        raise ReviewError("Say where in the source you checked the row (document, page, table or figure). If the "
                          "source could not be opened, use reject with 'source not accessible'.")
    corrected = {k: str(out[f"corrected_{k}"]).strip() for k in CORRECTABLE}
    if out["decision"] == "correct" and not any(corrected.values()):
        raise ReviewError("A correction needs at least one corrected field.")
    if out["decision"] != "correct" and any(corrected.values()):
        raise ReviewError("Corrected fields are only recorded with the decision 'correct'.")
    if out["decision"] in ("reject", "correct") and not str(out["reason"]).strip():
        raise ReviewError("Give a reason for a rejection or a correction.")
    if corrected["value"]:
        try:
            float(corrected["value"])
        except ValueError:
            raise ReviewError("Corrected value must be a number.") from None
    out["row_id"] = package_row["row_id"]
    out["original_value"] = _clean(package_row.get("value_original"))
    out["original_unit"] = _clean(package_row.get("unit_original"))
    out["package_verification_status"] = package_row.get("verification_status", "")
    out["reason"] = str(out["reason"]).replace("\n", " ")[:1000]
    out["source_checked"] = str(out["source_checked"]).replace("\n", " ")[:300]
    out["saved_utc"] = out["saved_utc"] or _now()
    out["tool_version"] = TOOL_VERSION
    return out


def save_decision(review_dir: Path, row: dict, package_row: dict) -> dict:
    v = validate_decision(row, package_row)
    path = Path(review_dir) / "decisions" / f"{v['reviewer_id']}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=DECISION_COLUMNS, lineterminator="\n")
        if new:
            w.writeheader()
        w.writerow(v)
    return v


def load_decisions(review_dir: Path, reviewer_id: str | None = None) -> pd.DataFrame:
    d = Path(review_dir) / "decisions"
    files = [d / f"{validate_reviewer_id(reviewer_id)}.csv"] if reviewer_id else sorted(d.glob("*.csv"))
    frames = [pd.read_csv(f, dtype=str, keep_default_na=False) for f in files if f.exists()]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=DECISION_COLUMNS)


def current_decisions(history: pd.DataFrame) -> pd.DataFrame:
    if history.empty:
        return history
    h = history.reset_index(drop=True)
    h["_o"] = range(len(h))
    return h.sort_values("_o").groupby(["reviewer_id", "row_id"], as_index=False).tail(1).drop(columns="_o")


def verified_view(package: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    """Package rows with each reviewer's latest decision beside the original values (originals never overwritten).
    `human_review_status` is `human_row_verified` only where a person recorded a decision; otherwise
    `automated_check_only`. Rows reviewed by more than one person show one line per reviewer."""
    cur = current_decisions(history)
    keep = ["row_id", "source_id", "site", "spill", "habitat_class", "technique_code", "arm", "endpoint",
            "value_original", "unit_original", "verification_status", "evidence_kind"]
    base = package[keep].copy()
    if cur.empty:
        base["human_review_status"] = "automated_check_only"
        return base
    m = base.merge(cur, on="row_id", how="left")
    m["human_review_status"] = m.decision.map(lambda d: "human_row_verified" if d in DECISIONS else
                                              "automated_check_only")
    return m


def progress(package: pd.DataFrame, history: pd.DataFrame) -> dict:
    cur = current_decisions(history)
    done = set(cur.row_id) if not cur.empty else set()
    ai = set(package.loc[package.evidence_kind == "ai_extracted", "row_id"])
    return {"rows": len(package), "reviewed": len(done & set(package.row_id)), "ai_rows": len(ai),
            "ai_reviewed": len(done & ai),
            "by_decision": cur.decision.value_counts().to_dict() if not cur.empty else {}}
