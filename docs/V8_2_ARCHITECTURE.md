# V8.2 architecture and information architecture

Status: WP01 audit (2026-12-10). §5 is extended as V8.2 packages land; the release version is in §6.

## 1. Code architecture (verified in code, not taken from reports)

```
dashboard.py ── ui_nav (4 areas + aliases) ──┬─ ui_overview / ui_landing (Overview)
                                             ├─ ui_landing → ui_atlas (Comprehensive map) | ui_scenario_quick (Scenario Studio mode)
                                             ├─ site_view (Remediation Advisor) → ui_pipeline → decision_pipeline.run_decision()
                                             │      └─ ui_results (advisor sections 1–6, trajectories) ← advisor_view (pure)
                                             └─ ui_confidence (Evidence & Confidence: findings, treatment matrix, tabs:
                                                    ui_models, ui_evidence_explorer, ui_research_layers ← research_layers (pure))
Pure science layer: applicability, trajectory_categories, assimilation, scenario_studio/*, decision_pipeline, model adapters
Review apps (separate processes): apps/hq11_annotation_app.py, apps/treatment_review_app.py ← human_review/*
```

There is one decision engine: `run_decision()`. Every view reads its `DecisionReport` and none recomputes a category.
Scenario Studio arithmetic (`scenario_studio/`) is separate and never calls `run_decision()`.

## 2. Four areas and the user journeys

| Journey | Entry | Path today | Friction found (WP01) |
| --- | --- | --- | --- |
| Emergency responder: "what may I do here, what must I avoid?" | Overview → Remediation Advisor | Pick habitat (8 tabs) → Place → Scenario → Run → sections 1–6 | No visible overview of how far the assessment is or which essential inputs are assumed. Oiling provenance is shown only inside section 1 after the run. The site page has 102 buttons, 16 of them under 24 px (desktop) |
| Scientist: "is this number validated here?" | Explore Shorelines map → point card | Click point → forecast card with status chips | Map opens at world zoom; Louisiana cells are tiny until the user zooms. There is no coordinate entry (only a location list) and no layer or status filter |
| Researcher: "which models, which data, what failed?" | Evidence & Confidence | Findings → treatment matrix → 3 tabs | The page is long: 4,155 px desktop, 6,211 px phone. Failed alternatives are spread over the model tabs. The Research layers tab (V8.1) is one long scroll |
| Stakeholder: "what can and can't you say?" | Overview | Hero + 4 limitation cards | Works. The hero's right half is empty space on desktop |

Measured with `scripts/v8_2_screens.js` (real Chromium at desktop 1440×900 and iPhone 13). Before-state screenshots and
metrics: `docs/v8_2_screenshots/before/`. Every page rendered with 0 Streamlit exceptions and 0 page errors.

## 3. Terminology to keep consistent

| Term | Use | Avoid |
| --- | --- | --- |
| Validated (in scope) / experimental / extrapolation / abstain | `applicability.STATUSES`, the same four labels everywhere | "confidence", "accuracy" for scope |
| Eligible | not excluded by harm or feasibility screening | "recommended" as a synonym; eligibility is not effectiveness |
| Natural recovery (reference) | the comparator of every option | "do nothing" |
| Hypothetical | Scenario Studio outputs | "forecast" for user-assumption arithmetic |
| SCAT oiling class, ESI | shown with a one-line gloss on first use | bare acronyms in headings |

## 4. Decisions (WP01)

1. Keep the four areas and the existing Streamlit framework. A framework migration is not justified: no audited
   journey failed because of Streamlit.
2. Add, do not duplicate:
   - a guided-assessment progress panel at the top of the Advisor (WP02);
   - coordinate entry, layer and status controls on the research map (WP04);
   - a multi-site workspace and site profile reusing the batch applicability engine (WP05/06);
   - a structured assessment export reusing the advisor view model (WP16).
3. Shorten long pages: Research layers becomes sub-sections chosen by a control rather than one scroll (WP03).
4. Scenario Studio and the recovery trajectory views already meet most of WP08/WP09. They are audited and verified, and
   rebuilt only where a defect is found.

## 5. V8.2 additions (filled in as packages land)

See §6 at release.
