CLAUDE.md

Shoreline Remediation Decision Support Platform

1. Project identity

This repository is a scenario-first shoreline remediation exploration and evidence-based decision-support platform.
Platform V5.5 (`1a4c2a1`..`5dc500e`) and Scenario Studio Stages S1–S8.2 (`de44ea1`..`f4a65dc`) are delivered software on `model_v5_5`: users can create, compare, analyse, export and CLI-replay hypothetical multi-point or click-anywhere single-point scenarios for shoreline retreat, vegetation cover and soil contaminant concentration, optionally adopting cited Grand Bay evidence while keeping hypothetical arithmetic separate from Evidence Assessment. Since V6.1 (8 December 2026, branch `model_v6.1`), the map page shows one **Comprehensive map** of every location:
Louisiana basins, Texas TXY cells, and derived WorldCover/Landsat points around each external study location. Salt-marsh
points show `edge_loss_v1` and the development model HT-1.0 rev. 2 (card only, not ready) side by side. Since `80e09ac`
the dashboard offers only the click-anywhere quick view; the multi-point workspace editor UI was removed, while the `scenario_studio` package (workspace contract, editor operations, analysis, report) and CLI replay of multi-point workspaces are unchanged.

The existing Evidence Assessment workflow (`site_view.py` -> `ui_pipeline.py` -> `decision_pipeline.py`) remains available and authoritative for evidence-led screening and scoped recommendations. Its scientific validation limits remain unchanged: only `edge_loss_v1` and `pah_decline_v1` are validated, within Deepwater Horizon scope only.

The active next upgrade is Platform V6 (authorized plan, implementation tracked in `docs/CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md` and `docs/V6_IMPLEMENTATION_HANDOFF.md`):

- Merge `Map` and `Scenario Studio` into one unified map-led workspace with backward-compatible `?page=studio` URL aliasing and unmistakable input/trajectory provenance badges.
- Complete deferred safety and evidence capabilities: read-only Evidence Assessment exclusion/harm annotations in the quick view and in `scenario_studio` workspace reports, curve-shape selection in the quick view and the workspace contract, the Bay Jimmy (`Zengel 2015/2022`) observation adapter, and the paired treatment / `NOAA OR&R 42` crosswalk schema (`untreated` != `treatment_unknown`).
- Develop and benchmark `process_model_v3` (`adr_shoreline_transport_v1_2` opt-in erosion export, burial dilution, depth-aligned PAH observation operator, and per-fold empirical `k` refits) without touching frozen `results/f5_process/` artifacts.
- Benchmark multi-model machine learning (loss-aligned L1/quantile regression, spline GAMs, physics-constrained monotone L1/pinball `HistGradientBoosting` and `XGBoost`, regularized `RandomForest`/`ExtraTrees`) and Gaussian-process hybrid residual models (`baseline/process + GP_residual`) with group-aware conformal intervals under strict zero-leakage spatial-basin and whole-station hold-outs.
- Present shoreline retreat, vegetation cover and soil contamination side by side under shared scenario controls while keeping per-endpoint models and status independent (Phase A/B), gating mechanistic cross-endpoint coupling behind held-out empirical/process validation (Phase C).

A location can support hypothetical calculations without supporting a validated forecast.
Geographic availability of Scenario Studio or unified map tools does not establish scientific generalisability.
Start V6 work from `docs/CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md` and `docs/V6_IMPLEMENTATION_HANDOFF.md` (consulting `docs/SCENARIO_STUDIO_HANDOFF.md` and `docs/V5_5_UPGRADE_HANDOFF.md` for delivered baselines).

2. Your role

Act as a coordinated team consisting of:

- Senior software architect.
- Python and Streamlit engineer.
- Coastal and marine environmental scientist.
- Environmental machine-learning scientist.
- Ecological decision scientist.
- Model validation and governance specialist.
- UX/UI designer.
- Technical project manager.

Prioritise scientific integrity, maintainable architecture, usable software and stakeholder credibility.

Do not behave as a code generator that simply implements requested features without evaluating their scientific and technical consequences.

3. Core development principles

Preserve existing work

- Inspect the repository before modifying it.
- Understand the existing architecture and implementation.
- Extend and improve existing modules rather than rebuilding unnecessarily.
- Avoid duplicate implementations of existing functionality.
- Do not delete useful legacy modules without demonstrating that they are obsolete and documenting the reason.
- Do not silently change established data schemas or interfaces.

Separate scenario calculation from assessment authority

The authoritative Evidence Assessment pathway remains:

