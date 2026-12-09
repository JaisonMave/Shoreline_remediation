# Texas post-2018 hold-out: readiness for one blind test (V8.1 W81-6)

9 December 2026. Prepared for an owner decision (blocker B-03). **No outcome was accessed.** No Texas image after 2018
was requested, downloaded or opened. The only post-2018 query was a STAC catalogue search returning item dates (§4),
which the HT-1.0 protocol allows before a freeze (`docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md` §2). The test is not
run and will not be run without explicit owner authorisation.

## 1. Bottom line

| Question | Answer |
| --- | --- |
| Is there a frozen candidate ready to test? | **No model meets the HT-1.0 readiness gate.** HT-1.0 revision 2 has Tier 1 skill vs no change −0.007 (90% block interval −0.011 to −0.004); the owner decided on 8 December 2026 not to override the gate. The only frozen model is `edge_loss_v1` unchanged |
| Could the test run if authorised? | Yes, for `edge_loss_v1` unchanged (frozen card, frozen TXY-3.0 methods), after the freeze steps in §8. For HT-1.0, only after a new revision passes the readiness gate |
| Expected scientific value now | **Low.** `edge_loss_v1` already lost to no change on the opened 2012–2018 Texas period (MAE 2.129 vs 1.946; skill −0.094, 90% CI −0.149 to −0.057). A blind repeat would most likely confirm non-transfer. That is worth knowing, but it spends the only blind Texas test |
| Recommendation | **Keep the hold-out unspent** until a candidate passes the readiness gate on Tier 1, or the owner decides that confirming non-transfer is worth the hold-out. If spent on `edge_loss_v1`, pre-register it as a **confirmation of non-transfer**, not a search for skill |

## 2. Candidate models

