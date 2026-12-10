# V8.2 WP14: targeted data acquisition report

10 December 2026. Agent work, no commit, no correspondence sent. Only the named leads were followed (about 6 web
searches, 8 page fetches, 2 API metadata queries). Register: `results/v8_2_acquisition/lead_register.csv`. Frozen
thresholds (`docs/V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md`: M3 at least 5 independent studies, M4 at least 3 sites with at
least 3 units per arm and repeated surveys, M5 BACI) are unchanged. Closed tracks untouched.

## 1. Per-lead result

| Lead | Study | Access status | What was obtained | Design facts now known | Still unknown |
| --- | --- | --- | --- | --- | --- |
| 1 / N1 | Tate et al. 2012 (LA experimental spill) | Paywalled (Unpaywall is_oa=false); LSU repository page says "not available here" | Abstract and design summary | Randomised complete block, n=10 blocks, 1 site; 142 L over 100 m2; fast NH4NO3 and slow urea; 180 days; alkanes hopane-normalised; rates 0.003-0.008 per day, no consistent fertiliser effect | Whether an unfertilised oiled control exists (abstract does not describe one); arm means, SD, n; licence |
| 2 / N3 | Lee & Cobanli 2005; Lee et al. 2003 (Nova Scotia 2000-2001) | Primary paywalled. EPA guideline (secondary) open | EPA guideline PDF (743 kB) saved with SOURCE.md and SHA-256 | 18 plots 3 m x 3 m, 3 blocks x 6 arms, **including oiled no-nutrient natural-attenuation arm** (3 plots per arm); cutting arm (e) is cutting plus nutrients, comparator is (d); hopane-normalised alkanes and PAH, vegetation, toxicity; 20 weeks | Arm means, SD/SE, n per survey, vegetation values, T0 survey on both arms, licence of primary data |
| 2 / N4 | Lee & Levy 1991 (1989 trial) | Secondary only | Paragraph in the EPA guideline | Two oil levels x two nutrient levels; fertiliser helped at 0.3% oil, not 3% | Control arm, replication, statistics |
| 3 / C1 | Michel et al. 2009 (Chalk Point 7 y) | Paywalled; abstract open | Abstract (Europe PMC) | Oiled vs unoiled sites, no treated arm; PAH up to 453 mg/kg (0-10 cm); single survey at 7 y | Station data, compound list, dates |
| 3 / C2 | NOAA DARRP Chalk Point; DIVER admin record | Case page open; data are in a dynamic DIVER workspace (6408) not opened. A restoration-plan PDF redirected and was not read | Trustee roles and where records sit | Nothing numerical | Whether marsh PAH tables are in the admin record and shareable |
| 4 / Z1 | Zengel 2015/2021/2022 and GRIIDC synthesis | Open (CC0), already in `data/external/` | Re-checked the synthesis Sources and Site type columns | 10 data sources, 1,158 rows, Site type is Oiled vs Reference: oiling response, not treatment comparison. 2021 SiteIDs are the same Bay Jimmy network | Paper supplement not re-opened (Wiley 403 earlier) |
| New | G1 Gladstone (Burns/Ramsay 2000) | Secondary summary only | EPA text | Tropical Halosarcia salt marsh, oiled untreated vs oiled + fertiliser, 4 plots per treatment, 9 months | Primary papers; statistics |
| New | S1 San Jacinto, TX (Mills et al.) | Secondary summary only | EPA text | Brackish; 21 plots RCB; natural attenuation vs DAP etc. | Primary papers; per-arm n |

Nothing else was downloaded. No paywalled content was fetched; no data repository (GRIIDC, Dryad, Zenodo, PANGAEA, PMC)
returned a dataset for any lead (Europe PMC: no PMC copy for any of the three papers).

Corrections to `docs/V8_1_TREATMENT_DATA_SEARCH.md`: (i) the Lee & Cobanli abstract names the *unoiled* plots as controls,
but the EPA guideline shows an oiled no-nutrient arm, so N3's untreated oiled comparator is now design-verified from a
secondary source; (ii) the earlier "cutting suppressed recovery versus no treatment" wording is not supported by what was
read here, because the cutting arm includes nutrients and its comparator is oiled + nutrients; (iii) the journal
abstract (significant differences for alkanes, not aromatics) and the EPA text (no significant differences among
treatments) conflict; this is unresolved without the primary paper.

## 2. Gate reassessment (thresholds unchanged)

Counting rule: only evidence that meets the protocol's M2 requirement (arm mean, dispersion and n, same site, shared
dates) can count toward M3/M4. Counts below are per salt-marsh cell, independence per spill x programme.

