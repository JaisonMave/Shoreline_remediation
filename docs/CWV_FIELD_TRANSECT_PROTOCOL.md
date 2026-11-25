# CWV field-transect qualification and exploratory comparison protocol

Version **CWV-1.0**, 25 November 2026. This document is frozen before opening
site-level CWV outcomes. Its exact bytes are identified in
[`CWV_FIELD_TRANSECT_PROTOCOL.sha256`](./CWV_FIELD_TRANSECT_PROTOCOL.sha256).
Results and later revisions belong in separate documents; changes to this protocol
require a new version and an explicit disclosure of any outcomes already seen.

## 1. Purpose and limits

Determine whether Mississippi/Alabama Coastal Wetland Vegetation (CWV) repeated
field-transect measurements can support an exploratory within-Deepwater-Horizon
geographic-transfer comparison. The source's published aggregate results were seen
before this protocol. The analysis is neither blind nor preregistered confirmation,
and is not independent-spill validation.

This is not a treatment-effect study, a model-promotion protocol or permission to
change production recommendations. Treatment effects require comparable treatment and
control groups and documented treatment histories. `edge_loss_v1` predicts
NAIP-derived land loss at 100 m-cell support, not this field endpoint; do not score
or pool the two as interchangeable. DWH/source overlap also prevents assuming
independence from PAH and vegetation evidence.

## 2. Source and access

The candidate source is the NOAA DIVER CWV spring 2011 and fall 2011–2013
seasonal field-observation packages. Their presence and published method are
described in the [regional handoff](./REGIONAL_EXPANSION_HANDOFF.md).
Download authorization is not proof of reuse or redistribution rights: preserve
source attribution and do not redistribute source files or derived outputs unless
applicable terms are established. Record unresolved rights, and honor any applicable
restrictions identified; do not claim a licence. The user's authorization permits
local exploratory use without first resolving redistribution permissions.

Before reading outcome values, inspect package metadata, dictionaries, blank forms
and manifests to identify the relevant tables, fields, units, joins, dates, source
versions, missing-value codes and quality flags. If any table combines metadata
with observations, use a metadata-only alternative for this step. Do not select or
adjust rules based on outcome values.

## 3. Eligibility and endpoint

- Population: documented mainland herbaceous salt-marsh CWV sites in Mississippi
  or Alabama. State and CWV-to-study crosswalk must be supported by source metadata
  or documentation. Do not assign a state or identity from a filename or guess.
- Analysis unit: one documented fixed transect nested within a site. Link surveys
  only with a documented stable site/transect key and crosswalk. A site identifier
  alone is insufficient unless documentation establishes one persistent transect
  per site and how it is linked across visits.
- Measurement: horizontal distance from the same inland reference stake to the
  current marsh edge along the fixed shoreline-perpendicular transect. Original
  units and values are retained; convert to metres only using documented units.
  Baseline and follow-up must use the same reference, with documented continuity
  through any stake replacement or relocation. Do not infer missing units, datum,
  dates, sign or quality status.
- For a qualifying unit with first eligible position D(o) and later position D(t),
  define cumulative landward displacement R(t) = D(o) - D(t), in metres. Forecast
  increment is R(t) - R(c) = D(c) - D(t), where c is the cutoff. Positive is
  landward retreat; negative is seaward movement and is retained. The time before
  the first observed position is not measured by this endpoint.
- Use exact documented survey dates. The intended MS/AL origin is the spring 2011
  visit; do not substitute a later origin without a new protocol version. Days
  divided by 365.25 define elapsed years. Site-level dates, units and reference
  positions must be documented, not inferred from package or season names.

## 4. Qualification and exclusions

Stop before outcome analysis if the archive cannot document the target field,
its unit and reference, site/transect joins or dates, or if identified applicable
use conditions prohibit the intended analysis.
Record each unavailable prerequisite; absence from reviewed metadata is not
proof that it does not exist. Source-level confirmation of QA flags, missing-value
codes, precision and treatment/disturbance history is required for interpreting
results; if unavailable, report the limitation and exclude affected comparisons
when their eligibility cannot be established.

