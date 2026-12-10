#!/usr/bin/env python
"""Build distributable human-verification packages (V8.2 WP15) into results/v8_2_reviewer_packages/.

Deterministic. Seeds: HQ-1.1 presentation order of reviewer slot S is
`numpy.default_rng(int(sha256("v8_2:hq11:<S>")[:16], 16)).permutation(sorted chip ids)`, S in {reviewer_A, reviewer_B}.
The treatment order is fixed: the 100 AI-extracted rows first, then the remaining rows, each in package order.

It creates NO labels and NO answers. Response templates are empty; reviewer_id is filled by each human. The 92 chip
PNGs (26 MB) are not copied: they are listed with SHA256 and must be shipped from data/external/hq11_sample/chips/.
Reviewer packages hold no model prediction, candidate attribute (land share, tidal-marsh share), location, block,
AI label or other-reviewer answer.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.shoreline_remediation.human_review import hq11 as H  # noqa: E402
from src.shoreline_remediation.human_review import treatment_review as T  # noqa: E402
from src.shoreline_remediation import review_agreement as R  # noqa: E402

OUT = ROOT / "results" / "v8_2_reviewer_packages"
SAMPLE = ROOT / "data" / "external" / "hq11_sample"
SEED_TAG = "v8_2:hq11:"
AUDIT_COLUMNS = ["event_utc", "actor_id", "action", "item_id", "detail"]
TREATMENT_TEMPLATE_EXTRA = ["order_position"]
# columns shown to treatment reviewers: source references and the value to be checked; no notes, no automated checks,
# no package attestation status (these could bias the verification).
TREATMENT_SHOWN = ["order_position", "row_id", "evidence_kind", "source_id", "site", "spill", "habitat_class",
                   "technique_code", "arm", "endpoint", "source_file", "source_row", "value_original", "unit_original",
                   "lit_citation", "lit_doi", "lit_source_location"]
FORBIDDEN_TOKENS = ("pred", "model", "ai_label", "land_fraction", "tm_share", "candidate", "block", "lat", "lon")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def reviewer_order(chip_ids, slot: str) -> list:
    seed = int(hashlib.sha256((SEED_TAG + slot).encode()).hexdigest()[:16], 16)
    ids = sorted(chip_ids)
    return [ids[i] for i in np.random.default_rng(seed).permutation(len(ids))]


def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False, lineterminator="\n").encode("utf-8")


def write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))


def frozen_manifest() -> dict:
    fr = H.frozen_hashes()
    ok = not H.verify_sample()
    chips = pd.read_csv(SAMPLE / "chips_manifest.csv", keep_default_na=False)
    chips = chips[chips.ok.astype(str).str.lower() == "true"]
    return {"frozen_files_sha256": fr, "frozen_sample_intact": ok, "n_chips": len(chips),
            "n_sample_cells": int(len(pd.read_csv(SAMPLE / "sample.csv"))),
            "chip_sha256": {f"{c}.png": sha(SAMPLE / "chips" / f"{c}.png") for c in sorted(chips.chip_id)}}


README_COMMON = """\
Rules (all packages)
- Labels and decisions must be entered by a person. Never use AI or an automated tool to propose, fill or "pre-check"
  an answer. Automated checks are not human verification.
- Work independently. Do not discuss items, show your file, or look at the other reviewer's answers before the
  adjudicator has both exports.
