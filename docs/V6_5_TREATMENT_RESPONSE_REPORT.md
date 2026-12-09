# V6.5 treatment-response intelligence: protocol, feasibility, estimands and dispositions (WP 6.5-1 to 6.5-7)

Date: 9 December 2026. **Verdict: scientific NO-GO for any treatment-effect estimate.** This is a completed research
outcome, not a capability. Natural recovery remains the reference everywhere.

## 1. Feasibility under the frozen gates (WP 6.5-1)
`python scripts/v6_2_treatment_feasibility.py --table v2 --out results/v6_5_treatment` reproduces the V6.2 outputs
byte for byte (`results/v6_5_treatment/feasibility_reproduction.json`; protocol digest `4b9a78cb…`). The evidence
table is unchanged: the V6.3 search (Zenodo, Dryad; DATA_REGISTER) found no new treated-versus-untreated data.
- 140 cells; M3 (≥ 5 independent studies) 0 cells; M4 (≥ 3 independent sites) 0 cells; best cell 2 independent
  studies. M1 (descriptive) only at Bay Jimmy.
- The V6.3 tightening (independence per spill × programme) can only lower these counts.
No threshold was lowered.

## 2. Estimands (WP 6.5-2), defined now for any future qualifying data
| Endpoint | Population | Treatment vs comparator | Baseline | Horizon | Key confounders | Scale |
| --- | --- | --- | --- | --- | --- | --- |
| Physical: marsh-edge retreat | Oiled salt-marsh edge plots/transects | Technique vs documented untreated oiled control (not unoiled reference; `untreated` ≠ `treatment_unknown`) | Pre-treatment survey or first post-oiling survey | Fixed years since treatment (1, 2, 5) | Initial oiling, exposure/fetch, pre-spill trend, elevation, site | Difference in cumulative retreat (m) |
| Chemical: soil PAH sum 0–2 cm | Oiled marsh soil stations | Same | Pre-treatment concentration | Same | Initial PAH, oiling class, depth, analytical basis | Log response ratio |
| Biological: total vegetation cover | Oiled marsh plots | Same | Pre-treatment cover | Same | Oiling, season of survey, species composition, elevation | Difference in cover (pp) and LRR |
| Harm (secondary impacts) | Same | Same | Same | Same | Access/trampling, sediment removal volume | Endpoint-specific |
Interpretation: an average effect in the sampled sites under the observed assignment (non-random by oiling class at Bay
Jimmy); association, not validated causal prediction, unless assignment is randomised or a BACI design is available.

## 3. Dispositions
| WP | Disposition | Reason |
| --- | --- | --- |
| 6.5-1 Feasibility | VERIFIED (result: no-go) | Gates re-applied; 0 qualifying cells |
| 6.5-2 Estimands | VERIFIED | Section 2 |
| 6.5-3 Meta-analysis / BACI / hierarchical | NO_GO_SCIENTIFIC | Needs M2–M5 cells; none |
| 6.5-4 Causal ML | NOT_APPLICABLE | One site, non-random assignment, a few dozen units: no positivity across sites, no confounder variation |
| 6.5-5 Empirical response curves | NO_GO_SCIENTIFIC | Only Bay Jimmy; its descriptive table (`results/v6_2_treatment/bay_jimmy_descriptive_v2.csv`) stays descriptive, one site, not an effect |
| 6.5-6 Leave-study/spill-out evaluation | NOT_APPLICABLE | No estimate to evaluate |
| 6.5-7 Report | this document | — |

## 4. What would unblock it
≥ 5 independent studies (spill × programme) with treated and documented untreated oiled units per cell, or ≥ 3
independent sites with ≥ 3 units per arm and repeated surveys, or one BACI design with pre-treatment surveys
(BLOCKERS B-02). The human-review package (`results/v6_3/treatment_audit/human_review_package.csv`) should be
checked first, because 183 rows rest on AI extraction or unverified transcription.
