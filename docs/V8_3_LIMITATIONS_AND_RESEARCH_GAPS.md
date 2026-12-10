# V8.3 limitations and research gaps

## 1. Limitations of the V8.3 results
**Physical**
- There is one retreat interval (2010–2015), at 100 m cell scale, in three Louisiana basins. Leave-one-basin-out gives
  only 3 folds, so basin-level bias cannot be estimated from more than three contrasts.
- Wind climatology comes from only 2 CO-OPS stations, with gaps.
- Wave power uses a fetch-limited Young & Verhagen (1996) form at a fixed 1.5 m depth, not a calibrated wave model.
- Bathymetry, tide range, sediment supply and subsidence are not resolved per cell.
- CRMS soil, vegetation and hydrology values are interpolated by inverse distance from sparse stations; 24% of Breton
  cells borrow values from stations across the basin boundary. These families worsened transfer, which may reflect the
  interpolation rather than the processes.

**Chemical**
- 61 stations, 0–2 cm depth, at most 2.6 years after the first campaign.
- Total-PAH decline is not proof of biodegradation.
- Measurement error in the t0 sample dominates change-scale skill.
- Two-pool kinetics are not identifiable with this follow-up.
- Raw DIVER sample files are absent from the checkout (flag F10).

**Biological**
- 37 units from 9 studies, of which 4 studies (22 units) are heavily oiled. One high-leverage unit (Silliman 2010
  zone 1).
- No co-located chemistry, so the effect of exposure on recovery cannot be tested.

**Integration and treatment**
- No coupling improves held-out skill.
- No treatment-effect design reaches the M3, M4 or M5 thresholds.

**Reproducibility**
- Tree, boosting and GP learners drift with library versions (erosion 8 of 19 models, PAH 8 of 38 model sets). Frozen
  files remain the record.

**Post hoc elements (disclosed)**
- the E2 gate run;
- re-scoring of C4 and HGBR;
- the regression-to-the-mean check (D5);
- the deviation in C5 (D4);
- the X-D0 diagnostics.

## 2. Highest-value additional data, ranked by expected effect on held-out skill
1. **Repeated shoreline positions** for 2015–2025 in the same cells. These would allow a temporal hold-out and replace
   the single-interval target. The Texas post-2018 hold-out stays reserved unless the owner authorises its use.
2. **Per-cell hydrodynamics:**
   - modelled waves (for example a regional SWAN hindcast);
   - water level and tide range;
   - nearshore bathymetry.
   These address the residual spatial structure (Moran's I 0.36–0.48) and the basin bias that failed GP3.
3. **Sediment and elevation:** SET and marker-horizon accretion, and soil shear strength at the eroding edge.
4. **PAH:** replicate t0 cores, or a measurement-error variance, to support an errors-in-variables model. Also:
   - hopane-normalised composition;
   - temperature, redox and organic carbon per station;
   - follow-up beyond 3 years.
5. **Vegetation:** plot-level series with co-located PAH or TPH, and more independent heavy-oiling studies.
6. **Treatment:** plot-level data from independent programmes with untreated oiled controls (candidate C01, Zengel
   design).

## 3. Methodological next steps (not started)
- Errors-in-variables or state-space PAH model, scored on later intervals.
- A spatial residual model that is transferable across basins, using standardised physical covariates. A `(lat, lon)`
  kernel was quarantined as within-basin only.
- Bias correction per basin family with cross-basin calibration, to address GP3.
- Formal noise-ceiling estimation from repeat imagery of unchanged cells.
