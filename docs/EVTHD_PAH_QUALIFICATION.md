# EVTHD qualification for an external test of the DWH soil PAH decline model

Metadata-only qualification, 25 November 2026. Reproduce with `python -m validation.evthd_qualification`. Outputs are in
`results/evthd_qualification/`: `attrition.csv`, `panel_crosswalk.csv`, `field_audit.csv`, `qualification_record.json`
and `summary.txt`. No concentration, concentration summary or trend was read. Nothing was fitted or scored, and no
registry state changed.

**Decision: not eligible.** Neither the full frozen model (A) nor a frozen class-rate forecast against persistence (B) can
be evaluated on these files. The blocking fields are listed under C.

## What the DWH model needs at prediction time

Traced from `models/pah_decline_v1.json`, `validation/pah_decline.py`, `src/shoreline_remediation/diver_soil.py` and
`results/pah_decline/`.

- **Prediction:**

  `ln y(target) = ln y(anchor) − k[class] × (t_target − t_anchor)`

  - The anchor is the station's first measurement at the same depth class.
  - t is years since 2010-04-20.
  - k is chosen by SCAT oiling class (none, very_light, light, moderate, heavy, unknown). The pooled k is used where the
    class has fewer than 3 multi-campaign training stations.
  - The baseline M0 keeps the anchor value.
- **Outcome:** the sum of 58 named compounds (parent PAHs and C1-C4 alkyl groups; isomers removed), soil, dry weight, ppb.
  Rows qualified R are dropped. The value is the median over a station × campaign × depth-class cell.
- **Oiling class:** the SCAT maximum oiling of the nearest DWH shoreline within 100 m. "Unknown" means no SCAT segment
  within 100 m.
- **Censoring:** non-detects are taken from a flag.
  - Proxy limit: the 5th percentile of detects per compound and DWH campaign.
  - Tobit imputation on ln(TOC), DWH campaign dummies and depth.
  - Fallback: half the proxy limit.
- **Card versus code:** the card says M1 includes "total organic carbon and campaign". In the code, TOC and campaign enter
  only the non-detect imputation, not the decline model.
- **Time support:** 0.969-3.644 years after the spill.
- **Available only as class summaries:** k per class and pooled (the card and `by_oiling_class.csv`). Pooled k = 0.147/yr.
- **Not persisted:** class intercepts, the depth effect, Tobit coefficients and sigma, and proxy limits.
- **Full replay at an unseen campaign: not possible as a frozen replay.** The imputation has no coefficient for a new
  campaign, and its proxy limits are DWH-campaign quantiles. The decline step alone needs only the anchor, the class and k.

## Source bytes

- All seven files match `data/external/evthd_goa/SOURCE.md`.
- The six CSVs match as working-copy bytes. They are CRLF in the source itself, and the committed blob is identical.
- `metadata_EML.xml` matches only as the committed blob, read with `git cat-file blob HEAD:...` (142,895 bytes). The
  working copy is CRLF-converted (146,491 bytes). The audit uses the blob. The recorded hashes are unchanged.

## Keys and joins

- **`Sample.csv`:** 12,730 rows, one per unique `Sin`. `Sin` is a **sample** id.
- **No persistent station id exists.** The available fields are:
  - `location`, a general area code, which the EML says is not a coordinate;
  - `LAT` and `LONG`;
  - free-text `invest`.

  Stations are therefore a proxy: location plus coordinates rounded to 4 decimal places. Rounding to 3 decimal places gives
  identical counts.
- **`PAH.csv`:** 16,960 rows for 12,726 SINs, with several rows per SIN from lab replicates or QC. 435 PAH SINs have no
  Sample record.
- **Non-EVOS exclusion:** 392 SINs are listed in `Non-EVOS_SINs.csv`. All are in `PAH.csv` and none is in `Sample.csv`, so
  the Sample join removes them. Every Sample row is EVOSTC-funded.
- **`CollectionMethods.csv`:** 38 codes with no header row. Seven `CollectMethod` values in `Sample.csv` (e.g. `SPOON`,
  `PUMP`) have no code.
- **Unit metadata:** only `PAH.csv`'s `Funding`, `Sin`, `type`, `Rep`, `LAB`, `strMAT`, `AnalysisType` and `Units` were read.

## Attrition

A visit is one proxy station on one date; aliquots at one visit count once. Unknown samples are carried in the lenient
cohort and removed in the strict cohort.

