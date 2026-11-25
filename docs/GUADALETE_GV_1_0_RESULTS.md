# Guadalete mapped marsh-edge transfer test: GV-1.0 results

Scored once on 26 November 2026 with `python -m validation.guadalete_gv_benchmark`, under the frozen protocol
`docs/GUADALETE_GV_1_0_PROTOCOL.md`. The protocol's SHA-256 (`d8ed54589b8d1dff638558d6c97e6e5048f2a27a4878158919af6325f92e60c9`,
LF-normalised) was matched before any geometry was read. All input hashes were verified. The Bay Jimmy rate was read live:
2.193348 m/yr. Outputs are in `results/guadalete_gv/`.

**Claim class:** descriptive geographic transfer test at one unoiled estuary (Guadalete, Cadiz Bay, Spain). The feature is
the outer, river-facing edge of combined low and medium marsh in the publisher's habitat polygons. Operational tolerance is
unset; nothing passes or fails, and no model status changed.

## Qualification of transects

Every pair was kept. No pair was dropped by a frozen rule.

| Pair | Anchors | Internal low/medium | Not outer edge | Clip / unmapped | Invalid at cutoff | Retained | Valid in target | Units for C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2008→2010 | 16,158 | 2,591 | 7,160 | 2,880 | 1,786 | 1,288 | 1,133 | 1,108 |
| 2010→2013 | 16,591 | 2,712 | 7,590 | 2,858 | 1,827 | 1,212 | 1,025 | 1,006 |
| 2013→2016 | 16,731 | 2,968 | 7,459 | 2,874 | 1,745 | 1,223 | 1,090 | 1,048 |
| 2016→2019 | 16,658 | 3,212 | 7,062 | 3,001 | 1,736 | 1,198 | 1,089 | 1,069 |
| 2019→2022 | 16,926 | 3,437 | 7,305 | 2,785 | 1,673 | 1,192 | 1,138 | 1,114 |

- **Other anchor exclusions:** orientation ambiguous (359-491 per pair) and duplicate anchors (33-68).
- **Target-year losses:** ambiguous crossing (31-159), no marsh (7-21), clip/unmapped (5-26) and edge beyond the seaward
  end (1-11).
- All category labels matched in all ten years.
- Full per-anchor and per-position records are in `transects.csv`, `positions.csv` and `attrition.csv`.

## Results per pair (metres; signed error = forecast − observed; positive = landward)

AB set (all retained units). The nominal lead uses 1 July dates.

| Pair | Units | Observed mean Δ | A forecast / error | B forecast / error | B − A abs. error | Reversal shift (B) | Ordering at min / nominal / max date |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- |
| 2008→2010 | 1,133 | −0.34 | 0 / +0.34 | 4.38 / +4.73 | +4.38 | 2.53 | A / A / A |
| 2010→2013 | 1,025 | −0.04 | 0 / +0.04 | 6.58 / +6.62 | +6.58 | 3.33 | A / A / A |
| 2013→2016 | 1,090 | −0.27 | 0 / +0.27 | 6.58 / +6.85 | +6.58 | 3.56 | A / A / A |
| 2016→2019 | 1,089 | +0.24 | 0 / −0.24 | 6.58 / +6.34 | +6.10 | 3.05 | A / A / A |
| 2019→2022 | 1,138 | −0.38 | 0 / +0.38 | 6.58 / +6.96 | +6.58 | 3.67 | A / A / A |

**ABC subset** (units with at least one valid position before the cutoff; 96-98% of the AB units, with observed means
within 0.01 m of the AB set). The local rates fitted from 1956-cutoff positions were 0.018-0.027 m/yr.

| Pair | Units | Observed | C rate (m/yr) | C forecast / error | C − A abs. error |
| --- | ---: | ---: | ---: | --- | ---: |
| 2008→2010 | 1,108 | −0.34 | 0.024 | 0.05 / +0.39 | +0.05 |
| 2010→2013 | 1,006 | −0.05 | 0.023 | 0.07 / +0.12 | +0.07 |
| 2013→2016 | 1,048 | −0.27 | 0.019 | 0.06 / +0.33 | +0.06 |
| 2016→2019 | 1,069 | +0.24 | 0.027 | 0.08 / −0.16 | −0.08 |
| 2019→2022 | 1,114 | −0.39 | 0.018 | 0.05 / +0.45 | +0.05 |

On the ABC subset, A and B errors differ from the AB set by at most 0.01 m.

**Pooled (secondary, equal pair weight, descriptive):** A MAE 0.26 m (bias +0.16); B MAE 6.30 m (bias +6.30).

**Date uncertainty:** in all 64 assignments of 1 January or 31 December to the six survey years (shared years
consistent), B's pooled MAE ranges from 5.86 to 6.74 m. B is closer than A in **0 of 5** pairs in every assignment. No
per-pair ordering changes within the admissible lead range for B or C.

**Positional uncertainty:**
- 2008-2019: unknown. The ranking cannot be compared with survey error for the first four pairs.
- 2019→2022: the combined change uncertainty is at least 5.03 m, the published 2022 value alone. B's reversal shift
  (3.67 m) is below it, so even this ranking lies within the published 2022 error alone.

## Post-scoring descriptive diagnostic (not a GV-1.0 rule; changes no score)

`displacement_distribution.csv` was computed from the saved positions.
- At every pair the **median transect displacement is exactly 0 m**.
- **49-65% of transects show no change at the 0.25 m sampling step**, and 64-80% move less than 1 m.
- The 10th-90th percentiles span roughly −2.3 to +1.8 m, and the maximum |Δ| is 7-24 m.

Successive map editions therefore reuse many edge segments unchanged. This is consistent with maps updated from the
previous edition, although the release does not document its digitising workflow. It is hard to reconcile with the
publisher's 1956-2022 aggregate mean retreat of 2.4 m/yr (disclosed before the freeze), which would imply about 5-7 m per
pair if the retreat were steady. Possible explanations include:
- change concentrated before 2008;
- habitat maps whose short-interval edge revisions are partial;
- a cohort that excludes edges retreating more than 50 m.

This record does not distinguish them. GV-1.0 did not use this diagnostic to choose anything.

## What the evidence supports

- **Supported:** for the outer marsh edge as mapped in the Guadalete habitat polygons (Zenodo 10.5281/zenodo.24279815),
  over the five 2-3-year intervals from 2008 to 2022:
  - the mean mapped displacement was near zero (−0.38 to +0.24 m);
  - the frozen Bay Jimmy rate overpredicted it at every pair by 4.7-7.0 m;
  - persistence was closer at every pair and under every admissible date;
  - a cutoff-only local rate stayed within 0.1 m of persistence.
- **Interpretation:** as a forecast of **this mapped feature** at this estuary, the Bay Jimmy rate does not transfer.
  Together with IV-2.0 (Massachusetts, 12-15 years) and GB-1.0 (Grand Bay, 1-4 years), this is a third, geographically
  distinct descriptive result.
- **Not supported:**
  - that the physical Guadalete marsh edge was stable from 2008 to 2022 (see the diagnostic: the mapped edge is often
    carried over between editions, and survey error is unknown for 2008-2019);
  - any claim about oiled marsh, spill recovery or treatment effectiveness (no spill; no treatment design);
  - any change to `edge_loss_v1` or another registered model;
  - an operational accuracy claim (tolerance unset);
  - independent geographic replication (one estuary; transects and shared survey years are not independent).
