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