For each candidate site, transect and date, record eligibility and reason without
inventing data. Exclude missing or ambiguous identity (`ID_UNRESOLVED`), state or
habitat (`SCOPE_UNRESOLVED`), date (`DATE_UNRESOLVED`), unit (`UNIT_UNRESOLVED`),
reference or stake continuity (`DATUM_UNRESOLVED`), or measurement
(`MEASUREMENT_MISSING`). Flag source-defined quality failures (`QA_FAIL`).
Unknown relevant intervention, construction, or restoration history excludes a
comparison (`DISTURBANCE_UNKNOWN`); documented disturbance during the interval
excludes it (`DISTURBED`). Duplicate conflicting unit/date records stop
qualification until resolved with provenance (`DUPLICATE_CONFLICT`).

Do not interpolate, borrow another unit's outcome, or fill a missing visit. A
missing fall 2011 visit does not by itself exclude an otherwise documented later
pair. Report attrition by reason, site, season and rule; no sites or reasons are
suppressed merely because a comparison is inconvenient.

## 5. Cutoffs and rules

If qualification succeeds, enumerate each
eligible site's observed cutoff c at or after its spring 2011 origin and each
later observed target t. Pair the same transect at c and t. Rules use only data
available on or before c. Do not infer or fabricate dates or intervals. A site may
contribute multiple overlapping pairs, which are not independent.

For the identical qualifying transects and cutoff/target pair, compare:

1. **Persistence:** predicted increment is 0 m.
2. **Bay Jimmy transfer:** predicted increment is 2.193348 m/year times elapsed
   years, the frozen P-RET-1 B1 rate described in
   [IV-2](./EXTERNAL_RETREAT_PROTOCOL.md). It was fitted to heavily oiled untreated
   Bay Jimmy plots and is an out-of-population exploratory transfer unless
   comparability is documented. It is not `edge_loss_v1`.
3. **Local-history rate:** where the target site's own transect has at least its
   origin and one later eligible position on or before c, use the least-squares
   slope through the origin of its R values against elapsed years through c.
   Multiply that slope by the target lead time. No later observation is used.

Report persistence and Bay Jimmy on all eligible pairs. Compare all three rules
only on the common subset where local history exists, and report its size and
attrition separately. This local-history rule is not a site-held-out learned model.
No additional model or rule is fitted under CWV-1.0; a site-held-out learned
comparison requires an addendum frozen before its fitting and scoring, including
features, leakage controls and disclosure of any outcomes previously seen.

## 6. Reporting and interpretation

Report per-site and per-pair counts, lead times, signed prediction error
(prediction minus observed increment), absolute error, and descriptive mean
absolute error and mean signed bias on explicitly identified common samples.
Give site counts separately from transect and pair counts; overlapping pairs and
transects within a site are not independent replicates. Do not assert calibrated
uncertainty or numerical precision beyond documented measurement precision.

No owner-approved operational error or bias tolerance is available. Do not
derive a pass threshold from observed errors; without independently agreed
criteria there is no pass/fail, operational-accuracy or promotion claim. Report
missingness, selection, prior-publication exposure, source overlap, rights status,
measurement support and all exclusions alongside any authorized result.

## 7. Gates and next action

1. Freeze this document and record its SHA-256 before opening site-level outcomes.
2. Qualify package metadata and rights without opening outcome rows. Record the
   exact source, schema and unresolved evidence gaps.
3. Stop if eligibility, reference continuity or disturbance history cannot be
   established, or if identified terms prohibit the intended analysis. Unresolved
   redistribution rights alone do not block the user-authorized local work. If the
   evidence is adequate, seek owner agreement on useful error/bias thresholds
   before scoring.
4. Do not change any existing frozen protocol, data hash, registry status, or
   production decision pathway under this protocol.
