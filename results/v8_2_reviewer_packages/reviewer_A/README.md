# HQ-1.1 habitat annotation, reviewer_A

Label each of the 92 frozen evaluation chips (see `chip_list.csv`; images in `chips/`, not copied here) using
`docs/V6_3_HQ_1_1_ANNOTATION_GUIDE.md` (primary label: EDGE, MARSH_POND_EDGE, MARSH_INTERIOR, WATER_FRINGE, NOT_MARSH, UNCLEAR; plus secondary fields).
Your item order is your own randomisation (`order_position`); the other reviewer sees the same chips in a different
order. Fill `response_template.csv` (or use `apps/hq11_annotation_app.py`, same fields). No location, model output,
AI label or other reviewer's answer is included in this package.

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