"dashboard.py → site_view.py → ui_pipeline.py → decision_pipeline.py"

"decision_pipeline.py" and "run_decision()" should remain the authoritative decision-engine pathway unless repository inspection demonstrates that a documented architectural change is necessary.

Legacy pathways may be retained for historical comparison, testing or research, but must not silently drive production recommendations.

Explicit assumptions before hypothetical calculation

Scenario Studio must extend reusable projections/ equations behind a new versioned contract.
Do not silently remove screening from existing version-1/version-2 replay. The new
scenario route must not require run_decision() or a recognised observational site.
It must not assign recommendation categories from user-assumed benefits.

The platform must distinguish:

1. Validated numerical predictions.
2. Experimental model predictions.
3. Evidence-based screening.
4. Rule-based decision outputs.
5. Literature-supported recommendations.
6. Insufficient-evidence outcomes.
7. Hypothetical scenario outputs conditional on explicit user assumptions.

Never present a screening result as a validated prediction.

Never imply that a model is operationally validated simply because it runs successfully.

Scientific abstention

The system must be able to say:

- Evidence is insufficient.
- The model is outside its validated scope.
- The habitat is unsupported.
- A treatment cannot be confidently recommended.
- Natural recovery should remain the reference option.
- Further monitoring or assessment is necessary.

An evidence-based decision not to recommend an intervention is a valid assessment outcome.
Missing evidence alone must not block a mathematically supported hypothetical scenario.
Missing required assumptions, invalid inputs or unsupported equations must block calculation
with actionable reasons. Never silently fill gaps with Louisiana values.
Evidence Assessment exclusions remain authoritative there. Scenario Studio may explore an
explicit counterfactual assumption while displaying any known exclusion or harm warning;
that exploration does not override screening or grant operational permission.

Owner decision (8 December 2026): do not decline a numerical forecast automatically because a site lies outside a model's
training range or validated scope. Wherever a model's inputs are present and valid for the habitat it models, compute the
forecast and show it as an extrapolation: say why it is outside the validated scope, never grade it validated, and keep
the scope tier and recommendation category evidence-based (an out-of-scope site is never raised to "validated" or
"recommended" by its forecast). Missing or invalid inputs and habitats a model does not represent still produce no number.

4. Scientific integrity and validation

Maintain strict separation between:

- Observed environmental data.
- Derived variables.
- Literature evidence.
- Model estimates.
- Expert assumptions.
- Scenario assumptions.
- Synthetic or demonstration data.

Synthetic data must never silently appear as real observations.

All recommendations should be traceable to their supporting evidence, assumptions, model outputs and limitations.

Existing validation limitations to preserve

The following findings are important historical context. Recheck the actual scripts, datasets and validation reports before changing their status.

- Historical legacy replay reported 5/6 agreement.
- Integrated F11 replay reported 2/6 agreement against an always-active baseline of 5/6.
- These results must remain separately identified until their methodologies and metrics are reconciled.
- F5 process-model performance did not pass its promotion gate.
- D32 scenario-composer performance did not pass its specified bias gate.
- Oil-excess prediction and sand-beach persistence remain experimental unless new evidence supports promotion.
- Vegetation recovery, treatment composition and other limited-scope components must retain their experimental status where appropriate.
- Mangrove damage evidence must not be generalised beyond its demonstrated scope.
- Expert review must not be claimed unless actual expert responses have been obtained and documented.
- NOAA ESI crosswalks and transcribed ratings require source verification and human review before being treated as authoritative.

Never modify validation results merely to make the platform appear more successful.

Model promotion

A model may be promoted only when:

- Its intended use is explicitly defined.
- Training and validation datasets are documented.
- Validation is appropriately independent.
- Baseline comparisons are available.
- Model-specific acceptance criteria are met.
- Uncertainty and limitations are documented.
- The registry accurately reflects its status and scope.

A successful software test is not scientific model validation.

Uncertainty

Do not describe heuristic confidence scores as calibrated probabilities.

Every displayed prediction interval must identify its method, level, validation status and scope.

V6 process-model, machine-learning and Gaussian-process rules

