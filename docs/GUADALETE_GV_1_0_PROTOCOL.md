# Guadalete mapped marsh-edge transfer test: protocol GV-1.0

Version **GV-1.0**, frozen **25 November 2026**. Frozen before any polygon geometry, coordinate, edge position or
displacement of the Guadalete release was read. Its SHA-256 (UTF-8, LF line endings, whole file) is recorded in
`results/guadalete_gv/protocol_freeze.txt`, with a frozen copy beside it. The evaluator stops unless the live file matches.
Results go in separate files. Any change needs a new version number, with the reason and the date.

Builds on, and does not change: P-RET-1 rule forms; IV-2/IV-2.1 rules A-C, sign and year-only lead rule; GB-1.0 (Grand
Bay); the Guadalete metadata qualification (`docs/GUADALETE_QUALIFICATION.md`).

## 1. Question, claim and tolerance

- **Question:** at the Guadalete estuary (Cadiz Bay, Spain), over five mapped intervals of about 2-3 years, is the frozen
  Bay Jimmy rate (rule B) closer to the mapped displacement of the outer marsh edge than no further displacement (rule A)?
  Where enough earlier positions exist, how does a locally calibrated rate (rule C) compare?
- **Claim class:** a **descriptive geographic transfer test** at one estuary.
  - It is not spill-specific: no oiling is documented, and r_BJ comes from heavily oiled, untreated Bay Jimmy plots, so
    applying it here is an out-of-population exploratory transfer.
  - It is not a treatment test and not a test of `edge_loss_v1`.
- **Tolerance:** no owner-approved tolerance exists. **Operational tolerance unset; descriptive only.** Nothing can pass
  or fail, and no model status changes.
- **Independence:** one estuary. Transects, pairs and shared survey years are not independent geographic replicates.

## 2. Inputs (verified before any geometry is read)

| Input | Bytes | SHA-256 |
| --- | ---: | --- |
| `data/raw/guadalete/02_Processed_GIS_Layers.zip` (Zenodo 10.5281/zenodo.24279815, CC BY 4.0, published 2026-11-16, no version string) | 233,254,481 | `eac59584ddcc9ac685cd360ce0bcb8767e04134c753105098b512acb96753585` |
| member `02_Processed_GIS_Layers/Geodatabase_north_GuadaleteRiver.gpkg` (extracted, read-only) | 219,664,384 | `08492a488c50534d7c4209393ecbe010eff413c8fab8965f9a1c2c200bdf9845` |
| `data/raw/guadalete/04_Data_Tables_Scripts.zip` (uncertainty table) | 477,699 | `801f0fb143c71b8b505f559a54db9edbfc7a840db1b4b6ca1f767d6ad414b05f` |

- **Layers:** `Intertidal_habitats_<year>` for 1956, 1978, 1990, 2004, 2008, 2010, 2013, 2016, 2019 and 2022. CRS
  EPSG:25829 (ETRS89 / UTM 29N, metres); all distances are in that CRS.
- **Not used:**
  - the DSAS package, whose transects, baselines and rates were built with the 2022 shoreline and full-period data;
  - the category-split GeoPackage;
  - area tables, the article and the raw imagery.

## 3. Category check (per year, before measurement)

- **Classes:** marsh **M** = `Marisma.baja` or `Marisma.media`; mapped non-marsh **N** = `Suelo.desnudo` (bare mudflat) or
  `Cauce.natural` (natural channel); **U** = inside no polygon of that year (unmapped).
- **Label check:** a year is usable only if its category field holds exactly these four labels, regardless of letter case
  or accents in the field name. Otherwise every pair using that year is `CATEGORY_MISMATCH`.
- **Conflict:** a point inside both an M and an N polygon of the same year is **X** (`TOPOLOGY_CONFLICT`).
- **Basis for meanings:** the publisher's description gives the same five intertidal coverages for all years, and the
  labels are the meaning check. No reinterpretation is made.

## 4. Feature: outer, river-facing boundary of combined marsh

