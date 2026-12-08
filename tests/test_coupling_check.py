"""V6 Session 7, Phase C: the gated cross-endpoint coupling diagnostic (validation/coupling_check.py).

Checks the leakage rule, the leave-one-plot-out isolation, the gate logic, the exact reproduction of the Session 4 F5
ablation numbers, that the committed results match a fresh run, and that Scenario Studio stays uncoupled.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from validation import coupling_check as CC

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def report():
    return CC.run()


@pytest.fixture(scope="module")
def plots():
    return CC.load_plots()


def _assert_close(new, old, path="$"):
    """Same structure, keys, strings, integers and booleans; floats equal to 1e-9 relative (last-bit floating-point
    drift between platforms and NumPy/pandas releases is allowed, a real change is not)."""
    if isinstance(old, dict):
        assert isinstance(new, dict) and set(new) == set(old), f"{path}: keys differ"
        for k in old:
            _assert_close(new[k], old[k], f"{path}/{k}")
    elif isinstance(old, list):
        assert isinstance(new, list) and len(new) == len(old), f"{path}: length differs"
        for i, (a, b) in enumerate(zip(new, old)):
            _assert_close(a, b, f"{path}[{i}]")
    elif isinstance(old, float) and not isinstance(old, bool):
        assert isinstance(new, (int, float)) and new == pytest.approx(old, rel=1e-9, abs=1e-12), f"{path}: {new} != {old}"
    else:
        assert new == old, f"{path}: {new!r} != {old!r}"


def test_committed_results_match_a_fresh_run(report):
    saved = json.loads(CC.REPORT.read_text(encoding="utf-8"))
    _assert_close(json.loads(json.dumps(report, sort_keys=True)), saved)
    assert CC.SUMMARY.read_text(encoding="utf-8") == CC.summary_text(report)


def test_tied_plots_are_counted_separately_from_better_and_worse(report):
    """Plots where the two models coincide in exact arithmetic are ties, not a noise-dependent win or loss."""
    primary = report["a_cover_to_retreat"]["sets"]["primary"]
    assert primary["M1g_vs_M0g"]["plots_tied"] > 0
    for name, s in report["a_cover_to_retreat"]["sets"].items():
        for key, cmp in s.items():
            if isinstance(cmp, dict) and "plots_better" in cmp:
                assert cmp["plots_better"] + cmp["plots_worse"] + cmp["plots_tied"] == s["n_plots"], (name, key)


def test_primary_set_uses_only_cover_observed_before_the_retreat_period(plots):
    f = CC.attach_cover(plots, CC.load_cover(), strict=True, max_lag=CC.MAX_LAG)
    ok = f[f.ineligible == ""]
    assert len(ok) and (ok.cover_year < ok.start_year).all() and (ok.start_year - ok.cover_year <= 1).all()
    assert set(ok.time_period) == {"2012-2013", "2013-2015"}
    assert not (f[f.plot_type == "TREATED - PLANTED"].ineligible == "").any()          # Spartina-only cover: excluded
    assert f[f.time_period == "2010-2011"].cover_pct.isna().all()                       # no earlier cover survey
    same = CC.attach_cover(plots, CC.load_cover(), strict=False, max_lag=CC.MAX_LAG)
    assert (same[same.ineligible == ""].cover_year <= same[same.ineligible == ""].start_year).all()


def test_held_out_plot_predictions_never_see_that_plot(plots):
    f = CC.attach_cover(plots, CC.load_cover(), strict=True, max_lag=CC.MAX_LAG)
    f = f[f.ineligible == ""].reset_index(drop=True)
    plot = f.plot_id.iloc[0]
    a = CC.lopo(f)
    g = f.copy()
    g.loc[g.plot_id == plot, "erosion_rate"] += 50.0                                     # change only its outcomes
    b = CC.lopo(g)
    mask = (f.plot_id == plot).to_numpy()
    for m in ("M_mean", "M0", "M1", "M0g", "M1g"):
        np.testing.assert_allclose(a.loc[mask, f"pred_{m}"], b.loc[mask, f"pred_{m}"], rtol=0, atol=1e-9)
        assert not np.allclose(a.loc[~mask, f"pred_{m}"], b.loc[~mask, f"pred_{m}"])


def test_gate_logic():
    s = {"n_plots": 28, "cover_groups": ["a", "b", "c"], "models": {"M0": {"MAE": 1.0, "bias": 0.1},
                                                                   "M1": {"MAE": 0.9, "bias": 0.12}},
         "M1_vs_M0": {"hi90": -0.01}}
    assert CC.gate_a(s)["verdict"] == "pass"
    for change in ({"M1_vs_M0": {"hi90": 0.001}}, {"n_plots": 19}, {"cover_groups": ["a", "b"]},
                   {"models": {"M0": {"MAE": 1.0, "bias": 0.1}, "M1": {"MAE": 0.9, "bias": 0.2}}}):
        assert CC.gate_a({**s, **change})["verdict"] == "fail"


def test_verdicts_counts_and_session4_cross_reference(report):
    a, b = report["a_cover_to_retreat"], report["b_retreat_to_pah"]
    p = a["sets"]["primary"]
    assert (a["source_plots"], a["source_cells"]) == (33, 165)
    assert (p["n_plots"], p["n_cells"], len(p["cover_groups"])) == (28, 56, 4)
    assert a["crms"]["eligible_pairs"] == 0 and a["crms"]["retreat_columns"] == []
    assert a["gate"]["verdict"] == "fail" and not a["gate"]["checks"]["beats_M0"]
    core = b["core"]
    assert (core["n_stations"], core["n_cells"]) == (61, 130)
    assert round(core["models"]["P_v3b_erosion_calibrated"]["MAE"], 4) == 0.8039
    assert round(core["models"]["B_emp_fold"]["MAE"], 4) == 0.7635
    e = core["v3b_vs_B_emp_fold"]                                     # the F5 ablation interval, reproduced exactly
    assert (round(e["diff"], 4), round(e["lo90"], 4), round(e["hi90"], 4)) == (0.0403, 0.0028, 0.0781)
    assert b["verdict"] == "not_supported"
    assert report["coupling_gate"] == "fail" and report["decision_path"] is False
    assert report["scenario_studio_default"] == "uncoupled"


def test_scenario_studio_stays_uncoupled(report):
    from src.shoreline_remediation.scenario_studio import bundle as BD
    assert report["coupling_gate"] == "fail" and BD.COUPLING_NOTE.startswith("Uncoupled")
    assert "did not pass its gate" in BD.COUPLING_NOTE
    pkg = ROOT / "src" / "shoreline_remediation" / "scenario_studio"
    banned = ("coupling_check", "process_model", "f5_process", "ml_benchmark", "ml_pah")
    for py in pkg.glob("*.py"):
        imports = [ln for ln in py.read_text(encoding="utf-8").splitlines() if ln.lstrip().startswith(("import ", "from "))]
        assert not [ln for ln in imports if any(b in ln for b in banned)], py.name
