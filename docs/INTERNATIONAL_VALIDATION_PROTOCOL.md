# International external benchmark: protocol IV-1

Plan: `docs/INTERNATIONAL_VALIDATION_PLAN.md`, Stage 2. Data and admission: `data/external/intl_cases/` (`SOURCE.md`,
`endpoints.csv`). Code: `validation/intl_benchmark.py`. Output: `results/intl_validation/`.

**Status: sections 1-6 were written on 25 November 2026 before `validation/intl_benchmark.py` was run. Results were added to
section 7 afterwards. Sections 1-6 were not changed after scoring.**

## 1. Disclosure before scoring

- The Ram Island stake values were read while they were being transcribed and checked against the report's Table H-1. The
  group means used below were hand-computed during that check: untrampled Ram Island stakes average 0.0556 ft in April 2006 and
  0.3111 ft in October 2006.
- No model, rule, parameter, threshold, cutoff or exclusion below was chosen or changed after those values were seen:
  - Every rule comes from P-RET-1 (`docs/PROJECTION_RETREAT_PROTOCOL.md`), which was frozen on 20 November 2026.
  - The exclusions follow the plan's text: score only stakes without documented disturbance, and keep a different marsh
    separate.
- None of the three incidents is used to fit, impute, select features or tune a threshold anywhere in the repository.
- The audit (`results/intl_validation/independence_audit.csv`) finds two Amoco Cadiz rows in the training data of
  `marsh_recovery_model` and one in the literature evidence. Those endpoints are therefore not scored (section 4).

## 2. Frozen models, populations and scope

| Endpoint ID | Model and version | Intended population | Target and time origin | Scope |
| --- | --- | --- | --- | --- |
| B120-RETREAT-B1-REFIT | P-RET-1 rule **B1** (least-squares slope through the origin of per-stake increments, using only surveys on or before the cutoff), computed by the unchanged `projections.evaluation.rates_at` | Heavily oiled untreated marsh-edge plots (P-RET-1 section 2) | Group-mean increment of scarp-edge distance to stake from the cutoff survey to the next survey. Origin is the first survey (Oct 2005), and every stake's distance is 0 at that origin | **Exploratory transfer**: no Ram Island stake is documented as untreated, and the site is outside the rule's population |
| B120-RETREAT-BJRATE | P-RET-1 **B1 rate fitted to the full Bay Jimmy untreated record** (all seven surveys, 4 Dec 2010 to 5 Oct 2016, `rates_at(untreated_plots(), "2016-10-05")`), transferred unchanged. This is the default historical rate offered to scenario users | As above, at Bay Jimmy | As above | **Exploratory transfer**: out of population (deltaic Louisiana marsh to glacial New England marsh) |
| All other external endpoints | none | | | Not scored. See `endpoints.csv` for the reason codes |

The P-RET-1 **C1** rule is not scored separately. At an April 2006 cutoff, the only earlier survey is the origin, so C1 equals B1
by construction. C2 is ineligible because it needs three post-origin surveys.

## 3. Data, units, eligibility and attrition

- **Source:** `b120_stakes.csv`, variable `scarp_edge_distance_to_stake`, in original feet. It is converted to metres at
  0.3048 m per ft for comparison with P-RET-1, which uses metres. The original values are kept.
- **Time:**
  - Survey dates are known only to the month, so each survey is placed at the midpoint of its month. Elapsed time is days
    divided by 365.25.
  - This affects the transferred-rate forecasts by at most about ±1 day per survey (≤ 0.006 m at 2.2 m/yr).
- **Eligibility is checked at stake level:**
  - Location RI only. Sites 1-4 are Long Island, a different marsh (`LOCATION_DIFFERENT_MARSH`).
  - Category C only. TR and TU stakes were trampled during cleanup (`TREATMENT_DISTURBED`).
  - A stake must have a value at every survey. A missing stake or a missing assessment excludes it (`MISSING_SURVEY`), and no
    value is filled.
- **Attrition:** reported from 41 source stakes to the scored panel.
- **Treatment status of category C:** recorded as **unknown**, not untreated. These stakes were not trampled, but the island
  received cleanup in 2003 and emergency planting in June 2003 and June 2004. Per-stake records do not exist in the
  accessible source.

## 4. Pairs, baselines and comparisons

- **Identical-pair comparison set:**
  - One pair, with cutoff Apr 2006 and target Oct 2006 (lead about 0.5 yr).
  - Every rule is scored on this pair: B0 (persistence, zero further retreat), B1-refit and the transferred Bay Jimmy rate.
- **Supplementary pairs:**
  - From the Oct 2005 origin to Apr 2006 and to Oct 2006.
  - These are scored only for B0 and the transferred rate, because B1-refit has no prior survey there.
  - They are reported separately and are not mixed into the identical-pair comparison.
- **Scale:** the forecast is the group-mean increment over the scored stakes. The per-stake MAE of that group forecast is
  reported too, as P-RET-1 does.