- Low and medium marsh are merged into M, so a low/medium reclassification inside the marsh never moves the feature.
- **Sampling:** each transect is sampled every 0.25 m. Offset o is positive **landward**.
- **Seam smoothing:** runs of N or U shorter than 1.0 m between M samples become M (map seams and slivers). Runs of M
  shorter than 1.0 m between non-M samples become non-M (fragments).
- **Edge in a year:** the offset of the single boundary between the seaward-most M sample and the next seaward sample,
  taken as the midpoint between the two samples. It is valid only if every condition holds; otherwise the code given is
  recorded:
  1. at least one M sample (`NO_MARSH`);
  2. the seaward end (o = −50 m) is not M (`EDGE_BEYOND_SEAWARD_END`);
  3. exactly one M→non-M transition, going seaward, after smoothing (`AMBIGUOUS_CROSSING`). An interior creek, pan, hole
     or detached marsh fragment crossed by the transect produces two or more.
  4. the sample immediately seaward of the edge is N, not U or X (`CLIP_OR_UNMAPPED`). A boundary against unmapped space
     may be a study-area clip or map limit rather than the river edge.
  5. no X sample within 2 m of the edge (`TOPOLOGY_CONFLICT`).
- U landward of the edge (the inland study boundary) does not invalidate a position. U seaward of the first N sample does
  not either (open river not mapped).

## 5. Transects (cutoff-safe; cast per pair from the cutoff year only)

- **Source rings:** every exterior and interior ring of every M polygon in the **cutoff-year** layer, in table order (fid,
  then ring, then vertex order).
- **Anchors:** every 10 m of arc length along each ring, starting 5 m from its first vertex and stopping at least 5 m
  before its end.
- **Normal:** perpendicular to the chord between the points 5 m before and 5 m after the anchor on that ring.
- **Orientation and acceptance**, from probes at ±2 m along the normal in the cutoff year:
  - one probe must be M and the other N; the M side is landward (+);
  - both M is `INTERNAL_BOUNDARY` (for example low/medium);
  - a non-M probe that is U or X is `CLIP_OR_UNMAPPED`;
  - any other combination is `ORIENTATION_AMBIGUOUS`.
- **Seaward clearance:** after smoothing, no M sample between o = −2 m and o = −50 m (`NOT_OUTER_EDGE`). This separates
  the outer river-facing edge from creek banks, holes and seams narrower than 50 m.
- **Length:** 50 m landward and 50 m seaward of the anchor.
- **Cutoff validity:** the transect must give a valid edge (section 4) in the cutoff year (`INVALID_AT_CUTOFF`).
- **Duplicates:** an anchor within 5 m of an already accepted anchor of the same pair is `DUPLICATE_ANCHOR`.
- **No later geometry:** no geometry later than the cutoff year is used to place, orient or accept a transect. The same
  transects are measured in the target year and in every polygon year up to the cutoff (for rule C).

## 6. Pairs, dates and units

- **Pairs (fixed):** 2008→2010, 2010→2013, 2013→2016, 2016→2019, 2019→2022. Cutoff c = first year, target t = second.
- **Dates:**
  - Every year is `YEAR_ONLY`. No anonymous metadata in the files used link exact acquisition dates to these layers and
    reaches, so no exact date is used.
  - Nominal date: 1 July. Primary elapsed time is (t − c) whole years, because 1 July to 1 July gives day counts divided by
    365.25 within 0.003 years of the whole-year value; the day-count value is used.
  - Admissible range per survey: 1 January to 31 December. Minimum and maximum leads as recorded in
    `results/guadalete_qualification/candidate_pairs.csv`.
- **Unit:** a transect with valid edges in both c and t. Displacement Δ = o(t) − o(c) m (positive = landward retreat).
- **Coverage:** a pair is scored only if at least **5** transects are retained (`TOO_FEW_UNITS`).

## 7. Rules (each uses only information dated on or before the cutoff)