| Step | Samples | Stations | Stations with ≥2 visits | Repeat visits | Removed (incompatible) | Unknown | Strict samples |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| With PAH record, EVOSTC | 12,291 | 2,403 | 547 | 1,321 | — | — | 12,291 |
| Environmental samples | 10,971 | 2,395 | 534 | 1,268 | 1,320 | 92 | 10,879 |
| QC GOOD (BIAS removed) | 10,971 | 2,395 | 534 | 1,268 | 0 | 1,637 | 9,334 |
| Sediment, not oil | 4,109 | 1,143 | 233 | 518 | 6,862 | 0 | 3,532 |
| Units / dry basis | 3,601 | 901 | 206 | 484 | 508 | 3,601 | **0** |
| Dates in DWH support (Mar 1990-Nov 1992) | 1,872 | 437 | 137 | 242 | 1,729 | 0 | 0 |
| Station resolvable | 1,872 | 437 | 137 | 242 | 0 | 2 | 0 |
| Salt-marsh habitat | 1,872 | 437 | 137 | 242 | 0 | 1,872 | 0 |
| Soil depth interval | 1,872 | 437 | 137 | 242 | 0 | 1,872 | 0 |
| Oiling class | 1,872 | 437 | 137 | 242 | 0 | 1,872 | 0 |
| Detection limits / censoring | 1,872 | 437 | 137 | 242 | 0 | 1,872 | 0 |
| TOC | 1,872 | 437 | 137 | 242 | 0 | 1,872 | 0 |

- **Units:** no sediment sample states a dry-weight basis. Units are blank or bare `ng/g` (unknown), or explicitly wet,
  device, L, oil or ng (incompatible).
- **Habitat:** within the support window no sample is marsh-indicated. The only "marsh" text (Death Marsh, 2008) lies
  outside it.
- **Depth:** `depth` is metres relative to MLLW (tidal elevation), not a sampled soil interval.

## Analyte panel

Of the 58 DWH compounds, 42 have a counterpart by name in EVTHD: 36 match and 6 carry caveats. The 6 caveats are:
- chrysene + triphenylene co-elution;
- benzo(j+k) versus benzo(k);
- dibenzo(a,h+a,c) versus dibenz(a,h);
- three EML definitions that contradict the column codes.

**16 are absent:** benzo(b)thiophene and C1-C4 benzothiophenes, naphthobenzothiophene and C1-C4 naphthobenzothiophenes,
carbazole, dibenzofuran, retene, benzo(b)fluorene, benzo(a)fluoranthene, and the C1-naphthalene group (only 1- and
2-methyl isomers are reported). EVTHD's C4-fluorenes have no DWH counterpart.

## Decisions

**A. Full frozen DWH model on an Alaska cohort: no.** 0 eligible stations, 0 repeat visits. The frozen 58-compound sum
cannot be formed. The model also needs four inputs these files lack:
- a SCAT oiling class;
- detection limits or censoring flags;
- TOC;
- a soil depth interval.

In addition, the repository cannot replay the imputation step at an unseen campaign.

**B. Frozen class-rate forecast anchored at a first station measurement, against persistence: no.** 0 strict stations,
0 repeat visits.
- If every unknown were resolved favourably, the provisional cohort would be 437 proxy stations, 137 with at least two
  in-window visits and 242 repeat visits. These are sediment samples of unknown habitat and basis.
- Even then the test would be a redefinition rather than the frozen model:
  - The frozen k applies to the 58-compound sum; a 42-compound subset sum is a different quantity.
  - No class k is defensible without an oiling class. The DWH "unknown" class is defined by DWH SCAT coverage, and the
    pooled k would itself need to be prespecified as a new experiment.

**C. Blocking fields.**
- **For A:** the analyte panel (incompatible), the oiling class, censoring/MDL, TOC and the depth interval (all unknown),
  and the non-replayable imputation step.
- **For B:** the quantity (panel, incompatible), the oiling class, salt-marsh habitat, dry/wet basis, detection limits and
  the depth interval (all unknown), and the absence of a persistent station id.
- Resolving these would need a source outside the CSV export. The 2014 Access database, with its lexicon, MDL and
  dry/wet options and source-oil flags, is listed on NOAA InPort 17283, which was not reachable by script on 14 Nov 2026.
  An independent EVOS shoreline-oiling survey joined by location would also be needed.

## Reuse and independence

- **Model development:** none. `pah-decline-v1` uses only DIVER DWH files.
- **Literature evidence:** Exxon Valdez studies supply 14 of 90 sources and 35 of 144 effects in `data/knowledge`, mostly
  washing studies on rocky or cobble shores. Effects D011/D012 (Short et al., residual oil loss on gravel beaches) come
  from the EVTHD originators' programme and may share samples with these files. Any future beach-persistence use must
  treat them as non-independent.
- **`intl_independence_audit.py`:** mentions EVTHD only as an unrelated field value.
