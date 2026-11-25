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
