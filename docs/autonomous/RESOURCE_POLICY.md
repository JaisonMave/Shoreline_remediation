# Resource policy

- **Compute:** container has 4 CPUs, 15 GB RAM, no swap, no GPU. No paid compute, no paid APIs.
- **Test suite:** never run the whole suite in one pytest process (the V6.2 attempt was killed, exit 137). Run it per
  file: `bash scripts/run_suite_per_file.sh <outdir>` writes `summary.tsv` (file, exit code, peak RSS, time, last line).
  Per-file timeout 1,500 s. Account collected/passed/failed/skipped per file.
- **Experiments:** pilot on a subset first; at most 2 parallel workers; each experiment states a wall-clock budget in
  EXPERIMENT_REGISTER.csv; stop at 2× budget and record FAILED_RETRYABLE or NO_GO.
- **Retries:** at most 2 retries per task for technical failure; then FAILED_RETRYABLE with reason in BLOCKERS.md.
- **Data downloads:** public, licence recorded first, subset only, < 2 GB per dataset, raw caches under an ignored
  path with SHA-256 recorded in DATA_REGISTER.csv.
- **Git:** commit coherent checkpoints; `git push origin model_v6.3` only; no force push.
- **Usage limits:** never bypassed. Continuation is by a scheduled task (see RESUME.md) or by the user typing "Continue".
