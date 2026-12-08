# External chemistry transfer protocol

**Protocol:** CHEM-3.0. **Date:** 2026-12-07.
This is a new protocol, not an amendment to CHEM-2.0. Freeze its LF-normalized
SHA-256 before reading any EVTHD concentration data rows.

## GRIIDC: held

The requested GRIIDC track is held, not scored. During pre-freeze preparation
a web search inadvertently displayed a published aggregate PAH outcome range
for this study. Thus the track is not fully blinded. The user explicitly
chose to hold it; do not open workbook outcome rows or calculate GRIIDC
results in this run.

The authorized header-only inspection identified `Data Summary`: row 3
columns A trial, B sampling date, C n, D initial oil dose, E initial
weathering, F total PAH (mg/kg), G live Juncus stems, H:AW analyte
concentrations (micrograms/kg), and AY:CN corresponding analyte-to-hopane
ratios. There is no separate total hopane or total-PAH-to-hopane column.
The downloaded wrapper hash and inner file hash match the user's supplied
values; GRIIDC's public manifest reports the same inner filename and size,
not the inner SHA-256. The 2 cm by 10 cm cores and homogenization are
documented in the source metadata. These headers do not establish matched
individual cores or a valid total physical-washout partition. Header-only
checks do not restore blinding.

## EVTHD: anchored cross-spill transfer

This is a cross-spill/cross-habitat anchored exponential-rate transfer test:
EVOS intertidal/subtidal sediments versus DWH 0-2 cm salt-marsh soil, not
an exact within-domain validation. No DWH SCAT/oiling class is mapped.
Recreate the exact 100 V2 metadata-qualified groups from `Sample.csv`:
case-insensitive sediment matrix; dates 1989-04-30 through 1999-03-24
inclusive; nonblank location and exact LAT and LONG; at least two distinct
dates; one nonmissing, consistent MLLW depth across all eligible records
in a group. Use exact recorded `(location, LAT, LONG)` strings. Require
the reconstructed group count to be exactly 100 before concentration rows.
Non-EVOS SIN exclusions follow the V2 metadata qualification and exact
matching, with its documented zero overlap. MLLW depth is not core depth.

The header and EML define `TtlAromatic` in
`Total_Aromatic_Alkanes_PWS.csv` as the sum of all measured PAHs in ng/g;
the separate `TPAH_adj` omits three analytes and is not the primary outcome.
Join to the qualified metadata on exact unique sample `Sin`; reject ambiguous
joins. Retain the source's recorded total without claiming MDL correction.
Explicitly exclude missing, nonnumeric, nonpositive and censored (`<...`)
totals, recording counts; do not silently substitute detection limits.
Check units and QC flags and report their distributions. Compare only
station dates with compatible stated concentration units/basis; where
units/basis cannot be verified, do not report a quantitative score.
Take the median positive TtlAromatic within each station-date before logs.
The baseline is the earliest eligible metadata visit, not the first positive
outcome selected retrospectively: it must have a positive compatible
station-date value, otherwise exclude that station. Score all strictly later
eligible station dates with positive compatible values. No outcome-based
station replacement, fit, tuning, class selection or incident re-query.

With `y0 = ln(TPAH0)` and `dt` exact elapsed days / 365.25 years, M1 is
`y0 - 0.1470 * dt` and M0 is `y0`. The frozen pooled 90% rate interval is
`[ln(2)/7.29, ln(2)/3.47]` yr^-1 and is a rate interval, not a prediction
interval. Prespecified secondary sensitivity rates only are 0.0876, 0.2422,
0.3780 and 0.4302 yr^-1 (very light, light, moderate, heavy); these are an
envelope, not inferred EVOS classes.

On follow-up station-date observations report M1 and M0 ln-MAE, ln-RMSE,
signed bias (prediction minus observed), and paired ln-MAE difference
M1 minus M0. The primary metrics weight station-date observations equally;
report stations and follow-up visits. Compute paired 90% percentile CIs from
1,000 whole-station bootstrap draws, seed 20261207, retaining all follow-up
visits and sampled-station multiplicity. Report the number of independent
groups, finite draw counts and uncertainty in the inferred station key,
concentration basis, censoring, and depth horizon. Results cannot establish
causation, degradation, operational efficacy, or model promotion.

EDI remains pending; Piles Creek is excluded on depth scope; no new DIVER
query is authorized. Do not modify V1/V2 files or model cards.
