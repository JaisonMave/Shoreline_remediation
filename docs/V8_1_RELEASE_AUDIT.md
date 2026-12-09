# V8.1 independent release audit (W81-1)

Branch `model_v8.1`, created from the verified V8 tip `31ce711`, 9 December 2026. This is an **agent audit**, not
independent human review. It checked the final V8 changes, source code, model registry, tests and commit history.
The V8 reports themselves are kept unchanged as the historical record; this document is their errata. The guard
enforces that the V8 record does not change.

## 1. Summary

| # | Finding | Severity | Action |
| --- | --- | --- | --- |
| A1 | Class-specific PAH half-lives were labelled validated anywhere inside the all-station DWH box. Every classed station lies at or west of −88.82; the 31 stations further east are "unknown" class | **Unjustified validation label** | Fixed (labels only): a class half-life needs the site inside the stations of its own class |
| A2 | **Grand Bay** (30.38 N, 88.41 W) was reported as in scope for `pah_decline_v1` (V8 finding 6; V7.0 report; AD-011) | **Wrong claim** | Corrected: extrapolation for every SCAT class; see §3 |
| A3 | A site with no SCAT oiling is run as "no oil" (AD-013), and its "none"-class half-life was still shown as validated | **Unjustified validation label** | Fixed: an assumed oiling class is never validated |
| A4 | `applicability.assess()` graded `edge_loss_v1` (and the composer) validated for **any** point inside the Louisiana training box with supplied inputs, even if not one of the 12,696 mapped in-scope cells | **Box treated as sufficient** | Fixed: validated only with `site_confirmed=True`; otherwise extrapolation with reason |
| A5 | V8 finding 2: "1,824 rows reduce to one study, one site and one spill per salt-marsh cell" omits the exception: surface-washing agents have 2 (mesocosm/laboratory) studies | Overstated (minor) | Erratum |
| A6 | V8 reports say no human row-level verification exists, but do not say the 100 AI-extracted rows carry `owner_verified_blanket_2026-12-09` (a blanket attestation, not a row check) | Omission | Erratum; W81-3 review tool separates the two |
| A7 | E-V64-2a: V8 reports only the hierarchical/oiling models. In the same run `Quantile_L1` beat `OLS_M1` on point error (MAE 1.249 vs 1.296; difference −0.046, 95% CI −0.058 to −0.034) but failed the heavy-cell bias gate | Omission | Erratum: "every alternative failed" holds only because gates include bias and intervals |
| A8 | V8 release table lists V64-4 (contaminants) as "Blocked (external)" while its experiment E-V64-4a is NO-GO | Cosmetic | Erratum: the task is blocked for lack of independent PAH data; its experiment is NO-GO |
| A9 | V8 finding 14 quotes the V6.3-era run (2,232 passed, 850 MB); the final V8 run was 2,285 passed, 834 MB | Cosmetic | Erratum |
| A10 | `docs/V8_ARCHITECTURE.md` shows `dashboard.py`; the file is `src/shoreline_remediation/dashboard.py` | Cosmetic | Erratum |

About 75 further claims were checked and hold: the registry counts (2 validated, 9 experimental: 4 with adapters and
5 card-only), all commit hashes, model-card numbers, experiment numbers, batch counts, protected paths, and the claim
that `multi_endpoint`, `assimilation` and `trajectory_categories` are not wired into the UI. Model parameters and values
are unchanged by every fix (tests assert the card values).

## 2. Scope logic: are bounding boxes treated as sufficient?

| Model | Before V8.1 | After V8.1 |
| --- | --- | --- |
| `edge_loss_v1`, composer | Engine (`run_decision`): validated only for mapped cells with status `in_scope` (correct). `assess()`: the box alone sufficed (A4) | `assess()` needs `site_confirmed`; the batch passes the cell status, so its counts are unchanged (12,696 validated) |
| `pah_decline_v1` | All-station box (LA to AL) for every oiling class (A1); assumed oiling validated (A3) | Class box per SCAT class; assumed oiling is outside scope; "unknown" class uses the pooled fit and the all-station box |
| `veg_recovery_v1` | DWH station box (experimental anyway) | Unchanged: the curve is not a per-class fit, so the class rule is not applied to it |
| `beach_sand_persistence_v1` | DWH SCAT box (experimental) | Unchanged |
| Mangrove | No box; every site is an extrapolation | Unchanged |

**What a box still cannot establish.** Even the class box is a rectangle. Measured from the 31,501 mapped cells still
validated for a class half-life to the nearest station of the same class: median 1.5 to 9.4 km depending on the class,
95th percentile 11 to 52 km, maximum 55 km (`results/v8_1_audit/pah_class_scope_impact.json`). No distance threshold was
added, because none was pre-specified and choosing one now would be arbitrary. This is recorded as a limitation. The
next scope refinement should be pre-registered: for example a convex hull or a nearest-station rule, decided before
looking at its effect.

