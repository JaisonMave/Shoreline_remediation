# Protected assets (autonomous V6.3–V8 programme)

Machine check: `python scripts/autonomous_guard.py protected` compares every path below with the V6.2 baseline
`07dd524` and fails on any change or new untracked file. Run it before every commit (Gate A).

## Read-only paths
The authoritative list is `PROTECTED` in `scripts/autonomous_guard.py`. It contains every path in CLAUDE.md section 4,
the V6.2 baseline-audit section 5.2 list, the V6 / V6.1 / V6.2 output folders (`f5_process_v3`, `ml_benchmarks`,
`v6_1_refinements`, `hier_transfer_v1`, `map_point_external_check_v1`, `v6_2_habitat_eval`, `v6_2_regional`,
`v6_2_treatment`, `v6_2_input_quality`), all of `models/`, and the frozen protocol documents.

New outputs go to new versioned paths (`results/v6_3*/`, `results/v6_4_*/` …). A change to a protected path needs a
committed decision in DECISION_LOG.md and an entry in `AUTHORISED_CHANGES`. None exists.

## Closed tracks and unspent hold-outs (do not open)
| Asset | Status | Source |
| --- | --- | --- |
| Texas NAIP / imagery after 2018 (Tier 2 blind test) | Unspent; needs explicit owner approval to spend | V6.2 future work 1 |
| HT-1.0 frozen protocol and Texas site term | Frozen | `scripts/freeze_hier_transfer.py` |
| CWV-1.0 | NO-GO until custodian answers Q1–Q7 | CLAUDE.md §4 |
| EVTHD PAH | Closed for fitting and scoring (CHEM-3.0 check is descriptive only) | CLAUDE.md §4 |
| Refugio PAH | Closed for fitting and scoring | CLAUDE.md §4 |
| GRIIDC held data | Held | V6.2 limitations §4 |
| HQ-1.0 evaluation labels (`results/v6_2_habitat_eval/`) | Spent; may not be reused to tune HQ-1.1 | V6.2 habitat protocol |
| Frozen PAH candidates (`pah_hgbr_l1_mono_v1`, HGBR_L1_Mono_ClassMean) | Frozen spec; no retuning | V6.2 PAH audit |
| Treatment feasibility protocol (digest `4b9a78cb…`) | Frozen; thresholds may not be lowered | V6.2 treatment protocol |

## Registry
`models/registry.json`: 2 validated (`edge_loss_v1`, `pah_decline_v1`, DWH scope only), the rest experimental.
Promotion needs every CLAUDE.md §4 condition and human approval; agents cannot supply that approval.
