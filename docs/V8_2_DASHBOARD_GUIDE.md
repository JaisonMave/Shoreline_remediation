# V8.2 dashboard guide

A page-by-page map of the current dashboard (`streamlit run src/shoreline_remediation/dashboard.py`). Control labels and
widget keys were read from the code; file names are given so each can be re-checked. Task-oriented instructions are in
`docs/V8_2_USER_GUIDE.md`; the architecture is in `docs/V8_2_ARCHITECTURE.md`. This guide does not claim that any
control was exercised in a browser beyond the real-browser audit recorded in `docs/V8_2_ARCHITECTURE.md` section 2 and the
screenshots listed in section 8.

## 1. Navigation and URLs

Entry point `src/shoreline_remediation/dashboard.py`; navigation `src/shoreline_remediation/ui_nav.py`. The navigation bar is a single
segmented control (key `page`) with four areas (`ui_nav.NAV_ITEMS`):

| Area (label) | `?page=` | Notes |
| --- | --- | --- |
| Overview | `overview` | Entry page |
| Explore Shorelines | `landing` (default) | One map page with three modes; `?page=studio` opens it in Scenario Studio mode |
| Remediation Advisor | `site` | Evidence Assessment |
| Evidence & Confidence | `evidence` | `?page=models` opens the same area on the Models tab |

Also routable: `legacy` ("Research and historical comparisons"; reached from a button inside Evidence & Confidence, nav
highlights Evidence & Confidence). `?page=studio` is a lossless alias (`ui_nav.PAGE_ALIASES`): it opens `landing` with
the map mode set to Scenario Studio, and the address bar keeps `?page=studio` while that mode is shown, so share links
with `qlat`, `qlon`, `qshore` are unchanged. `?focus=<point or cell id>` deep-links a map point (`ui_atlas.apply_focus_param`).
Unknown `?page=` values fall back to the default page. Back buttons: "Back to home" (to `landing`) and "Back to
Evidence & Confidence".

Sidebar: the evidence legend is shown on the Advisor, Evidence & Confidence and legacy pages.

## 2. Overview (`ui_overview.py`)

Hero headline and lead; "Where to start" with three entry cards, each with a button (keys `sr_ov_go_explore`,
`sr_ov_go_advisor`, `sr_ov_go_evidence`) that opens its area; "What we can and cannot say today" (four text cards);
"Three outcomes, each with its own status" (shoreline retreat, vegetation recovery, contaminant decline, each with the
registry-restated statuses). Data source: static text restating `models/registry.json` states; no model run.

## 3. Explore Shorelines (`ui_landing.py`, `ui_intl_cases.py`)

Top row: **Map mode** segmented control (key `home_view`) and the button "How evidence is graded" (opens an explanatory dialog).
Three modes (`ui_intl_cases.VIEW_LABELS`):

### 3a. Comprehensive map (all locations) (`ui_atlas.py`)
- **Go to location** select (key `atlas_location`): moves the map only; every location's points are always drawn.
- Map (pydeck, click to select a point; alt text describes it) with a legend; data attribution caption.
- Expander "Check a coordinate (keyboard alternative to clicking the map)": **Latitude**, **Longitude**, button **Select this
  point**. Only coordinates within the map's nearest-point radius (`atlas_points.NEAREST_M`) are matched; elsewhere the page
  directs you to Scenario Studio.
- Point panel for the selected point: habitat check ("Why this habitat check"), "Inputs at this point (what is known)",
  "Research comparison (not an operational forecast)" (edge_loss_v1 beside the development model HT-1.0), "Why these
  grades", "Habitat evidence for this location", "How this compares with simple references (Louisiana held-out basins)".
  Buttons: "Open in Scenario Studio" (or "... (hypothetical only)" when the point has no model inputs), "Study location
  evidence", and for a Louisiana cell the place and scenario panel with one **Run assessment** button (key `home_run`),
  "Use Bay Jimmy (worked example)" and "Clear selection" (`ui_site_panel.py`).
- Expander "All locations: points, inputs and forecasts": select a location and **Download this table (CSV)**.
- Data: map point inventory (`atlas_points`), habitat gate (`atlas_habitat`), registered model forecasts; statuses are the
  applicability statuses.

### 3b. Any shoreline point (Scenario Studio) (`ui_scenario_quick.py`)
Hypothetical scenarios; never calls the Evidence Assessment for its numbers.
- **Jump to region** select; click map; expander "Type a coordinate instead (keyboard alternative)" with **Latitude (WGS84)**,
  **Longitude (WGS84)** and **Use these coordinates**.
