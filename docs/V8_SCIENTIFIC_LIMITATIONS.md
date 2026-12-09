# V8 scientific limitations

Branch `model_v6.3`, 9 December 2026. These limits apply to every output of the platform after the V6.3 to V8
programme. They supersede nothing in `docs/V6_2_SCIENTIFIC_LIMITATIONS.md`; they add to it.

## 1. Validated scope is narrow and unchanged

- Two models are validated, each for one place and one spill context:
  - `edge_loss_v1`: marsh-edge retreat rate, three Louisiana basins (leave-one-basin-out).
  - `pah_decline_v1`: soil PAH-sum decline, Deepwater Horizon marsh stations, 0–2 cm, about 1–3.6 years after the
    spill.
- Everything else is experimental, hypothetical or unavailable. No model was promoted from V6.3 to V8. Agents cannot
  promote a model.
- Outside these scopes the platform still computes a number where inputs exist (owner decision, 8 December 2026). It
  labels that number an extrapolation. Extrapolation intervals are not calibrated: in Texas, Louisiana-calibrated
  90% intervals covered 0.766, and the edge-loss model did worse than "no change".
- An applicability box is necessary, not sufficient. A site inside the DWH station box (for example Grand Bay) is
  labelled in scope for PAH. The box does not test matrix, depth or oiling history beyond the inputs given.

## 2. No treatment effect is estimable

- The frozen feasibility gates (M1–M5) were re-applied in V6.5 with byte-identical results: M3 = 0, M4 = 0. Each
  salt-marsh cell rests on one study, one site and one spill. The seven EVOS hot-water citations are one programme.
- Treatment outputs are evidence screening and harm warnings only. No ranking, effect size or multiplier is offered.
  Causal machine learning was not applicable (one site, non-random assignment).

## 3. No endpoint coupling

Vegetation → retreat and retreat → PAH coupling failed a pre-specified gate on the only matched data (28 Bay Jimmy
plots; 61 stations). No new matched data exist, so the endpoints stay independent. Joint uncertainty cannot be
estimated.

## 4. Vegetation, mangrove and beach

- No transferable vegetation recovery trajectory exists: under heavy oiling every curve family is worse than a
  constant (E-V64-5a). `veg_recovery_v1` is experimental.
- Vegetation cover is not ecosystem recovery.
- Mangrove values come from one 1986 spill in Panama and are always extrapolations.
- Beach persistence curves describe cleanup-as-performed on DWH SCAT beaches (MS, AL, FL). They are not natural
  recovery, and their gates failed.

## 5. Data and labels

- Human verification has not been done for: HQ-1.1 habitat labels (B-01), the 318-row treatment review package, and
  the NOAA ESI crosswalks. The agent work in this programme is not independent human review.
- 100 AI-extracted and 594 derived treatment rows remain unverified at row level.
- Feature gaps: tides, wind/wave fields, storms, oiled-edge sediment and edge length are not model inputs.
- Map-point `pre_rate` outside Louisiana covers 2014–2021, not the pre-spill period.

## 6. Monitoring

The Landsat monitoring pilot (E-V75-3a) is descriptive. Tide stage is uncontrolled. A 100 m cell holds about 11
Landsat pixels. The water-fraction threshold is fixed and assumed. Nothing is inferred about oil or PAH. Satellite
indicators are not converted into edge-loss rates, because no validated observation operator exists. Observation
updating is therefore restricted to same-quantity field data.

## 7. Spatial coverage

Mapped coverage is the 45,404 Louisiana edge cells; edge-loss applies at 12,696 of them in scope. Everywhere else is
not covered, and absence from the map is not evidence of anything. Of the mapped cells, 21,657 abstain for edge loss
(missing inputs, habitat not established, or no model domain).

## 8. Software is not science

Passing tests show the software behaves as specified. They do not validate a model. Browser rendering was not
inspected in this programme; navigation was verified with Streamlit AppTest only.
