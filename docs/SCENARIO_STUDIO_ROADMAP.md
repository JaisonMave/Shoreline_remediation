# Scenario Studio roadmap

Direction authorized 27 November 2026. Status: **delivered software on `model_v5_5` (Stages S1–S8.2 committed through `f4a65dc`)**.
Next planned upgrade: [V6 Unified Map, Process Model v3 & Multi-Model ML Plan](./CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md)
(active ledger: [V6_IMPLEMENTATION_HANDOFF.md](./V6_IMPLEMENTATION_HANDOFF.md)).
This document records the Scenario Studio architecture and acceptance gates; it does not announce an operationally validated forecast release or model promotion.
The implemented V5.5 baseline is [V5.5](./V5_5_UPGRADE_HANDOFF.md), and the S1–S8.2 session history is in
[Scenario Studio handoff](./SCENARIO_STUDIO_HANDOFF.md).

## 1. Product decision

Make hypothetical scenario creation the primary workflow. A user can select a location,
create several shoreline points, enter conditions and intervention assumptions, and inspect
detailed trajectories even when no observations exist. Evidence is available alongside the
scenario and can be deliberately adopted where compatible. Lack of evidence is not a gate
on hypothetical calculation. Missing required assumptions or unsupported mathematics is.

Retain Evidence Assessment as a separate workflow with its current screening, abstention,
model scope and recommendation authority. Neither workflow's outputs may be relabelled as
the other's. No existing benchmark is rescored and no historical validation result changes.

## 2. First usable milestone

At Grand Bay, open a detailed workspace, create at least three shoreline points, assign
individual initial conditions and retreat-rate assumptions, compare a no-intervention
reference with a temporary assumed rate change, and save/replay the complete workspace.
At least one point must work with no linked observations. A custom location outside the
study catalogue must support the same mathematical workflow. These are acceptance examples,
not fabricated measured stations or a claim that Grand Bay rates are transferable.

Start with retreat. Add vegetation and chemistry only after their own equation contracts pass.
Do not make every endpoint appear available before it is implemented.

## 3. Existing implementation to extend

| Existing component | Reuse opportunity | Boundary |
| --- | --- | --- |
| `projections/spec.py`, `catalogue.py`, `runner.py` | Parsing, provenance, execution and replay conventions | Current v1/v2 contracts include known-site and screening restrictions; preserve them |
| `projections/projection.py`, `whatif.py`, `cover.py`, `pah.py` | Pure equation kernels, explicit effect definitions and figures | Separate generic mathematics from Bay Jimmy observation loading and screening |
| `ui_intl_cases.py`, `benchmark_evidence.py` | Location navigation and optional benchmark context | Research locations are not automatically observed points or forecast-enabled sites |
| `site_view.py` and existing scenario components | Detailed plots, inputs, exports and progressive disclosure | Reuse presentation without copying the full Louisiana page per location |
| `provenance.py`, `integrity.py` | Runtime identity and named hashing policies | Address replay provenance gap F4 without changing old scenario IDs silently |

Inspect exact interfaces before implementation. Prefer small adapters and extracted pure
functions over a second copy of the scenario engine. The new workspace schema is separate
from model-registry status. Preserve old files and exports without silent migrations.

## 4. Planned architecture

Scenario Studio UI -> workspace validation -> scenario runner -> pure endpoint equations
-> point outputs/comparison -> replay and report exports.

Optional evidence adapters -> explicit user adoption -> attributed scenario inputs.
Evidence availability does not control scenario navigation or execution.

Evidence Assessment remains:
`dashboard.py -> site_view.py -> ui_pipeline.py -> decision_pipeline.run_decision()`.

The scenario runner must not call the assessment engine as a prerequisite. Existing v1/v2
assessment-linked scenarios retain their original screening behavior. Known exclusions or
harm warnings can appear as evidence annotations in the new workflow, never as implied
permission to intervene. Hypothetical benefits cannot generate recommendation categories.
No spatial coupling, hydrodynamics or ecological interactions are assumed between points.
Such models would require a separate explicit extension.

## 5. Workspace contract to implement in S1

Implemented in S1 as `shoreline-scenario-workspace/1`; see [SCENARIO_STUDIO_WORKSPACE.md](./SCENARIO_STUDIO_WORKSPACE.md).