- Panel "Point and scenario": **Shoreline type at this point** select, **Scenario horizon (years)** slider (3 to 30),
  "Name of the assumed intervention (when no technique is chosen)", **Compare treatment options (up to 3)** multiselect,
  model source radio ("Source") and expander "Model inputs at this point" (number inputs, empty until you enter them).
- Three tabs: Shoreline retreat, Vegetation cover, Soil contaminant concentration; each has a **Curve shape** select and its own
  status and provenance badges. Expander "Assumptions behind these trajectories" (editable timing per intervention) and
  **Reset to the starter values**.
- Buttons: "Open the full assessment" (to the Advisor), downloads **Download summary (HTML)**, **Download workspace (JSON)**,
  **Download trajectories (CSV)**; a bundle panel (`ui_scenario_bundle.py`).
- Data: user assumptions and illustrative starter values (badges: Measured, Derived, Evidence adopted, Illustrative
  starter, User assumption, Unavailable; `scenario_studio/badges.py`).

### 3c. Several sites (compare) (`ui_multisite.py`, `multisite.py`, `site_profile.py`)
Controls and keys: **CSV file (site_id, lat, lon; optional habitat, label)** uploader (`ms_upload`); **Or paste CSV text**
(`ms_text`); checkbox **Replace the current workspace instead of adding to it** (`ms_replace`); button **Import sites**
(`ms_import`); expander "Add one site by coordinates" (`site_id`, `lat`, `lon`, `habitat (optional)`, **Add site**,
keys `ms_one_*`); **Group name** (`ms_group_name`), **Save workspace as group** (`ms_group_save`), **Saved groups** select
(`ms_group_pick`), **Load group** (`ms_group_load`), **Download group (JSON)** (`ms_group_dl`), **Restore a group file (JSON)**
(`ms_group_up`) and **Restore group** (`ms_group_restore`); **Clear workspace** (`ms_clear`).
Outputs: Comparison table; checkbox "Run the Evidence Assessment engine where possible ..." (`ms_engine`, off by default);
**Build batch assessment** (`ms_batch`); **Download CSV** (`ms_dl_csv`) and **Download JSON** (`ms_dl_json`); per-site
"Site profiles" expanders (attributes by group with unit, provenance, source, date, resolution; model applicability).
Limits: 200 sites, 25 engine runs, 1,000,000 bytes per CSV. Rows stay in input order; no risk score or ranking.

## 4. Remediation Advisor (`site_view.py`, `ui_site_panel.py`, `ui_results.py`, `guided_assessment.py`)

- **Habitat** segmented control (key `site_habitat`): Salt marsh, Mangrove, Fine-to-medium sand beach, Coarse sand beach,
  Mixed sand and gravel beach, Gravel beach, and rocky shore types by ESI code (`site_view.HABITATS`).
- Salt marsh: **Site** radio (key `site_mode`): worked example, "Pick a Louisiana edge cell" (**Basin** `pick_basin`,
  **SCAT maximum oiling** `pick_oil`, **In-scope cells only** `pick_scope`) or "New site (enter values)" with the toggle
  "Enter the four edge-loss model inputs for a forecast (outside the validated scope)" (`new_inputs_on`) and number inputs.
