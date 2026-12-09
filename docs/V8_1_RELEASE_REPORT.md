# V8.1 release report: scientific validation and research deployment

Branch `model_v8.1` (from `model_v6.3` at `31ce711`), 9–10 December 2026. Autonomous agent work authorised by the owner.
It is **not** independent human scientific review, and no model was promoted. Research use only; not operational.

## Verdict

All ten work packages are VERIFIED. What V8.1 can do without people and new data is done. The scientific bottlenecks now
need human labour, owner decisions or new data (blockers B-01 to B-07, `docs/autonomous_v8_1/BLOCKERS.md`). The
validated capability is unchanged:

- `edge_loss_v1`: DWH Louisiana marsh-edge retreat.
- `pah_decline_v1`: DWH marsh soil PAH, 0–2 cm.

The places where those models are labelled validated are now narrower and better justified.

## Work packages

| Id | Result | Record |
| --- | --- | --- |
| W81-1 Release audit | Four label fixes, values unchanged. A1: PAH scope uses the station box of the site's own SCAT class. A2: the Grand Bay PAH claim is corrected to extrapolation. A3: assumed oiling is outside the PAH scope. A4: a box alone no longer confers edge-loss validated scope. 7,452 Louisiana cells moved from PAH validated to extrapolation. Errata A5–A10 | `docs/V8_1_RELEASE_AUDIT.md`, `results/v8_1_audit/` |
| W81-2 HQ-1.1 annotation app | Sample drawn and frozen per protocol (335 cells, 92 evaluation chips; amendments A1/A2). Blind, randomised app with kappa and third-person adjudication; no labels exist | `docs/V8_1_HQ_1_1_SAMPLE_CLARIFICATION.md`, `docs/V8_1_ANNOTATION_REVIEWER_GUIDE.md`, `apps/hq11_annotation_app.py` |
| W81-3 Treatment review app | 318 rows, the 100 AI-extracted first. Accept/correct/reject is append-only and keeps original values. Automated checks are never shown as human verification | `docs/V8_1_TREATMENT_REVIEW_GUIDE.md`, `apps/treatment_review_app.py` |
| W81-4 New treatment data | New leads (Tate 2012; Nova Scotia Lee programme; others). No gate cell reaches M3 or M4 | `docs/V8_1_TREATMENT_DATA_SEARCH.md` |
| W81-5 Collaboration drafts | CWV Q1–Q7 email and four data requests. **Not sent** | `docs/V8_1_COLLABORATION_DRAFTS.md` |
| W81-6 Texas hold-out readiness | No candidate meets readiness; recommendation is to keep the hold-out unspent. No outcome accessed | `docs/V8_1_TEXAS_HOLDOUT_READINESS.md` |
| W81-7 PAH validation readiness | Independent validation is not feasible with public data now. A transfer-test protocol template is ready | `docs/V8_1_PAH_INDEPENDENT_VALIDATION_READINESS.md` |
| W81-8 Dashboard | New *Research layers* tab: applicability map, categories, Landsat monitoring, tide-stage check, priorities, same-quantity updating. Treatment ranking and coupling are not connected. Real-browser check on desktop and iPhone 13 | `docs/V8_1_DASHBOARD_INTEGRATION.md`, `docs/v8_1_screenshots/` |
| W81-9 Deployment | Fresh clone runs; startup under 1 s; about 413 MB per session. Public release is blocked by 48 third-party PDFs, the missing licence, and ephemeral label storage | `docs/V8_1_RESEARCH_DEPLOYMENT.md` |
| W81-10 Manuscript | Outline with results inventory R1–R13, figure plan and limitations | `docs/V8_1_MANUSCRIPT_OUTLINE.md` |

## New scientific observations

- **PAH scope (A1):** nearest same-class station distances reach 55 km even inside the class boxes. A box is necessary,
  not sufficient. No distance threshold was pre-specified, so none was added.
- **Tide stage at Landsat time (W81-8):** in five of six monitored blocks, the water level at image time rose
  1.3–2.0 cm per year over 2014–2024 (NOAA CO-OPS gauges 19–49 km away). The V7.5 water-fraction indicator is
  therefore partly tide-confounded. A banded, tide-controlled indicator looks feasible but needs pre-registration.

## Verification

- Full suite, one process (`python -m pytest -q -p no:cacheprovider tests/`): 2,323 passed, 2 failed, 3 skipped.
- Both failures came from new V8.1 data files: the data catalogue lacked them, and an independence-audit role was
  missing. Both are fixed, and `tests/test_data_catalogue.py` and `tests/test_intl_cases.py` then passed (89 tests).
  New V8.1 tests: 13 + 9 + 10 + 8.
- `scripts/autonomous_guard.py protected` PASS at every commit: the frozen protocols and HQ-1.1 sample are unchanged,
  and the V8 record is unchanged against `31ce711`.
- Real-browser checks (Chromium via Playwright): dashboard and both apps, desktop and phone, 0 exceptions.

## Constraints kept

- No artificial human labels.
- Automated checks are never called human verification.
- The Texas hold-out is unspent.
- EVTHD and Refugio stay closed.
- No external correspondence sent.
- Nothing published or purchased.
- No treatment-effect or operational claim.
- Pushed only to `origin/model_v8.1`.

## Owner and human actions (in priority order)

1. Send the CWV Q1–Q7 request (R1) and the data requests R2–R5, if agreed.
2. Recruit two HQ-1.1 reviewers and an adjudicator (local app run recommended).
3. Recruit a domain reviewer for the 318-row treatment package.
4. Decide on the Texas post-2018 hold-out (recommendation: keep it unspent until a candidate meets readiness).
5. Before any public deployment: choose a licence and remove or clear the third-party PDFs.
