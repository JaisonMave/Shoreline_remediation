# External marsh-edge retreat benchmark: protocol IV-2

Version **IV-2.0**, frozen **25 November 2026**. Sections 1-8 were written before any candidate external retreat dataset was
searched for, downloaded or opened. Their SHA-256 is recorded in `results/intl_validation_iv2/protocol_freeze.txt`. Results
are added only in section 9, after scoring. Any later change to sections 1-8 needs a new version number, with the reason and
the date stated.

Builds on:
- P-RET-1 (`docs/PROJECTION_RETREAT_PROTOCOL.md`): rules B0 and B1, the target form and Delta.
- IV-1 (`docs/INTERNATIONAL_VALIDATION_PROTOCOL.md`): the Ram Island exploratory comparison.

## 1. Question and claim boundary

**Question:** can the frozen Bay Jimmy retreat rate predict additional marsh-edge retreat at an independent salt-marsh site
outside Louisiana, preferably one oiled by a different spill?

**Scoring:** IV-2 scores three rules:
- the Louisiana rate;
- a no-further-retreat baseline;
- a locally calibrated rate, where local history allows one.

**What IV-2 is not:**
- It is not a remediation-effectiveness test. A treatment-effect claim needs documented, comparable, oiled treated and oiled
  untreated groups, and IV-2 does not supply them.
- It does not promote any model. Every result is descriptive.

**Management decision the forecast could support:** whether an oiled marsh shoreline is expected to lose enough edge within a
1-5 year planning window to justify edge protection, replanting priority or continued monitoring.
- A forecast is useful only if its error is small compared with the retreat that would change that decision, and with the
  survey precision.
- **Operational tolerance pending:** the owner has not agreed a useful error or bias limit for external sites. No pass
  threshold is set here, none will be derived from the observed errors, and no rule can pass under IV-2.0.

## 2. Target, sign, units and feature

- **Target:**
  - The **additional lateral marsh-edge retreat** Δ = R(t) − R(c), in metres, between a forecast cutoff survey c and a later
    survey t.
  - R is cumulative landward displacement of the marsh edge from that unit's first eligible survey (its origin).
- **Sign:** positive means the edge moved landward (land lost). Seaward movement is negative and is kept, not truncated.
- **Units:** original values and units are kept. Conversions are derived separately (0.3048 m per ft, exact). No unit is
  inferred. A record without a stated unit is ineligible (`UNIT_UNSTATED`).
- **Eligible habitat:** vegetated intertidal salt marsh (ESI 10A-equivalent) with an erosional edge or scarp. Beaches, armoured
  shores, mudflats and freshwater marsh are excluded (`HABITAT_INELIGIBLE`).
- **Eligible features and methods, in order of preference:**
  1. **Field:** fixed stake or transect distance from a fixed reference to the marsh edge, or GPS positions of the marsh edge
     along fixed transects.
  2. **Remote sensing:** marsh edge or vegetation line mapped from repeat imagery and measured along fixed shore-normal
     transects.
  3. **Shoreline-change transects** where the mapped feature is a proxy, such as high-water line or wet/dry line. These are
     admissible only as a separately labelled feature-proxy dataset (`FEATURE_PROXY`) and are never pooled with 1 or 2.
- **Unit of analysis:** one stake or one transect is one unit. Units are grouped by site. A different marsh is a different
  site, and sites are never pooled into one group mean.

## 3. Dates, lead times and missing data

- **Date precision:**
  - Exact day: used as given.
  - Month only: placed at the month midpoint.
  - Year only: placed at 1 July and flagged `YEAR_ONLY`.
  - Elapsed time is days divided by 365.25.
- **Lead-time range scored:** 0.25 to 15 years.
  - Leads above 4.05 years (the longest lead tested in P-RET-1) are flagged `BEYOND_PRET1_LEADS`.
  - Leads under 0.25 years are excluded (`LEAD_TOO_SHORT`).
- **Missing data:**
  - A unit is scored for a pair only if it has a value at the origin, the cutoff and the target.
  - For rule C, it also needs every survey used in the fit.
  - No value is filled, interpolated or borrowed from another unit or category. A lost stake is excluded with its reason
    (`MISSING_SURVEY`).
