# V6.2 release report (independent release review)

Date: 9 December 2026. Branch `model_v6.2`, from the verified baseline `model_v6.1` = `d8d4ccc`. Everything below is
**uncommitted**; no commit, push, merge or tag has been made.

**Verdict: GO for a research release candidate, not for operational use.** The software-integrity and
scientific-integrity checks passed. Unsuccessful experiments are reported as such. One pre-existing high-severity
labelling defect (F1, needs owner decision D3) and the unrun full test suite are stated conditions (section 6).

## 1. V6.1 → V6.2 before and after

| Area | V6.1 (`d8d4ccc`) | V6.2 (this candidate) |
| --- | --- | --- |
| Validated models | `edge_loss_v1`, `pah_decline_v1` (DWH scope) | Unchanged. No promotion, no registry or model-card change |
| Habitat of map points | One marsh flag per point (V6.1 tidal-marsh rule). Visual check agreed at 25/54 | HQ-1.0: four categories with reason codes, sources and input grade, under a frozen protocol. NWI precision 0.95 (qualified, n = 20) vs 0.93 (V6.1 flag), difference +0.02 (−0.07 to +0.12): **not demonstrated**. Visual check 0.40. **80% target not met** |
| Regional retreat evidence | Texas TXY-3.0 was the only external result (`edge_loss_v1` worse than no change) | One benchmark interface (`benchmark_compare.py`) scores every model and baseline on identical units with a group bootstrap: Louisiana skill +0.114; Texas −0.094 (2018) and −0.053 (2016); Grand Bay +0.626 on 11 units. All post-hoc. No new model fitted; candidates pre-specified only |
| Treatment evidence | V6 schema and readiness record; no harmonised table | `treatment-response/1` table: v2 has 1,824 rows, with Zengel 2021 added. Frozen feasibility protocol (M1–M5); a data-gap report; habitat × technique evidence matrix. **No treatment-effect estimate supported**: the best cell has 2 independent studies, against ≥ 5 needed |
| Dashboard | Map-led pages: Map/Studio, Assessment, Evidence, Models, Research | Four areas: Overview, Explore Shorelines, Remediation Advisor, Evidence & Confidence. One scientific-status vocabulary; habitat quality on a separate scale. "No validated forecast" with reasons outside scope, and model estimates in a research section. D4 references (no change, regional mean). Advisor without ranking. Exports state status, source, model version, assumptions and uncertainty |
| Data obtained | — | Zengel 2021 planting data (CC0, GRIIDC) and NOAA OR&R 42 PDF (CC0), both owner-approved, catalogued with checksums |
| Tests | 2000 passed, 3 skipped (baseline audit) | Session 4 full suite: 2101 passed, 3 skipped. Release review priority runs: see section 3 |

### Failed or unsuccessful experiments (kept and labelled)

- HQ-1.0 did not meet its precision target, and did not improve on the V6.1 flag.
- `edge_loss_v1` does not transfer to Texas. HT-1.0 rev. 2 ties no change in Texas and remains experimental; it is
  the Studio default only by owner decision D9 and is labelled experimental.
- The treatment-effect feasibility protocol found no analysable cell, so no analysis was run.
- These V6 and V6.1 failures carry over unchanged: `process_model_v3`, the ML/GP benchmarks, Phase C coupling, and
  V6.1 refinements A and B.

## 2. Software review (Task A)

**Diff.**
- 30 tracked files modified (including `.gitattributes`, README and `docs/ROADMAP_STATUS.md` in this review) and about 200 untracked files.
- Modified tracked files: dashboard presentation modules, eight existing UI tests (edited for the navigation change
  only, no assertion weakened), the catalogue builder and catalogue, `validation/intl_independence_audit.py` (a new
  `quality_check_inputs` role for V6.2 habitat inputs), `validation/treatment_data_readiness.py` (writes a v2 record
  to `results/v6_2_treatment/`; the frozen V6 record is not rewritten), `dwh_treatment/SOURCE.md` and CHANGELOG.
- `decision_pipeline.py`, `site_view.py`, `ui_pipeline.py`, `registry.py` and `models/`: **no diff**.

**Accidental changes.** None found in tracked code. Intermediate per-agent screenshot folders
(`results/v6_2_ux/screenshots/after_ui_b/`, `after_ui_c/`, 30 files, about 28 MB) are working captures. They are
proposed for exclusion from the commit (section 7).

**Duplicates.**
- `ui_status.py` (scientific status) and the Scenario Studio provenance badges (input origin) are different scales on
  purpose; both are documented.
- `regional_baselines.py` reads the benchmark summary and does not recompute it.
- Pre-existing duplicates are unchanged: F14, the HT formula and `conformal_offsets`.
- No new duplicate implementation was found.

**Reproducibility** (re-run, then a byte-for-byte comparison with the stored results):

