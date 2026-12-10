# V8.2 WP15: human verification packages

Status: **awaiting human reviewers (owner action).** No label, decision or reviewer answer exists in the packages.
Automated checks are not human verification, and no final HQ-1.1 evaluation is run before human labels exist.

## Audit of existing tools

| Feature | Existed? | Where | Now provided |
| --- | --- | --- | --- |
| HQ-1.1 annotation app | yes | `apps/hq11_annotation_app.py`, `human_review/hq11.py` | unchanged; offline CSV package added |
| Treatment review app | yes | `apps/treatment_review_app.py`, `human_review/treatment_review.py` | unchanged; offline CSV package added |
| Frozen sample (335 cells, 92 chips) with hashes | yes | `data/external/hq11_sample/`, `results/v8_1_hq11/protocol_freeze.txt` | hashes re-verified at build, chip SHA256 listed |
| Blindness | yes (chip id only; candidate attributes not read) | `hq11.evaluation_chips` | package check: no prediction/candidate/location columns (tested) |
| Randomisation | yes (per-reviewer shuffle) | `hq11.presentation_order` | fixed per-slot orders in the template (seed rule in manifest) |
| Independent identities | partly (id format, adjudicator is a third person) | `hq11.validate_reviewer_id`, `save_adjudication` | distinct-id check on import (`review_agreement`) |
| Progress | yes | both apps | `order_position` and blank template show progress |
| Export / import / recovery | yes (append-only, restore export) | `hq11.import_history` | README instructions for offline use |
| Adjudication | yes | `hq11.save_adjudication`, `reference_labels` | adjudicator package (structure only) |
| Agreement | yes (kappa, confusion) | `hq11.compare` | `review_agreement.compare_reviewers` with frozen-set validation, "human labels pending" status |
| Audit history | partly (append-only rows with timestamps) | label CSV history | `audit_history_template.csv` in each package |
| Treatment: AI-extracted first | yes | `treatment_review.load_package` | 318 rows, 100 AI-extracted first (tested) |

## Packages (`results/v8_2_reviewer_packages/`, about 0.3 MB)

- `reviewer_A/`, `reviewer_B/`: same 92 frozen chips, independently randomised order (seed `sha256("v8_2:hq11:<slot>")`), empty response template, chip list with SHA256, README, manifest, audit template.
- `adjudicator/`: item set, empty adjudication template, README, manifest. No answers.
- `treatment/`: 318 rows (AI-extracted first) with source reference fields and the value to verify; notes, automated checks, blanket attestation status and harmonised values withheld; empty decision template.
- `frozen_inputs_manifest.json`, `SHA256SUMS.txt`.
- The 92 chip PNGs (26 MB) are not copied: ship `data/external/hq11_sample/chips/` with each reviewer package and check against `chip_list.csv`.

## Distribution (owner)
1. Give each of two independent people one reviewer folder plus the chips; give the treatment folder to the treatment reviewer(s). A third person receives the adjudicator folder.
2. Reviewers return only their response CSV and audit history. Place returned files under `data/labels_hq11_human/` (not done here).
3. Run `review_agreement.compare_reviewers` for agreement and the disagreement list; adjudicate; only then evaluate HQ-1.1.

## Limitations
Builder: `python scripts/v8_2_build_reviewer_packages.py`; tests: `tests/test_v8_2_reviewer_packages.py` (synthetic, test-only fixtures). The treatment reviewer sees `evidence_kind` (needed for ordering) and the value being checked; verification needs the value. Reviewer independence is procedural, not enforced by software.
