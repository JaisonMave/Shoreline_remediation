# HQ-1.1 annotation guide: marsh–water interface of a 100 m cell (V6.3 WP 6.3-2)

Status: frozen with the HQ-1.1 protocol (`docs/V6_3_HQ_1_1_PROTOCOL.md`, digest in
`results/v6_3_hq11/protocol_freeze.txt`). For **human** labellers. AI labels may help development only; they are never
the evaluation reference (HQ-1.0 showed one AI labeller contradicting NWI: 0.40 vs 0.95).

## 1. Why HQ-1.0 failed (review)
1. **Lenient reference.** The NWI rule (marsh ≥ 10% and tidal water ≥ 5% of the cell, in contact) labelled 78% of
   evaluation cells as edges, so a 0.95 precision was only 0.17 above chance and its Wilson lower bound (0.76) missed 0.80.
2. **Definition mismatch.** NWI counts pond–marsh contact inside a marsh platform as an edge; the rules did not; the
   visual check counted a thin fringe in a mostly-water cell as open water. Three "truths" measured three things.
3. **Seasonal water confound.** Tidal flooding appears as JRC "seasonal water" at real edges (29/41 development edges);
   the `SEASONAL_WATER` gate withheld visual marsh edges from "qualified" (14 of 17).
4. **Undated references.** NWI mapping predates the 2021 imagery; no reference stated its mapping date per cell.
5. **No independent non-US reference.** Most false edges (aquaculture, salinas, dikes) are outside the US.

## 2. Definitions (label these, in this order)
All judgements are made on the 100 m cell outlined on a 300 m chip, using the imagery date printed on the chip.

| Term | Definition used in HQ-1.1 |
| --- | --- |
| **Vegetated marsh** | Emergent herbaceous wetland vegetation (e.g. *Spartina*, *Juncus*) on a surface flooded by tides. Not forest, shrub, mangrove (labelled separately), lawn, crop or reed bed behind a dike |
| **Open tidal water** | Water connected to the sea without a visible barrier at the chip scale: bay, sound, tidal channel ≥ 10 m wide |
| **Isolated pond** | Water body inside the marsh platform with no visible channel to open water at chip scale |
| **Mudflat / unvegetated intertidal** | Bare sediment between vegetated marsh and water; counts as water side only if the marsh edge itself lies on it |
| **Marsh–water interface (edge)** | A boundary where vegetated marsh meets open tidal water (or tidal channel ≥ 10 m) directly or across ≤ 10 m of mudflat |
| **Contact length** | Length of edge inside the 100 m cell, estimated in classes: 0, < 25 m, 25–100 m, > 100 m |
| **Continuity** | Edge is continuous (one boundary) or fragmented (≥ 3 separate pieces) |
| **Tidal connectivity** | Connected / not connected / cannot tell |
| **Engineered edge** | Bulkhead, seawall, riprap, levee or dike on the boundary: label `engineered` even if marsh is present behind it |
| **Agriculture / aquaculture / salinas** | Rectangular ponds, embankments, crop rows: label `managed`, never edge |
| **Tidal stage** | High / mid / low / cannot tell, as seen on the chip; record it, do not correct for it |
| **Scale** | Judge only inside the 100 m cell; context outside the cell may inform connectivity only |

## 3. Primary label (one per cell)
- `EDGE` — vegetated marsh and open tidal water meet inside the cell with contact length ≥ 25 m.
- `MARSH_POND_EDGE` — marsh meets only isolated ponds or channels < 10 m wide.
- `MARSH_INTERIOR` — vegetated marsh, no water contact.
- `WATER_FRINGE` — the cell is mostly water and the marsh fringe inside it is < 25 m long.
- `NOT_MARSH` — no vegetated tidal marsh in the cell (upland, built, forest, beach, mangrove, managed ponds, engineered).
- `UNCLEAR` — imagery cannot support a label (cloud, resolution, glare). Unclear cells are reported, not dropped.

Secondary fields: contact length class, continuity, connectivity, engineered (y/n), managed (y/n), tidal stage,
imagery source and date, confidence (high/medium/low), free note.

## 4. Procedure
1. Two labellers label every evaluation cell independently, blind to model outputs, NWI, C-CAP, OSM and each other.
2. Chips are shown in a shuffled order without location names.
3. Disagreements are adjudicated by a third person **after** both labels are saved; raw labels are kept.
4. Report Cohen's kappa for the primary label before adjudication.
5. Labellers record their name/role and whether they have coastal-wetland field experience. No AI-generated label may be
   entered as a human label.