- **Exclusions:**
  - A unit with documented construction, armouring, fill or restoration during the interval (`DISTURBED`).
  - A unit whose feature changes type, for example marsh to beach (`FEATURE_CHANGE`).
  - Duplicate unit/date records stop the run (`DUPLICATE`).
  - Every exclusion is counted in an attrition table.

## 4. Prediction rules (frozen)

All three rules forecast the group-mean increment. Each uses only information dated on or before the cutoff.

| Rule | Definition | Source |
| --- | --- | --- |
| **A. Persistence** | Δ̂ = 0 | P-RET-1 B0 |
| **B. Frozen transfer** | Δ̂ = r_BJ × (t − c). r_BJ is the P-RET-1 B1 rate fitted to all seven Bay Jimmy untreated surveys (4 Dec 2010 to 5 Oct 2016), read at run time from `projections.evaluation.rates_at(untreated_plots(), "2016-10-05")["B1"]`, in m/yr. The value at freeze is 2.193348 m/yr. The run stops if the computed value differs by more than 1e-6 m/yr | P-RET-1 B1, as in IV-1 |
| **C. Local calibration** | Δ̂ = r_loc × (t − c). r_loc is the least-squares slope through the origin of the site's per-unit increments R against elapsed time, using only surveys on or before c. It is computed with the same `rates_at(...)["B1"]` code applied to the site's own frame. It requires at least two dated positions by the cutoff (the origin plus at least one later survey) and a later held-out survey | P-RET-1 B1 form, refitted locally |

Frozen settings:
- **No other rules:** no other rule, parameter, transformation or smoothing will be added for IV-2.0.
- **No Delta or criterion:** the P-RET-1 Delta (0.5 m) is a Bay Jimmy research criterion and is **not** applied here.
- **r_BJ scope:** r_BJ was fitted to heavily oiled, untreated deltaic marsh plots. Applying it to any other site is an
  **out-of-population exploratory transfer** unless that site is heavily oiled, untreated and comparable, which must be
  documented.

## 5. Forecast pairs and comparisons

- **Pairs:** every survey after the origin that has a later survey is a cutoff. Every later survey is a target.
- **Identical comparisons:** where A, B and C all qualify for the same site, units and (cutoff, target), the three rules are
  scored on exactly those pairs.
- **Two-survey cases:** pairs whose cutoff is the origin, so that C cannot be fitted, are scored for A and B only and reported
  separately.
- **Aggregation:**
  - Primary: the site group mean over the units eligible for the pair, as in P-RET-1 and IV-1.
  - Secondary: the per-unit MAE of the group forecast.
  - Any departure must be documented here before scoring.
- **Measures:**
  - Signed error is prediction minus observation. Absolute error, MAE and mean signed bias are given in metres.
  - Counts: spills, sites, units and forecast intervals, each reported separately.
  - Overlapping pairs share data, so they are not independent tests. They are reported, but no interval estimate is presented
    as forecast skill.
- **Interpretation against precision:** an error difference between rules smaller than twice the stated survey precision is
  reported as "within measurement precision".

## 6. Dataset search and selection order (frozen)

- **Classes:** candidates are searched and, if eligible, scored in this order. Each result is labelled with its class.
  1. **D1, different spill, outside Louisiana:** salt marsh, field stake or transect edge data, with at least one survey after
     the spill.
  2. **D2, different spill, outside Louisiana:** salt marsh, remote-sensing marsh-edge transects, with at least one survey
     after the spill.
  3. **S1, new site, same spill (Bouchard B-120):** for example Leisure Shores or another B-120 marsh, with field or
     remote-sensing edge data.
  4. **T1, known site, later time:** later Ram Island surveys, which would test transfer through time at a site already
     evaluated.
  5. **P, feature-proxy datasets of any class:** reported separately.
- **Order within a class:** documented initial oiling, then a longer post-spill record, then finer date precision.
- **Lower classes:** a lower class is still scored when it qualifies, but the headline answer comes from the highest class
  with an eligible dataset.

## 7. Independence and provenance

- **Independence check:** every candidate's spill names, aliases, publications and dataset identifiers are checked against
  training data, coefficient selection, priors, validation records and historical replay, using
  `validation/intl_independence_audit.py` and its alias method.
