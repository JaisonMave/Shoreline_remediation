"""V6.4 E-V64-4a and E-V64-5a stored results reproduce and match the reports."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _rerun(script, out):
    before = {p.name: p.read_bytes() for p in (ROOT / out).iterdir()}
    subprocess.run([sys.executable, str(ROOT / script)], check=True, capture_output=True, cwd=ROOT)
    assert before == {p.name: p.read_bytes() for p in (ROOT / out).iterdir()}


def test_pah_residual_pool_reproduces_and_fails_gate():
    _rerun("validation/v6_4_pah_residual_pool.py", "results/v6_4_pah")
    s = json.loads((ROOT / "results/v6_4_pah/summary.json").read_text(encoding="utf-8"))
    assert s["pass"] is False and s["post_hoc"] is True


def test_veg_curves_reproduce_and_fail_gate():
    _rerun("validation/v6_4_veg_curves.py", "results/v6_4_veg")
    s = json.loads((ROOT / "results/v6_4_veg/summary.json").read_text(encoding="utf-8"))
    assert not any(s["all"]["gate_pass"].values()) and not any(s["heavy"]["gate_pass"].values())
    assert round(s["all"]["study_avg_mae"]["M2"], 3) == 0.417     # V5 veg_recovery_v1 value reproduced