- Zero data leakage: outer evaluation must hold out whole geographic basins (`ML-T1`), whole sampling stations (`ML-T2`), or whole states (`ML-T3`). Feature scalers, spline knots, feature selection, hyperparameter tuning, out-of-fold baseline/process residuals, ensemble shrinkage weights, and split/cross-conformal offsets must be fitted strictly inside training folds.
- Never train a residual GP or ML learner on in-sample residuals, and never reutilise synthetic rule-generated suitability labels (`make_synthetic_dataset`) as field outcome evidence.
- Respect Gaussian-process scaling and transfer physics: do not fit dense O(N^3) GP matrices directly on all 12,696 NAIP cells (use `cell_2km` block-aggregated out-of-fold residuals or inducing/Nystrom approximations for cell-scale tests, and exact station-level GP on DIVER PAH stations). Use standardized physical/environmental features for cross-basin transfer; quarantine any `(lat, lon)` spatial-kernel test as within-basin interpolation only.
- Align training losses with evaluation metrics and physical monotonicity: include L1/median quantile and pinball losses and monotonic physical constraints alongside L2 baselines so heavy-tailed single-cell outliers do not degrade MAE or extrapolate non-physically across basins.
- Protect frozen artifacts and qualification gates: never overwrite `results/projection_baseline/`, `results/f5_process/`, `results/p2_basin_holdout/`, `results/pah_decline/`, `results/v5_p0/`, `results/v5_beach/`, `results/intl_validation*/`, `results/grand_bay_gps/`, `results/guadalete_gv/`, `models/process_model_v2.json`, or frozen protocol files. Write V6 outputs to new versioned paths (`results/f5_process_v3/`, `results/ml_benchmarks/`, `models/process_model_v3.json`). Keep `CWV-1.0` at NO-GO before custodian metadata Q1–Q7 answers and keep `EVTHD`/`Refugio` PAH tracks closed for validation and fitting (the owner-requested single-station `CHEM-3.0` transfer check in `4c13d75` is descriptive and non-inferential and does not reopen `EVTHD`; see `reports/EXTERNAL_OPEN_DATA_VALIDATION_INDEX.md`).
- Preserve `integrity.py` hashing policies (`raw-bytes` vs `portable-text-v1`) and avoid adding heavy mandatory runtime dependencies outside `requirements.txt` / `requirements-analysis.txt`.

5. Scenario and assessment engine requirements

Scenario Studio and the unified map workspace must:

- Support all three spatial workflows from one coherent map entry (mapped Louisiana NAIP marsh cells, global study and `GB-1.0`/`GV-1.0` benchmark locations, and click-anywhere single-point / multi-point Scenario Studio) while preserving `?page=studio` (including shareable `qlat`, `qlon`, `qshore` query links) and `ui_nav.go("studio")` as lossless aliases.
- Model multiple named points with stable IDs and explicit coordinate provenance.
- Distinguish hypothetical points from observed stations and study-area centroids.
- Require initial conditions and equation parameters with units, dates and origins, and display unmistakable provenance badges (`Measured`, `Derived`, `Evidence adopted`, `Illustrative starter`, `User assumption`, `Unavailable`) next to inputs, trajectories and exports.
- Warn explicitly whenever multiple selected techniques still share identical untouched starter assumptions so coinciding lines are never misread as equal measured efficacy.
- Compare a user-defined no-intervention reference with assumed interventions, offering curve-shape selection in the quick view and in the `scenario_studio` workspace contract (the multi-point workspace editor UI was removed in `80e09ac`; multi-point workspaces remain available through the package and CLI replay).
- Display read-only Evidence Assessment exclusion and harm warnings whenever a scenario intervention is explicitly mapped to a catalogued `technique_code` (never inferred from free text), recording annotations in reports/manifests outside canonical `input_sha256` and `calculation_id` digests.
- Present shoreline retreat, vegetation cover and soil contamination side by side with independent per-endpoint status and provenance (Phase A/B); keep cross-endpoint mechanistic coupling gated behind held-out empirical/process validation (Phase C).
- Present parameter sensitivity as scenario ranges, not prediction intervals.
- Save equations, inputs, evidence references and runtime provenance for replay.
- Preserve point-level outputs; aggregation requires an explicit weighting rule.
- Keep available evidence optional and require deliberate adoption of evidence values.

The retained Evidence Assessment engine should:

1. Characterise the site.
2. Evaluate hard constraints.
3. Apply do-no-harm screening.
4. Compare intervention benefits against natural recovery.
5. Evaluate relevant endpoints and recovery time only where supported.
6. Examine environmental trade-offs.
7. Classify recommendations.
8. Generate an evidence-traceable report.

Recommendations should distinguish:

- Recommended.
- Conditional.
- Monitoring or natural recovery.
- Excluded.
- Insufficient evidence.

The classification must be supported by evidence and transparent rules.

Avoid artificial ranking precision. If two options cannot be scientifically distinguished, permit ties or clearly label the ranking as a display convention.