- Workspace: stable ID, title, description, schema version and location ID.
- Location: name, coordinate reference (initially WGS84), bounding context and source.
- Point: stable ID, name, coordinates, habitat, observed/custom status, coordinate provenance
  and optional station/transect links. A centroid is not a station. IDs survive rename/reorder.
- Input: value, unit, origin, source reference where applicable, date/support, and missing reason.
  Separate observations, derived values, evidence-adopted assumptions, user assumptions and
  labelled demonstration fixtures. Adopting evidence never converts it into a local observation.
- Scenario: stable ID, point selection, endpoint/equation version, initial state/time, horizon,
  cadence, reference parameters, intervention schedule/effects and optional parameter ranges.
- Output: point/scenario/endpoint IDs, timestamps, values, units, input origins, equation version,
  calculation status and explicit hypothetical label. Do not insert recommendation fields.
- Export: canonical inputs, code revision and relevant tree status, dependency/equation versions,
  used-source digests with named policies, output identity and reproducible run IDs.

Keep canonical input identity separate from runtime provenance. Missing is never zero.
Validate finite numbers, coordinates, date ordering, units, duplicate IDs and references.
Reject incompatible replay versions clearly. Define import limits and validate content; do not
allow imports to execute code or fetch arbitrary paths/URLs. No cloud persistence is required
for the first milestone: downloadable/importable workspace JSON is sufficient.

## 6. Equation and interpretation rules

- Retreat: explicit sign convention; integrate piecewise rates over elapsed time. Record whether
  negative rates represent assumed advance. Initial offset and rate are supplied or adopted.
- Intervention: signed change over defined dates; zero effect reproduces the reference exactly.
  Support one intervention per endpoint initially; reject overlapping schedules until composition
  is specified. Never infer an intervention effect from a treatment name.
- Vegetation: choose and document bounded behavior (0-100 percent), time units and endpoint
  semantics before implementation. No silent clipping that conceals invalid parameters.
- Chemistry: define analyte, matrix, units, depth if relevant, initial concentration, background
  and decay assumptions. Existing soil tPAH semantics cannot become generic contaminant efficacy.
- Reference: label 'user-defined no-intervention reference'; it is not measured natural recovery
  unless linked to observations with matching scope. A default flat reference is an assumption.
- Sensitivity: parameter envelopes are scenario ranges, not confidence/prediction intervals.
  Do not assign probability distributions without explicit justification and provenance.
- No implicit cross-endpoint effects. Equal point weighting is a display choice, not independence
  or an area-weighted regional estimate; point-level results are always accessible.

## 7. Implementation stages and acceptance gates

S1 (workspace contract), S2 (multi-point retreat calculation), S3 (Scenario Studio page), S4 (optional evidence
and deliberate adoption: Grand Bay adoptable, Guadalete and international cases context only), S5 (hypothetical
vegetation-cover and soil-concentration scenarios) and S6 (one-input-at-a-time sensitivity, compatible comparisons,
opt-in weighted summaries, HTML report, analysis export/import/replay) are **implemented and tested**, browser-checked
at 1440 and 390 px ([SCENARIO_STUDIO_WORKSPACE.md](./SCENARIO_STUDIO_WORKSPACE.md)). S7 (command-line replay into a
run folder, verification against browser downloads, consolidated S3-S6 journey) is **implemented and browser-verified**;
S8 (owner request, 28 Nov 2026: a quick view where any clicked map point gets a scenario, with the habitat-level
screening shown beside it) is **implemented and browser-checked**. The upgrade awaits owner review. Still deferred: the Bay Jimmy observation adapter and Evidence Assessment
exclusion and harm annotations. Evidence Assessment is otherwise the unchanged V5.5 baseline. Execute small stages; update the handoff after each.

