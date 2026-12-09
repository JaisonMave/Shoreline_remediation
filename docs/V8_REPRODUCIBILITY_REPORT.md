# V8 reproducibility report

Branch `model_v6.3`, 9 December 2026.
- Baseline: `07dd524` (`model_v6.2`).
- Plan commit: `678b264`.
- Programme commits: 30 on `model_v6.3` before this report.

## Environment

| Item | Value |
| --- | --- |
| OS | Linux container (4 CPUs, 16 GB RAM) |
| Python | 3.13.18 |
| Core packages | pytest 9.1.1, pandas 3.0.5, numpy 2.5.3, scipy 1.18.1, statsmodels 0.15.0, scikit-learn 1.9.1, streamlit 1.68.0 |
| Analysis-only packages (`requirements-analysis.txt`) | rasterio 1.5.2, pystac-client 0.9.1, planetary-computer 1.0.0 |
| Paid services | none |

## How to reproduce each output

| Output | Command | Determinism | Integrity record |
| --- | --- | --- | --- |
| Treatment audit (`results/v6_3/treatment_audit/`) | `python scripts/v6_3_treatment_audit.py` | Deterministic | Count check with sha256 of the source table |
| E-V64-2a (`results/v6_4_retreat/`) | `python validation/v6_4_retreat_hierarchical.py` | Seed 20261209; 2,000 bootstrap draws | `tests/test_v6_4_retreat.py` reproduces the card MAE |
| E-V64-5a (`results/v6_4_veg/`) | `python validation/v6_4_veg_curves.py` | Deterministic (bootstrap seed from `validation/veg_recovery_curve.py`) | `tests/test_v6_4_pah_veg.py` |
| E-V64-4a (`results/v6_4_pah/`) | `python validation/v6_4_pah_residual_pool.py` | Seed 20261209; 2,000 draws; 5 folds | `tests/test_v6_4_pah_veg.py` |
| V6.5 feasibility (`results/v6_5_treatment/`) | see `docs/V6_5_TREATMENT_RESPONSE_REPORT.md` | Byte-identical to V6.2 | `feasibility_reproduction.json` |
| Batch applicability (`results/v7_5_batch/`) | `python validation/v7_5_batch_applicability.py` (about 2 s) | Deterministic | `SHA256SUMS.txt`; source sha256 in `summary.json` |
| Priorities (`results/v7_5_priorities/`) | `python validation/v7_5_priorities.py` | Deterministic | `SHA256SUMS.txt` |
| Monitoring (`results/v7_5_monitoring/`) | `python validation/v7_5_monitoring_pilot.py` (about 15 min, network) | Deterministic given the same catalogue contents. The Planetary Computer catalogue can change (reprocessing), so scene lists are recorded in `scenes_used.csv` | `SHA256SUMS.txt`; `tests/test_v7_5_monitoring.py` |

## Tests

| Run | Command | Result |
| --- | --- | --- |
| Per file, V6.3 | `bash scripts/run_suite_per_file.sh` | 114 files: 2,182 passed, 2 failed (pre-existing navigation breaks F17/F18, fixed afterwards), 3 skipped |
| Single process, V6.3 | `python -m pytest -q -p no:cacheprovider tests/` | 2,232 passed, 0 failed, 3 skipped; peak 850 MB; 1,120 s |
| Final, V8 | same command at `74a53ea` | 2,285 passed, 0 failed, 3 skipped; 1,104 s; peak 834 MB; exit 0 |

The 3 skips need gitignored raw archives (Grand Bay, Guadalete, Refugio).

## Frozen and protected assets

- `python scripts/autonomous_guard.py protected` compares the 50 protected paths with `07dd524` and checks the
  protocol-freeze hashes. It passed before every commit.
- HQ-1.1 protocol and guide: frozen 2026-12-09T17:42Z. Digest in `results/v6_3_hq11/protocol_freeze.txt`; both files
  are marked `-text` in `.gitattributes` so line endings cannot change the hash.

## Portability

- New code uses `pathlib` paths relative to the repository root and explicit `encoding="utf-8"` for text files.
- State files are written atomically with `\n` line endings.
- No absolute paths or credentials are present in committed files (checked by grep at V8 review).
- Windows was not tested in this programme.
