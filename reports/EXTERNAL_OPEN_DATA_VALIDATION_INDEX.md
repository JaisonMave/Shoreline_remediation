# External open-data validation runs: index

The report file names are one behind the run numbers. They are not renamed, because their paths are recorded in
`results/txy_edge_v3/protected_baseline_sha256.json` and are linked from each other:

| Run | Report file | Protocols frozen (SHA-256 of LF-normalised text in each `protocol_freeze.txt`) | Outcome |
| --- | --- | --- | --- |
| V1 | none (records only, in `results/*_v1/`) | TXY-1.0 [`GALVESTON_TXY_EDGE_PROTOCOL.md`](../docs/GALVESTON_TXY_EDGE_PROTOCOL.md); CHEM-1.1 [`EXTERNAL_CHEMISTRY_BENCHMARK_PROTOCOL.md`](../docs/EXTERNAL_CHEMISTRY_BENCHMARK_PROTOCOL.md); BEACH-MANGROVE-1.0 [`EXTERNAL_BEACH_MANGROVE_PROTOCOL.md`](../docs/EXTERNAL_BEACH_MANGROVE_PROTOCOL.md) | Nothing scored. TXY stopped at its target-alignment, cohort and rights gates; chemistry stopped after a DIVER access incident ([record](../results/external_chem_v1/phase3_qualification.md)); beach/mangrove NO-GO for protocol contamination ([record](../results/external_beach_mangrove_v1/phase1_qualification.md)) |
| V2 | [`EXTERNAL_OPEN_DATA_VALIDATION_V1.md`](EXTERNAL_OPEN_DATA_VALIDATION_V1.md) | TXY-2.0, CHEM-2.0, BEACH-MANGROVE-2.0 (`docs/*_V2.md`) | TXY stopped: no 2015 NAIP for the footprint. Chemistry gated. EVOS 2015 beach survey described only (not blinded) |
| V3 | [`EXTERNAL_OPEN_DATA_VALIDATION_V2.md`](EXTERNAL_OPEN_DATA_VALIDATION_V2.md) | TXY-3.0 [`EXTERNAL_RETREAT_PROTOCOL_V3.md`](../docs/EXTERNAL_RETREAT_PROTOCOL_V3.md); CHEM-3.0 [`EXTERNAL_CHEMISTRY_BENCHMARK_PROTOCOL_V3.md`](../docs/EXTERNAL_CHEMISTRY_BENCHMARK_PROTOCOL_V3.md) | TXY scored (below). CHEM-3.0: one usable EVTHD station, no inference. GRIIDC held |

`tests/test_external_open_data.py` checks every freeze record against its protocol and recomputes the TXY-3.0 scores
from `results/txy_edge_v3/cell_results.csv` and the unchanged `models/p5_edge_loss_v1.json`.

## Headline results (descriptive; no model status changes)

**TXY-3.0, Texas Upper Coast (Galveston Bay) ESI 10A marsh, `edge_loss_v1` unchanged.** Cell MAE in m/yr, signed error is
prediction minus observation; skill is `1 - MAE(M1)/MAE(comparator)` with 90% whole-2 km-block bootstrap intervals.

| Endpoint | Cells / blocks | `edge_loss_v1` | DWH mean rate | No change | Skill vs no change | Skill vs DWH mean | 90% interval coverage |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2012-2018 (primary) | 278 / 53 | 2.129 | 2.197 | **1.946** | −0.094 (−0.149, −0.057) | 0.031 (−0.014, 0.067) | 0.766 |
| 2012-2016 (sensitivity) | 279 / 53 | 2.242 | 2.280 | **2.130** | −0.053 (−0.090, −0.017) | 0.016 (−0.032, 0.073) | 0.760 |

`edge_loss_v1` is worse than assuming no change in both periods, cannot rank cells (Spearman 0.05 and 0.13), and its
card interval under-covers. This is consistent with the other external marsh tests (IV-2 Massachusetts, GV-1.0
Guadalete) and supports keeping the card's scope at the Deepwater Horizon Louisiana basins. Limits stated in the run:
2012-2018 and 2012-2016 are not the card's 2010-2015 estimand; image season differs (May-June 2012 against September
2016 and December 2018); it is a physical transfer test, not an oil-effect estimate.

Post-hoc reviewer diagnostic (2026-12-08; not part of TXY-3.0 and cannot change its result): 111 of the 279 cells have a
2012 land fraction outside the [0.1, 0.9] band that defines an edge cell in the DWH training data
(`validation/naip_edge_loss.py`). On the 167-168 in-band cells `edge_loss_v1` still does not beat no change (2018: 2.18
against 2.05 m/yr; 2016: 2.60 against 2.60). A test restricted to edge cells would need its own frozen protocol.

**CHEM-3.0, Exxon Valdez sediments (EVTHD).** Owner-requested cross-spill, cross-habitat transfer of the frozen pooled
`pah_decline_v1` rate (k = 0.1470 per year). 675 of 685 qualified results have no stated unit or basis; only one
station-date pair (1989-05-07 to 1990-08-07) was scoreable, so the bootstrap is degenerate and the result is not evidence
of transfer. This does not reopen EVTHD as a validation source for `pah_decline_v1`: the 2026-11 qualification record
(`results/evthd_qualification/`) stands, and the track remains closed for fitting, promotion or validation claims.

## Process incidents disclosed by the runs

All were disclosed in the records and none changed a model. They are listed together because they recur:

| Run | Incident | Disposition |
| --- | --- | --- |
| V1 | DIVER outcome column displayed during metadata qualification | Chemistry candidate quarantined; no scoring ([record](../results/external_chem_v1/phase3_qualification.md)) |
| V1 | Beach/mangrove protocol contamination | NO-GO for confirmatory scoring ([record](../results/external_beach_mangrove_v1/phase1_qualification.md)) |
| V2 | A post-freeze QA command printed value counts including TPAH | Not interpreted or used (V3 report) |
| V3 | A web search displayed a published GRIIDC aggregate PAH range before the freeze | GRIIDC held, not scored, cannot be presented as blind |
| V3 | The three V1 protocol files were left out of the pre-outcome integrity snapshot | Checked afterwards; all three matched their freeze records |

Recommendation for later runs: open outcome files only through a script that first verifies the freeze record and the
protected-baseline digests and refuses otherwise (both V3 run scripts already call `verify_freezes()` before reading
outcomes), and do literature or web searches about a candidate dataset only after its protocol is frozen.

## Line endings and digests

- Protocol freeze digests are of LF-normalised text and hold on any checkout.
- `data/external/txy_marsh_v2/SHA256SUMS.txt` and the TXY-3.0 cohort digest are of CRLF bytes. `.gitattributes` checks
  that folder out with CRLF on every platform so they hold on Linux and macOS too.
- `results/txy_edge_v3/protected_baseline_sha256.json` was taken on a Windows checkout (125 of 138 committed files as
  CRLF bytes). Verify it with line-ending normalisation, as `tests/test_external_open_data.py` does; the 12 entries under
  the git-ignored `data/raw/` exist only on the machine that ran the study.