| Stage | Deliverable | Acceptance gate |
| --- | --- | --- |
| S1 Contract and compatibility | Versioned location/point/workspace contract, validation, import/export and labelled fixtures | Round-trip custom locations with no observations; stable IDs; reject invalid units/dates/references; existing v1/v2 replay and IDs unchanged |
| S2 Generic retreat calculation | Pure multi-point runner using reusable equation kernels; reference plus one assumed intervention | Hand-calculated fixtures; zero-effect equality; cadence-independent endpoints; no assessment dependency; no evidence required; invalid input yields actionable errors |
| S3 First detailed workspace | Scenario Studio entry, Grand Bay pilot and custom location; map/list point selection, editing, plots, comparison and workspace download/import | Three points with distinct assumptions; observation-free point works; no stale point/scenario state; save/reload/replay equivalent; desktop/mobile inspection |
| S4 Optional evidence and other locations | Adapters for available Grand Bay/Guadalete/international context and deliberate input adoption | Missing evidence never blocks S2 calculations; incompatible units/feature/support rejected; station/centroid distinction; sources retained after adoption; no frozen IV tables edited |
| S5 Vegetation and soil chemistry | Explicit equation contracts and reuse of suitable cover/PAH kernels | Bounded/physical-domain checks; zero effect; endpoint-specific units; hand-calculated fixtures; no unsupported cross-endpoint inference |
| S6 Sensitivity and comparisons | Parameter ranges, per-point differences, explicit aggregation and detailed export report | Ranges labelled hypothetical; point weights disclosed; ties preserved; missing points reported; no probability or treatment ranking implied |
| S7 Integration and release review | Complete journey, provenance/replay hardening, compatibility regression, documentation | Browser journeys at 1440 and 390 px; downloaded workspace CLI replay; legacy assessment baseline preserved; full suite reported; owner review before release |
| S8 Quick view (click any point) | Click-anywhere map; one-point workspace of three processes from labelled starter assumptions; Evidence Assessment habitat-level screening beside it | Any coordinate builds a valid workspace; every value `user_assumption` with its starter note; no cover on unvegetated shores and no retreat-rate starter on rocky shores; trajectories never feed the screening; CLI replay identical; browser check at 1440 and 390 px |

Dependencies: S1 -> S2 -> S3 -> S4 -> S5 -> S6 -> S7 -> S8. The first usable retreat milestone
is S3; ship no claim that S4-S7 are complete at that point. Review scope after S3 rather
than expanding into transport/process-model development.

## 8. Location rollout

Grand Bay first: use existing site identities only where their provenance is available;
start with user-created points if source coordinates cannot be packaged. Link benchmark
summaries as context without converting summary errors into assumed retreat rates.
Guadalete next: mapped-edge evidence remains distinct from physical shoreline observations.
Ram Island, Wild Harbor, Ile Grande and Taean then use the same workspace and optional adapters.
Custom locations and rocky/mangrove points support explicit mathematics where implemented,
without numerical defaults borrowed from Louisiana or claims of habitat validation.
Evidence Assessment retains its existing unsupported-habitat outcomes.

## 9. Verification and protected work

Use targeted tests per stage, then the full documented regression suite at integration or
when shared behavior changes. Test scientific assessment logic separately from hypothetical
mathematics and UI. Existing suite command:
`python -m pytest -q tests --tb=line -p no:cacheprovider -rs`.

Keep `results/`, scientific protocols/freezes, source data and model-registry statuses intact.
Do not overwrite the frozen projection baseline. Compare recommendation/evidence payloads
under the existing narrowly scoped provenance-field exception; do not ignore entire reports.
Preserve hash policies. Software tests demonstrate implementation behavior, not field validity.
Use explicit synthetic fixtures only in tests or clearly labelled demonstration workspaces.

## 10. Deferred and independent work

CWV qualification and its unsent request, NOAA source verification, expert review and operational
tolerances remain in the [V5.5 open-task register](./V5_5_UPGRADE_HANDOFF.md#open-task-register).
They do not block hypothetical Scenario Studio development. They still block the corresponding
scientific claims. No new threshold can be called prespecified for already-seen GB/GV results.
Deferred: hydrodynamic transport, automatic optimal-treatment recommendations, cross-location
model training, cloud accounts/collaboration and causal treatment-effect estimation.

## 11. Next-session instruction

Implement S1 only. Inspect existing spec/runner and replay tests, finalize the new contract,
add serialization/validation plus focused tests, preserve v1/v2 semantics, and record exact
files/commands/results in the handoff. Do not start with a dashboard redesign. No commit,
push, external message, raw-data download or model promotion is authorized by this roadmap.
