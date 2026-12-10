# V8.2 user guide

Audience: stakeholders, responders, scientists and reviewers who use the dashboard. Every statement below was checked
against the code named beside it. This guide describes software behaviour; it is not a statement that any model is
validated beyond what `models/registry.json` says (only `edge_loss_v1` and `pah_decline_v1`, within Deepwater Horizon
scope; see `docs/V8_2_MODEL_VALIDATION_REPORT.md`). No expert review is claimed anywhere in the platform.

Start the dashboard with `streamlit run src/shoreline_remediation/dashboard.py` (`docs/V8_2_DEPLOYMENT_GUIDE.md` section 1).
A page is chosen with the navigation bar or with `?page=` in the address (`src/shoreline_remediation/ui_nav.py`). Page-by-page
detail is in `docs/V8_2_DASHBOARD_GUIDE.md`.

## 1. Two kinds of output: keep them apart

| What you see | Where it comes from | What it is not |
| --- | --- | --- |
| Evidence Assessment (Remediation Advisor) | `run_decision()` in `src/shoreline_remediation/decision_pipeline.py`: rule screening, cited evidence, scoped recommendations | Not a validated forecast and not permission to treat |
| Model numbers (retreat, soil PAH, vegetation) | Registered models, each labelled with an applicability status (section 3) | Not validated outside the registry scope |
| Scenario Studio trajectories | Arithmetic on assumptions you or the starter values supply (`src/shoreline_remediation/scenario_studio/`) | Not a forecast; never sets a recommendation |
| Research layers (maps, monitoring, updating) | Committed result tables (`results/v8_1_dashboard/`, `results/v7_5_monitoring/`, `results/v8_2_tide/`) | Descriptive; they feed no forecast |

Natural recovery is the reference every option is compared with. An evidence-based decision not to recommend an
intervention is a valid outcome.

## 2. Assess a site (Remediation Advisor)

Open **Remediation Advisor** (`?page=site`).

1. Choose the shoreline type with the habitat control (labelled "Habitat"; collapsed label, one segment per type): Salt marsh,
   Mangrove, four sand/gravel beach types, and rocky shore types (`site_view.HABITATS`).
2. Choose the place. For salt marsh the control is "Site": the worked example, "Pick a Louisiana edge cell" (basin, SCAT
   maximum oiling, "In-scope cells only") or "New site (enter values)". A cell picked from a map record carries observed
   SCAT and ESI values; typed values are your own.
3. Set the oil and oiling in the scenario. Oiling class is never invented: if it is not given, the pipeline assumes no oil,
   the PAH row is outside its validated scope, and the page says so (`guided_assessment.OILING_NOT_GIVEN_TEXT`).
4. Press **Run assessment**.
5. Read the **Assessment steps** panel at the top. Seven steps: Location, Habitat, Oil and oiling, Intervention
   screening, Recovery, Report, Monitoring. Each is done, needs attention, pending or not applicable, with a provenance
   pill (observed, hypothetical, insufficient) for the first three (`src/shoreline_remediation/guided_assessment.py`). If you
   change inputs after a run, the steps say the results are stale and you must run again.

The results then show the finding, the screening outcome, the options, trajectories and a research monitoring checklist.

## 3. Read the applicability status and the display categories

Applicability status of a model number (`src/shoreline_remediation/applicability.py`):

| Status | Meaning | Number shown? |
| --- | --- | --- |
| `validated_in_scope` | Inside every documented scope dimension and the registry state is validated | Yes, as a validated prediction within its scope |
| `experimental_in_scope` | Inside the data the model was built on, but the registry state is not validated | Yes, labelled experimental |
| `extrapolation` | Inputs present and habitat supported but outside the validated geography, horizon or input quality | Yes, labelled an extrapolation; never graded validated |
| `abstain` | Missing or invalid inputs, unsupported habitat, or mismatched analyte/matrix/depth | No number |

Proximity to a validated area is not applicability. Out-of-scope sites are never raised to "validated" or "recommended"
by their forecast.

Recommendation categories (`decision_pipeline.CATEGORY_LABELS`):

- **Recommended**: evidence of benefit, no harm flag, and the input is inside the scope where the evidence was gathered.
- **Conditional**: allowed but harm flagged under some conditions, mixed evidence, or benefit evidence from outside its scope.
- **Natural recovery with monitoring (reference option)**.
- **Allowed, no demonstrated benefit over natural recovery**.
- **Insufficient evidence**: no comparison with natural recovery is possible.
- **Excluded**: removed by a hard constraint or evidence of harm.

"Eligible" means not ruled out; it does not show that an option works. Order within a category is a display
convention unless a benefit interval separates options (`decision_pipeline.RANK_BASIS_TEXT`). Whole-report outcomes
include "Outside the scope of this tool" and "Unsupported habitat: no screening, comparison or recommendation was made".

Example records generated from the committed tree (`results/v8_2_reports/`): Bay Jimmy cell `8018_32612` (scope tier
`validated`, outcome `intervention_recommended`), a bedrock shoreline (scope tier `rules_and_literature`, no forecast) and
"kelp" (`unsupported_habitat`, abstained).

## 4. Download the assessment record