- Enter your own reviewer_id (2-32 letters/digits/-/_; no names or e-mail addresses) in every answered row.
- Progress, export and recovery: the response CSV is append-only. Save often. To keep a backup, copy the CSV (or use
  the app's "Download my labels" button, which exports the full history). To resume after a restart, re-open the same
  CSV (or use the app's "Restore my earlier export"). A later row for the same item supersedes the earlier one; keep
  the earlier row, do not delete history. Record notable events (interruptions, corrections, restores) in
  audit_history_template.csv.
- Return: send only your response CSV and your audit history file to the coordinator through the agreed channel.
"""


def build_hq11(manifest: dict) -> dict:
    chips = H.evaluation_chips()
    ids = chips.chip_id.tolist()
    info = chips.set_index("chip_id")
    out = {}
    for slot in ("reviewer_A", "reviewer_B"):
        order = reviewer_order(ids, slot)
        d = OUT / slot
        tmpl = pd.DataFrame({"order_position": range(1, len(order) + 1), "chip_id": order})
        for c in H.LABEL_COLUMNS:
            if c not in tmpl.columns:
                tmpl[c] = ""
        tmpl["image_source"] = [info.loc[c, "image_source"] for c in order]   # image metadata is shown to reviewers
        tmpl["image_date"] = [info.loc[c, "image_date"] for c in order]
        tmpl = tmpl[["order_position", *H.LABEL_COLUMNS]]
        write(d / "response_template.csv", csv_bytes(tmpl))
        write(d / "chip_list.csv", csv_bytes(pd.DataFrame({
            "order_position": range(1, len(order) + 1), "chip_id": order,
            "chip_file": [f"chips/{c}.png" for c in order],
            "chip_sha256": [manifest["chip_sha256"][f"{c}.png"] for c in order]})))
        write(d / "audit_history_template.csv", csv_bytes(pd.DataFrame(columns=AUDIT_COLUMNS)))
        write(d / "manifest.json", json.dumps({
            "package": f"HQ-1.1 {slot}", "seed_rule": SEED_TAG + slot, "n_items": len(order),
            "frozen_sample_intact_at_build": manifest["frozen_sample_intact"],
            "frozen_files_sha256": manifest["frozen_files_sha256"],
            "chips_not_copied": "ship data/external/hq11_sample/chips/ (92 PNG); verify with chip_list.csv",
            "contains_labels": False, "contains_model_or_ai_output": False}, indent=1, sort_keys=True) + "\n")
        write(d / "README.md", f"""# HQ-1.1 habitat annotation, {slot}

Label each of the {len(order)} frozen evaluation chips (see `chip_list.csv`; images in `chips/`, not copied here) using
`docs/V6_3_HQ_1_1_ANNOTATION_GUIDE.md` (primary label: {', '.join(H.PRIMARY)}; plus secondary fields).
Your item order is your own randomisation (`order_position`); the other reviewer sees the same chips in a different
order. Fill `response_template.csv` (or use `apps/hq11_annotation_app.py`, same fields). No location, model output,
AI label or other reviewer's answer is included in this package.

{README_COMMON}""")
        out[slot] = order
    # adjudicator: structure only
    d = OUT / "adjudicator"
    write(d / "item_set.csv", csv_bytes(pd.DataFrame({"chip_id": sorted(ids)})))
    write(d / "adjudication_template.csv", csv_bytes(pd.DataFrame(columns=H.ADJ_COLUMNS)))
    write(d / "audit_history_template.csv", csv_bytes(pd.DataFrame(columns=AUDIT_COLUMNS)))
    write(d / "manifest.json", json.dumps({
        "package": "HQ-1.1 adjudicator", "n_items": len(ids), "frozen_files_sha256": manifest["frozen_files_sha256"],
        "frozen_sample_intact_at_build": manifest["frozen_sample_intact"], "contains_answers": False,
        "loads": "reviewer A and B response CSVs returned by the reviewers (not included)"}, indent=1,
        sort_keys=True) + "\n")
    write(d / "README.md", f"""# HQ-1.1 adjudicator package

Contains no answers. When both reviewers have returned their response CSVs, run
`shoreline_remediation.review_agreement.compare_reviewers(resp_A, resp_B, frozen_items)` (or the adjudication page of
`apps/hq11_annotation_app.py`). It validates that both files cover the frozen item set with distinct reviewer ids,
reports raw agreement and Cohen's kappa, and lists disagreements. The adjudicator must be a third person, enter a
label for each disagreement in `adjudication_template.csv` (columns follow the app), and never edit a raw label.
Status until the files arrive: **{R.PENDING}**.

{README_COMMON}""")
    return out


def build_treatment() -> list:
    pkg = T.load_package()
    pkg = pkg.reset_index(drop=True)
    pkg["order_position"] = range(1, len(pkg) + 1)
    shown = pkg[TREATMENT_SHOWN]
    d = OUT / "treatment"
    write(d / "rows_to_review.csv", csv_bytes(shown))
    tmpl = pd.DataFrame({"order_position": pkg.order_position, "row_id": pkg.row_id})
    for c in T.DECISION_COLUMNS:
        if c not in ("row_id",) and c not in tmpl.columns:
            tmpl[c] = ""
    for c in ("original_value", "original_unit"):
        tmpl[c] = ""          # left blank on purpose: the reviewer copies what they saw
    write(d / "response_template.csv", csv_bytes(tmpl[["order_position", *T.DECISION_COLUMNS]]))
    write(d / "audit_history_template.csv", csv_bytes(pd.DataFrame(columns=AUDIT_COLUMNS)))
    n_ai = int((pkg.evidence_kind == "ai_extracted").sum())
    write(d / "manifest.json", json.dumps({
        "package": "treatment review", "n_rows": len(pkg), "n_ai_extracted_first": n_ai,
        "order_rule": "ai_extracted rows first, then literature_summary, then primary_measurement; package order within",
        "inputs_sha256": {str(T.PACKAGE.relative_to(ROOT)): sha(T.PACKAGE),
                          str(T.LITERATURE.relative_to(ROOT)): sha(T.LITERATURE)},
        "withheld_from_reviewer": ["notes", "review_reason", "verification_status", "automated checks",
                                   "harmonised values"],
        "contains_decisions": False}, indent=1, sort_keys=True) + "\n")
    write(d / "README.md", f"""# Treatment-row verification ({len(pkg)} rows; first {n_ai} are AI-extracted)

For each row in `rows_to_review.csv` (in order) open the cited source (`lit_citation`, `lit_doi`,
`lit_source_location`, `source_file`/`source_row`) and record accept, correct or reject in `response_template.csv`
(fields as in `docs/V8_1_TREATMENT_REVIEW_GUIDE.md`): `source_checked` is mandatory (document, page, table or figure);
a rejection or correction needs a reason; corrections go in the `corrected_*` columns, originals stay untouched.
The value shown is the value to be verified; extraction notes, automated checks and blanket-attestation status are
deliberately withheld. A row is human-verified only after a person has checked it against the source.

{README_COMMON}""")
    return pkg.row_id.tolist()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = frozen_manifest()
    orders = build_hq11(manifest)
    rows = build_treatment()
    write(OUT / "README.md", "# V8.2 reviewer packages\n\nStatus: awaiting human reviewers. No labels or decisions exist "
          "in this directory. See docs/V8_2_HUMAN_VERIFICATION_PACKAGES.md.\n")
    write(OUT / "frozen_inputs_manifest.json", json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    lines = [f"{sha(p)}  {p.relative_to(OUT)}" for p in sorted(OUT.rglob("*"))
             if p.is_file() and p.name != "SHA256SUMS.txt"]
    write(OUT / "SHA256SUMS.txt", "\n".join(lines) + "\n")
    print(f"HQ-1.1 items {len(orders['reviewer_A'])}; treatment rows {len(rows)}; "
          f"frozen sample intact: {manifest['frozen_sample_intact']}")


if __name__ == "__main__":
    main()