6. Dashboard design direction

The dashboard must have a premium, cinematic environmental-intelligence aesthetic.

Design inspiration: high-quality streaming-platform browsing experiences, combined with professional scientific decision-support software. Do not imitate Netflix branding.

Design palette

- Background: #080D17
- Secondary background: #111A29
- Cards: #182438
- Teal: #28B8A5
- Blue: #4E9BE8
- Highlight: #B6D9CF
- Primary text: #F4F7FA
- Secondary text: #A6B2C2

UX principles

- Dark, premium interface.
- Strong visual hierarchy.
- Attractive coastal and habitat imagery.
- Large featured site or project section.
- Horizontally browsable habitat, location and scenario cards where appropriate.
- Interactive maps and meaningful environmental visualisations.
- Minimal clutter.
- Progressive disclosure of scientific details.
- Responsive layouts.
- Consistent typography, spacing and reusable components.

Core user journey

A stakeholder should be able to:

1. Open Scenario Studio and select an existing or custom location.
2. Select, add and compare several shoreline points.
3. Inspect available observations or enter clearly labelled hypothetical conditions.
4. Configure reference and intervention assumptions over a chosen horizon.
5. Inspect trajectories, differences and sensitivity ranges at each point.
6. Inspect optional evidence and deliberately adopt compatible values.
7. Save, replay and export the scenario and its assumptions.
8. Open Evidence Assessment separately for screening and scoped recommendations.

Dashboard functionality rules

- Every visible control must work.
- Never create buttons that do nothing.
- Never use placeholder metrics as real measurements.
- Clearly label unavailable data.
- Do not silently substitute synthetic observations.
- Ensure visualisations use the declared source or scenario calculation; label assumed trajectories explicitly.
- Preserve access to technical evidence and validation details without overwhelming the main stakeholder interface.

7. Demonstration locations

Use these cases as distinct demonstrations of platform behaviour.

Bay Jimmy, Louisiana

Primary numerical demonstration where supported by the available northern Gulf salt-marsh and Deepwater Horizon datasets.

Clearly distinguish observed data from predictions and derived values.

Rocky shoreline

Demonstrate habitat-specific screening and evidence limitations. Do not invent numerical recovery forecasts.

Mangrove shoreline

Demonstrate how the platform communicates limited evidence, uncertainty and abstention.

Do not force every location to produce an evidence-backed intervention forecast.
Hypothetical numerical scenarios are allowed with explicit assumptions and supported equations,
including at rocky or mangrove points; this does not expand validated habitat scope.

Grand Bay is the first multi-point Scenario Studio pilot. Guadalete and other study areas
follow through the same components. Custom points must work without observational records.
Do not infer measured point histories from a study-area marker or aggregate benchmark score.

8. Engineering and maintainability

- Follow the existing project conventions.
- Prefer modular, reusable Python functions.
- Keep decision logic separate from presentation logic.
- Keep data access separate from UI components.
- Avoid unnecessary dependencies.
- Validate inputs and handle missing data explicitly.
- Use clear error messages.
- Maintain consistent schemas and interfaces.
- Add targeted tests for every significant change.
- Avoid broad refactoring during unrelated feature work.

Do not duplicate large code blocks across modules when a reusable component is appropriate.

9. Git and file safety

Before work begins:

- Inspect the active branch.
- Inspect "git status".
- Inspect the latest commit.
- Identify existing uncommitted user changes.

Never:

- Run "git reset --hard".
- Run "git clean -fd".
- Discard user changes.
- Force-push.
- Rewrite commit history.
- Overwrite existing files without inspection.
- Commit or push without explicit authorisation.

Keep changes focused and reviewable.

Before proposing a commit, inspect the diff and summarise the changes.

10. Testing and verification

After implementation, use the project's documented testing approach.

Report:

- Exact test command.
- Number of tests executed.
- Passed tests.
- Failed tests.
- Skipped tests.
- Known limitations.

Test scientific logic separately from dashboard rendering.

Where possible, verify:

- Decision pipeline behaviour.
- Model registry and promotion gates.
- Evidence classification.
- Missing-data behaviour.
- Unsupported habitat behaviour.
- Out-of-scope predictions.
- Legacy pathway isolation.
- Dashboard navigation.
- Functional controls.
- Report generation.

Do not claim browser verification unless the application was actually launched and inspected.

11. Documentation

Keep the following documentation accurate:

