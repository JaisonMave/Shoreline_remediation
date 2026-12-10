# V8.2 Owner action guide

What only the owner (or people the owner engages) can do. Agents prepared each item but did **not** perform it: no
correspondence was sent, no human task was marked complete, no licence was chosen, nothing was deployed publicly and no
protected outcome was opened. Blocker ids follow `docs/autonomous_v8_2/BLOCKERS.md`.

| # | Action | Why it matters | Prepared material | Blocker |
|---|---|---|---|---|
| 1 | Recruit two independent HQ-1.1 reviewers and an adjudicator; send each their package | No HQ-1.1 evaluation can run without human labels | `results/v8_2_reviewer_packages/` (reviewer_A, reviewer_B, adjudicator), `docs/V8_2_HUMAN_VERIFICATION_PACKAGES.md`; ship `data/external/hq11_sample/chips/` (92 PNGs, checksums in `chip_list.csv`) with each reviewer package | B-01 |
| 2 | Engage a domain reviewer for the 318-row treatment package (100 AI-extracted rows first) | Rows are not human-verified | `results/v8_2_reviewer_packages/treatment/` | B-05 |
| 3 | Decide whether to send the drafted data requests (R1–R6) | New evidence is the only route past M3/M4/M5 and the CWV NO-GO | Drafts in `docs/V8_1_COLLABORATION_DRAFTS.md` and `docs/V8_2_DATA_ACQUISITION_REPORT.md` (R6) — all marked NOT SENT | B-02, B-04, B-06, B-07 |
| 4 | Decide whether to authorise spending the Texas post-2018 hold-out | It is the remaining independent test for edge-loss transfer; it can be spent once | `docs/V8_1_TEXAS_HOLDOUT_READINESS.md` | B-03 |
| 5 | Choose a licence (code and derived data separately) | Required before any public distribution | Options table in `docs/V8_2_DEPLOYMENT_GUIDE.md` (owner decision pending) | — |
| 6 | Decide on public distribution and hosting | Third-party PDFs and draft correspondence must not be published | `docs/V8_2_PUBLIC_DISTRIBUTION_AUDIT.md`, `results/v8_2_distribution/public_snapshot_manifest.csv` (14 replace with citation / 26 exclude; regenerate at the release commit before use), snapshot procedure in the deployment guide (new repository, fresh history; nothing rewritten here) | — |
| 7 | Resolve the B-120 PDF inconsistency noted in the distribution audit | Citation integrity | `docs/V8_2_PUBLIC_DISTRIBUTION_AUDIT.md` | — |
| 8 | Decide whether to run the drafted environmental-feature experiments E1/E2 | Draft protocols exist (not yet pre-registered or run; decision AD82-002) | `docs/V8_2_ENVIRONMENTAL_FEATURES.md` | — |
| 9 | Confirm the employer/IP position before any publication | Git commit metadata on 12 commits carries an employer-domain author address (no file content names an employer); a further reason to publish only a fresh-history snapshot | `docs/V8_2_PUBLIC_DISTRIBUTION_AUDIT.md` | — |
| 10 | Treatment review app: decide whether a restore (re-upload) function is needed before hosting | Only download exists today; recovery depends on the coordinator keeping exports | `docs/V8_2_DEPLOYMENT_GUIDE.md` | — |

## What happens after each action
- Human labels returned (1): load both exports with `review_agreement.compare_reviewers`, adjudicate the listed
  disagreements, then run the frozen HQ-1.1 evaluation protocol (thresholds unchanged).
- New treatment data (3): re-assess M3/M4/M5 with the frozen thresholds of `docs/V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md` (unchanged).
- Texas authorisation (4): run the frozen readiness protocol once; report whatever it shows.