**Impact on the 45,404 mapped Louisiana cells** (`validation/v8_1_pah_class_scope_impact.py`):

| `pah_decline_v1` status | V8 | V8.1 |
| --- | --- | --- |
| validated_in_scope | 38,953 | 31,501 |
| extrapolation | 367 | 7,819 |
| abstain | 6,084 | 6,084 |

7,452 cells moved to extrapolation. By basin: Breton 3,683, Terrebonne 2,220 and Birdfoot 1,549. By class: none
6,711, moderate 373, very light 224, heavy 103 and light 41. They lie outside the extent of the stations of their own
class, mostly in the east (Breton Sound, Birdfoot delta) and the west. `edge_loss_v1` counts are unchanged. The frozen V8
output `results/v7_5_batch/` is not overwritten.

## 3. Grand Bay PAH applicability, requirement by requirement

| Requirement of `pah_decline_v1` | Model (card, station data) | Grand Bay | Verdict |
| --- | --- | --- | --- |
| Habitat | DWH salt-marsh stations; `Spartina alterniflora` dominates the Louisiana stations (species not recorded per station) | Map points have WorldCover "herbaceous wetland" and Global Tidal Marshes 2020 marsh. Dominant species is not recorded in the repository (often described as *Juncus roemerianus* marsh; not verified here) | Habitat class matches (salt marsh); species composition differs and is not checked. **Not established as equivalent** |
| Contaminant | Sum of 58 PAHs, DWH MC252 oil | No PAH measurement at Grand Bay in the repository | Analyte definition matches only if a user supplies a DIVER-type 58-PAH sum; no observation available |
| Matrix and depth | Marsh soil, 0–2 cm (682 of 684 station-campaign rows) | None measured | Must be supplied; otherwise not testable |
| Oiling class | SCAT class within 100 m; class-specific k fitted on LA stations (plus 1 MS light station) | No SCAT class in the platform's Grand Bay points. The 5 nearest DWH stations (0.8–2.8 km, Alabama) and the 15 MS stations are **all "unknown" class** | Class half-lives: **extrapolation** (A1). Pooled/unknown fit: geographically supported, see below |
| Time | Campaigns 0.97–3.64 years after the spill (2011–2013) | Any forecast for today is 16 or more years after the spill | A half-life is a rate; applying it beyond 3.64 years after the spill is **temporal extrapolation** (`assess` flags it when a horizon is passed) |
| Skill there | Held-out stations, M1 vs no change: Alabama ln-MAE 0.453 vs 0.459 (17 stations), Mississippi 0.586 vs 0.619 (16) | — | Skill near Grand Bay is marginal, and those stations inform only the pooled fit |

**Conclusion.** The V8 statement "Grand Bay lies inside the DWH PAH station area, so the PAH model is in scope there"
is not supported. The box was treated as sufficient. Only the pooled ("unknown" oiling) half-life is fitted with
stations near Grand Bay. Even that number is validated only for the quantity and period of the data: a 0–2 cm,
58-PAH soil sum, 1–3.6 years after the spill. At Grand Bay, the platform now shows class half-lives as extrapolations,
and shows any half-life for a site without SCAT oiling as outside validated scope (A3). Edge loss remains an
extrapolation there, as in V8.

## 4. Code changes (labels only)

| File | Change |
| --- | --- |
| `src/shoreline_remediation/applicability.py` | `PAH_CLASS_STATION_BOX`, `PAH_CLASS_KEY`, `pah_class_scope_reasons()`; `ModelScope.confirmation_text`; `assess(..., site_confirmed=False)`; `site_profile(..., site_confirmed=False)` |
| `src/shoreline_remediation/decision_pipeline.py` | `_pah_scope(ctx, by_class=True)` applies the class rule; `PAH_OILING_ASSUMED_REASON`; vegetation row uses the geography-only check |
| `validation/v7_5_batch_applicability.py` | Passes `site_confirmed` from the cell status (results unchanged; not re-run over the frozen V8 output) |
| `validation/v8_1_pah_class_scope_impact.py` → `results/v8_1_audit/` | Impact on the 45,404 cells and nearest same-class station distances |
| Tests | `tests/test_v8_1_pah_class_scope.py` (13); expectations updated in `test_v7_0_cases.py` (Grand Bay), `test_v6_3_applicability.py` and `test_v8_integration.py` (explicit `site_confirmed`) |

## 5. Registry, tests and history

- Registry (`models/registry.json`, protected): unchanged; guard PASS.
- Commit history `07dd524..31ce711`: 30 programme commits, linear, all on `model_v6.3`; no force push. V8.1 commits are on
  `model_v8.1` only.
- Test totals: see `docs/V8_1_RELEASE_REPORT.md`, written at the end of V8.1.