| Rule | Forecast of Δ |
| --- | --- |
| A. Persistence | 0 |
| B. Frozen transfer | r_BJ × elapsed years, with r_BJ from `validation.external_retreat_benchmark.bay_jimmy_rate()` (2.193348 m/yr at freeze; stops on a difference > 1e-6) |
| C. Local calibration | r_loc × elapsed years, with r_loc from `validation.external_retreat_benchmark.local_rate()` (unchanged `rates_at(...)["B1"]`) on the pair's transects |

- **Rule C inputs:** edge positions at every polygon year ≤ c on those transects. Each transect's origin is its earliest
  valid year ≤ c, and its increments are o(year) − o(origin).
- **Rule C eligibility:** a transect qualifies only if its origin is earlier than c, giving at least two dated positions
  by the cutoff.
- **Sets:**
  - **AB set:** all retained transects; A and B on identical units.
  - **ABC subset:** retained transects that qualify for C, if at least 5. A, B and C are reported on this subset, and A
    and B are also reported on it to show how it differs from the AB set.
  - A pair without enough history stays visible as `C_INSUFFICIENT_HISTORY`.
- No other rule, parameter, smoothing or transformation is added. The P-RET-1 Δ criterion is not applied.

## 8. Metrics and aggregation

- **Per pair, before any pooling:**
  - retained transects; observed mean Δ;
  - each rule's forecast, signed error (forecast − observed) and absolute error;
  - change in absolute error against A;
  - reversal shift |observed − (A + R)/2|;
  - per-transect MAE.
- **Pooled (secondary, descriptive):** the mean over pairs of the absolute and signed errors, with equal pair weight. Pairs
  share survey years and transects overlap, so no interval is presented as forecast skill.
- **Date sensitivity:**
  - For each pair, B (and C) at the minimum and maximum admissible lead; report whether the A-versus-B (and A-versus-C)
    ordering changes. A and the observation are date-independent; only the forecasts move.
  - Combined analysis: every assignment of 1 January or 31 December to each of the six survey years (2008, 2010, 2013,
    2016, 2019, 2022), with a shared year given the same date in both adjacent pairs. Report the range of pooled results.
  - All of this is labelled **date uncertainty**.

## 9. Positional uncertainty

- **Published values:** 1956 3.19 m, 1978 3.07 m, 2022 5.03 m. For **2008-2019 the uncertainty is unknown** and is kept as
  unknown; nothing is imputed.
- **Pair 2019→2022:** the combined change uncertainty is at least 5.03 m, the 2022 value alone. A reversal shift below
  5.03 m is reported as "ranking within the published 2022 error alone".
- **Other pairs:** "survey error unknown: the ranking cannot be compared with positional uncertainty". The reversal shift
  is still reported.

## 10. Stopping and reporting rules

- Every candidate, retained and excluded transect is saved with its reason.
- A pair failing a rule stays recorded. If all five pairs fail, the determination is reported and nothing is scored.
- After outcomes are seen, none of the following is allowed: changing any number above, choosing a subset of pairs or
  transects, adding rules, or setting a tolerance.

## 11. Disclosure before this freeze

- **Seen:** the companion report abstract (Zenodo 10.5281/zenodo.24278232), including a 1956-2022 aggregate mean retreat
  of **2.4 m/yr** and the low- and medium-marsh area contractions (78.4% and 44.3%).
- **Also seen:** metadata only. That covers layer names, years, tide labels, CRS, category labels and polygon counts per
  category, the DSAS date, uncertainty and count fields, the uncertainty table, workbook sheet names and the surfaces CSV
  header.
- **Not seen:** any geometry, coordinate, edge position, DSAS distance or rate, area value, or **any of the five
  short-interval outcomes**.
- No value above was chosen with reference to the 2.4 m/yr figure. The 50 m transect half-length is shorter than the
  60-year aggregate change but longer than any 3-year change implied by rates of a few metres per year; it was fixed for
  creek separation, as in GB-1.0.
