# V7.0 milestone report: predictive decision intelligence

Branch `model_v6.3`, 9 December 2026. Programme: `docs/MASTER_PLAN_V6_3_TO_V8.md`. Agent work, not independent human
review. Nothing in V7.0 promotes a model or changes a numerical value; it changes how existing numbers are labelled,
screened and traced.

## Packages

| Package | Status | What was done | Evidence |
| --- | --- | --- | --- |
| V70-1 Trace | VERIFIED | One decision engine: `run_decision()` is called only from `decision_pipeline`, `ui_pipeline`, `assessment_screening` and `evidence_catalog`; `CATEGORY_LABELS` is defined once. No competing engine | `docs/V7_0_TRACE.md`, `tests/test_v7_0_trace.py` (AST-locked) |
| V70-2 Feasibility | VERIFIED | The existing eight-step engine screening is reused (habitat, oil category, oiling, access, sensitivity, season, contraindications, harm). `applicability.site_profile()` gives one status per model at a site and abstains on missing inputs. Gap fixed: a site record without SCAT oiling now states `OILING_NOT_GIVEN` instead of citing SCAT for an assumed "NOO" (AD-013) | `tests/test_v7_0_cases.py` |
| V70-3 Evidence filters | VERIFIED | `evidence_catalog.filter_catalog` is deterministic; all 389 records have a unique `record_id` and an existing source file. No module imports an LLM or paid-API client | `tests/test_v7_0_evidence_filters.py` |
| V70-4 Endpoints, Pareto/MCDA | VERIFIED | No cross-endpoint ranking exists. `comparison.py` ranks only within one endpoint target, provisionally, with shared ties. `multi_endpoint.py` adds an unordered Pareto set and a weighted score that requires user weights and refuses mixed status categories or missing values. It is deliberately not wired into the dashboard: V6.5 found no comparable treatment effect estimates (M3 = M4 = 0), so an MCDA is not justified | `tests/test_v7_0_multi_endpoint.py` |
| V70-5 Categories | VERIFIED | `trajectory_categories.py`: observed, validated, experimental, empirical, hypothetical. An extrapolation maps to experimental, never validated; an abstention has no category. Scenario Studio exports are unchanged (their label already says hypothetical), so replay digests are identical | `tests/test_v7_0_categories.py` |
| V70-6 Navigation | VERIFIED | The four areas (Overview, Explore Shorelines, Remediation Advisor, Evidence & Confidence) exist since V6.2. Verified by the existing AppTest suites. Defect found and fixed: mangrove and off-SCAT beach rows flagged outside scope had no `extrapolation_note`, so the decision board would have shown an empty warning. No browser was launched | `tests/test_v6_2_ui_nav.py`, `tests/test_v54_shell.py`, `tests/test_decision_board.py` |
| V70-7 Cases | VERIFIED | Nine demonstration cases (below) | `tests/test_v7_0_cases.py` |

## Demonstration cases (applicability profile, `tests/test_v7_0_cases.py`)

| Case | Habitat | Validated in scope | Everything else |
| --- | --- | --- | --- |
| Bay Jimmy NAIP cell (Louisiana) | salt marsh | `edge_loss_v1`, `pah_decline_v1` | experimental models labelled experimental |
| Galveston Bay, Texas | salt marsh | none | numbers shown as extrapolations (owner decision, 8 Dec 2026) |
| Grand Bay, Mississippi | salt marsh | `pah_decline_v1` only | edge loss is an extrapolation (outside the Louisiana NAIP box). Grand Bay lies inside the DWH PAH station area and 16 Mississippi stations are at its longitudes (AD-011); the box is necessary, not sufficient |
| Guadalete, Spain | salt marsh | none | extrapolations |
| Rocky shore (Maine) | rocky | none | every model abstains: no number |
| Sand beach, Alabama | sand beach | none | beach persistence baseline is experimental, inside its SCAT area |
| Mangrove, Florida | mangrove | none | mangrove damage values are an extrapolation of a one-spill model (F1c) |
| Uncertain habitat | uncertain | none | every model abstains |
| Arbitrary point, no habitat | none | none | every model abstains |

The engine tiers for generic (unlocated) runs are also checked: rocky and unknown habitats give
`unsupported_habitat`; mangrove and salt marsh give `experimental`; no generic run shows a validated number without an
outside-scope flag.

## Scope-label defects fixed during V7.0 (values unchanged)

- F1c: mangrove rows of `run_decision()` are always outside scope (one spill, Bahia Las Minas 1986).
- F1d: the sand-beach persistence reference follows the SCAT box (MS/AL/FL); elsewhere it is an extrapolation.
- Missing extrapolation notes on those rows (would have rendered empty warnings).
- Missing SCAT oiling stated as an assumption.

## Gates

- A data integrity: no data added or changed; protected-asset guard PASS at every commit.
- B software integrity: 35 new V7.0 tests pass, as do the related files run in targeted batches (mangrove batch 820
  passed; dict-site batch 110 passed; UI batches pass). The full per-file suite is reported in
  `docs/V6_3_FOUNDATION_AUDIT.md`.
- C science: no model fitted or promoted; ranking and MCDA refused where estimates are not comparable.
- D integration: status, scope, abstention and export labelling verified by the case and category tests.
- E release: commits `81c9225`, `6d87b84`, `36ff106` pushed to `origin/model_v6.3`.

## Limitations

- Optional local semantic retrieval (plan V7.0-3) was not built: deterministic filters already answer the stakeholder
  questions, and adding an embedding model would add a heavy dependency for no validated gain.
- No browser verification was performed; navigation is verified by Streamlit AppTest only.
- The applicability boxes are bounding boxes; inside a box a site can still differ from the training sites in ways the
  box does not test (matrix, depth, oiling history).
