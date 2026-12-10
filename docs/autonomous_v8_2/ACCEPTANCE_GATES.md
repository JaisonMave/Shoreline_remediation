# V8.2 acceptance gates (fixed before results)

| Gate | Requirement |
| --- | --- |
| A Data integrity | Every new dataset is in DATA_REGISTER.csv with source, licence, units, resolution and date; the catalogue test passes; protected-asset guard PASS; independence audit passes |
| B Software | Targeted tests for every change; full suite accounted (collected / passed / failed / skipped); numerical outputs of `run_decision()` and Scenario Studio replay digests unchanged unless a verified defect is fixed and recorded |
| C Science | Experiments pre-registered (EXPERIMENT_REGISTER.csv plus a protocol commit before outcomes); compatible baselines; grouped evaluation; leakage audit; uncertainty stated; negative results reported; frozen gates unchanged |
| D UX | Real-browser checks at desktop and phone sizes with screenshots; keyboard and contrast checks; every visible control works; status labels on every number |
| E Performance | Before/after measurements with the same method; no claim without a measurement |
| F Release | Documentation updated; limits and licensing readiness stated; final push verified with `git ls-remote`; continuation disabled |

Scientific failure (NO_GO_SCIENTIFIC) is a valid outcome and is never presented as validated capability.