| Generator | Result |
| --- | --- |
| `validation/v6_2_benchmark_run.py` | Identical (all files) |
| `scripts/v6_2_regional_diagnostic.py` | Identical (all files) |
| `scripts/build_treatment_evidence_matrix_v6_2.py` | Identical |
| `scripts/build_treatment_response_v6_2.py --version v2` (to scratch) | Identical: table, dictionary, manifest, literature verification |
| `scripts/v6_2_treatment_feasibility.py --table v2` (to scratch) | Identical: matrix, summary, Bay Jimmy descriptive |
| HQ-1.0 evaluation | Not re-run: its output folder is protected after freeze. Protocol, rules and evidence hashes re-verified (section 4) |

**Dependencies and portability.**
- No new runtime dependency. `openpyxl` was already in both requirement files.
- `pyogrio` (used by analysis scripts) comes with `geopandas>=1.0`.
- `scripts/build_habitat_evidence_v6_2.py` imports Unix-only `fcntl`. It is an analysis script, not a runtime one,
  and its output is frozen. Recorded as future work.
- No runtime code reads Git-ignored paths. Paths are built with `pathlib` from the repository root.

**Routes, exports, replay.**
- Every old route (`?page=landing|site|evidence|models|legacy|studio`, including `qlat`/`qlon`/`qshore` links) and
  every `ui_nav.go()` id still resolves (`tests/test_v6_2_ui_nav.py` and the existing link tests).
- Exports and scenario replay are covered by the CLI, what-if, cover and tPAH replay tests (section 3).
- The quick-view `input_sha256` and `calculation_id` digests are unchanged (tested).

## 3. Tests run in this review

The owner asked for priority tests only, so the full suite was **not** run in this review. Results:

1. **Priority set, 29 files.** Governance, hash policy, provenance, international cases, model validation, V6.1
   refinements, HT transfer, habitat (3 files), V6.2 benchmark, outside-scope forecasts, decision board, F9 pipeline,
   scenario CLI, screening and the what-if, cover and tPAH replays, catalogue, ML benchmark, PAH decline, V5 P0,
   map-point external check, treatment (4 files), UI status. Command:
   `python -m pytest -q -p no:cacheprovider tests/test_v5_1_governance.py tests/test_hash_policy.py tests/test_provenance.py tests/test_intl_cases.py tests/test_v52_model_validation.py tests/test_v6_1_refinements.py tests/test_hier_transfer.py tests/test_habitat_qualification.py tests/test_map_point_habitat.py tests/test_habitat.py tests/test_v6_2_benchmark.py tests/test_outside_scope_forecast.py tests/test_decision_board.py tests/test_f9_pipeline.py tests/test_scenario_cli.py tests/test_scenario_screening.py tests/test_whatif_replay.py tests/test_cover_replay.py tests/test_tpah_replay.py tests/test_data_catalogue.py tests/test_ml_benchmark.py tests/test_pah_decline.py tests/test_v5_p0.py tests/test_map_point_external_check.py tests/test_v6_2_treatment.py tests/test_v6_2_treatment_feasibility.py tests/test_v6_2_treatment_matrix.py tests/test_treatment_records.py tests/test_v6_2_ui_status.py`.
   Result: **685 passed, 1 failed** (13 min 25 s).
2. **The failure was real and introduced in this cycle.**
   - `test_hash_policy.py::test_verbatim_lf_text_is_protected_from_checkout_conversion`:
     `data/external/zengel2021/SHA256SUMS.txt` was catalogued as a verbatim file but was not marked `-text`.
   - Fixed by one line in `.gitattributes`, beside the existing raw-bytes entries.
   - Re-run of `tests/test_hash_policy.py tests/test_data_catalogue.py`: **82 passed, 0 failed**.
3. **Full-suite attempt before commit:** stopped (exit 137) before reporting, so there is no result. A final targeted re-run after the last `.gitattributes` and doc edits gave 172 passed.
4. **Documentation consistency.** `tests/test_current_status_docs.py`: **27 passed**, after the README and roadmap
   updates.

Earlier in this release cycle:
- Session 5: 24 UI and treatment files, 556 passed, 0 failed.
- Session 4: full suite, 2101 passed, 3 skipped.

The UI code has not changed since the Session 5 run, except for the advisor missing-information helper, which was
re-tested (104 passed).

## 4. Scientific review (Task B)

