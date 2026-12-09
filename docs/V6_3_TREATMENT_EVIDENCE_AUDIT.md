# V6.3 treatment evidence audit (WP 6.3-5 and 6.3-6)

Date: 9 December 2026. Script: `python scripts/v6_3_treatment_audit.py` (reads the V6.2 table read-only).
Outputs: `results/v6_3/treatment_audit/`. Status: inventory only; no value changed, no effect estimated.

## 1. Count verification
`results/v6_2_treatment/treatment_response_v2.csv` (sha256 `1600ea88…`) has **1,824 rows**, matching the V6.2 report.

| Quantity | Count |
| --- | --- |
| Sources (`source_id`) | 20 |
| Independence groups (citation-level, as in the frozen protocol) | 17 |
| Sites | 14 |
| Spills or experiments | 15 |
| Units | 193 |
| Comparator groups | 53 |
| Arms | treated 822; untreated control 606; unoiled reference 390; treatment unknown 6 |

**Rows are not independent observations.** 1,724 rows (94.5%) come from one independence group, the Bay Jimmy
plots (Zengel 2015/2021/2022), one site in one spill. Repeated surveys of the same plots dominate the row count.

## 2. Row-level provenance (WP 6.3-6)
| Provenance class | Rows | Meaning |
| --- | --- | --- |
| original_measurement | 1,047 | Parsed from a source data file (GRIIDC / supplements) |
| derived_from_original | 594 | Computed from parsed source data |
| ai_extracted | 100 | Extracted by an AI agent; covered only by the owner's blanket statement of 9 Dec 2026, not a row-level check |
| study_summary | 83 | Literature summary values transcribed in the repository; unverified |

Verification: 1,641 `source_file_parsed`; 100 `owner_verified_blanket_2026-12-09`; 83 `transcribed_in_repo_unverified`.
No row has had independent human row-level verification. **Automated parsing is not human verification.**

The human-review package (`human_review_package.csv`, **318 rows**) lists every row that is not parsed from a source
file, overlaps other rows, or duplicates a physical key, with source file, row and original value, so a reviewer can
check each against the original publication.

## 3. Independence by technique × habitat (coarse cells)
`independence_by_cell.csv` aggregates by technique, habitat class and endpoint family (physical / chemical /
biological / other). These cells are **coarser** than the frozen feasibility protocol's cells and are for inventory
only; the frozen protocol's own result (best cell 2 independent studies, no cell meets M3, M4 or M5) is unchanged.

- **Salt marsh:** every technique cell has exactly **1 independent study, 1 site, 1 spill** (Bay Jimmy), except
  surface-washing agents (chemical: 2 mesocosm/laboratory studies). Planting has **no untreated control** in the table.
- **Rocky or gravel, high-pressure hot-water washing, biological:** 7 citation-level groups, 4 sites — but all seven are
  reports of the **same Exxon Valdez NOAA monitoring programme** (Houghton et al. 1991–1996), mostly the same
  Northwest Bay West Arm site. Counted by spill and programme, this is **1 independent study**.
- **Sand beach bioremediation:** 2 independent experiments (Fowler Beach; one other).

## 4. Finding: citation-level independence overstates independence
The frozen protocol defines an independent study as one `independence_group`, which is a citation. Several citations
report the same programme and sites (`study_duplicates.csv` flags the Houghton 1993a/1993b groups by author and year;
the hot-water-washing case above shows the wider problem). The protocol may not be edited after freezing, and the
finding does not change any V6.2 feasibility outcome (no cell qualified). For any future analysis, the stricter rule
**one effect per spill × research programme**, with sites as sub-units, is recorded in SCIENTIFIC_ACCEPTANCE_GATES.md as
a tightening (gates may be tightened, never loosened).

## 5. Search for new treatment–control evidence (bounded)
Metadata search, 9 Dec 2026: Zenodo and Dryad APIs, 8 queries (oil spill × marsh/shoreline × cleanup/treatment/
bioremediation/burning/mangrove). Results in DATA_REGISTER.csv:
- No new dataset with treated and untreated units of a shoreline cleanup technique was found.
- EVOS ADEC post-treatment and bioremediation records on Zenodo are metadata only (rejected).
- Beland et al. 2026 (oiling × wave energy × land loss, Barataria Bay, CC-BY-4.0) is relevant to retreat and features,
  not to treatment effects (CANDIDATE for V6.4).
- GRIIDC search needs its web interface (redirects); NOAA DIVER and OR&R 42 are already known. Ingesting OR&R 42
  needs a georeferencing protocol first (V6.2 future work).

## 6. Conclusion
Treatment-effect estimation remains **not feasible** under the frozen M1–M5 gates: salt-marsh evidence is one site
and one spill. This is carried to WP 6.5-1 as an expected NO_GO_SCIENTIFIC unless new multi-site data appear.
