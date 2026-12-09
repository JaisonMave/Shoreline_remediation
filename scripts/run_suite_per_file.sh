#!/bin/bash
# Run the test suite one file per pytest process, recording exit code, peak RSS and duration.
# Usage: bash scripts/run_suite_per_file.sh OUTDIR [test-glob]
# Written for the V6.3 programme after the single-process run was killed (exit 137). See docs/autonomous/RESOURCE_POLICY.md.
set -u
OUT=${1:?outdir}; GLOB=${2:-tests/test_*.py}
cd "$(dirname "$0")/.."
mkdir -p "$OUT"; : > "$OUT/summary.tsv"
for f in $GLOB; do
  b=$(basename "$f" .py)
  timeout 1500 python - "$OUT/$b.time" python -m pytest -q -p no:cacheprovider --tb=short -rfEs "$f" > "$OUT/$b.log" 2>&1 <<'PY'
import resource, subprocess, sys, time
t = time.time(); rc = subprocess.call(sys.argv[2:])
r = resource.getrusage(resource.RUSAGE_CHILDREN)
open(sys.argv[1], "w").write(f"{r.ru_maxrss // 1024}MB {time.time() - t:.0f}s\n"); sys.exit(rc)
PY
  rc=$?
  echo -e "$b\t$rc\t$(tail -1 "$OUT/$b.time" 2>/dev/null)\t$(tail -1 "$OUT/$b.log" | tr -d '\n')" >> "$OUT/summary.tsv"
done
echo DONE >> "$OUT/summary.tsv"
