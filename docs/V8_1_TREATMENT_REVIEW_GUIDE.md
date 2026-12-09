# Treatment evidence: human review guide (V8.1 W81-3)

For a domain reviewer who checks the 318-row treatment review package
(`results/v6_3/treatment_audit/human_review_package.csv`, V6.3, read only) against the cited sources.

## Why this matters

The treatment table behind every "treatment effect" statement has never had a row-level human check. The package
holds the rows that most need it:

| Rows | Kind | Current status | What it means |
| --- | --- | --- | --- |
| 100 | `ai_extracted` literature values (`data/knowledge/literature_effects.csv`) | `owner_verified_blanket_2026-12-09` | An AI agent read the values; the owner approved the review as a whole. No row was checked against its source by a person |
| 83 | Zengel 2015 group means transcribed in the repository | `transcribed_in_repo_unverified` | Typed in, not parsed from a file |
| 135 | Zengel 2021 planting analysis rows parsed from the source file | `source_file_parsed` | Parsed, but they overlap other rows (possible double counting) |

The 100 AI-extracted rows come first. The frozen feasibility gates (M3 = M4 = 0) do not depend on this review, but any
publication or treatment statement does.

## How to review one row

1. Open the cited source. The app shows the citation, DOI (as a link), the location in the source (page, table or figure)
   and the repository file and row.
2. Find the value. Check:
   - the number and unit;
   - the study, site and spill (or experiment);
   - the technique and the arm (treated, untreated oiled control, unoiled reference);
   - the comparator: is there an untreated oiled control, and what are its mean, spread and n?
   - the sampling time (days since treatment);
   - whether the value comes from the primary study or from a secondary summary.
3. Record a decision:
   - **accept**: the row matches the source as shown;
   - **correct**: something differs. Enter only the corrected fields, give the reason, and keep the originals (the
     app stores them beside your correction automatically);
   - **reject**: the row should not be used. Start the reason with one of: value not in the cited source; wrong
     study or duplicate; wrong treatment or arm; wrong comparator; wrong unit or endpoint; source not accessible;
     other.
4. Say where you checked (document, page, table, figure). This is required. If you could not open the source, reject
   with "source not accessible". Do not accept a row you could not check.

The yellow box lists **automated checks**. These are software hints, such as "read from a secondary summary" or "no
untreated oiled control recorded". They are not verification, and they do not change any status.

## What the app records

- One CSV per reviewer, appended at each save (`<TREATMENT_REVIEW_DIR>/decisions/<id>.csv`). A later decision on the
  same row supersedes the earlier one, and both are kept.
- `human_review_status = human_row_verified` only for rows where a person saved a decision. Every other row stays
  `automated_check_only`. The package's own status (for example the blanket attestation) is shown unchanged.
- The package and the source tables are never modified. Applying accepted corrections to the treatment table is a
  separate, reviewed step: a new versioned table, with the decisions file cited, and never an overwrite of
  `results/v6_2_treatment/` (protected).

## Running

```bash
streamlit run apps/treatment_review_app.py          # TREATMENT_REVIEW_DIR defaults to data/labels/treatment_review
```
Hosting is as for the annotation app (`docs/V8_1_ANNOTATION_REVIEWER_GUIDE.md`, "Running the app"): download your
decisions CSV at the end of each session on a hosted service.

Typical time: 5–15 minutes per AI-extracted row, depending on access to the source, so about 10–20 hours for the 100
priority rows. Two reviewers are better than one; the overview page counts decisions by reviewer.
