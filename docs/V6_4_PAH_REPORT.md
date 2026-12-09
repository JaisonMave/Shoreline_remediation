# V6.4 contaminant models: review, two-pool test, independent evaluation search (WP 6.4-4)

## 1. Review of existing models (no change)
| Model | State | Evidence | Open gate |
| --- | --- | --- | --- |
| `pah_decline_v1` | validated, DWH only | Whole-station hold-out, ln-MAE 0.592 vs 0.631 no change | Any other spill/habitat (labelled extrapolation since V6.3 F1 fix) |
| `pah_hgbr_l1_mono_v1` (HGBR_L1_Mono_ClassMean) | experimental, frozen | V6.1 gates (a)–(d) passed on 61 DWH stations | Independent spill or prospective hold-out — not met |
| `process_model_v3` | experimental, outside registry | Failed vs `B_emp_fold` | — |
Process failures (V6): process v3 over-depletes moderate stations; GP residuals help moderate but hurt heavy; native
intervals under-cover; only whole-station cross-conformal intervals are near nominal. No frozen artifact was retuned.

**Definitions kept separate.** All models predict the **PAH sum** in **soil, 0–2 cm**. TPH, n-alkanes, other depths
and other matrices are different quantities; the V6.3 applicability interface abstains on any mismatch
(`applicability.SCOPES["pah_decline_v1"]`: analyte, matrix, depth). No concentration-to-mass conversion is made.

## 2. E-V64-4a two-pool (residual) decline — NO-GO
Preregistered (commit `28ba17d`). `python validation/v6_4_pah_residual_pool.py` → `results/v6_4_pah/`. Post-hoc on
`results/pah_decline/station_campaign.csv` (read-only); 5-fold whole-station CV; y = ln(C/C₀) at later campaigns.
The heavy+moderate set is the V6 core set (61 stations, 130 cells); the single exponential gives MAE 0.766 (V6
`B_emp_fold` 0.7635 with different folds).

| Class | M0 no change MAE (bias) | EXP1 single exponential | RP2 two-pool |
| --- | --- | --- | --- |
| Heavy (36 stations) | 0.913 (+0.520) | 0.730 (−0.022) | 0.729 (−0.030) |
| Moderate (25) | 0.870 (+0.591) | 0.811 (+0.083) | 0.826 (0.000) |
| Light (24, secondary) | 0.654 (+0.395) | 0.662 (+0.004) | 0.665 (−0.025) |
| Heavy + moderate | 0.894 | 0.766 | 0.772 |

RP2 − EXP1 MAE: +0.006, 90% station bootstrap −0.005 to +0.018 → point gate fails (bias gate passes). Over 0.97–3.64
years after the spill a residual pool is not identifiable from three or four campaigns per station.

## 3. Independent evaluation search
Bounded Zenodo/Dryad metadata search (5 queries; Dryad API returned 403 on later queries). No salt-marsh soil PAH
time series from another spill was found. Rejected candidates are in DATA_REGISTER (Ste. Croix freshwater wetland:
habitat and analyte mismatch; BIOS Arctic beach: habitat mismatch, 12.7 GB). EVTHD and Refugio stay closed.
**The independent-spill gate of `pah_hgbr_l1_mono_v1` remains unmet: BLOCKED_EXTERNAL (data).**

## 4. Environmental covariates
Station-level covariates (exposure, elevation, sediment) are not in the station table; adding them needs the
git-ignored DIVER extract and would be a new preregistration. Not attempted (bounded effort; no independent test set).