- **Measures:**
  - Signed error is prediction minus observation, in metres.
  - MAE in metres.
  - Per-pair counts: forecast count and stake count. Feet are also given for reference.
- **Not scored:**
  - Treatment contrasts. The trampling categories are not a documented technique, and the zero-difference rule needs the same
    technique in both arms (`endpoints.csv` B120-TRAMPLING-CONTRAST).
  - Vegetation endpoints of Ram Island (stem counts) and Île Grande (records unavailable, and recovery-time windows overlap
    training).
  - Hebei Spirit PAH. Station records are unavailable, and the regional summaries are pooled across stations and habitats.

## 5. Acceptance criteria

**No error or bias limit has been agreed with the owner for these external endpoints.** The plan requires criteria to be agreed
before scoring. Without them, the verdict is fixed in advance:
- **Verdict:** `evaluated_exploratory`. No rule can be recorded as passing, and every model keeps its current registry state.
- **Baseline comparison:** a rule that fails to beat persistence (B0) on the identical pair is reported as not beating the
  baseline.
- **Uncertainty:** there is one site and one forecast pair, so no interval is attached. A resampling interval over 9 stakes and
  one pair would describe between-stake spread, not forecast skill, and is not reported as skill.

## 6. Recorded confounders

- **Season:** the cutoff interval (Oct to Apr) is winter and the target interval (Apr to Oct) is summer. A rate fitted on a
  winter half-year is applied to a summer half-year.
- **Storms:** the source records no storms between surveys.
- **Measurement:** distances are recorded to 0.05 ft (about 1.5 cm), comparable to many of the increments.
- **Lost plots:** one stake was lost (site 10, TR), and the Oct 2006 value of one stake was not assessed (site 20, TU). Neither
  is in the scored panel.
- **Non-detects:** not applicable for this endpoint. For Hebei Spirit PAH, Table S1 reports "n.d." minima in five rows. No
  model is scored there.

## 7. Results (run on 25 November 2026, `python -m validation.intl_benchmark`)

**Attrition, Table H-3 stakes:**

| Step | Stakes |
| --- | --- |
| Source stakes | 41 |
| Ram Island only | 37 |
| Untrampled (C) | 9 |
| Value at every survey | 9 |

The excluded stakes are 4 Long Island stakes and 28 trampled stakes (TR and TU, including site 10 with a missing stake and site
20 not assessed).

**Observed group-mean retreat** of the 9 stakes, from the Oct 2005 origin:
- Apr 2006: 0.0169 m (0.0556 ft).
- Oct 2006: 0.0948 m (0.3111 ft).
- The Apr to Oct 2006 increment is 0.0779 m.

**Identical pair, cutoff 15 Apr 2006 to target 16 Oct 2006 (lead 0.504 yr; one forecast; 9 stakes):**

| Rule | Rate (m/yr) | Forecast (m) | Signed error (m) | MAE (m) | Per-stake MAE (m) |
| --- | ---: | ---: | ---: | ---: | ---: |
| B0 persistence | 0 | 0 | -0.0779 | 0.0779 | 0.0779 |
| B1 refitted on Ram Island | 0.0342 | 0.0172 | -0.0607 | 0.0607 | 0.0726 |
| Bay Jimmy full-record B1, transferred | 2.1933 | 1.1049 | +1.0270 | 1.0270 | 1.0270 |

**Supplementary pairs from the origin** (B0 and the transferred rate only; two pairs, both overlapping):

| Rule | MAE (m) | Bias (m) |
| --- | ---: | ---: |
| B0 | 0.0559 | -0.0559 |
| Transferred Bay Jimmy rate | 1.5835 | +1.5835 |

**Reading:**
- The refitted B1 rule had a smaller error than persistence by 0.017 m on a single pair. This is smaller than the 0.05 ft
  (0.015 m) recording precision summed over two surveys, and the pair is winter-to-summer. It is not evidence of skill.
- The transferred Bay Jimmy rate overpredicted Ram Island retreat about 14-fold on the identical pair (1.10 m forecast,
  0.078 m observed). It did not beat persistence. The Louisiana historical rate does not transfer to this marsh, which is
  consistent with the rule's population definition.
- **Verdicts:** both endpoints are `evaluated_exploratory`. No acceptance criterion was agreed, so neither can pass. P-RET-1,
  `edge_loss_v1` and every other model keep their current registry states, and nothing in `models/` was changed.
- **Not scored:** 8 endpoints, each with the record or predictor that is missing (`results/intl_validation/summary.txt`). Amoco
  Cadiz vegetation recovery time is training data for `marsh_recovery_model`, and Hebei Spirit station records are not public.

Export: `results/intl_validation/evaluation_record.json` holds the data and code hashes, frozen settings, attrition,
exclusions, predictions, observations and baseline errors. `predictions.csv` holds one row per rule and pair.