- **Bay Jimmy:** the development site, never external.
- **Ram Island (B-120):**
  - The April-October 2006 interval and the October 2005 origin were evaluated in IV-1.
  - Re-scoring those intervals is not new evidence.
- **Long Island, Fairhaven (B-120):**
  - Four stakes (sites 1-4) were transcribed in IV-1 and their values were seen, but they were excluded from scoring there.
  - They are a different marsh, so they may be scored as S1. The disclosure in section 8 applies.
- **Provenance recorded per source:** URL, version, access date, SHA-256, licence or redistribution status, and extraction
  method. Treatment stays "unknown" unless the source establishes it.

## 8. Disclosure of outcome values already seen (before this freeze)

- **B-120 injury report:** read in full during IV-1. That includes Appendix H (all 41 stakes, including the four Long Island
  stakes at all three surveys) and Appendix I Table I-1, whose text extraction is garbled.
- **Table I-1:** lists marsh-level historical erosion rates and oiling for Long Island, Leisure Shores and Ram Island. The
  extracted text shows values such as 0.46, 0.50, 1.0 and 0.25 ft/yr, but cannot reliably be assigned to marshes.
- **No other external retreat outcome has been seen.**
- **Not tuned on these values:** no rule, setting or selection order above was chosen after seeing them. Rules A-C and the
  selection order follow P-RET-1, IV-1 and the request for this milestone.

## Addendum A (25 November 2026): dataset qualification and site delineation, fixed before any distance value was read

Sections 1-8 are unchanged. This addendum fixes operational details for the one dataset that qualified on its metadata.

**Dataset.**
- USGS Open-File Report 2012-1183, Massachusetts Shoreline Change Project (2013 update), Buzzards Bay region, file
  `BuzzardsBay_intersects_LTw`, from DSAS v4.3. It records one point per (transect, shoreline date), with the along-transect
  distance `Distance` in metres from an offshore baseline.
- **Feature:**
  - Historic shorelines are proxy high-water lines (HWL).
  - 2000 is a lidar mean-high-water (MHW) shoreline.
  - On marsh shores, the 2009 HWL was digitised at "the outer limits of emergent marsh vegetation".
- **Class:** under section 2, this is a **feature-proxy dataset (class P)**. Its results are reported separately from field
  data and are never pooled with them.
- **Public domain:** the metadata says "Public domain data from the U.S. Government are freely redistributable with proper
  metadata and source attribution".
- **Sign:** the baseline is offshore, so `Distance` is negative. Landward retreat makes it more negative. Retreat since the
  origin is therefore R = −(Distance(t) − Distance(origin)).
- **Dates:** the date comes from `ShorelineI`. A 1 July date marks year-only shorelines (section 3 `YEAR_ONLY`).
- **Datum:** the HWL-to-MHW proxy bias is applied by DSAS only in rate calculations, not in the intersect distances.
  - No bias correction is applied here; rule B and rule C add no transformation (section 4).
  - Pairs whose two surveys use different datums (lidar MHW against HWL) are labelled `DATUM_MIX` and reported. They are not
    excluded.

**Sites, chosen by protocol section 6 class.**