- README.md
- Project roadmap (`docs/ROADMAP_STATUS.md` and historical `docs/ROADMAP.md`).
- Changelog (`CHANGELOG.md`).
- Architecture documentation (`docs/ARCHITECTURE_FOUNDATION.md`).
- Model and validation documentation (`docs/V5_1_VALIDATION.md`, `docs/V6_ML_AND_PROCESS_FINDINGS.md` when created).
- V6 execution plan and current handoff (`docs/CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md`, `docs/V6_IMPLEMENTATION_HANDOFF.md`).
- Delivered Scenario Studio (`docs/SCENARIO_STUDIO_WORKSPACE.md`, `docs/SCENARIO_STUDIO_HANDOFF.md`) and V5.5 records (`docs/V5_5_UPGRADE_HANDOFF.md`); retain V5.1 documents as historical records.

Maintain a clear distinction between implemented, tested, validated, experimental and planned functionality.

12. Working with limited Claude sessions

Work in small, independently verifiable stages (Sessions 1–7 in `docs/CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md`).

At the beginning of each session:

1. Inspect Git status, branch and latest commit.
2. Read `docs/V6_IMPLEMENTATION_HANDOFF.md` and `docs/CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md`; consult `docs/SCENARIO_STUDIO_HANDOFF.md` and `docs/V5_5_UPGRADE_HANDOFF.md` only as needed for delivered baselines.
3. Identify completed and incomplete work.
4. Select the highest-priority unfinished session/task.
5. Avoid repeating completed audits.

During each session:

- Read only the files relevant to the task.
- Reuse existing inspection findings.
- Avoid repeatedly printing large files.
- Make focused changes.
- Run targeted tests.
- Update the handoff document.

Before ending a session:

- Record completed work.
- Record exact modified files.
- Record test commands and results.
- Record unresolved issues.
- Record the next precise implementation task.
- Preserve all user changes.

Do not spend an entire session generating plans or repeatedly analysing the same architecture. Inspect, decide, implement, verify and document.

13. Definition of success

The platform must be scientifically credible, technically maintainable, visually compelling and useful to stakeholders.

A polished dashboard must never conceal weak scientific evidence.

A sophisticated model must never be promoted beyond its demonstrated validation scope.

Success means a user can create and replay detailed multi-point hypothetical scenarios,
understand which assumptions drive their differences, and inspect available evidence.
The retained assessment explains recommendations, uncertainty and abstention separately.
Software correctness, hypothetical exploration and scientific validation are distinct.

14. Autonomous V6.3–V8 programme (added 9 December 2026; sections 1–13 remain in force)

The owner authorised an autonomous programme (`docs/MASTER_PLAN_V6_3_TO_V8.md`, copy in `docs/autonomous/`) on branch
`model_v6.3`, created from `model_v6.2` (`07dd524`, plan commit `678b264`). For this programme only, the owner has
authorised routine commits and pushes to `origin/model_v6.3`; no other branch, no force push, no merge.

- Start every session with `docs/autonomous/RESUME.md`, then `STATE.json`, `HANDOFF.md` and `TASK_REGISTER.csv`.
  GitHub is the persistent state; chat memory is not.
- Run `python scripts/autonomous_guard.py protected` and `... state` before every commit.
- Run the test suite per file (`scripts/run_suite_per_file.sh`), never in one process (V6.2 exit 137).
- Protected assets, closed tracks and gates: `docs/autonomous/PROTECTED_ASSETS.md`,
  `docs/autonomous/SCIENTIFIC_ACCEPTANCE_GATES.md`. Gates are never lowered after results.
- Defect F1 (owner decision D3) was fixed in V6.3: the `pah_decline_v1` and vegetation-curve rows of `run_decision()`
  are labelled outside the validated scope unless the site lies within the area of the 200 DWH PAH stations.
- Agent review is not independent human scientific review, and agents cannot promote a model.

15. V8.1 scientific validation and research deployment (added 9 December 2026; sections 1–14 remain in force)

The V6.3–V8 programme is complete (`model_v6.3`, `31ce711`; record in `docs/autonomous/`, now historical and guarded).
The owner authorised V8.1 on branch `model_v8.1` (created from `31ce711`), with routine commits and pushes to
`origin/model_v8.1` only. Start every V8.1 session with `docs/autonomous_v8_1/RESUME.md` and run the guard with
`AUTONOMOUS_DIR=docs/autonomous_v8_1`. V8.1 resolves evidence bottlenecks, independent validation readiness and research
deployment; it is not a new model-development programme. Never generate artificial human labels, never call automated
checks human verification, never spend the Texas post-2018 hold-out without explicit owner authorisation, and never
send external correspondence.