| Gate | Before (V6.5, `docs/V6_5_TREATMENT_RESPONSE_REPORT.md`) | After, M2-verified | Upper bound if every design-level candidate later passed M2 |
| --- | --- | --- | --- |
| M3 (5 studies) | 0 cells; best cell 2 studies | **0 cells, unchanged** | Salt marsh fertiliser x contaminant: Tate, Nova Scotia (1 programme, or 2 if 1989 and 2000 count separately), up to 3-4. Gladstone (Halosarcia, tropical) and San Jacinto (brackish) would reach 5 only by pooling habitats, which the frozen cell definition does not allow without a documented decision. Cutting x vegetation: Nova Scotia + DeLaune 1984 = 2 |
| M4 (3 sites x 3 units x repeat) | 0 cells | **0 cells, unchanged** | Each new candidate is one site; Nova Scotia has 3 plots per arm (the per-site unit rule is plausible), but three independent sites per cell are not reachable from these programmes |
| M5 (BACI) | 0 | **0, unchanged** | T0 surveys on both arms are plausible in the experimental designs but not verified anywhere |

No gate count changed. The new design-level facts raise the upper bound for the fertiliser x contaminant cell from 2 to
3-4 (salt marsh only), still below 5, and every one of these is blocked on M2 statistics that sit behind paywalls or with
the authors. The platform keeps showing no treatment-effect estimate.

## 3. Remaining blockers and the request that unblocks each

| Blocker | Needed | Request (drafted, not sent) |
| --- | --- | --- |
| Nova Scotia plot-level or arm-level hydrocarbon and vegetation data (M2, T0 for M5) | Fisheries and Oceans Canada / Univ. Cincinnati data or full text | **R2** |
| Tate 2012: control arm, per-arm means, SD, n | Authors (LSU Pardue group) or a publisher copy | **R4** |
| Chalk Point marsh PAH station data (transfer test only) | DIVER admin record 6408 tables or trustee release | **R3** |
| Additional independent cleanup-treatment sites with their own controls (M4) | NOAA OR&R / DWH trustees | **R5** (helps M4 only; not M3) |
| Gladstone and San Jacinto primary papers and data | Authors | No draft exists; a new request would be needed (R6, not drafted) |
| CWV-1.0 metadata | Custodian answers Q1-Q7 | R1 (unchanged, outside this WP) |
| Full text access in general | A human with institutional access to Springer (Water Air Soil Pollut, Biodegradation) and Mar Pollut Bull could read arm statistics without contacting anyone | Not a request; owner action |

External access is the blocker for every lead; the search stopped there.

## 4. Chalk Point and the PAH transfer protocol

Compatibility is unchanged from `docs/V8_1_PAH_INDEPENDENT_VALIDATION_READINESS.md`: No. 6/No. 2 fuel oil, brackish
marsh, 0-10 cm and 20 cm cores, one survey 7 years after the spill, so it fits at most a descriptive transfer test and
would not change `pah_decline_v1` scope. The abstract values above were read, so any later transfer test using Chalk
Point must record that exposure (summary figures seen before the freeze); the station-level data themselves remain unseen.

## 5. Files

- `results/v8_2_acquisition/lead_register.csv` (9 rows).
- `data/external/v8_2_acquisition/N3_nova_scotia_epa_guidelines/` (PDF, `SOURCE.md`, `SHA256SUMS.txt`). Licence of the
  EPA archive copy is not stated; do not republish.

## R6 draft (added by the orchestrator; NOT SENT)

**To:** the corresponding authors of the Gladstone (Queensland) *Halosarcia* marsh bioremediation trial and of the San
Jacinto (Texas) brackish-marsh trial. Use the addresses in the primary papers once identified; the owner verifies them.

> Dear Dr [surname],
>
> I am compiling field experiments on oil-spill treatment in tidal marshes that include untreated oiled control plots,
> for an open research platform that reports treatment effects only when independent evidence supports them. Could
> you share, or point me to, plot-level or arm-level results of your trial? I am looking for:
> - per arm (including the oiled, untreated arm) and per sampling date: mean, SD or SE, and n;
> - plot layout and assignment;
> - oil loading;
> - sampling depth and analytes;
> - terms of use.
>
> I would cite your work and not redistribute raw data without permission.
>
> [Name], [role, affiliation]

These trials are in tropical and brackish habitats. Under the frozen cell definitions they are not pooled with salt
marsh (`docs/V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md`), so R6 cannot by itself change the salt-marsh M3 count.
