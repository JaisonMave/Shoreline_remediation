# Scientific acceptance gates

Gates are fixed here before results are seen. They may be tightened, never loosened, after results.

| Gate | Checks | Evidence required |
| --- | --- | --- |
| A Data integrity | Provenance, licence, units, independence, protected assets | DATA_REGISTER row; `autonomous_guard.py protected` PASS |
| B Software integrity | Tests, numerical correctness, regression, reproducibility | Per-file suite summary; targeted tests; re-run byte comparison where generators exist |
| C Science | Hypothesis, baselines, design, leakage, uncertainty, limitations | Preregistered EXPERIMENT_REGISTER row committed before outcome access; grouped splits |
| D Integration | Status vocabulary, scope, abstention, export | Applicability-interface tests; no validated label outside scope |
| E Release | Docs, failures, blockers, verified Git | Milestone report; remote SHA verified |

## Model-level gates (inherited, unchanged)
- Promotion to validated: CLAUDE.md §4 (intended use, documented data, independent validation, baseline comparison,
  model-specific criteria, uncertainty, registry) **plus human approval**. Agents cannot promote.
- Retreat candidates must beat no change **and** `edge_loss_v1` on identical held-out basins (leave-basin-out),
  with the 95% grouped-bootstrap interval of skill difference excluding 0, to be called an improvement.
- HQ-1.1: independently supported precision ≥ 0.80 for the qualified class, with Wilson lower bound reported,
  recall and retained coverage reported; labels must be independent of rule development.
- Treatment effects: frozen M1–M5 (≥ 5 independent studies for meta-analysis, ≥ 3 sites for hierarchical, or BACI).
- Intervals: empirical coverage on held-out groups within ±0.10 of nominal to be described as calibrated for that scope.

A failed gate is a completed research task (NO_GO_SCIENTIFIC), never a validated capability.

## Tightenings recorded after V6.2 (never loosenings)
- 2026-12-09 (V63-5): for any treatment-effect analysis, independence is counted per **spill × research programme**,
  with sites as sub-units; several citations reporting one programme count once. The frozen V6.2 protocol is unchanged.
