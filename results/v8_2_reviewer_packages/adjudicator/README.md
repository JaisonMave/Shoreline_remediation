# HQ-1.1 adjudicator package

Contains no answers. When both reviewers have returned their response CSVs, run
`shoreline_remediation.review_agreement.compare_reviewers(resp_A, resp_B, frozen_items)` (or the adjudication page of
`apps/hq11_annotation_app.py`). It validates that both files cover the frozen item set with distinct reviewer ids,
reports raw agreement and Cohen's kappa, and lists disagreements. The adjudicator must be a third person, enter a
label for each disagreement in `adjudication_template.csv` (columns follow the app), and never edit a raw label.
Status until the files arrive: **human labels pending**.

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
