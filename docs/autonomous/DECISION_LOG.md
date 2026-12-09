# Decision log

| Date | Id | Decision | Basis | By |
| --- | --- | --- | --- | --- |
| 2026-12-09 | AD-001 | Baseline = `model_v6.2` at `07dd524` (remote and local agree; clean tree). Master plan committed to model_v6.2 as `678b264`; `model_v6.3` created from it | Owner instruction | orchestrator |
| 2026-12-09 | AD-002 | F1 (owner decision D3) treated as decided by the master plan ("correct F1 PAH applicability labelling outside DWH scope"). Rule: PAH row is in DWH context only for a located site inside the bounding box of the 200 DWH PAH stations (`results/pah_decline/station_campaign.csv`); otherwise it is labelled an extrapolation (same keys as the edge-loss outside-scope row). Value unchanged | Master plan V6.3-1; owner decision 8 Dec 2026 (forecast, label, do not decline) | orchestrator |
| 2026-12-09 | AD-003 | The full suite is run per file, never in one process, because the single-process V6.2 run was killed (exit 137) | Resource policy | orchestrator |
| 2026-12-09 | AD-004 | Sub-agents: the master plan prefers Sonnet/Haiku delegation; this session runs work inline unless a task is large and parallelisable, to save usage. Agent review is not independent human review | Master plan §Persistent execution; cost | orchestrator |
