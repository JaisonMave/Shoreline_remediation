"""Engine v1_2 (opt-in process extensions) and the F5 v3 ablation outputs. Does not run the gated analysis."""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.shoreline_remediation.data_model import Scenario  # noqa: E402
from src.shoreline_remediation.process_uncertainty import load_targets, marsh_case  # noqa: E402
from src.shoreline_remediation.shoreline_transport import (  # noqa: E402
    MODEL_VERSION, MODEL_VERSION_V1_2, band_average, sampled_band_m, simulate_transect,
)

DAYS = list(range(0, 1461, 90))
OUT = ROOT / "results" / "f5_process_v3"
CARD = ROOT / "models" / "process_model_v3.json"
SINKS = ["evaporated_oil_kg", "biodegraded_oil_kg", "exported_oil_kg", "treatment_removed_oil_kg", "eroded_oil_kg",
         "buried_oil_kg"]
ALL_ON = {"retreat_rate_m_per_yr": 1.657, "burial_rate_cm_per_yr": 0.95, "seasonal_start_date": "2010-04-20"}


def _heavy(options, treatment="no_cleanup", overrides=None):
    scenario, thickness = marsh_case("heavy")
    return simulate_transect(scenario, treatment, DAYS, oil_thickness=thickness, penetration_depth_cm=2.0,
                             parameter_overrides=overrides, process_options=options)


def _closure(frame: pd.DataFrame) -> float:
    pools = (frame.surface_oil_mass_kg + frame.subsurface_oil_mass_kg + frame[SINKS].sum(axis=1))
    return float(((pools - frame.initial_oil_kg).abs() / frame.initial_oil_kg).max())


def test_default_path_is_v1_1_without_v1_2_columns():
    frame = _heavy(None)
    assert set(frame.model_version) == {MODEL_VERSION}
    assert not set(SINKS) & set(frame.columns)


@pytest.mark.parametrize("options", [
    {},
    {"retreat_rate_m_per_yr": 1.657},
    {"burial_rate_cm_per_yr": 0.95},
    ALL_ON,
    {"retreat_rate_m_per_yr": 6.0, "burial_rate_cm_per_yr": 4.0, "seasonal_start_date": "2010-04-20",
     "seasonal_amplitude_c": 15.0},
])
def test_v1_2_closes_mass_balance(options):
    frame = _heavy(options, overrides={"labile_fraction": 0.3, "k_up": 0.01, "v_out_scale": 2.0, "evap": 0.02})
    assert set(frame.model_version) == {MODEL_VERSION_V1_2}
    rel = (frame.mass_balance_error_kg.abs() / frame.initial_oil_kg).max()
    assert rel < 1e-6
    # The rounded output columns close too, to rounding precision.
    assert _closure(frame) < 1e-6 + 1e-3 / float(frame.initial_oil_kg.iloc[0])
    assert (frame[SINKS] >= -1e-9).all().all()
    for column in SINKS:
        assert frame[column].is_monotonic_increasing or column == "buried_oil_kg"


def test_v1_2_closes_mass_balance_with_treatment_on_a_beach():
    sand = Scenario("sand_beach", oil_category="medium", oil_coverage=50.0, oil_thickness=5.0)
    frame = simulate_transect(sand, "manual_removal", DAYS,
                              process_options={"burial_rate_cm_per_yr": 2.0, "seasonal_start_date": "2010-04-20"})
    assert (frame.mass_balance_error_kg.abs() / frame.initial_oil_kg).max() < 1e-6
    assert frame.treatment_removed_oil_kg.iloc[-1] > 0
    assert frame.eroded_oil_kg.abs().max() < 1e-9


def test_v1_2_with_no_mechanism_matches_v1_1():
    v11, v12 = _heavy(None), _heavy({})
    diff = (v11.residual_oil_kg - v12.residual_oil_kg).abs().max()
    assert diff / v11.residual_oil_kg.iloc[0] < 1e-5
    assert v12.eroded_oil_kg.abs().max() < 1e-9 and v12.buried_oil_kg.abs().max() < 1e-9


def test_erosion_and_burial_each_lower_the_sampled_pah_index():
    def index(frame):
        series = frame.sampled_pah_0_2cm_kg_m2
        return float(series.iloc[-1] / series.iloc[0])

    base = _heavy({})
    erosion = _heavy({"retreat_rate_m_per_yr": 1.657})
    burial = _heavy({"burial_rate_cm_per_yr": 0.95})
    assert index(erosion) < index(base) and index(burial) < index(base)
    assert erosion.eroded_oil_kg.iloc[-1] > 0 and erosion.buried_oil_kg.abs().max() < 1e-9
    assert burial.buried_oil_kg.iloc[-1] > 0 and burial.eroded_oil_kg.abs().max() < 1e-9
    assert erosion.edge_retreat_m.iloc[-1] == pytest.approx(1.657 * DAYS[-1] / 365.25)


def test_seasonal_forcing_uses_the_calendar():
    frame = _heavy({"seasonal_start_date": "2010-04-20", "seasonal_amplitude_c": 8.0})
    assert frame.survey_date.iloc[0] == date(2010, 4, 20)
    assert frame.temperature_c.max() > 22.0 > frame.temperature_c.min()
    assert frame.temperature_c.max() <= 30.0 + 1e-9 and frame.temperature_c.min() >= 14.0 - 1e-9
    assert set(_heavy({}).temperature_c) == {22.0}


