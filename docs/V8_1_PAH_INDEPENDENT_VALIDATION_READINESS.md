# Independent PAH validation: readiness (V8.1 W81-7)

9 December 2026. The frozen candidates are unchanged: `pah_decline_v1` (validated within DWH scope, card
`models/pah_decline_v1.json`) and `pah_hgbr_l1_mono_v1` (frozen experimental spec, no retuning). EVTHD and Refugio stay
closed. GRIIDC DWH aggregates stay held: a published range was seen before a freeze, so they cannot be presented as a
blind test. No dataset was downloaded or opened. Leads come from searches and earlier V6 records only.

## 1. What a compatible independent dataset must have

The quantity must be the one the model predicts. Otherwise no comparison is valid (`applicability.assess` abstains on
an analyte, matrix, depth or basis mismatch).

| Requirement | `pah_decline_v1` definition | Why it matters |
| --- | --- | --- |
| Analyte | Sum of the individual PAH compounds (parent and alkylated) reported in all four DIVER campaigns; "total PAH" text rows not used (`docs/PAH_DECLINE_PLAN.md` §1) | A 16-EPA-PAH total is a different quantity, typically much smaller for petrogenic oil. The compound list must be mapped before any value is read |
| Matrix and basis | Marsh soil, dry weight, µg/kg | Wet-weight or sediment-trap data are not comparable |
| Depth | 0–2 cm | 0–10 cm cores dilute surface oil |
| Habitat | Emergent salt marsh | Beaches, tidal flats and gravel are out of scope (EVTHD lesson) |
| Oiling | SCAT-type class per station, or explicit "unknown" | The validated quantity is the class half-life; without a class only the pooled rate applies |
| Time | Repeated campaigns at the same stations, about 1–3.6 years after the spill | The fitted window; later times are temporal extrapolation |
| Oil type | DWH-like weathered light crude | Heavy fuel oils weather differently; a different oil is a transfer test, not a validation |
| Independence | Different spill, or DWH stations not among the 200, with no use in fitting or tuning | Otherwise the test is not independent |
| Blind status | No values or summary statistics seen before the freeze | GRIIDC precedent |

## 2. Candidate datasets (none yet verified as compatible)

| Spill (year) | Habitat | Evidence of repeated marsh PAH sampling | Compatibility gaps | Status |
| --- | --- | --- | --- | --- |
| Chalk Point, Patuxent River, MD (2000) | Interior brackish marsh | "Recovery of interior brackish marshes seven years after the Chalk Point oil spill", *Mar Pollut Bull* 2009 (PubMed 19303609): PAH loss of 22–76% after 7 years; surficial soils 0–10 cm | No. 2/No. 6 fuel oil mixture (not light crude); brackish; 0–10 cm; 7-year timing outside 1–3.6 years; trustee data access unknown | Transfer test at best; request trustee data (draft R3) |
| Bouchard B-120, Buzzards Bay, MA (2003) | Salt marsh and beaches | Consultant site model (buzzardsbay.org) reports sediment PAH below ERL at most beach locations within 4 months; marsh series not seen | No. 6 fuel oil; mostly beaches; redistribution of the locally held trustee PDFs unclear | Lead only |
| Bouchard 65, Winsor Cove, Buzzards Bay (1974) | Salt marsh | Peacock et al. 2007, *Mar Pollut Bull*: hydrocarbons persist after about 30 years | Decades, not years; fuel oil | Not compatible with the fitted window |
| West Falmouth / *Florida* barge (1969), Wild Harbor | Salt marsh | Long-term cores (Reddy, Teal, Culbertson programme) | Decades; No. 2 fuel oil; cores | Not compatible with the window; descriptive only |
| Hebei Spirit, Taean (2007) | Mostly sandy and rocky intertidal | Kim et al. 2017 regional monitoring (partly in repo as `hebei_regional_pah.csv`) | Habitat mismatch; analyte list unverified | Not compatible (habitat) |
| Gulf War, Saudi Arabia (1991) | Salt marsh | Long-term monitoring papers (Barth; Michel et al.) | Kuwait crude; years 10 and later | Lead only |
| DWH, non-NRDA programmes (MS/AL marsh) | Salt marsh | GRIIDC datasets | **Held** (exposure before freeze) | Not usable as blind |
| Future spill (prospective) | Salt marsh | — | Would need DIVER-type sampling from the start | The only route to a truly blind, same-quantity test |

**Conclusion.** No legitimately available dataset now meets all the requirements. Every candidate differs in oil type,
depth or timing, or is held. An independent **validation** of `pah_decline_v1` is not currently feasible. What is
feasible is a pre-registered **transfer test** (Chalk Point is the best candidate) that asks a different question: does the
DWH pooled rate describe a fuel-oil brackish marsh? Its result could not raise the validated scope.

## 3. Evaluation protocol template (to freeze before any value is read)

1. **Question and estimand.** Pre-specify one of the following:
   - (a) validation of `pah_decline_v1` (same quantity, light crude, salt marsh);
   - (b) transfer of the pooled or class rate to another oil and marsh type.
2. **Data qualification from metadata only.** Compound list, matrix, basis, depth, units, dates and station ids. Map the
   compounds to the DIVER list by name before any value is read. Stop if fewer than 10 stations have 2 or more
   campaigns 0.5–4 years after the spill.
3. **Predictions frozen first.** For each station, ln(C_t2) = ln(C_t1) − k·(t2 − t1), with k from the card for the
   station's class, or pooled if the class is unknown. Comparator M0 = no change. `pah_hgbr_l1_mono_v1` may be scored as
   a secondary candidate under its frozen spec only.
4. **Metric.** ln-MAE per station, averaged over stations, as in the card. 90% interval coverage of the k-interval
   prediction. Whole-station bootstrap (2,000, fixed seed) for the difference against M0.
5. **Pass rule.** (a): the upper 90% bound of the ln-MAE difference against M0 < 0, **and** coverage within ±0.10 of 0.90.
   (b): report the difference and coverage descriptively; no status change.
6. **Leakage.** No values or published summary statistics of the target dataset seen before the freeze. Record any
   exposure; exposure voids the blind status.
7. **Scope.** A pass in (a) would be evidence for one more spill. Any registry change still needs the CLAUDE.md §4
   conditions and human approval.

## 4. What would unblock

- Trustee or custodian data for Chalk Point marsh PAH (station-level, dates, depth, analyte list): request R3 in
  `docs/V8_1_COLLABORATION_DRAFTS.md`.
- For any future spill: DIVER-type 0–2 cm marsh soil sampling with SCAT oiling classes, repeated at 1, 2 and 3 years.
  This is the design recommendation for trustees.