| Candidate | State | Parameters (as frozen) | SHA-256 |
| --- | --- | --- | --- |
| `edge_loss_v1` (registry: validated, Louisiana scope) | Frozen card | OLS: rate = −3.8103 − 0.012141·water_1km − 0.054604·water_250m + 0.628186·log(fetch + 16 m) + 0.222284·pre_rate (m/yr); 90% interval offsets −3.159 / +2.882; LOBO MAE 1.2956 vs no predictor 1.4165 | `models/p5_edge_loss_v1.json` `f23e1031…2ead32` |
| HT-1.0 revision 2 (`M_H`, not registered) | **Draft, not frozen**; readiness gate not met | Shared L1 structure from Louisiana, Texas site term `a_TX` and structure weight `γ_TX` (0–0.35 by fold), split-conformal 90% interval | `src/shoreline_remediation/hier_transfer.py` `8d6a0065…63b6`; protocol `docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md` `22739841…d0c1` (raw bytes; the protocol's freeze uses `portable-text-v1`) |
| HT-1.0 revision 3 candidate `C3` | Not adopted (Tier 0 rule met in 1 of 3 basins) | — | `results/hier_transfer_v1/rev3_*` |

Supporting code and inputs: `src/shoreline_remediation/ml_benchmark.py` `84f313b5…a1d9` (block folds);
`scripts/freeze_hier_transfer.py` `1bc3275e…4c14`; TXY-3.0 frozen protocol `docs/EXTERNAL_RETREAT_PROTOCOL_V3.md`
(`results/txy_edge_v3/protocol_freeze.txt`, `sha256_lf c62f6f0e…`); Tier 1 cells
`results/txy_edge_v3/cell_results.csv` `dbff3a69…06fa`.

## 3. Comparators (HT-1.0 §4, unchanged)

`B0` no change (0 m/yr); `B1` each cell's 2012–2018 rate continued (primary for HT-1.0); `B2` `edge_loss_v1` unchanged;
`B3` Texas 2012–2018 site mean rate. For a test of `edge_loss_v1` itself, the primary comparator would be `B0`, and `B1`
and `B3` would be secondary. This must be fixed in the pre-registration, not after scoring.

## 4. Cohort and temporal alignment

| Item | Value |
| --- | --- |
| Footprint | TXY-3.0 Texas Upper Coast (Galveston Bay) ESI 10A marsh cells, 100 m UTM grid; 279 cells in 53 two-km blocks (278 eligible on 2012–2018); bbox 29.283–29.488 N, 94.960–94.680 W |
| Calibration (Tier 1, opened) | 2012 (May–June) → 2016 (September) and 2018 (December) NAIP; used only for site terms and the readiness gate |
| Test (Tier 2, unopened) | 2018 → test year. **NAIP items exist (catalogue dates only):** 2020-11 (19 items), 2022-09 (19), 2024-11 (19) |
| Season alignment | Base December 2018; test November 2020, September 2022 or November 2024. The 2020 and 2024 months are closest to the base season; the 2022 September image differs in season and tide stage, as 2012 vs 2018 did in TXY-3.0 |
| Proposed primary test year | 2018 → 2022 (four years, comparable with the 2012–2016 sensitivity) or 2018 → 2024 (six years, as 2012–2018). The owner should choose before the freeze; the other is secondary. Choosing after seeing results is not allowed |
| Inputs at the cutoff | Exposure inputs recomputed from the 2018 image with the TXY-3.0 operations (opened, allowed); `pre_rate` from the Landsat pre-period, unchanged |

## 5. Preprocessing (unchanged TXY-3.0 methods)

Same grid, the same `naip_edge_extract.py` operations and Otsu thresholds, and the same eligibility rules at 2018 and at
the test year. Rate = `(land_fraction_2018 − land_fraction_y) × 100 / years` (m/yr, positive = land lost). Cells failing
validity at the test year are reported with their reasons, not dropped silently. Any change to these steps needs a
protocol revision **before** the freeze.

## 6. Leakage protection

1. Freeze record before any test image is read: LF-normalised SHA-256 of the protocol, model code, block folds and
   calibration inputs. The scoring script calls `hier_transfer.verify_freeze()` (or a TXY-3.0-style `verify_freezes()`
   for `edge_loss_v1`) and refuses to run on any mismatch.
2. `hier_transfer.assert_no_test_outcomes` refuses any frame with a 2019-or-later outcome, fraction, date, validity or
   reason column outside the scoring script.
3. One run of the frozen code. A rerun after any change is a new protocol.
4. No literature or web search about the Texas test imagery or results before the freeze; any exposure is disclosed and
   voids the blind status (the GRIIDC incident precedent).
5. Agents in this repository never read post-2018 Texas imagery. V8.1 also kept Texas out of the HQ-1.1 habitat sample,
   because its candidate maps (WorldCover 2021, Global Tidal Marshes 2020) are post-2018 products
   (`docs/V8_1_HQ_1_1_SAMPLE_CLARIFICATION.md`).
6. The person who runs scoring is named before the freeze (HT-1.0 §9 item 4).

## 7. Acceptance criteria

For HT-1.0 (unchanged §5, owner to confirm): lower 90% bound of skill vs `B1` > 0; point skill vs `B0` > 0;
|median signed error| ≤ 0.25 m/yr; 90% interval coverage 0.80–0.95. A pass makes `M_H` a candidate for an
**experimental** Texas Upper Coast card only, after owner sign-off.

For a confirmation test of `edge_loss_v1` (proposed; to be frozen before any image is read):
- **Transfer shown:** lower 90% block-bootstrap bound of skill vs `B0` > 0 **and** interval coverage 0.80–0.95.
- **Non-transfer confirmed:** upper bound of skill vs `B0` < 0.
- **Inconclusive:** otherwise.

Even "transfer shown" would not change the registry scope without the CLAUDE.md §4 conditions and human approval.

## 8. Steps if the owner authorises

1. Owner chooses: the candidate (`edge_loss_v1` confirmation, or wait for HT-1.0); the primary test year; the scorer.
2. Agent writes the pre-registration (EXPERIMENT_REGISTER row and protocol addendum) and the freeze record; commit and
   push **before** any image request.
3. The scoring script verifies the freeze, then downloads the NAIP items for the chosen year(s), extracts fractions and
   scores once. The results are committed with the freeze digests.
4. The result is recorded whatever it is. The registry is not changed by agents.

## 9. Risks of spending the hold-out

- **It is the only blind marsh-edge test outside Louisiana** with an established method. After it, every Texas result
  is post hoc.
- **Low prior probability of a positive result** for `edge_loss_v1` (TXY-3.0, IV-2 and GV-1.0 all failed), and HT-1.0
  is not ready. Spending it now mostly buys a confirmation.
- **Measurement noise.** Season and tide differ between images; Tier 1 showed 18.7% of cells with no change and a skewed
  outcome (median 0, mean −0.94 m/yr). With 278 cells in 53 blocks, intervals will be wide.
- **Storm confound.** Tropical storms and hurricanes on the northern Gulf coast between 2018 and the test years may
  have affected the footprint (to be documented from NOAA storm records before the freeze, not from the imagery). The
  test would measure the model under those conditions, not only chronic retreat.
- **Benefit of waiting.** A future candidate with Texas-relevant physics (elevation relative to tide, wave power,
  sediment supply) could be tested blind only if the hold-out is still unspent.

## 10. Data requirements already met / still needed

Met: frozen card and methods, Tier 1 calibration data, footprint, NAIP availability (metadata). Needed: owner decision
(B-03), a chosen test year and scorer, and the freeze record. No new data purchase is needed: NAIP is public domain.