@pytest.mark.parametrize("options, message", [
    ({"unknown": 1}, "unknown"),
    ({"retreat_rate_m_per_yr": -0.1}, "non-negative"),
    ({"burial_rate_cm_per_yr": float("nan")}, "non-negative"),
    ({"seasonal_amplitude_c": 4.0}, "seasonal_start_date"),
    ({"seasonal_start_date": "2010-04-20", "seasonal_peak_day_of_year": 400}, "peak"),
])
def test_invalid_process_options_are_rejected(options, message):
    with pytest.raises(ValueError, match=message):
        _heavy(options)


def test_retreat_is_rejected_off_marsh():
    sand = Scenario("sand_beach", oil_category="medium", oil_coverage=50.0, oil_thickness=5.0)
    with pytest.raises(ValueError, match="marsh"):
        simulate_transect(sand, process_options={"retreat_rate_m_per_yr": 1.0})


def test_band_operator_weights_partial_cells_and_follows_the_edge():
    field = np.arange(10, dtype=float)
    assert band_average(field, 0.0, 3.0) == pytest.approx(1.0)
    assert band_average(field, 0.5, 2.0) == pytest.approx((0.5 * 0 + 1.0 * 1) / 1.5)
    assert sampled_band_m(0, 13, 4.0) == (0.0, 9.0)
    lo, hi = sampled_band_m(0, 13, 20.0)  # band fully eroded: read the current edge
    assert lo == 0.0 and hi == pytest.approx(0.5)


def test_core_targets_and_fold_baseline_have_no_test_station_leakage():
    from validation import f5_process_v3 as V3
    from validation import pah_decline as PD

    core = V3.load_targets_for(V3.CORE_CLASSES)
    ref = load_targets()
    assert len(core) == 130 and core.station.nunique() == 61
    assert core[["station", "t", "obs"]].equals(ref[["station", "t", "obs"]])
    assert core.groupby("station").fold.nunique().max() == 1
    cells = PD.make_cells(pd.read_csv(V3.PU.PAH_CELLS), "pah_sum")
    pred, record = V3.emp_fold_predictions(core, cells)
    # Corrupting the test stations' own data must not move their fold predictions.
    test0 = set(core.loc[core.fold == 0, "station"])
    corrupted = cells.assign(y=np.where(cells.station.isin(test0), cells.y + 5.0 * cells.t, cells.y))
    pred_c, _ = V3.emp_fold_predictions(core, corrupted)
    mask = (core.fold == 0).to_numpy()
    np.testing.assert_allclose(pred_c[mask], pred[mask], rtol=0, atol=1e-12)
    assert not np.allclose(pred_c[~mask], pred[~mask])
    assert all(r["n_train_stations"] + r["n_test_stations"] == cells.station.nunique() for r in record)


needs_outputs = pytest.mark.skipif(not (OUT / "summary.txt").exists(), reason="gated v3 run not present")


@needs_outputs
def test_v3_outputs_are_complete_and_consistent():
    ablation = pd.read_csv(OUT / "ablation_cv.csv")
    stations = pd.read_csv(OUT / "station_predictions.csv")
    mass = json.loads((OUT / "mass_balance_check.json").read_text())
    card = json.loads(CARD.read_text())
    summary = (OUT / "summary.txt").read_text()
    modes = ["P_v2_repro", "P_v3a_obs", "P_v3b_erosion", "P_v3c_burial"]
    expected = {"B_emp_full", "B_emp_fold"} | {f"{m}_{s}" for m in modes for s in ("prior", "calibrated")}
    assert set(ablation[ablation.set == "core"].model) == expected
    core = stations[stations.set == "core"]
    assert len(core) == 130 and core.station.nunique() == 61
    assert core.groupby("station").fold.nunique().max() == 1
    for m in modes:
        assert core[f"{m}_calibrated"].notna().all()
    # Station MAE recomputed from the saved out-of-fold predictions matches the table.
    row = ablation[(ablation.set == "core") & (ablation.model == "P_v3c_burial_calibrated")].iloc[0]
    recomputed = (core.assign(ae=(core.P_v3c_burial_calibrated - core.obs).abs())
                  .groupby("station").ae.mean().mean())
    assert recomputed == pytest.approx(row.MAE, abs=1e-12)
    # F5 v2 is reproduced exactly on the same draws, folds and targets.
    v2 = json.loads((ROOT / "models" / "process_model_v2.json").read_text())["gate"]
    core_ab = ablation[ablation.set == "core"].set_index("model")
    assert core_ab.loc["P_v2_repro_prior"].MAE == pytest.approx(v2["mae_prior"], abs=1e-12)
    assert core_ab.loc["P_v2_repro_calibrated"].MAE == pytest.approx(v2["mae_calibrated"], abs=1e-12)
    assert core_ab.loc["B_emp_full"].MAE == pytest.approx(v2["mae_empirical"], abs=1e-12)
    assert mass["pass"] and mass["max_relative_error"] < 1e-6
    assert card["status"] == "experimental" and card["decision_path"] is False
    assert card["engine"] == MODEL_VERSION_V1_2
    assert ("GATE: PASS" in summary) == card["gate"]["gate_pass"]


def test_v3_card_is_not_in_the_decision_path():
    registry = (ROOT / "models" / "registry.json").read_text()
    pipeline = (ROOT / "src" / "shoreline_remediation" / "decision_pipeline.py").read_text(encoding="utf-8")
    assert "process_model_v3" not in registry and "process_model_v3" not in pipeline
    assert "simulate_transect_v1_2" not in pipeline and "process_options" not in pipeline