- Scenario inputs: oil category, optional expander "Optional: season and a named oil" (season of cleanup; "Search NOAA ADIOS
  oils by name"; "Matching oils"). Expander "Change place or scenario" (open before a run, collapsed after).
- **Run assessment** (key `run_<habitat>`, primary). Stores the run; the results show the current run, with a warning if inputs
  changed since.
- Panel "Assessment steps: N of 7 steps complete" (seven steps, state icons, provenance pills).
- Results (`ui_results.py`): finding and "Screening outcome", option groups by category, trajectories per endpoint, "Research
  monitoring checklist (N item(s))" expander with **Download checklist (CSV)** (`<habitat>_mon_csv`), technical areas
  ("Methods and sources", "Option evidence in detail (current inputs)", "Model assumptions and limitations", "Technical trace",
  "Provenance of the literature priors"). Downloads: **Download report (HTML)** (`dl_<habitat>`) and **Assessment record
  (ZIP)** (`dlz_<habitat>`). Button "Held-out test on Models" opens the model page for the referenced model.
- Data: `decision_pipeline.run_decision()` only; the progress panel and the record read its `DecisionReport` and recompute nothing.

## 5. Evidence & Confidence (`ui_confidence.py`)

Top to bottom: "What the evidence supports" (plain-language findings), "Treatment evidence" (frozen treatment feasibility
matrix, counts of records and techniques), then **Go deeper** with four tabs and a final button "Research and historical
comparisons" (key `ec_open_legacy`; opens `legacy`).

| Tab (`ui_confidence` constant) | Content | Source |
| --- | --- | --- |
| Models and validation | Registry-driven model pages (`ui_models.py`): intended use, held-out tests, gates | `models/registry.json`, `results/` |
| Model performance | **Model** select (key `mp_model`); toggle "Include subgroup rows (basin, oiling class)" (`mp_subgroups`); header, metrics, comparable baselines, "Failed or not-adopted alternatives", "Gates, selection and limitations", "Cross-model view" | `model_performance.py`, committed artifacts, each metric with a source path |
| Evidence records and citations | Evidence explorer (`ui_evidence_explorer.py`) | `evidence_catalog` |
| Research layers | One section at a time via **Research layer** segmented control (key `rl_section`); banner states that treatment rankings, treatment-effect predictions and coupled predictions are not connected | `research_layers.py`, `ui_research_layers.py` |

Research layer sections (`ui_research_layers.SECTIONS`):

- **Applicability map**: **Model** radio (`rl_model`: edge_loss_v1, pah_decline_v1), **Status** multiselect
  (`rl_f_status_sel`), **Basin** multiselect (`rl_f_basin`), 2 km block map with legend, count of blocks shown, status totals
  table, and the coordinate lookup form (**Latitude**, **Longitude**, **Find**; keys `rl_q_lat`, `rl_q_lon`). Data:
  `results/v8_1_dashboard/block_layers.csv`.
- **Number categories**: the five categories observed, validated, experimental, empirical, hypothetical
  (`trajectory_categories.py`).
- **Landsat monitoring**: per-block descriptive water-fraction table (C0), tide-stage warning, expander "Scene-level tide
  stage", and the V8.2 tide-controlled comparison (C1 next to C0). Data: `results/v7_5_monitoring/`, `results/v8_1_dashboard/`,
  `results/v8_2_tide/`. Descriptive; no forecast uses it.
- **Data availability**: availability table; no intervals added.
- **Data priorities**: **Action** select (`rl_action`: acquire missing model inputs, verify habitat, recheck imagery).
- **Observation updating**: form `rl_update_form` with Forecast, Interval low/high, Interval level, Applicability of the forecast,
  Measured rate, Measurement error SD, Source, and **Update with this observation**. Experimental.

## 6. Legacy and research (`?page=legacy`)

Historical scenario screening, kept for comparison. A warning states it is not the production recommendation path
(`dashboard.LEGACY_WARNING`).

## 7. Status labels used across pages

Applicability: Validated in scope, Experimental in scope, Extrapolation, Abstain (`applicability.STATUS_LABELS`,
`research_layers.STATUS_LABELS`); number categories (`trajectory_categories.LABELS`); recommendation categories
(`decision_pipeline.CATEGORY_LABELS`); input provenance pills (`ui_status.STATUS`); Scenario Studio badges.
Definitions are in `docs/V8_2_USER_GUIDE.md` section 3.

## 8. Screenshots

Real-browser captures (Chromium, desktop 1440x900 and phone) from `scripts/v8_2_screens.js`:

- Before: `docs/v8_2_screenshots/before/before_desktop_{landing,overview,site,evidence}.png`,
  `before_mobile_landing.png`, `desktop_evidence_research_layers.png`, `metrics.json`.
- After: `docs/v8_2_screenshots/after/after_desktop_{landing,overview,site,evidence}.png`,
  `after_mobile_{landing,overview,site,evidence}.png`, `desktop_evidence_research_layers.png`.

- Final (WP19): `docs/v8_2_screenshots/final/final_{desktop,mobile}_{landing,overview,site,evidence}.png`,
  `desktop_multisite.png` (multi-site workspace after importing two sites) and `desktop_model_performance.png`.
  Interactive browser checks (`scripts/v8_2_browser_checks.js`, results in `results/v8_2_verification/browser_checks.json`)
  imported sites in the multi-site mode, opened the Model performance tab and ran the Advisor to the assessment-record ZIP
  button and the monitoring checklist, with no exception or page error.

The element screenshots of the Research layers tab paint only the viewport-visible part.
