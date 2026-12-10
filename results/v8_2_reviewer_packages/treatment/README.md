# Treatment-row verification (318 rows; first 100 are AI-extracted)

For each row in `rows_to_review.csv` (in order) open the cited source (`lit_citation`, `lit_doi`,
`lit_source_location`, `source_file`/`source_row`) and record accept, correct or reject in `response_template.csv`
(fields as in `docs/V8_1_TREATMENT_REVIEW_GUIDE.md`): `source_checked` is mandatory (document, page, table or figure);
a rejection or correction needs a reason; corrections go in the `corrected_*` columns, originals stay untouched.
The value shown is the value to be verified; extraction notes, automated checks and blanket-attestation status are
deliberately withheld. A row is human-verified only after a person has checked it against the source.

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