After a run, **Assessment record (ZIP)** (key `dlz_<habitat>`) contains `report.html` (readable without the app),
`report.json` and CSV tables (`src/shoreline_remediation/assessment_report.py`, bundle version `assessment-report-v1`). It reformats
the run's own report; nothing is recalculated. Its 14 sections: executive assessment, site and spill, map and
environment, intervention screening, available trajectories, evidence, applicability, uncertainty, monitoring,
assumptions, sources, versions, reproducibility, limitations. The reproducibility section holds a SHA-256 digest of the request
(`request_digest`); see `docs/V8_2_REPRODUCIBILITY_REPORT.md`. A separate **Download report (HTML)** button gives the
earlier report format. The ZIP states, in its limitations, that no expert review is claimed.

## 5. Research map and coordinate lookup

Open **Evidence & Confidence**, tab **Research layers**, section **Applicability map**. Choose the model (marsh-edge retreat
or soil PAH decline), filter by status and basin, and read the 2 km blocks. To check a coordinate, enter latitude and
longitude in the lookup (`research_layers.locate`):

- A point inside a mapped 2 km block (centre distance up to 1.42 km) gets the block's dominant cell status, labelled as a
  block summary, not this exact point.
- Any other point gets no status. Proximity is not applicability; use the Remediation Advisor, which computes the status
  from the point's own inputs.

## 6. Compare several sites

Open **Explore Shorelines** (`?page=landing`) and choose the map mode **Several sites (compare)**
(`ui_intl_cases.VIEW_LABELS`). Import a CSV (file upload or pasted text), or add one site by coordinates.

CSV columns (`src/shoreline_remediation/multisite.py`): required `site_id`, `lat`, `lon`; optional `habitat`, `label`
(aliases accepted: `id`, `name`, `latitude`, `longitude`, `lng`, `long`, `shoreline_type`). Example:

```
site_id,lat,lon,habitat,label
bayjimmy_1,29.43598,-89.83912,salt marsh,Barataria cell
```

Rules and caps: `site_id` is 1-64 letters, digits, space or `_ . : -` and unique; coordinates are validated; at most 200 sites
per file, workspace or group; file size at most 1,000,000 bytes; UTF-8 text. A file over a cap is rejected whole;
an invalid row is reported with its row number and the valid rows are kept. Groups can be saved and restored as JSON.

The comparison table lists, in input order, availability and missingness (applicability per model, evidence records for the
habitat class, attributes available and missing). It is not a risk score, priority or ranking, and a missing attribute is
missing, not low risk. **Build batch assessment** exports CSV/JSON; with the engine option ticked, the Evidence Assessment
runs only for sites matching a Louisiana SCAT cell record and at most 25 sites per export; every other site gets profile and
applicability only, and the export says so per row.

## 7. Explore a hypothetical scenario (Scenario Studio)

Open **Explore Shorelines**, mode **Any shoreline point (Scenario Studio)** (alias `?page=studio`, with `qlat`, `qlon`,
`qshore`). Click the map, jump to a region or type a coordinate, choose the shoreline type, a horizon (3 to 30 years) and up
to 3 treatment options to compare against a no-intervention reference. Three tabs show shoreline retreat, vegetation
cover and soil contaminant concentration side by side, each with its own status.

Every trajectory is a hypothetical calculation from illustrative starter values or your own assumptions, at a point with no
observations. Provenance badges (Measured, Derived, Evidence adopted, Illustrative starter, User assumption,
Unavailable; `scenario_studio/badges.py`) sit beside inputs and results. If several techniques share untouched starter
values, the page warns that coinciding lines are not equal efficacy. Sensitivity is a scenario range, not a prediction
interval. Downloads: summary (HTML), workspace (JSON) and trajectories (CSV). A saved workspace can be replayed offline with
`python -m src.shoreline_remediation.scenario_studio run --input <file> --output <new dir>`.

## 8. Update with observations (experimental)

Open **Research layers**, section **Observation updating** (`src/shoreline_remediation/assimilation.py`). The form takes a forecast
of marsh-edge retreat rate (m/yr) with its interval, level and status, and one measured rate with its error and source, all
entered by you. The update refuses unless the observation is the same quantity and unit with a finite value, a positive
error and a source. The data layer also checks, whenever the forecast declares them, the same spatial support, date,
matrix and depth interval; the form in the dashboard exposes only value, error and source. A different quantity (for
example a satellite water-fraction trend) is refused because no validated observation operator links it to an edge-loss
rate. The original forecast is kept beside the updated estimate; the update assumes a normal reading of the interval, is
labelled EXPERIMENTAL, changes no model status, and an updated extrapolation stays an extrapolation.

## 9. Monitoring checklist

Each assessment has a collapsed **Research monitoring checklist** (`src/shoreline_remediation/monitoring_checklist.py`), downloadable as
CSV. Items come from abstentions, scope reasons, assumed inputs, forecast endpoints and missing-information fields of the
report, each traced to its report field. They are research considerations with no invented frequency, deadline or
threshold, are not operational requirements, and are listed in report order, not ranked.

## 10. What the platform will not do

- Rank treatments by effectiveness or predict treatment effects: treatment evidence stays below its frozen gates
  (`research_layers.DISCONNECTED_TEXT`).
- Produce coupled cross-endpoint predictions or a composite ecological recovery score: retreat, vegetation and
  contamination keep independent models and status.
- Treat eligibility as effectiveness, or observed recovery as a causal treatment effect.
- Infer marsh loss from satellite water fraction, or sea-level rise from acquisition-time water levels
  (`docs/V8_2_TIDE_CONTROLLED_MONITORING.md`).
- Fill missing oiling or inputs, use Louisiana values elsewhere, or substitute synthetic observations.
- Call a model validated because it runs, or claim human verification or expert review.