| Check | Result |
| --- | --- |
| Habitat qualification is supported by evidence | Partly. The rules are evidence-based and frozen (digest `fd133efb…`), and evaluated on held-out blocks against NWI and a blind visual check. Its claims are limited correctly: target not met, not shown to improve, screening aid only. The map legend says so |
| Evaluation independent of development | Yes for HQ-1.0: rules frozen on development blocks before the evaluation labels were built. Regional benchmark numbers are **post-hoc on opened outcomes** and labelled so; in-sample HT-1.0 rows are flagged `in_sample = True` |
| Protected outcomes unopened | Yes: Texas post-2018, CWV site archives, EVTHD and Refugio fitting, and GRIIDC held data were not accessed |
| Frozen protocols and artifacts unchanged | Yes. HQ-1.0 protocol sha256 `b29288ea…` matches. Rule-file hashes (4) match. Treatment feasibility protocol `4b9a78cb…` matches. `git status` on every protected results path and `models/` is clean |
| Metrics reproducible from recorded results | Yes. Every figure in the handoff, the diagnostic and this report matches `results/v6_2_regional/benchmarks/summary.csv`, and the regenerated files are byte-identical |
| No improper promotion | Yes. Registry unchanged: 2 validated, 9 experimental. HT-1.0 is labelled experimental at every use |
| Transfer claims limited | Yes. Only in-scope Louisiana cells show a validated number. Texas, Grand Bay, international and non-marsh points show "No validated forecast" with a reason (browser-checked) |
| Treatment effect vs association | Yes. No effect estimate is produced. Bay Jimmy is labelled "descriptive, one site, not an effect estimate". Eligibility is stated not to be effectiveness |
| Scenario assumptions not shown as measurements | Yes. Hypothetical, illustrative-starter and experimental-reference line styles and labels are used. A clicked point states that it has no observed data |
| Uncertainty visible | Yes. Bands are captioned as scenario ranges, and validated intervals state method, level and scope. Exports carry an uncertainty block. Known gap: F7 (Studio model metrics show interval details in a tooltip) |
| **Open** | **F1**: the decision pipeline's PAH reference row reads "validated, in range" for generic salt-marsh runs outside DWH context. This is pre-existing and needs D3. It is listed in the scientific limitations document |

## 5. Stakeholder review (Task C)

Evidence: 24 browser captures (desktop 1440×900, mobile 390×844) with 0 page exceptions; the four areas plus the six
cases. Details are in [V6_2_UX_REVIEW.md](./V6_2_UX_REVIEW.md).

- **Usability and hierarchy.** Overview gives three entry points and four plain findings. Each area opens with its
  finding, with technical detail behind expanders.
- **Accessibility.**
  - All palette text and pill colours have a contrast ratio of at least 5.3:1 on every background (WCAG AA).
  - Status is carried by text labels and line style, not by colour alone.
  - Navigation targets are 44 px on mobile.
  - No screen-reader test was done.
- **Mobile.** The navigation is a 2×2 grid; cards stack. The Advisor evidence table is long on mobile (open item).
- **Provenance.** One status vocabulary and a separate habitat scale. The Texas and Louisiana habitat pills show the
  original record label without saying "as recorded" (open item).
- **Unsupported sites.** Non-marsh and uncertain-habitat points give no number in the primary view; mangrove and rocky
  sites abstain in the Advisor.

## 6. Conditions on the verdict

1. Run the full suite once before tagging: `python -m pytest -q -p no:cacheprovider --tb=short -rfEs`, about 20
   minutes. Release only if it shows 0 failures.
2. The owner acknowledges F1 as a known limitation of this research release, or decides D3 first.
3. The release is described as a research release. No document claims operational readiness.

## 7. Proposed commit contents

One commit on `model_v6.2` (V6.2 Sessions 1–5 plus this review):
- **Code:**
  - 8 new modules in `src/shoreline_remediation/`: `habitat_qualification`, `benchmark_compare`,
    `treatment_response`, `regional_baselines`, `ui_status`, `ui_overview`, `ui_confidence`, `advisor_view`;
  - 11 modified presentation modules;
  - 8 new V6.2 scripts in `scripts/` and 4 in `validation/`.
- **Tests:** 9 new test files and 9 edited ones.
- **Data:**
  - `data/external/map_points_v6_2/` and `map_points_v6_2_reference/`;
  - `zengel2021/` (xlsx, SOURCE, SHA256SUMS);
  - `dwh_treatment/NOAA_TM_NOS_ORR_42.pdf` (17.7 MB; the repository already tracks PDFs of this size);
  - catalogue updates.
- **Results:** `results/v6_2_habitat_eval/`, `v6_2_input_quality/`, `v6_2_regional/`, `v6_2_treatment/`, and
  `v6_2_ux/screenshots/before/` and `after/` (about 23 MB).
- **Excluded (proposed):** `results/v6_2_ux/screenshots/after_ui_b/` and `after_ui_c/` (intermediate captures).
- **Docs:** 24 new `docs/V6_2_*.md`, README, CHANGELOG, `docs/ROADMAP_STATUS.md` and the handoff.

Suggested message: `V6.2 research release candidate: habitat qualification, regional benchmark, treatment evidence,
four-area dashboard`. Proposed tag after the full suite passes: `v6.2.0-rc1`, research release, not operational.
