# Scenario Studio workspace contract: `shoreline-scenario-workspace/1`

> **Update (4 December 2026, `80e09ac`):** the multi-point workspace editor UI described in the Stage S3 and later page
> sections below was removed from the dashboard. Scenario Studio now shows only the click-anywhere quick view. This
> contract, the `scenario_studio` package (including its editor operations, analysis and report) and the command-line
> replay of multi-point workspaces are unchanged. The browser checks below describe the UI as it was then.

Status (27 November 2026), all software, none of it scientific validation of any value:

- **Stage S1:** the workspace contract is implemented and tested.
- **Stage S2:** the multi-point retreat calculation is implemented and tested.
- **Stage S3:** the Scenario Studio dashboard page is implemented, tested with AppTest and checked in a real browser
  (headless Chromium) at 1440×900 and 390×844. See [Scenario Studio page](#scenario-studio-page-stage-s3).
- **Stage S4:** optional evidence adapters and deliberate adoption are implemented, tested and browser-checked at both
  widths. Grand Bay records can be adopted; Guadalete and the international cases are context only. See
  [Optional evidence and adoption](#optional-evidence-and-adoption-stage-s4).
- **Stage S5:** hypothetical vegetation-cover and soil-concentration scenarios are implemented, tested and
  browser-checked at both widths. See [Vegetation cover and soil concentration](#vegetation-cover-and-soil-concentration-stage-s5).
- **Stage S6:** one-input-at-a-time sensitivity, compatible comparisons, opt-in weighted summaries, a standalone HTML report
  and analysis export/import/replay are implemented, tested and browser-checked at both widths. See
  [Sensitivity, comparisons, summaries and report](#sensitivity-comparisons-summaries-and-report-stage-s6).
- **Stage S7:** a command-line replay (`python -m src.shoreline_remediation.scenario_studio`), a run-folder contract and
  verification against browser downloads are implemented and tested. The consolidated S3-S6 journey was browser-checked
  at both widths, and the actual browser downloads were replayed and verified. See
  [Command line, run folder and verification](#command-line-run-folder-and-verification-stage-s7).
- **V6 Session 2:** input provenance badges, an identical-starter banner, a workspace curve-shape selector and read-only
  Evidence Assessment exclusion/harm annotations for an optional, explicitly chosen `technique_code` (outside every
  identity). See [Provenance badges and screening annotations](#provenance-badges-and-screening-annotations-v6-session-2).
- **V6 Session 3:** a read-only Bay Jimmy (Zengel 2015/2022) plot-group adapter with spatial-support and
  analyte/depth gates; records are adopted one input at a time. See
  [Bay Jimmy plot-group records](#bay-jimmy-plot-group-records-v6-session-3).
- **Not yet built:** site-specific (point-level or season-specific) Evidence Assessment screening. See the
  [roadmap](./SCENARIO_STUDIO_ROADMAP.md).

Code: `src/shoreline_remediation/scenario_studio/` (`workspace.py`, `equations.py`, `retreat.py`, `editor.py`,
`evidence.py`, `cover.py`, `concentration.py`, for S6 `analysis.py`, `sensitivity.py`, `compare.py`, `report.py`, and for S7
`replay.py` and `__main__.py`) and `src/shoreline_remediation/ui_scenario_studio.py`.
Tests: `tests/test_scenario_workspace.py` (S1), `tests/test_scenario_retreat.py` (S2), `tests/test_scenario_editor.py`
and `tests/test_scenario_studio_ui.py` (S3-S5 page), `tests/test_scenario_evidence.py` (S4) and
`tests/test_scenario_endpoints.py` (S5), `tests/test_scenario_sensitivity.py` (S6), `tests/test_scenario_cli.py` (S7) and
`tests/test_scenario_screening.py` (V6 Session 2).
Fixtures: `examples/scenario_studio/` (labelled demonstrations).

## Why a separate package and schema

- The research projection specs (`shoreline-projection-spec/1` and `/2`) are tied to a known site, plot groups,
  evidence citations and, for version 2, live re-screening. They are unchanged, and so are their run IDs.
- `projections/runner.py` hashes every module in `projections/` into `code_sha256`. A new module there would change
  the code hash recorded by every v1/v2 run, so the workspace lives in its own package.
- The workspace imports only `projections.catalogue` (shared endpoint names and cadences) and `projections.spec.Unsupported`
  (the structured "not available" outcome). It never imports the assessment pathway, screening, inventory, Streamlit
  or dashboard modules. It needs no observational site and carries no recommendation fields.

## Document structure

| Object | Fields |
| --- | --- |
| Workspace | `schema_version`, `workspace_id`, `title`, `description`, `demonstration`, `location`, `points`, `scenarios`, `evidence_refs` (optional) |
| Location | `location_id`, `name`, `origin` (`existing_study` or `custom`), `study_ref` (existing study only), `crs` (`EPSG:4326`), `context` {`lat`, `lon`, `kind`}, optional `bbox` [west, south, east, north], `description` |
| Point | `point_id`, `name`, `lat`, `lon`, `habitat`, `designation`, `coordinate_provenance` {`method`, `source_ref`, `note`}, `station_id`, `transect_id`, `note` |
| Scenario | `scenario_id`, `name`, `point_ids`, `endpoint`, `equation`, `start_date`, `end_date`, `cadence`, `initial_conditions`, `reference` {`parameters`}, optional `intervention`, `evidence_refs`, `description` |
| Intervention | `intervention_id`, `name`, `start_date`, `end_date`, `basis` (required text), `parameters`, optional `technique_code` (V6 Session 2; annotation only, outside every identity) |
| Input | `value` (number or null), `unit`, `origin`, `source_ref`, `as_of`, `support`, `missing_reason`, `note` |
| Evidence reference | `ref_id`, `kind` (`projection_evidence`, `study_location`, `citation`), `target`, `citation`, `locator`, `url` |

Per-point inputs are keyed `{point_id: {parameter: Input}}` and must cover exactly the scenario's `point_ids`.
Nothing is filled in for an absent point or parameter.

The reference is always the **user-defined no-intervention reference**. It is not measured natural recovery.
One intervention per scenario is supported. Its effect is always an assumption (`user_assumption`,
`evidence_adopted` or `demonstration_fixture`), and the treatment name never implies an effect.

## Origins, designations and coordinate provenance

| Origin | Meaning and rule |
| --- | --- |
| `observed` | Measured at this point. Allowed only at an `observed_station` point. Needs `source_ref` and `as_of`. |
| `derived` | Calculated from cited observations. Needs `source_ref`. |
| `evidence_adopted` | Deliberately adopted from cited evidence elsewhere. Still an assumption here, never a local observation. Needs `source_ref`. |
| `user_assumption` | Entered by the user. `source_ref` optional. |
| `demonstration_fixture` | Synthetic. Allowed only when the workspace has `demonstration: true`. |

| Designation | Allowed coordinate methods | Station/transect |
| --- | --- | --- |
| `hypothetical` | `user_placed`, `evidence_adopted` | none |
| `study_context` | `study_area_centroid`, `evidence_adopted` | transect optional |
| `observed_station` | `station_record` | `station_id` required |

A study-area centroid can never be designated as a sampling station. An `existing_study` location may use
`context.kind: study_area_centroid` only when it matches the catalogued study point (GB-1.0, GV-1.0 or the
international case table) within 1e-4 degrees. Every `source_ref` must name an entry in the workspace's `evidence_refs`.

## Equation contract: `retreat_piecewise_rate/1` (endpoint `cumulative_shoreline_retreat`)

| Parameter | Role | Unit |
| --- | --- | --- |
| `initial_cumulative_retreat` | initial condition at `start_date` | m |
| `retreat_rate` | reference | m/yr |
| `rate_change` | intervention | m/yr |

`reference(t) = R0 + r(t - t0)`; `intervention(t) = reference(t) + d * max(0, min(t, e) - max(s, t0))`, in calendar
decimal years. Positive values mean landward retreat. A negative rate or treated rate is an assumed seaward advance and
is reported as a readiness note. `rate_change` 0 reproduces the reference exactly (tested in S2).
No unit conversion is done. `total_vegetation_cover` and `soil_tpah` are recognised as **planned** (S5): a well-formed
request is valid input and reports `endpoint_not_implemented`, not an input error.

## Validation outcomes

- `WorkspaceError`: lists every problem as (field path, actionable message). This covers unknown fields, duplicate IDs,
  unknown point, evidence or study references, missing required fields or parameters, non-finite numbers, invalid
  coordinates, CRS or bbox, points outside the bbox, invalid dates or ordering, horizons over 100 years, incompatible
  units, unknown origins, contradictory origins, unsupported schema or equation versions, and limits.
- `readiness()` runs per scenario on a valid document. `inputs_complete` means every contract input is stated; it does not
  mean a calculation ran. `missing_inputs` lists null values with their reasons, and they are never treated as zero.
  `endpoint_not_implemented` carries a `projections.spec.Unsupported`.

## Identity and provenance

- `input_identity()`: `input_sha256` and `input_id` (first 16 hex characters) of the calculation-relevant inputs under policy
  `scenario-workspace-input-identity/1`. The hash uses canonical JSON (sorted keys, compact, ASCII). Collections are
  ordered by stable ID. Display text (title, descriptions, names, notes) is excluded, so renaming or reordering does
  not change it. Integers are stored as floats, so `0` and `0.0` are one value. `null` and `0.0` are different.
- `document_sha256`: SHA-256 of the deterministic serialisation (`dumps`). Any edit changes it.
- `point_input_sha256()`: one point's inputs across the scenarios that select it.
- `export_record()` (`shoreline-scenario-workspace-export/1`) keeps `workspace`, `identity` and `runtime_provenance`
  (Python version, export time, Git commit and working-tree state from `provenance.py`) in separate blocks. On import,
  the recorded identity is only compared, and runtime provenance is never used as input.

## Import safety and limits

`parse_text()` accepts UTF-8 JSON only (a leading BOM is allowed). It rejects:

- files over 1,000,000 bytes, more than 50 points, 25 scenarios or 100 evidence references;
- short text over 500 characters and long text over 5,000 characters;
- dates outside 1900-01-01 to 2300-12-31;
- duplicate JSON keys, NaN or Infinity, excessive nesting, control characters and unknown fields (including attempts to
  set application configuration);
- IDs that do not match `[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}`.

URLs must be http(s), and locators must not be absolute or parent-relative paths. Both are inert text and are never
fetched or opened. Nothing in a workspace is executed. The only files read during import are the repository's own
catalogue tables (habitat table and study-location catalogues).

## Retreat calculation (Stage S2): `scenario_studio.retreat`

`run(workspace, scenario_ids=None)` accepts a `Workspace`, a dict or JSON text. It returns a `WorkspaceRun`.

**Validation and execution**
- The input is always re-validated through `from_dict`, so an object built by hand cannot bypass the contract. The
  supplied object is never modified.
- An invalid workspace or request (`scenario_ids` not a non-empty list of strings) raises `WorkspaceError`, and nothing
  is calculated.
- Otherwise execution is **per scenario**. Every requested ID (duplicates collapse) gets exactly one `ScenarioResult`,
  ordered by `scenario_id`.

| Status | Meaning | Rows |
| --- | --- | --- |
| `calculated` | every selected point calculated | all |
| `missing_inputs` | a required input is null; `reasons` names point, parameter, unit and missing_reason | none |
| `endpoint_not_implemented` | planned endpoint (vegetation, chemistry); carries `Unsupported` | none |
| `unknown_scenario` | requested ID not in the workspace | none |
| `calculation_error` | a computed value was not finite (overflow); `reasons` names the point and date | none |

A scenario never returns partial rows. A failing scenario does not affect the others.

**Formula and conventions.** With `R0` (m), `r` (m/yr), optional `d` (m/yr) over `[s, e)` and start `t0`:

    reference(t)    = R0 + r * (t - t0)
    intervention(t) = reference(t) + d * max(0, min(t, e) - max(s, t0))

- **Time:** time is in calendar decimal years, `year + day_of_year / days_in_year`, computed by
  `recovery_trajectories.decimal_year`. A day is 1/366 year in a leap year and 1/365 otherwise. From 1 January to the
  next 1 January is exactly 1.0 year, whether or not the year is a leap year.
- **Event boundaries:** values are continuous at `s` and `e`. The difference accumulated by `e` is kept afterwards, and
  the reference rate resumes. `rate_in_effect` is the rate over the interval ending at the row date, so `r + d` applies
  when `s < date <= e`. On the start row, `rate_in_effect` is `null`.
- **Integration:** values are integrated at the actual boundaries with the unchanged kernel
  `projections.projection.additional_retreat`.
- **Signs:** nothing is clipped. Negative rates and treated rates are assumed advance and are noted.
- **Non-finite values:** any non-finite value gives `calculation_error`.

**Reuse and its limits.** `projection.additional_retreat`, `projection.sample_dates` and `decimal_year` are reused
directly, and `projections/` is unchanged. `whatif.two_arms` is not reused for three reasons:

- it anchors on a Bay Jimmy observation;
- it is called after live screening;
- it refuses negative treated rates. That refusal is a rule of the v2 what-if, not of this contract.

**Output grid.** The grid contains:

- the start date;
- regular cadence dates strictly inside the horizon (the first day of each month, of January/April/July/October, or of
  January);
- the intervention start and end dates when they are strictly inside the horizon;
- the end date.

Values depend only on the date, so monthly, quarterly and annual runs agree exactly at shared dates and at the end.

**Output rows** (`retreat.COLUMNS`) give one row per scenario, point, date and arm, ordered by `point_id`, then date,
then `reference` before `intervention`. Input list order is ignored.

- **Identity:** `workspace_id`, `scenario_id`, `point_id`, `calculation_id`, `point_input_sha256`.
- **Time and endpoint:** `date`, `decimal_year`, `years_since_start`, `endpoint`, `unit`, `equation`.
- **Arm:** `arm` is `reference` (the user-defined no-intervention reference) or `intervention`.
- **Values:** `value`; `difference_from_reference` (`0.0` on the reference arm when an intervention exists, otherwise
  `null`; `-0.0` is exported as `0.0`).
- **Rates and labels:** `rate_in_effect`, `intervention_in_effect`, `sample` (`start`, `end`, `intervention_start`,
  `intervention_end`, `regular`) and `status_label` (the hypothetical label).

Rows carry no display names, so a renamed point cannot leave a stale name in an export. Names are joined from the
current workspace at display time.

`ScenarioResult.inputs` keeps every input's value, unit, origin, source_ref, as_of, support and missing_reason per
point and role. `notes` carries the scope note, the reference label, assumed-advance notes and the
assumption-not-measured note. No recommendation, probability, confidence or validation field exists.

**Identity.**
- `calculation_id` is the first 16 hex characters of SHA-256 over the following, under policy
  `scenario-studio-calculation-identity/1`:
  - runner `scenario-studio-retreat-runner/1`;
  - the equation version;
  - `workspace.scenario_input_sha256`, which covers the scenario, its selected points and the evidence references they
    cite.
- Renaming or reordering does not change it. Changing an input does.
- `export_filename()` uses IDs only, so different inputs never share a file name.
- `result_record()` (`shoreline-scenario-calculation/1`) keeps the workspace identity, per-scenario results and
  `runtime_provenance` in separate blocks. `csv_text()` writes one scenario at `%.6f`.

**Worked example** (Grand Bay demonstration fixture, point `gb-pt-west`). The inputs are `R0 = 0 m` and
`r = 2.5 m/yr` from 2026-01-01 to 2036-01-01, with `d = -1.0 m/yr` from 2027-01-01 to 2030-01-01.

| Date | Elapsed (yr) | Reference (m) | Effect overlap (yr) | Intervention (m) | Difference (m) |
| --- | --- | --- | --- | --- | --- |
| 2026-01-01 | 0 | 0.0 | 0 | 0.0 | 0.0 |
| 2028-01-01 | 2 | 5.0 | 1 | 4.0 | -1.0 |
| 2030-01-01 | 4 | 10.0 | 3 | 7.0 | -3.0 |
| 2036-01-01 | 10 | 25.0 | 3 | 22.0 | -3.0 |

Leap-year check: from 2024-01-01 to 2024-03-01 is 60/366 year, so `r = 366 m/yr` gives 60.0 m. These numbers are
arithmetic on illustrative assumptions, not Grand Bay measurements.

## Scenario Studio page (Stage S3)

Until V6 Session 1 the page was the `studio` entry in the navigation, labelled "Scenario Studio" (`?page=studio`). It is
now the **Any shoreline point (Scenario Studio)** mode of the **Map & Studio** page (`landing`, mode key `home_view`).
`studio` remains a lossless alias: `?page=studio` (with or without `qlat`/`qlon`/`qshore`) and `ui_nav.go("studio")` open
the map page in this mode, and the address bar keeps `?page=studio` while the mode is shown. The id `studio` was chosen
because "scenario" already names the legacy research screening (`ui_scenario.py`) and the Bay Jimmy future-scenarios
panel. Evidence Assessment (`site`) and every other page are unchanged; a button on the page opens Evidence Assessment.
Since V6.1 the *Mapped Louisiana marsh* and *Study & benchmark locations* modes are one **Comprehensive map**. Its
point panels have an **Open in Scenario Studio** button that opens the quick view at the point. That view uses salt
marsh, with HT-1.0 as the reference retreat rate. The removed workspace editor's study-location hand-off no longer exists.
The quick request's `model_reference` field (V6.1) saves a model forecast as a *Derived* reference input with a `citation`
evidence reference. A user value for the same input wins.

**Layers.**
- `scenario_studio/editor.py` holds every edit as a pure function on a draft workspace dict, with no Streamlit. It covers
  creating, adding, renaming, moving and removing points, variants, interventions, inputs, guidance and transactional
  import.
- `ui_scenario_studio.py` only renders and keeps session state.
- `retreat.run` is the only calculation. Nothing on the page calls `run_decision()` or any screening.

**What a user can do.**
- **Start:** open the labelled Grand Bay demonstration, create a custom location (name and WGS84 coordinates), or import
  a workspace JSON.
- **Points:** add points by coordinates, select them in the list or on the pydeck map, and rename, move or change the
  habitat of each one. Point IDs never change. A point can be removed; its inputs are removed from every scenario, and
  the page names the scenarios affected.
- **Inputs:** enter the initial offset, reference rate and, with an intervention, the rate change, each with its origin
  (user assumption, adopted from a cited reference, or a demonstration value in a demonstration workspace). A value can
  be marked "not entered" with a reason.
- **Scenarios:** add variants (a copy of the current assumptions) or empty scenarios, and set dates, output interval,
  point selection and one intervention (name, dates, basis).
- **Results:** calculate every scenario. The page shows a status row for each scenario and a point-level end-of-horizon
  table with no totals. For one chosen point and scenario it shows a trajectory chart of both arms with the intervention
  period shaded, plus metrics and the assumptions behind them.
- **Downloads and replay:** download the results CSV, the result manifest (`result_record`) and the exact workspace
  snapshot the results came from. Re-import that snapshot and recalculate, then upload the manifest; the page reports
  whether rows and calculation IDs match (`retreat.compare_record`).

**State rules.**
- Widget keys combine a workspace generation counter with stable IDs. Opening, creating or importing a workspace
  increments the counter and clears the old widgets. Removing a point purges its widget keys.
- Results are stored with their input identity. When current inputs differ, the results are hidden and a "Results are
  out of date" notice appears. Downloads of the earlier snapshot remain available and are labelled as such.
- Renaming never invalidates results, because names are joined from the current workspace.
- An invalid import shows the validator's problems and leaves the workspace unchanged.
- New points and new scenarios start with every input not entered, never zero, and nothing is borrowed from Louisiana
  or Grand Bay.
- No UI control can make a point an observed station.

**Not on the page.** The page has no endpoint choice: vegetation and chemistry are shown as planned (S5), and an imported
scenario with a planned endpoint is reported as "Endpoint not implemented". There are no sensitivity ranges and no
aggregation across points. Workspaces are held only in the browser session; download the JSON to keep one.

## Optional evidence and adoption (Stage S4)

Evidence is optional. A location without an adapter, or a missing, malformed or inconsistent artifact, gives an
ordinary "none" or "unavailable" state with its reason. It never blocks a calculation.

**Adapters** (`scenario_studio/evidence.py`). The adapters are read-only, with no Streamlit, editing or calculation. They
read committed lightweight artifacts only, never raw geometry or observation archives, and never a path or URL taken
from an imported workspace.

| Location | Status | What is offered |
| --- | --- | --- |
| Grand Bay (`BENCH-GRANDBAY-GB1`, adapter `grand-bay-gb1/1`) | available | 996 rate records and 155 transect-anchor coordinates, plus context |
| Guadalete (`BENCH-GUADALETE-GV1`) | context only | The GV-1.0 claim, method and limits. Map-edition stability is never offered as a physical rate |
| International cases (`LOCAL-…`, `INTL-…`) | context only | The published case summary and its approximate study-area location |
| Custom locations | none | Nothing; none is needed |

**Grand Bay rate records.** These come from `results/grand_bay_gps/pairs.csv`, the identical set, column
`C_rate_m_per_yr` (GB-1.0 rule C, local calibration).

- **One candidate per (site, cutoff, target):** `gb1-rate:<site>:<cutoff>:<target>`. A pair's transects are those with
  positions at both the cutoff and the target, so one cutoff can give different rates for different targets (116 of
  164 site-cutoffs do). Records are never flattened into a site default, and none is preselected or preferred.
- **Method:** the least-squares slope through the origin of the pair's per-transect positions against elapsed time. It
  uses surveys from the site's origin to the cutoff only (`C_history_years`, `C_surveys_used`). Units are m/yr; positive
  means landward and negative means seaward, kept as published.
- **Availability:** a record counts as available from its target date, because the transect selection depends on the
  target survey. Its `as_of` is the cutoff.
- **Spatial support:** the site's used transects. A point counts as on-site within 100 m of one of the site's anchors.
  The 100 m value is an **operational matching convention** for the UI, borrowed from the GB-1.0 protocol's
  site-assignment scale. It is not a validated scientific transfer threshold, and being within it says nothing about
  whether a rate applies at the point.
- **Integrity:** `benchmark_evidence.load_view` checks the record, protocol freeze and aggregation. On top of that the
  adapter checks the record's counts (1,096 pairs, 996 identical, 155 used transects) and the required columns. Digests
  are raw-bytes SHA-256; the files are LF in Git.
- **Reuse:** USGS doi:10.5066/P9W8TNQM (GBNERR field data). Acknowledge USGS SPCMSC and GBNERR as originators.

**Never adoptable at Grand Bay:**
- rule A (persistence, a rule);
- rule B (the frozen Bay Jimmy rate, an out-of-population transfer; never filled in for another location);
- the two-survey pairs (no rule-C fit);
- the site MAE and bias summaries (errors, not rates).

**Grand Bay coordinate records.** These are used transect anchors from `transects.csv`, converted from NAD83 / UTM 16N
to latitude and longitude. NAD83 is used as WGS84, about 1 m apart here. The conversion matches `pyproj` to under
1 mm, and the anchors' mean reproduces the catalogued study-area point. An anchor is a study-context coordinate on the
origin survey's mapped edge, not a sampling station.

**Compatibility** (`evidence.assess_rate`) has three outcomes:

| Outcome | Conditions | Effect |
| --- | --- | --- |
| Incompatible | Wrong endpoint or equation, unit not m/yr (no conversion), different sign convention, non-finite value, missing dates, or a record marked not adoptable | Blocks adoption |
| Transfer required | `temporal_before_availability` (the scenario starts before the record's target date); `spatial_offsite` (more than 100 m from the site's anchors, or not checkable); `habitat_mismatch` (point not salt marsh, ESI 10A); `different_location` (workspace is not Grand Bay) | Adoption allowed only after the user ticks the explicit transfer box; the codes are stored with the value |
| Direct | None of the above | Adoption allowed |

Coordinates can be adopted only in a Grand Bay workspace (`assess_coordinates`).

**Adoption** (`editor.adopt_rate` and `editor.adopt_coordinates`):
- **Preview:** `editor.preview_rate` shows the target, the current value, the record, its window and availability, the
  issues and the exact change.
- **Rate adoption:** changes exactly one input, the reference `retreat_rate` of the selected point in the selected
  scenario. The input gets `origin: evidence_adopted`, `source_ref: gb1-local-rates` (an `EvidenceRef` added once),
  `as_of` set to the cutoff, a `support` text and an `adoption` record.
- **Coordinate adoption:** separate from rate adoption. It moves one point to the anchor, makes it `study_context` with
  method `evidence_adopted` and `transect_id`, and never makes it an observed station. No input changes, and no initial
  offset is inferred from the position.
- **Refusals:** a refused adoption raises `AdoptionError` and changes nothing.
- **Edits afterwards:**
  - Editing an adopted value makes it `origin: user_assumption` with `adoption.status: user_modified`. The record and
    `source_ref` stay as context, and the contract rejects an edited value labelled as the source value.
  - Moving an adopted point makes it a `user_placed` hypothetical point again.

**Contract extension (additive).** `Input.adoption` and `CoordinateProvenance.adoption` hold:
- `candidate_id`, `adapter`, `source_artifact` (inert text), `source_sha256` and `hash_policy`;
- `adopted` (the value and unit, or the latitude and longitude);
- `status` (`as_adopted` or `user_modified`) and `transfer` codes.

They are written only when present, so every S1-S3 document and identity is unchanged. They are part of the input
identity when present. Validation enforces the origin and status rules above.

**Re-verification** (`editor.reverify`) compares each adoption record with the current source and reports `matches`,
`source_changed`, `record_missing` or `unavailable`. It never updates a value. A missing source leaves the saved
assumption usable, and calculation never needs the source.

**Page.**
- **Study locations:** "Study location" on the start panel opens a workspace at any catalogued study location (the
  study-area marker as context, no points or values).
- **Evidence (optional):** a section between Scenarios and Results holds:
  - the status and reason;
  - context-only items;
  - an "Adopted values" table with source re-verification;
  - for Grand Bay, "Inspect and adopt Grand Bay records". There you choose site, cutoff and record (rates) or site and
    anchor (coordinates), with nothing preselected, then see the preview and adopt explicitly.
- **Widget state:** input and coordinate widgets carry a revision in their key. Adoption, clearing and origin changes
  redraw the widget, so the browser cannot re-send a stale value.

## Vegetation cover and soil concentration (Stage S5)

Both equations are explicit arithmetic on user assumptions. Neither is an ecological recovery forecast, a chemical fate
model or a demonstrated treatment effect. Endpoints are independent: no equation reads another endpoint's values, and a
workspace may mix endpoints, with each scenario calculated by its own equation.

**Schema decision.** The schema stays `shoreline-scenario-workspace/1`, with three backward-compatible optional additions:

- a scenario `endpoint_metadata` object;
- an intervention `peak_date`;
- an empty intervention `end_date` for an instantaneous event.

They are written only when present, so every S1-S4 document imports unchanged and keeps its input identity. Retreat
calculation identities are also unchanged: a test reproduces the calculation ID `6e2c12769e9065d5`, recorded in the S3
browser check before S5. When present, the additions are part of the identity, so the calculation ID changes with the
analyte, matrix, depth, basis, unit, decay choice and peak date. Parameter domains now live in the equation contracts.
An out-of-domain value is a validation error, never clipped.

### `cover_temporary_change/1` (endpoint `total_vegetation_cover`, unit %)

| Item | Definition |
| --- | --- |
| Inputs | `initial_cover` (%, initial, 0-100); intervention `peak_change` (percentage points) with `start_date` < `peak_date` < `end_date` |
| Initial state | total vegetation cover on the scenario start date, percent of ground area |
| Reference | constant: `reference(t) = C0` (an assumption, not a recovery forecast) |
| Intervention | `C0 + D(t)`. D is 0 before s, rises linearly to P at p, falls linearly to 0 at e, and is 0 after e (`projections.cover.difference`, reused because the semantics match). The arm returns to the reference: an assumed temporary effect, not persistent recovery |
| Units | percentage points add: 40 % + 10 points = 50 %, not 44 % |
| Time | calendar decimal years; s, p and e are added to the output grid when inside the horizon; the cadence never changes a value |
| Domain | 0 ≤ cover ≤ 100 at every instant. The reference is constant and D is piecewise linear, so the extremes over [start, end] lie at the start, s, p or e (when inside the horizon) or the end. All are checked, not only output dates |
| Out of domain | status `domain_error` for that scenario, giving the date, the value and the largest change that fits. No rows are returned and nothing is clipped |
| Unsupported | growth, succession, species interactions, persistent effects, more than one intervention |

Worked example: C0 = 40 %, P = +10 points, s = 2027-01-01, p = 2029-01-01, e = 2031-01-01. The intervention arm is
40 at the start, 45 on 2028-01-01, 50 at the peak, 45 on 2030-01-01, and 40 from 2031 on. With C0 = 95 % and P = +8 at
a peak on 2028-07-02, cover would reach 103 % at the peak. The scenario is rejected, and the message says that at most
+5 points fits.

### `concentration_first_order/1` (endpoint `soil_contaminant_concentration`, stated unit)

| Item | Definition |
| --- | --- |
| Metadata (all required) | `analyte` (or defined sum), `matrix`, `depth_top`, `depth_bottom` (> top), `depth_unit` (cm or m), `mass_basis` (dry or wet), `concentration_unit` (mg/kg or µg/kg), `decay` (`none` or `first_order_half_life`). Missing metadata gives `missing_inputs` for that scenario, not a workspace error |
| Inputs | `initial_concentration` (≥ 0); reference `background` (0 ≤ B ≤ C0); `half_life` (years, > 0, only under `first_order_half_life`); intervention `reduction_fraction` (0-1) on the event date (`start_date`; `end_date` must be empty) |
| Reference | `E(t) = (C0 − B)·exp(−k (t − t0))`, `k = ln 2 / half-life`, `reference = B + E(t)`. Under `none`, k = 0 and the reference holds C0. A zero half-life never means "no decay" |
| Intervention | before d: `B + E(t)`; from d: `B + (1 − f)·E(t)`, so the same law continues from the reduced excess. f = 0 reproduces the reference exactly (computed from the excess); f = 1 gives exactly B |
| Event-date rows | two intervention rows on d, in order: `intervention_pre` (just before the event, equal to the reference) and `intervention_post` (just after it). The reference has one row there. Charts draw a vertical step; nothing interpolates the jump |
| Units | the stated unit only. Changing the unit clears every concentration value; it is never converted. The basis and analyte are labels: no dry/wet conversion or analyte substitution |
| Numerics | a half-life so short that k is not finite gives `calculation_error`. An excess that underflows to 0 is reported in a note, and the value is then exactly B |
| Meaning | concentration only: not degradation, destruction, mass removal or ecological recovery |
| Not reused | `projections.pah` removes a percentage of the total concentration and assumes zero background, which is a different convention |

Worked example: C0 = 100 mg/kg, B = 20, half-life 2 years, start 2026-01-01, f = 0.5 on 2027-01-01.

| Date | Reference (mg/kg) | Intervention (mg/kg) |
| --- | --- | --- |
| 2026-01-01 | 100 | 100 |
| 2027-01-01 (pre) | 20 + 80·2^−0.5 = 76.569 | 76.569 |
| 2027-01-01 (post) | — | 20 + 0.5·56.569 = 48.284 |
| 2028-01-01 | 60 | 40 |
| 2036-01-01 | 22.5 | 21.25 |

**Runner.**
- `retreat.run` dispatches by equation to `cover.calculate` or `concentration.calculate`. Retreat is unchanged.
- Every requested scenario gets one status: `calculated`, `missing_inputs`, `endpoint_not_implemented`,
  `unknown_scenario`, `calculation_error`, or the new `domain_error`. Only `calculated` has rows, never partial ones.
- Each equation has its own runner version (`scenario-studio-cover-runner/1`,
  `scenario-studio-concentration-runner/1`; retreat keeps `scenario-studio-retreat-runner/1`).
- Rows keep the S2 columns, with `rate_in_effect` empty for the new endpoints. `unit` and `endpoint` are on every row.
- The result record adds `runner_version` and `endpoint_metadata` for the new endpoints.

**Page.**
- **Choosing an endpoint:** a "New empty scenario" chooser picks the endpoint. "Change endpoint" switches a scenario
  and replaces its inputs with empty ones; nothing is carried across.
- **Inputs:**
  - Point details show the endpoint's own inputs with their units.
  - Chemistry scenarios have a required metadata form.
  - Intervention dates follow the equation: start and end (retreat), start, peak and end (cover), or one event date
    (chemistry).
- **Results:**
  - Comparison tables are grouped by endpoint and unit, never mixed.
  - Chart axes are endpoint-specific; the chemistry heading names the analyte, matrix, depth and basis.
  - The intervention is marked by a band and peak line (cover) or an event line (chemistry).
- **Evidence:** Grand Bay rate records are offered only for retreat scenarios; anchors can still place points.
- **Widget state:** scenario-level widgets carry a scenario revision, extending the S4 fix. Endpoint, unit, decay and
  intervention changes redraw them in the browser.

## Sensitivity, comparisons, summaries and report (Stage S6)

All of this is optional and hypothetical. It produces no probability, confidence or prediction interval, calibrated
uncertainty, treatment ranking or validation claim, and it never needs evidence.

### Analysis document: `shoreline-scenario-analysis/1` (`scenario_studio/analysis.py`)

- A separate document beside the workspace, never inside it. The workspace schema, its input identity, every
  `scenario_input_sha256` and every calculation ID are unchanged. A test reproduces the pinned S1 input ID
  `c7a2eb91c9a00fad` and the S3-S5 calculation ID `6e2c12769e9065d5`.
- Blocks: `sensitivity` (method `one_input_at_a_time/1`, `ranges`), `comparisons`, `aggregations`. Any can be empty.
- **Range:** `range_id`, `scenario_id`, `point_id`, `parameter`, `unit`, `low`, `high`, `origin`, `basis`, `active`.
  - Both bounds are required, finite and `low <= high`, in the input's own unit. Nothing is defaulted or inferred from
    benchmark errors, and a missing bound is an error, never zero.
  - `origin` is `user_assumption` (or `demonstration_fixture` in a demonstration workspace). A range is an assumption even
    when the central value was adopted from evidence; that input keeps its own origin and source.
  - The central value is read from the workspace, not stored again. `low <= central <= high`, the unit, the target and
    a stated central value are checked against the workspace when the analysis is evaluated.
  - Only numeric equation inputs can be varied. Dates, endpoint metadata and intervention schedules stay fixed. One
    range per input.
- **Identity** (`scenario-analysis-identity/1`):
  - `sensitivity_sha256` covers the `scenario_input_sha256` of every varied scenario, the active ranges' targets, bounds
    and origins, the method and the evaluation settings (`summary_date = scenario_end_date`,
    `duplicate_bounds = reuse_central_result`, `perturbed_origin = range_origin`, `combinations = none`). Inactive
    ranges and the basis text are excluded.
  - `comparisons_sha256` and `aggregations_sha256` are built the same way.
  - `analysis_sha256` / `analysis_id` combines them with the workspace input identity. Runtime provenance is never
    part of any identity.
- **Export:** `shoreline-scenario-analysis-export/1` holds the workspace, the analysis, both identities and runtime
  provenance in separate blocks.
- **Import** (`analysis.parse_text`) accepts that export, a workspace export or a plain workspace file; a file without an
  analysis gets an empty one. JSON only, up to 2,000,000 bytes, with duplicate keys, NaN/Infinity and unknown fields
  rejected. A mismatched `workspace_id` is refused, and differing recorded identities are reported. Source references
  stay inert.

### One-input-at-a-time sensitivity (`scenario_studio/sensitivity.py`)

- Label: "One-input-at-a-time scenario sensitivity."
- For each active range the central scenario is calculated once. Then the low bound, and separately the high bound,
  replaces that one input in a deep copy of the validated workspace document, every other input stays central, and the
  unchanged runner `retreat.run` recalculates the scenario. No mathematics is duplicated.
- The perturbed input takes the range's origin. An adopted input keeps its source reference, and its adoption record
  becomes `user_modified` context, exactly as an edit would.
- **Validation:** each perturbed document passes the existing workspace and runner checks (parameter domains,
  background <= initial concentration, cover 0-100 %, finite values). Nothing is clipped or dropped.
- **Statuses:** every requested perturbation gets one of `calculated`, `same_as_central`, `invalid_range`,
  `invalid_input`, `domain_error`, `calculation_error` or `central_unavailable`.
  - A bound equal to the central value reuses the central result deterministically.
  - Evaluated and failed counts are reported, and a run with any failure is marked INCOMPLETE in a plain-text status
    summary.
- **Recorded per run:** the exact changed field path, central and perturbed values, the input's origin and source, the
  run's calculation ID, and whether the other points' rows stayed unchanged. That last point is checked, not assumed.
- **Summary per range** at the scenario end date, for reference, intervention and their difference:
  - central value, values at each bound and the signed changes;
  - the evaluated minimum and maximum, with the runs that gave them. These come from the results: the low bound need
    not give the lowest output, and ties list every run.
  - Incomplete ranges are listed last and not ranked. The display order (largest evaluated spread first, ties sharing
    a position) is a display convention only.
- **Envelope** per point, date and arm: the minimum and maximum over the central run and the evaluated perturbations of
  inputs at that point. It is drawn as a band labelled as spanning the evaluated perturbations: not a confidence or
  prediction interval, a probability distribution, a guaranteed bound or a joint range.
- **Workload:** the plan (perturbations to calculate, reused, not evaluable, estimated rows) is shown before running.
  Limits: 30 ranges, 40 calculated runs and 1,000,000 rows. Above them, nothing runs.
- **Exports:**
  - `shoreline-scenario-sensitivity/1` JSON: configuration, identities, plan, counts, per-run status and summary.
  - CSV: central and perturbed rows at each varied point, with the change from central.
  - `compare_record` replay check: sensitivity identity plus each run's status and calculation ID.

### Comparisons (`scenario_studio/compare.py`)

- `difference = second - first`. Each side is a scenario and an arm. Points are matched by ID, or one named pair is
  given.
- **Compatibility:** compatibility is checked first, even for scenarios that were not calculated.
  - Endpoint, equation and output unit must be the same. Retreat, cover and concentration are never compared: there is
    no common "benefit" scale.
  - Chemistry also needs the same analyte text, matrix, depth top, depth bottom, depth unit, mass basis and
    concentration unit. The text is compared exactly; nothing is interpreted or converted.
  - Absolute retreat offsets of different points are refused; use `change_from_initial`.
- **Common-time rule:** shared calendar dates only, with no interpolation, extrapolation or alignment by row number.
  - On an instantaneous event date the pre and post rows keep their order. Pre is matched to pre and post to post, and a
    continuous series is matched to both.
  - Dates and points outside the overlap are reported, as are differing horizons, output intervals and initial
    conditions.
- Cover differences are in percentage points. Rows are listed by point and date; equal differences stay equal and
  nothing is ranked.

### Weighted summaries (`scenario_studio/compare.py`)

- Opt-in, within one scenario and arm: `sum(w_i x_i) / sum(w_i)` over the included points
  (`divide_by_total_weight`).
- **Weights:** finite and non-negative, with a positive total.
  - Basis: `equal_points`, which needs equal positive weights, or a user-stated shoreline length, area or other basis,
    which needs an explanation. Area is never inferred from a point marker.
  - Normalised weights, both as stated and as used, and the included and excluded point IDs are shown and exported.
- **Quantities:** `change_from_initial`, `value` or `difference_from_reference`.
  - For retreat the default is each point's change from its own initial state.
  - Absolute retreat values are averaged only with a documented `shared_datum`.
  - Offsets are never summed, and an averaged concentration is labelled as not a contaminant mass.
- **Missing points:** a positive-weight point that is unavailable (not in the scenario) withholds the summary by
  default (`withhold`). `available_case` summarises the rest and discloses each omission and the renormalised weights.
  Nothing is renormalised silently, and a zero-weight point is not needed.
- **Sensitivity of a summary:** the summary is recomputed for each evaluated sensitivity run of that scenario. Per-point
  minima and maxima are never averaged into an envelope, and failed runs mark it INCOMPLETE.

### Report (`scenario_studio/report.py`, format `shoreline-scenario-report/1`)

- A standalone HTML page, following the `ui_report.build_html` conventions. It contains:
  - identities, the purpose statement, location and points;
  - every scenario's equation and runner versions, formula, dates, metadata, intervention basis and the full input
    table (value, unit, origin, source, as-of date, support, missing reason, adoption record);
  - central end values;
  - sensitivity method, bounds, every run and its status, and the summary;
  - comparisons with compatibility, notes and temporal support;
  - summaries with weights, exclusions and per-run sensitivity;
  - evidence references and the adopted-evidence source recheck;
  - runtime provenance with `provenance.revision_text`;
  - limitations and capabilities not available in this version.
- **Snapshot:** the report is built only from the calculated snapshot and carries its input and analysis IDs. On the page
  it is frozen when prepared; later edits mark it "from an earlier snapshot" and never change it.
- **Safety:** all text is escaped. There is no script, form or link built from imported text. Provenance holds no local
  path or secret.

### Page

- "Sensitivity, comparisons and summaries (optional)" follows Results. Its four sections use keyed, state-tracking
  expanders so they stay open across reruns, which was a browser finding. The sections are: sensitivity ranges,
  compare, weighted summary, and report and analysis export.
- **Sensitivity results** are stored with `sensitivity_sha256`. A changed bound, range or central input shows "out of
  date" and hides them.
- Comparisons and summaries use the current central results only.
- Imports accept analysis exports, and the save panel offers "Download workspace and analysis JSON".
- Result tables put numbers first so they are visible at 390 px.

## Command line, run folder and verification (Stage S7)

`scenario_studio/replay.py` is pure: no Streamlit, dashboard or Evidence Assessment import, and no network. The page's
report bundle and the command line both build their files with `replay.evaluate` and `replay.artifacts`, which call the
existing runners. No equation or sensitivity logic is duplicated, and downloaded result rows are never inputs.

### Commands (run from the repository root)

```
python -m src.shoreline_remediation.scenario_studio validate --input examples/scenario_studio/custom_location_no_evidence.json
python -m src.shoreline_remediation.scenario_studio run --input examples/scenario_studio/grand_bay_three_hypothetical_points.json --output runs/gb_demo
python -m src.shoreline_remediation.scenario_studio run --input <ws>__<id>__analysis_export.json --output runs/replay1 --reference <other downloaded files>
python -m src.shoreline_remediation.scenario_studio verify --run runs/replay1 --reference <downloaded files>
```

- **`--input`** takes a workspace file, a workspace export or an analysis export. A file without an analysis replays with
  an empty one.
- **`--reference`** files are only compared. Their kind is recognised from content, not file name.
- **`--evidence-root`** points the adopted-evidence source recheck elsewhere.
- **`verify`** writes nothing. It first checks every artifact of the run folder against its manifest checksum, and refuses
  a run that is not `completed`.

| Exit code | Meaning |
| --- | --- |
| 0 | Completed: every requested scenario, perturbation, comparison and summary was produced, and references match |
| 1 | The run failed (`manifest.json` status `failed`, with the error) |
| 2 | Invalid input, an unreadable or oversized file, or a workload above the limits; nothing was written |
| 3 | Completed but incomplete: every reason is in `manifest.json -> outcome.failures` |
| 4 | The output path already exists and was left untouched |
| 5 | Verification mismatch (see `verification.json`) |

When several apply, the precedence is 1, then 5, then 3. Import limits (2,000,000 bytes for an analysis export) and the
sensitivity workload limits (30 ranges, 40 runs, 1,000,000 rows) are checked before anything is written.

### Run-folder contract: `shoreline-scenario-run/1`

| File | Content | Comparison class |
| --- | --- | --- |
| `manifest.json` | Status, timing, input digest, identities, versions, code, dependencies, sources, work, outcome, artifacts, limitations, verification | — |
| `input.json` | The exact input bytes | raw-bytes digest in the manifest |
| `workspace.json`, `analysis.json` | Canonical inputs | byte-identical |
| `results.csv` | Central rows | byte-identical |
| `results_manifest.json` | Central result record | all but `runtime_provenance` identical |
| `sensitivity.json` | Sensitivity record, only with active ranges | all but `runtime_provenance` identical |
| `sensitivity.csv` | Rows at varied points, only with active ranges | byte-identical |
| `analysis_results.json` | Comparisons and weighted summaries (`shoreline-scenario-analysis-results/1`) | byte-identical |
| `analysis_export.json` | Replayable workspace and analysis export | all but `runtime_provenance` identical |
| `report.html` | Standalone report | identical outside the delimited runtime block; source-recheck block reported separately |
| `verification.json` | Only with references (`shoreline-scenario-verification/1`) | — |

- **Status lifecycle:** the manifest is written first with status `running`, and replaced only after every artifact is
  written. Final status is `completed` with outcome `complete` or `incomplete`, or `failed` with the error type and message.
  An interrupted run stays `running`. Neither failed nor interrupted runs can be read as completed, and `read_run` refuses
  them.
- **Manifest contents:**
  - the input name (base name only), kind, size and raw-bytes SHA-256, and whether the recorded identities match;
  - workspace and analysis identities, per-scenario status, calculation ID and `scenario_input_sha256`, and the
    sensitivity identity;
  - schema, method, equation runner, record and report versions;
  - Git commit and working-tree state of the relevant scope, plus a portable-text SHA-256 of the Scenario Studio package
    sources;
  - Python, pandas and numpy versions;
  - the adopted-evidence recheck, kept separate from reproducibility;
  - requested versus completed work, and every reason for incompleteness;
  - artifact checksums and limitations.
  No absolute path, user name or environment variable is recorded.
- **Serialisation:**
  - **CSV:** UTF-8 without BOM, LF, header first, `%.6f` floats, empty cells for missing values.
    - `results.csv` uses `retreat.COLUMNS`, ordered by scenario, point, date and arm. On an instantaneous chemistry event
      date the rows are reference, then `intervention_pre`, then `intervention_post`.
    - `sensitivity.csv` uses `sensitivity.CSV_COLUMNS`, ordered by scenario and point, then the central run, then each
      evaluated run by range ID (low before high).
  - **JSON:** UTF-8, two-space indent, LF, trailing newline, no NaN or Infinity, and Python's shortest round-trip float
    repr. `analysis_results.json` sorts keys.
  - Runtime timestamps appear only in `runtime_provenance` blocks and in the manifest, never in an identity.

### Verification (`replay.verify`)

- **Classes:**
  - calculation content (data files and records), which must be identical;
  - display content (the report outside its delimited blocks), which must be identical;
  - runtime metadata, which may differ only in `python`, `exported_at`, `git_commit`, `source_tree`,
    `source_tree_changes`, `source_tree_scope` and `source_tree_note`, plus the report block between
    `<!--runtime-provenance:begin-->` and `<!--runtime-provenance:end-->`. Any other runtime field is a mismatch, and
    differing runtime fields are listed.
- **Source recheck:** the block between `<!--source-recheck:begin-->` and `<!--source-recheck:end-->` is reported
  separately (`source_recheck`). It depends on the evidence files present, not on the calculation, and never causes a
  calculation mismatch.
- **Tolerance: none.** CSV values must match at their declared precision and JSON at full precision. This is justified
  because the same code on the same platform is deterministic. Replays on another platform or library version may differ
  in the last digits of full-precision JSON; that is reported as a mismatch with its location, never rounded away.
- **Detected:** changed values, missing or extra rows, units, point, scenario or range identities, event ordering,
  omitted perturbations, weights or included points, assumptions, equations and chemistry metadata. Tests corrupt
  reference files deliberately.
- A clean Git status or a recorded commit is not proof of full reproducibility: dependency versions, the platform's
  floating-point library and Git-ignored local files also matter.

### Integration fixes from the S7 review

- **Display order:** ranges whose central scenario failed are listed as "not evaluated" instead of disappearing from the
  summary table.
- **Comparison alignment:**
  - Each date of a series must hold exactly one continuous row or one pre/post pair. Anything else is `incompatible`
    with a reason.
  - Pre pairs only with pre, post only with post, and a continuous series (no jump on that date) is matched to both.
  - An empty intersection gives `no_shared_dates`.
- **Weighted summaries** are keyed by (date, event side) and fail loudly if a point's grid differs, instead of aligning
  by position.
- **Report bundle:**
  - The page's report bundle is evaluated from the snapshot by `replay.evaluate`, like the command line. A browser check
    found that a sensitivity record evaluated before an unrelated scenario was added carried the earlier workspace
    identity.
  - The sensitivity panel says when its own download names an earlier workspace state.
- **Expanders:** expanders containing rerun-triggering widgets are keyed and state-tracking: start/import, add a point,
  evidence adoption and the result check. They previously collapsed under the user.
- **Accessibility:** scenarios that are not calculated get a text status summary under the (canvas-rendered) status
  table.
- **Report layout:** wide tables scroll inside the page at 390 px.
- **Wording:** the intervention settings and the report state that assumed interventions are not screened here (no
  Evidence Assessment exclusion or harm annotations yet). V6 Session 2 keeps that wording for unmapped interventions and
  adds annotations for an explicit `technique_code`.

## Quick view: click any point (Stage S8)

Owner request (28 Nov 2026): select any point on a map and get a scenario there in the simple format of the Louisiana map
journey, with an overall recommendation and continuous trajectories of the three processes.

**Page.** The Scenario Studio page has two views: **Quick scenario: click the map** (default, `ui_scenario_quick.py`)
and **Workspace editor** (the unchanged S3-S7 page). Flow: click the map or type a coordinate → choose the shoreline type
(and, for screening, oil category, oiling class, wave exposure) → read the screening and three tabs (Shoreline retreat,
Vegetation cover, Soil contaminant concentration) → edit any assumption → optionally open it in the workspace editor,
download it, or open the full assessment.

**Map (`ui_click_map.py`).** `st.pydeck_chart` reports only clicked objects, never a click on empty map, so the quick view
uses a small Streamlit Components v2 element: plain JavaScript drawing OpenStreetMap raster tiles darkened by a CSS
filter, with drag, wheel and button zoom, arrow-key panning, and Enter to place the point at the centre. It loads no
third-party script and adds no Python dependency. Carto's keyless raster tiles now return an "API key required" image,
so they are not used. OpenStreetMap's tile policy allows light interactive use with attribution. A public or heavy
deployment should set `ui_click_map.TILE_URL` to its own tile service. If tiles fail, a coordinate grid remains, clicks
still work, and typed coordinates are always available.

**Workspace (`scenario_studio/quick.py`).** `build(QuickRequest)` makes an ordinary `shoreline-scenario-workspace/1`
draft, only through `editor`. It has one custom location and one hypothetical, user-placed point. The workspace ID comes
from the coordinate and shoreline type, so it is deterministic. There is one scenario per applicable process, at monthly
cadence. `run()` is `retreat.run`. There is no schema change, and the CLI replays a downloaded quick workspace to the
same rows (tested).
- **Starter assumptions `quick-starter/1`.** These are round illustrative values. Each input has origin `user_assumption`
  and a note saying it is a starter, not measured and not from any site:
  - retreat: 0 m initial, 1.0 m/yr reference, −0.3 m/yr during years 1-6;
  - cover: 60 % initial, −20 points peaking at year 2, back by year 4;
  - concentration: total PAH (illustrative analyte), shoreline soil 0-10 cm dry mg/kg; initial 100, background 10,
    half-life 2 yr, half the excess removed at year 1.

  An edited value gets the note "Entered by the user". A cleared value is null with a reason, never zero.
- **Applicability.** Vegetation cover is calculated only for salt marsh and mangrove. Elsewhere it is "not calculated"
  with a reason. Rocky shores (ESI 1A, 8A) get no retreat-rate or rate-change starter, so retreat reports
  `missing_inputs` until the user enters values (CLAUDE.md section 7).
- **Mapping.** Assessment shoreline keys map to Studio habitat names (`HABITAT_FOR_ASSESSMENT`). Tidal flat has no
  Assessment entry and is not offered.

**Overall recommendation.** This is the Evidence Assessment's own result, not a Scenario Studio output:
- It is built with `site_view.marsh_run_request` (new-site path), `screening_run_request` or `mangrove_run_request`.
- It comes from the cached `run_decision` call and is drawn by `ui_results.render_results`, as on the Assessment page.
- The breadcrumb names the hypothetical point "(no site record)", and the page labels the screening habitat-level and not
  location-specific. Mangrove shows the Panama evidence basis and its abstention.
- No quick-view value reaches the run request. Tests check that the quick calculation never imports the assessment
  modules and that editing assumptions stores no run record. The generic assumed intervention is free text, is not mapped
  to a technique, and is labelled not screened. Since V6 Session 2, each explicitly chosen treatment arm carries its
  technique code as `technique_code` (see below).

**S8.1 additions (28 Nov 2026):**
- **Assumption ranges.** `quick.ranges(req, spread)` moves every non-zero input one at a time to ±spread
  (default 50 %; cover clamped to 0-100 %, fractions to 0-1). It runs the workspace for each bound and returns:
  - a band per line: the min/max over the central result and the evaluated perturbations;
  - a "what drives this" table: the end-value change per input and line;
  - every perturbation that could not be calculated, listed instead of clipped.

  Shared inputs move the reference and every arm; an arm's effects move only that arm. The page labels the bands as an
  assumption range, not a prediction interval, probability or joint range. The bands are cached per request.
- **Treatment comparison.** The user can choose up to `MAX_ARMS` = 3 techniques from the screening's own option list
  (`ui_results.option_rows`). The natural-recovery reference is not offered, because it is the reference line.
  - Each technique is one arm (`QuickRequest.arms`) with its own assumed effects in an editable table. Every effect starts
    from the same starter value, because there is no technique-specific effect for an arbitrary point. All arms share the
    point's initial and reference inputs.
  - The screening status and reason are shown next to each technique as an annotation only. They are not stored in any
    identity.
  - An excluded technique can be drawn as an explicit counterfactual with its exclusion shown (CLAUDE.md section 3).
  - The scenario's intervention basis records the explicitly chosen technique code. A technique is never inferred from
    free text.
- **Timing.** Intervention start, peak and end are editable in whole years (`QuickRequest.timing`). They are checked for
  order and for starting before the horizon, and are capped at the horizon.
- **Summary.** `quick.summary_html` produces escaped HTML with no script. It holds the point, the screening outcome label,
  end values per process and arm with each arm's screening annotation, every assumption with its origin, the drivers
  table, failed perturbations and the limitations.
- **Shareable link.** The address bar carries `?page=studio&qlat=&qlon=&qshore=`, and opening it places the point and
  shoreline type once per session. Values, treatments and timing are not encoded in the link.

**S8.2 recovery-shaped equations (28 Nov 2026).** There are two new equation versions, added as second versions of their
endpoints. The first versions stay the defaults outside the quick view, so every existing workspace, identity and replay
is unchanged.
- **`retreat_decaying_excess/1`:**
  - rate(t) = b + E·exp(−kτ), with k = ln 2 / half-life;
  - reference(t) = R0 + bτ + (E/k)(1 − e^(−kτ));
  - the intervention adds d·overlap(t), as in the constant-rate version;
  - E = 0 reproduces `retreat_piecewise_rate/1` (tested).
- **`cover_logistic_recovery/1`:**
  - the log-odds are u(t) = ln(C0/(K − C0)) + rτ + d·overlap(t), and cover = K/(1 + e^(−u)), evaluated with `tanh`, so it
    cannot overflow;
  - this is the exact solution of the logistic with a rate that changes while the intervention acts;
  - cover stays strictly between 0 and K, so nothing is clipped;
  - 0 < C0 < K is required, otherwise that process alone gets `domain_error`.

Both have hand-calculated tests, are independent of the output cadence, and give identical arms when the effect is
zero. Implementation: `scenario_studio/recovery.py`, runner `scenario-studio-recovery-runner/1`. `editor.set_equation`
switches a scenario's version and clears its values.

The quick view now defaults to these shapes, with starter set `quick-starter/2`:
- retreat: long-run 0.5 m/yr, extra 2 m/yr fading with a 2-year half-life, intervention −0.3 m/yr in years 1-6;
- cover: 30 % → target 80 % at 0.6/yr, intervention +0.3/yr in years 1-4.

A **Curve shape** selector in each tab switches between versions, and each version uses its own inputs and starters. These
are assumed shapes, not fitted to the point and not validated recovery models.

**Not in S8 or S8.1:**
- One point per quick scenario. More points go through the workspace editor.

## Provenance badges and screening annotations (V6 Session 2)

**Provenance badges (`scenario_studio/badges.py`).** Every input gets one badge, derived from its existing `origin`,
`note` and value. Nothing new is stored:

| Badge | Rule |
| --- | --- |
| Observed / Derived / Adopted from cited evidence | origin `observed`, `derived`, `evidence_adopted` |
| Illustrative starter | origin `user_assumption` and a note starting "Starter assumption" (the quick-view starters) |
| User assumption | any other `user_assumption` |
| Demonstration value | origin `demonstration_fixture` |
| Unavailable | value null (never treated as zero) |

They are shown as pills on each workspace input, in the quick view's assumption list, as an input-provenance line under
each quick trajectory and each workspace trajectory, and as a "Provenance" column in the report's and the quick summary's
(`quick.summary_html`) input tables.

**Identical-starter banner.** `badges.coinciding_starter_groups(draft)` finds two or more scenarios whose intervention
effects are all untouched illustrative starters and whose calculation inputs are otherwise identical, so their
intervention curves coincide. The quick view (one banner above the tabs) and the workspace results then say: "Selected
techniques currently share the same illustrative starter assumption; curves coincide until you enter technique-specific
assumed effects. The platform does not infer numerical efficacy from a technique name." The report and the quick summary
flag the same groups.

**Curve-shape selector.** The workspace editor has a **Curve shape** popover next to **Change endpoint**. It lists the
endpoint's equation versions (for example `retreat_piecewise_rate/1` and `retreat_decaying_excess/1`).
`editor.set_equation(draft, sid, equation, keep_compatible=False)`:
- by default clears every input, as before, because a different shape gives its inputs different meanings;
- with **Keep compatible inputs** it keeps only inputs with the same role, name and unit in both shapes
  (`editor.compatible_inputs`) and the intervention's name, dates, basis and technique code. Values are never converted,
  and new inputs start as not entered.

**Technique code and screening annotation (`scenario_studio/screening.py`).**
- `Intervention.technique_code` is optional, empty by default, and must be one of the Evidence Assessment option codes
  except natural recovery (`screening.technique_codes()`, 15 codes). It is set explicitly by the user
  (`editor.set_technique`, the workspace selector "Evidence Assessment technique (optional, for screening only)") or by
  a quick-view treatment arm. It is never inferred from the intervention name or basis.
- It is in no identity: `input_sha256`, `scenario_input_sha256`, `point_input_sha256` and `calculation_id` are unchanged
  when a code is set (tested). Only the document hash changes. A workspace without a code serialises byte-identically to
  before.
- Scenario Studio still does not import the Evidence Assessment. The annotation is read from
  `scenario_studio/technique_screening.json` (`shoreline-technique-screening/1`), a deterministic catalogue written by
  `python -W ignore scripts/build_technique_screening.py` (about 6.5 minutes; `--check` compares without writing). The
  script runs `decision_pipeline.run_decision()` read-only over every habitat-level input combination the Assessment pages
  offer: oil category × oiling class, plus wave exposure for beaches and rocky shores, at the site-default season,
  `n_draws` 3000 and the default seed. It records the pipeline version and the knowledge-table checksums.
  **Regenerate it whenever the knowledge tables or the screening rules change.** A drift test re-runs 8 samples live.
- Per habitat (ESI class of each point's habitat), a technique is:
  - **Excluded:** excluded in every combination (`st.error`);
  - **Excluded under some conditions:** with the conditions when one input explains them, for example "when oil
    category is light or medium" (`st.error`);
  - **Harm warning:** do-no-harm flags without exclusion (`st.warning`);
  - **Not screened:** no technique mapped, or a habitat with no Assessment entry (tidal flat 9A, 8E, 10E): unknown, not
    absent (`st.warning`);
  - **Not excluded (not a recommendation)** (`st.info`).

  With several habitats the most severe state is shown. Reasons cite the Assessment's rule IDs and combination counts.
  Every annotation carries the caveat that it is read-only and habitat-level, never changes a value, identity or
  recommendation, and that an assumed effect does not make an excluded technique admissible.
- **Report and run folder:** the report adds a per-scenario screening block, a trajectory-provenance line, and a
  section "Evidence Assessment screening and provenance" (caveat, catalogue version, sha256 and pipeline version,
  identical-starter flag and badge legend). `manifest.json` gains `"screening"` (`shoreline-scenario-screening/1`:
  catalogue name, version, `sha256` under `portable-text-v1`, pipeline version, knowledge checksums, caveat and every
  annotation), and `versions.screening_record`. `replay.code_identity()` hashes only `*.py`, so the catalogue's own
  sha256 is what pins it. CLI `run` + `verify` pass on a bundle with a code.

## Bay Jimmy plot-group records (V6 Session 3)

A Bay Jimmy workspace (study location `LOCAL-BAYJIMMY`) gets read-only plot-group records from adapter
`bay-jimmy-zengel/1` (`evidence.bay_jimmy()`). Nothing is preselected, and no value enters a scenario until the user
adopts one record into one input.

**Sources.** Each source is read independently of `recovery_trajectories` and `projections.evidence`; tests check the
two agree.
- `data/external/zengel2022/zengel2022_griidc_erosion.xlsx`: field positions and plot types.
- `data/external/zengel2022_meta/dataset_compiled_for_GRIIDC.xlsx`, source "Zengel (B)": total cover.
- `data/external/zengel2015/zengel2015_group_means.csv`: S1 Table tPAH group means.

Digests are raw bytes for the workbooks and `portable-text-v1` for the CSV.

**Plot groups:**
- untreated, heavily oiled (9 plots);
- manual removal (5 plots);
- mechanical removal (6 plots with positions, never from the 4 Dec 2010 origin);
- unoiled reference (5 plots).

**Records:**

| Kind | Record ID | Value | Fills |
| --- | --- | --- | --- |
| Cumulative retreat | `bj-position:<group>:<date>` | Group mean since 4 Dec 2010, m | Initial offset |
| Retreat rate | `bj-rate:<group>:<cutoff>` | M0 slope through the origin on surveys up to the cutoff, m/yr | The untreated rate fills the reference `retreat_rate`. A reference-plot rate fills `retreat_rate` as a plot-group transfer, or the decaying `background_rate` as a condition transfer. A manual-group rate is context only. |
| Vegetation cover | `bj-cover:<group>:<year>` | Total cover, % | Initial cover. Reference plots can also fill the logistic `target_cover` as a condition transfer. |
| Soil tPAH | `bj-tpah:<group>:<year>` | Group mean of 43-45 compounds, mg/kg, 0-10 cm | Initial concentration. Reference plots can also fill `background` as a condition transfer. |
| Coordinates | `bj-plot-edge:<transect>` | First dated edge position on or after the origin, as published | Moves a point; changes no input |

The untreated reference rate at the last cutoff (5 Oct 2016) is 2.193348 m/yr, the same as the frozen rule-B rate.

**Hard blocks** (`assess_value`; adoption is impossible):
- wrong endpoint, parameter, unit or domain;
- a point that names a 100 m NAIP edge cell (for example `8018_32612`, the cell holding the Bay Jimmy marker) or is
  an observed station. A plot transect is never equated with a NAIP cell or a station.
- for tPAH, an analyte that is not a PAH sum of 43-45 compounds, or that does not state a compound count. "58-PAH",
  "16 PAH" and "PAH" are all blocked; write, for example, "tPAH (43-45)".
- for tPAH, a matrix that is not soil or sediment, or a depth other than 0-10 cm. 0-0.1 m is accepted; DIVER 0-2 cm and
  0-5 cm are blocked.

**Transfers** (allowed only after an explicit tick; the codes are stored with the value):
- `different_location`;
- `temporal_before_availability`;
- `observation_date_differs` (an initial state observed more than 31 days before the scenario start);
- `spatial_offsite` (more than 100 m from the group's transects, or from any Bay Jimmy transect for a condition
  transfer);
- `habitat_mismatch`;
- `group_condition` (a record from another plot group "assumes the point is in that condition");
- `basis_unverified` (tPAH always, because the dry or wet basis is not recorded).

**Adoption and re-verification.**
- `editor.preview_value` and `editor.adopt_value` change exactly one input, with origin `evidence_adopted`, a
  `projection_evidence` `source_ref`, `as_of` and an `adoption` record.
- `editor.adopt_coordinates` and `editor.reverify` now handle both the Grand Bay and the Bay Jimmy adapters. Changing a
  source file gives `source_changed`.
- The page shows the records in an "Inspect and adopt Bay Jimmy records" expander in the Evidence section.

**Limitations.** These are descriptions of one site's plots, not forecasts.
- The 2015 and 2022 papers report the same plots, which also calibrate the composer's treatment terms.
- The cover digest covers the vegetation workbook only, although plot types come from the erosion workbook.
- Treatment-effect contrasts are never offered as effect sizes. Paired treatment readiness is in
  `results/ml_benchmarks/treatment_data_readiness.*` (see [F6_TREATMENT_RECORDS.md](./F6_TREATMENT_RECORDS.md)).

## Three outcomes side by side (V6 Session 7)

`scenario_studio/bundle.py` (`shoreline-scenario-bundle/1`; export record `shoreline-scenario-outcomes/1`) is a derived,
read-only view of an ordinary `shoreline-scenario-workspace/1` workspace. It adds **no schema field, input or identity**:
workspace input identities, scenario input digests and calculation IDs are unchanged, and the bundle is not part of
`identities` or `versions` in a run manifest.

**Outcomes.** The existing, independent endpoints, each with its own equation version, inputs, origins and badges:

| Panel | Endpoint | Unit |
| --- | --- | --- |
| Shoreline retreat (m) | `cumulative_shoreline_retreat` | m |
| Total vegetation cover (%) | `total_vegetation_cover` | % (differences in percentage points) |
| Soil contaminant concentration | `soil_contaminant_concentration` | the scenario's stated unit, with analyte, matrix, depth and mass basis |

**Builder** (`BundleSpec`, `add_to_draft`; page: the "Add one schedule for all three outcomes" expander in the workspace
editor). Shared point(s), start date, horizon, cadence and one named intervention schedule (effect start and end, optional
cover peak) with an optional Evidence Assessment `technique_code` are entered once. One ordinary `/1` scenario is written per
applicable endpoint through the editor API and stays editable. Cover is written only for vegetated points (salt marsh,
mangrove), as in the quick view. Inputs are left not entered (never zero) unless the labelled illustrative starters are
requested; an invalid request raises `BundleError` and changes nothing.

**View** (`bundle_of(ws)`, `from_draft(draft)`). Scenarios are grouped into arms by (intervention name, technique code), plus
a reference-only arm. Every (point, arm, endpoint) cell has exactly one status: `calculated`, `missing_inputs`, `domain_error`,
`calculation_error`, `endpoint_not_implemented`, `not_applicable` (cover on a non-vegetated point, even if a scenario
calculates it), `not_configured`, `invalid_input` (this endpoint's scenario fails validation; `from_draft` still calculates
the valid ones) or `ambiguous` (two scenarios give the same cell; neither is shown). **Strict independence:** a missing,
non-applicable, out-of-domain or invalid endpoint never blocks, changes or fills in another; only a shared-part problem (an
invalid point, for example) blocks every cell, and then nothing is fabricated.

**Checkpoints.** Each scenario's start date, every 1 January strictly inside its horizon and its end date. A checkpoint
outside an endpoint's horizon is left empty: nothing is interpolated or extrapolated. On a concentration event date the
intervention value is the post-event value.

**Ledger.** One row per input of every scenario in the bundle (endpoint, role, point, parameter, value, unit, origin, badge,
source reference or missing reason), the concentration metadata, and each arm's screening annotation (state, message) from
`screening.py`. A screening annotation never changes a value.

**Coupling.** None. The Phase C coupling check (`validation/coupling_check.py`, [results](../results/ml_benchmarks/coupling_summary.txt))
did not pass its gate, so the endpoints stay uncoupled; no coupled equation exists behind any `/1` identifier.

**Exports and replay.** `outcomes.json` (statuses, checkpoints, ledger; runtime block), `outcomes.csv` (`bundle.CSV_COLUMNS`,
one row per point, arm and checkpoint, the three endpoints side by side) and `outcomes.html` (standalone page, no script).
`replay.artifacts` adds them to the run folder only when a workspace has scenarios of at least two of the three endpoints, so
every single-endpoint run folder keeps its exact file set. The manifest then records a `bundle` block (versions, files, cell
status counts). `verify` compares `outcomes.csv` exactly and `outcomes.json` / `outcomes.html` without their runtime blocks:

```text
python -m src.shoreline_remediation.scenario_studio run --input quick_scenario_workspace.json --output runs/q1 --reference quick_scenario__outcomes.json quick_scenario__outcomes.csv quick_scenario__outcomes.html
python -m src.shoreline_remediation.scenario_studio verify --run runs/q1 --reference quick_scenario__outcomes.csv
```

**Page.** The quick view and the workspace editor show a "Three outcomes side by side" section: a status table (point, arm,
three outcomes), three bordered panels on one shared time axis, a checkpoint table, the ledger expander and the three
downloads. In the editor the view is live for any draft with at least two endpoints (downloads appear once every scenario is
valid). No V6 ML/GP model, no `process_model_v3` and no `run_decision()` call is involved.

**Tests.** `tests/test_scenario_bundle.py` (unit, identity, CLI replay and AppTests) and `tests/test_coupling_check.py`.

## Not yet implemented

- No sampling, corner combinations or joint sensitivity.
- **Deferred from S4, now built in V6 Session 3:** the Bay Jimmy observation adapter (see
  [Bay Jimmy plot-group records](#bay-jimmy-plot-group-records-v6-session-3)).
- **Screening:** annotations are habitat-level only (no point-level oil, oiling, exposure or season).
- **Evidence:** no Guadalete or international value is adoptable. Bay Jimmy values are plot-group means at one site.
- **Equations:** vegetation growth or succession, persistent cover effects, chemistry processes other than first-order
  decline to background, and concentration increases.
- **Version 1 limits:** piecewise reference rates, more than one intervention per scenario, antimeridian bounding boxes
  are not supported. Aggregation is only the opt-in weighted mean described in S6.