| Site | Spill (date) | Class | Centre point | Source of point |
| --- | --- | --- | --- | --- |
| Wild Harbor River marsh, North Falmouth | barge *Florida*, No. 2 fuel oil (16 Sep 1969) | D2-proxy (different spill) | 41.634972 N, −70.644028 E | MassDEP Buzzards Bay Geographic Response Plan, site BB-30 (Wild Harbor River, 41°38'05.9"N 70°38'38.5"W) |
| Leisure Shores, Mattapoisett | Bouchard B-120 (27 Apr 2003) | S1-proxy (new site, same spill) | 41.62926 N, −70.8214 E | Brandt Cove Marina, formerly Leisure Shores Marina (PredictWind listing). Location confidence is low |
| Long Island, Fairhaven | Bouchard B-120 | S1-proxy (new site, same spill; field stakes already seen in IV-1) | 41.5973 N, −70.8453 E | GNIS feature 614839 via HometownLocator |
| Ram Island, Mattapoisett | Bouchard B-120 | T1-proxy (known site) | 41.6181611 N, −70.8022568 E | GNIS feature 614860 via HometownLocator |

**Transect membership.**
- **Distance rule:** a transect belongs to a site if its most recent intersect point lies within 1,000 m of the site centre.
- **Salt-marsh rule:** the transect is salt marsh only if that point lies inside, or within 20 m of, a USFWS National Wetlands
  Inventory polygon whose `ATTRIBUTE` begins with `E2EM` (estuarine intertidal emergent, the NWI class for salt marsh).
  - The 20 m tolerance allows for the marsh edge sitting on the polygon boundary and for differences in mapping date.
  - NWI is queried for each site's bounding box.
- **Failures:** a transect that fails is `HABITAT_INELIGIBLE`.
- **Transect oiling:** not documented by the source, so it is recorded as unknown. The spill's documented oiling is recorded
  only at site level.
- **Treatment:** unknown for every transect.

**Descriptive labels added at this point, before scoring.** Each pair is labelled by whether its cutoff and target precede,
span or follow the spill date: `pre_spill`, `spans_spill`, `post_spill`. These labels change no score or selection. The
headline for "after a different spill" uses `post_spill` pairs and states their count. Every pair is still reported, as
section 5 requires.

## 9. Results (scored 25 November 2026, `python -m validation.external_retreat_benchmark`)

**Run:** the frozen Bay Jimmy rate was read live and checked: 2.193348 m/yr.

**Dataset class:** every score below is **class P (feature proxy)**: shoreline-change transects, not field stakes. No D1, S1-field
or T1-field dataset could be obtained (section 6 and the handoff).

**Counts:** 2 spills; 4 sites; 145 salt-marsh transects (from 316 within 1 km); 5 forecast intervals. All 5 are identical
comparisons where A, B and C all qualify. No two-survey case qualified.

**Leads and labels:** every interval is longer than the 4.05-year range tested in P-RET-1 (`BEYOND_PRET1_LEADS`). None mixes
datums. The Long Island 1982 survey is year-only.

| Site (class) | Interval (spill relation) | Transects | Observed retreat (m) | A error (m) | B error (m) | C error (m) | C history |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Wild Harbor (D2-proxy, *Florida* 1969) | 1994-10 to 2009-03, 14.5 yr (post-spill) | 2 | +7.48 | −7.48 | **+24.23** | −7.25 | 5 surveys, 1845-1994 |
| Leisure Shores (S1-proxy, B-120) | 1994-10 to 2009-03 (spans spill) | 73 | −1.43 | +1.43 | +33.14 | +4.53 | 4 surveys, 1845-1994 |
| Long Island (S1-proxy, B-120) | 1994-10 to 2009-03 (spans spill) | 65 | −1.19 | +1.19 | +32.91 | +2.81 | 5 surveys, 1845-1994 |
| Long Island (S1-proxy, B-120) | 1982-07 to 1994-10, 12.3 yr (pre-spill) | 38 | +10.50 | −10.50 | +16.38 | −9.41 | 3 surveys, 1845-1982 |
| Ram Island (T1-proxy, B-120) | 1994-10 to 2009-03 (spans spill) | 5 | −7.04 | +7.04 | +38.76 | +16.80 | 4 surveys, 1845-1994 |

**Counts restated.** IV-2.0 evaluated 5 intervals at 4 Massachusetts marshes:
- Wild Harbor: one post-spill interval on 2 mapped marsh transects.
- B-120 marshes: three intervals that span the 2003 spill (Leisure Shores, Long Island, Ram Island).
- Long Island: one interval before the spill.

**Uncertainty.** Published survey uncertainty is ±5.1 m for 1972-1994 and ±2.3-4.3 m for 2009.
- Section 5 labels an error difference smaller than twice the larger value "within measurement precision". That label is a
  frozen reporting convention, **not a detectability test**.
- All rules are scored against the same mapped change, so a ranking between two rules reverses only if the true change lies
  on the other side of the midpoint of their two forecasts.
- `results/intl_validation_iv2/interval_table.csv` therefore reports three quantities (rows added 25 November 2026 by
  Addendum B.5; the scores are unchanged):
  - each rule's change in absolute error against persistence;
  - the shift in the true change that would reverse that ranking;
  - the combined published uncertainty of the change, √(u_c² + u_t²) with the larger published value per survey. This assumes
    independent errors; it is smaller if the surveys share georeferencing errors. The publisher does not state a confidence
    level.

**B, the Bay Jimmy rate.** It overpredicted retreat on every interval.
- **Wild Harbor** (different spill): over Oct 1994 to Mar 2009 it forecast 31.7 m against 7.5 m observed on two mapped marsh
  transects. The interval begins about 25 years after the 1969 spill.
  - B's error was +24.2 m and persistence's −7.5 m, so B's absolute error was 16.75 m larger.
  - That ranking reverses only if the true change were 8.4 m or more above the mapped change. The combined published
    uncertainty is about ±6.7 m.
- **Three spill-spanning B-120 intervals:** errors were +32.9 to +38.8 m. B's absolute error was 31.7 m larger than
  persistence's on each.
  - Reversal would need shifts of 17.1-22.9 m, about 2.6-3.4 times the combined uncertainty.
- **Pre-spill Long Island interval:** B's absolute error was 5.9 m larger than persistence's.
  - A shift of 2.9 m would reverse it, less than the combined uncertainty (±7.2 m).

**C, the local rate.** It used every earlier survey back to the 1845 T-sheets: 3-5 surveys spanning 137-149 years.
- **Wild Harbor:** 5 surveys over 149 years.
  - C reduced absolute error by 0.23 m against persistence (−7.25 against −7.48 m).
  - The ranking holds unless the true change was 7.4 m or more below the mapped change, about 1.1 times the combined
    uncertainty. The published precision alone cannot establish whether a 0.23 m difference is detectable.
- **Long Island, pre-spill:** C reduced absolute error by 1.1 m against persistence.
- **Three spill-spanning intervals:** C increased absolute error by 1.6-9.8 m against persistence.

**Signs.** Mapped changes at the B-120 marshes over 1994-2009 were small or negative (seaward), between −7.0 and −1.2 m.

**What this supports.** The Bay Jimmy rate does not transfer to these Massachusetts marsh shorelines over 12-15-year intervals.
- It forecast 26.9-31.7 m of retreat where the mapped change ranged from −7.0 to +10.5 m.
- It was never closer to the mapped change than assuming no further retreat.
- On the four intervals other than pre-spill Long Island, reversing that ranking would need the true change to differ from the
  mapped change by more than the combined published uncertainty.

**What it does not support:**
- A field-scale test, because the data are proxy shorelines with about 5 m uncertainty.
- A test of the early post-spill period, where Bay Jimmy retreat was fastest. The only post-spill interval begins 25 years
  after the *Florida* spill.
- Any conclusion about remediation effectiveness, since treatment is unknown for every transect.

**Status:** no model changed status. Operational tolerance is still pending.

## Addendum B (25 November 2026): IV-2.1, a matched 1-4-year interval, fixed before any new shoreline position was extracted

Sections 1-8, Addendum A and the IV-2.0 results in section 9 are unchanged. This addendum adds version **IV-2.1**. Its text,
from this heading to the end of subsection B.6, is checksummed in `results/intl_validation_iv2_1/addendum_B_freeze.txt`.

### B.1 Question, decision and tolerance

- **Question:** over a forecast interval of 1 to 4 years at the Addendum A salt-marsh transects, is rule B (the frozen Bay
  Jimmy rate) closer to the mapped change than rule A (no further retreat)? Rule C is added only where at least two dated
  positions precede the cutoff.
- **Decision the forecast would inform:** whether forecast retreat could help prioritise a field resurvey of a marsh edge.
- **Tolerance:** no owner-approved error or bias tolerance exists (searched: this protocol, the handoffs, README, CHANGELOG and
  `models/registry.json`). **Operational tolerance pending.** Scoring would be descriptive only. No model is promoted.

### B.2 Disclosure before this addendum

- All IV-2.0 outcomes in section 9 had been seen.
- For the later editions, only these were seen: their metadata, the shoreline years present within each site's 1 km envelope,
  and the extents of the 2013, 2014 and 2018 shorelines in the Buzzards Bay region. These came from attribute, count and
  extent queries with no geometry returned.
- No shoreline position from 2010-2018, no intersect distance and no transect rate (such as LRR or NSM) from the 2018 or 2021
  releases has been read.

### B.3 Later editions identified (official sources, 25 November 2026)

| Edition (publisher label) | Actual survey dates | Feature and method | Published horizontal uncertainty | At the four sites |
| --- | --- | --- | --- | --- |
| 2013 update, 2009 shoreline (OFR 2012-1183) | 17 Mar 2009 (date attribute) | Proxy high-water line (HWL) from orthophotos; on marsh shores, digitised at the outer limit of emergent vegetation | ±2.3-4.3 m | All four (IV-2.0 target) |
| 2018 update, "2013-2014" shoreline (doi:10.5066/P9O7S72B) | USGS CMGP Post-Sandy lidar (MA, NH, RI), **16 Nov 2013 to 27 Dec 2014** | Mean-high-water (MHW) datum shoreline, MHW = 0.6 m for all of Buzzards Bay. Profile method on open coast; **elevation-contour method** on crenulated sheltered coast. Sheltered profiles carry no proxy-datum bias correction | Contour ±2 m (average); profile ±1.84 m (south coast) | Year 2013 at Leisure Shores, Long Island and Ram Island; 2014 at Wild Harbor (MassCZM service: year only) |
| 2021 update, "2018" shoreline (doi:10.5066/P9O8QA8N; rates doi:10.5066/P9YGIYFX) | USACE NCMP topobathy lidar, **9 May to 5 Sep 2018** | MHW datum shoreline, profile or contour method | Per point, four components in quadrature | **Absent at all four.** In Buzzards Bay it covers only longitude −71.12 to −70.93, latitude 41.48-41.56 (Westport-Dartmouth) |

- **Why "2013" here means on or after 16 Nov 2013:** the 2018 update lists only three other lidar sources. These are the 2010
  JALBTCX survey (North Shore and South Coast), the 2011 USGS survey (South Shore and Outer Cape) and the Nov 2012 USACE
  survey (Martha's Vineyard and Nantucket). A Buzzards Bay shoreline labelled 2013 therefore comes from the CMGP survey.
  - This is inferred from the metadata. The per-segment date attribute is held only in the USGS files, and ScienceBase served
    a Cloudflare challenge to automated requests on 25 Nov 2026.
- **Transects:** the 2018 update (DSAS v5.0) and the 2021 update (DSAS v5.1) recast transects on new baselines, so their
  transect IDs differ from the DSAS v4.3 transects used in IV-2.0.

### B.4 Eligibility rules (all are required)

- **E1, lead:** the whole possible lead must lie within 1.0-4.0 years.
  - Bounds use the earliest and latest possible acquisition dates; a year-only date spans 1 Jan to 31 Dec.
  - Entirely outside the range: `LEAD_OUTSIDE_1_4`. Straddling 1 or 4 years: `LEAD_UNRESOLVED`.
  - Lead time uses survey dates, never publication years.
- **E2, same feature:** both editions must map the same physical marsh-edge feature, for example both a proxy HWL from imagery
  (the vegetated edge on marsh shores).
  - A proxy HWL paired with a lidar MHW elevation shoreline is `FEATURE_CHANGE` (section 3).
  - **Reasons:**
    - On a marsh, a 0.6 m elevation contour follows the platform and creek topography, not the vegetated scarp.
    - The publisher applies no proxy-datum correction to sheltered profiles or contour shorelines, so the offset between
      the two features is undocumented and would enter the observed change directly.
    - Over 4 years rule B forecasts at most 8.8 m, which is comparable to plausible offsets.
- **E3, coverage:** both editions must be present at the site's Addendum A salt-marsh transects. Otherwise the pair is
  `NOT_COVERED`, or `NO_SHARED_TRANSECTS` when both exist but on different transects.
- **E4, same transects:** both positions must be measured on the same fixed transects. They are either both read from one DSAS
  intersect file, or both re-intersected on the IV-2.0 DSAS v4.3 transects. Mixing transect sets is `TRANSECT_MISMATCH`.

### B.5 Method if an interval qualifies

- **Matching:** intersect each edition with the IV-2.0 DSAS v4.3 transects in EPSG:26986 (NAD83 Massachusetts Mainland, m).
  - Take the seaward-most intersection (the DSAS setting).
  - A transect that crosses an edition more than once within 50 m of the seaward-most crossing is `AMBIGUOUS_CROSSING` and
    excluded.
- **Sign:** retreat = −(Distance(t) − Distance(c)), with the offshore baseline (Addendum A). Positive is landward.
- **Aggregation:** site group mean over transects with both values (primary); per-transect MAE (secondary).
- **Rule C window:** every survey of the site on or before the cutoff, as in IV-2.0, with their number and span reported.
- **Uncertainty:**
  - Report the published ± for each edition.
  - Report the combined change uncertainty √(u_c² + u_t²). This assumes independent errors; it is an upper bound if
    georeferencing errors are shared between editions.
  - Errors are spatially correlated within an edition, so averaging transects does not reduce them.
- **Rule comparisons:** report each rule's change in absolute error against persistence, and the **reversal shift**.
  - Reversal shift = |observed − (forecast_A + forecast_R)/2|: how far the true change would need to differ from the mapped
    change for the ranking to reverse.
  - No pass threshold is set or derived.

### B.6 Statewide alternative, excluded before extraction

Other Massachusetts salt marshes with both a 2013-2014 and a 2018 lidar shoreline were considered and excluded:
- (i) both are elevation-based MHW shorelines, not the vegetated edge;
- (ii) the lidar seasons differ (leaf-off Nov-Dec against growing-season May-Sep), so canopy bias over marsh differs;
- (iii) per-segment survey dates are unavailable (year only in the MassCZM service):
  - 2014 to 2018 leads range from 3.36 to 4.68 years (`LEAD_UNRESOLVED`);
  - 2013 to 2018 is at least 4.48 years;
- (iv) they are not sites fixed by Addendum A and have no documented oiling.

## 10. IV-2.1 determination (25 November 2026, `python -m validation.external_retreat_qualification`)

This section is outside the Addendum B checksum. It was produced after the freeze from survey dates, feature definitions,
coverage and transect membership only.

**No interval qualified.** There were 13 candidate intervals at the four marshes and 0 eligible
(`results/intl_validation_iv2_1/candidates.csv`), for these reasons:
- **2009 to the 2013-2014 lidar shoreline (all four sites):**
  - The lead is 4.67-4.79 years where the shoreline is labelled 2013, and 4.79-5.78 years at Wild Harbor (labelled 2014). Both
    are `LEAD_OUTSIDE_1_4`.
  - The feature changes from the vegetated-edge HWL to a 0.6 m elevation contour (`FEATURE_CHANGE`).
- **2018 shoreline:** absent at all four sites (`NOT_COVERED`). Paired with 2009, the lead would also be 9.1-9.5 years.
- **Long Island 1978 to 1982:** both dates are year-only (lead 3.0-5.0 years, `LEAD_UNRESOLVED`), and no transect carries both
  surveys (`NO_SHARED_TRANSECTS`).

**Consequences:**
- No 2010-2018 shoreline position was extracted, and nothing was scored under IV-2.1.
- The IV-2.0 results in section 9 are unchanged.
- No model changed status. Operational tolerance remains pending.

**What this establishes about geographic transfer:** nothing new beyond section 9.
- The public Massachusetts shoreline record has no comparable marsh-edge interval of 1-4 years at these marshes.
- The Bay Jimmy rate therefore remains untested at the lead times where it was developed (up to 4.05 years) outside Louisiana.
- Section 9 shows only that it overpredicts mapped proxy change over 12-15-year intervals, decades after oiling.
- Neither result bears on early post-spill recovery or cleanup effectiveness. Those need dated field edge measurements from
  oiled, documented marshes (`docs/EXTERNAL_RETREAT_DATA_REQUESTS.md`).

**The most useful missing record:** dated field positions of the marsh edge at an oiled, untreated marsh outside Louisiana,
repeated within 1-4 years. Examples are later Ram Island or Long Island stake surveys, or Wild Harbor edge measurements.
After that:
- the USGS 2018-update Buzzards Bay contour-shoreline file, with per-segment survey dates (ScienceBase);
- a later vegetated-edge (HWL) mapping of the same marshes.
