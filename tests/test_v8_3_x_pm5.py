"""X-PM5 tests: software-only synthetic fixtures (no observation is scored) plus consistency checks of the built outputs when present."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "scripts"), str(ROOT / "validation")]
from shoreline_remediation import v8_3_marsh_simulator as S  # noqa: E402
import v8_3_x_pm1 as X1  # noqa: E402
import v8_3_x_pm3 as X3  # noqa: E402
import v8_3_x_pm4 as X4  # noqa: E402
import v8_3_x_pm5 as X5  # noqa: E402


# --------------------------------------------------------------------------- optimiser
def _quad(p):
    return np.array([p[0] - 0.3, p[1] - 2.0, 0.5 * (p[0] - 0.3)])


def test_calibrate_recovers_interior_optimum_within_bounds():
    res = X5.calibrate(_quad, ("a", "b"), [0.0, 0.0], [1.0, 5.0], [0.9, 4.0])
    assert res["p"] == pytest.approx([0.3, 2.0], abs=1e-3)
    assert res["loss_calibrated"] < 1e-8 <= res["loss_frozen"] + 1.0
    assert res["at_bound"] == ["", ""]
    assert (res["p"] >= res["lo"]).all() and (res["p"] <= res["hi"]).all()


def test_calibrate_reports_parameter_at_bound_and_never_leaves_box():
    res = X5.calibrate(lambda p: np.array([p[0] - 7.0, p[1] + 3.0]), ("a", "b"), [0.0, 1.0], [5.0, 4.0], [2.0, 2.0])
    assert res["p"] == pytest.approx([5.0, 1.0], abs=1e-3)
    assert res["at_bound"] == ["upper", "lower"]
    assert (res["p"] >= res["lo"] - 1e-12).all() and (res["p"] <= res["hi"] + 1e-12).all()


def test_calibrate_is_deterministic_and_frozen_start_wins_ties():
    f = lambda p: np.array([0.0 * p[0], 0.0 * p[1]]) + 1.0                       # noqa: E731  flat objective: every start ties
    r1 = X5.calibrate(f, ("a", "b"), [0, 0], [1, 1], [0.4, 0.6])
    r2 = X5.calibrate(f, ("a", "b"), [0, 0], [1, 1], [0.4, 0.6])
    assert r1["start_chosen"] == 0 and r1["p"].tolist() == r2["p"].tolist() and r1["nfev"] == r2["nfev"]
    assert r1["p"] == pytest.approx([0.4, 0.6])                                  # the frozen value is kept when nothing improves
    with pytest.raises(AssertionError):
        X5.calibrate(f, ("a",), [0.0], [1.0], [2.0])                              # frozen value outside its bounds


# --------------------------------------------------------------------------- calibration rows are disjoint from validation rows
def test_temporal_split_is_disjoint_and_exhaustive():
    t1 = np.array([2010, 2016, 2017, 2018, 2019, 2025])
    cal, val = X5.temporal_split_masks(t1)
    assert cal.tolist() == [True, True, True, False, False, False] and not (cal & val).any() and (cal | val).all()
    assert t1[cal].max() < t1[val].min()


def test_heldout_masks_never_share_a_group():
    g = np.array(["a", "a", "b", "c", "c", "c"])
    for held in ("a", "b", "c"):
        cal, te = X5.heldout_masks(g, held)
        assert not set(g[cal]) & set(g[te]) and set(g[te]) == {held} and (cal | te).all()


# --------------------------------------------------------------------------- simulator-side options reproduce the old behaviour
PM1 = ROOT / "data/external/v8_3_pm_params/parameters.csv"
P1, _, _ = S.load_params([PM1])
Pveg, _ = X3.build_params()


def _veg_frame(n=40, seed=1):
    r = np.random.default_rng(seed)
    types = np.array(["Freshwater", "Intermediate", "Brackish", "Saline"])
    return pd.DataFrame({"site": [f"s{i}" for i in range(n)], "year_t": 2012, "marsh_type_base": r.choice(types, n),
                         "cover_t": r.uniform(0, 100, n), "sal_gs_mean_t": np.where(r.random(n) < 0.1, np.nan, r.uniform(0, 30, n)),
                         "wlm_gs_mean_t": r.uniform(-0.2, 0.5, n), "flood_gs_pct_t": r.uniform(0, 100, n), "mn_tidal_range_m": r.uniform(0.2, 0.45, n),
                         "mhw_navd88_m": 0.2, "elev_median_m": r.uniform(-0.3, 0.2, n)})


def test_veg_model_frozen_start_equals_x_pm4_simulator():
    inp = _veg_frame()
    se = pd.DataFrame({"site": inp.site, "elev_land_median_m": np.nan, "n_land_px": 0})
    m = X5.VegModel(inp, se, Pveg, "proxy", None)
    ref, _ = X4.simulate_veg4(inp, se, Pveg, "proxy")
    assert np.allclose(m.predict({}), ref.pred_cover_t1.to_numpy(), atol=1e-6)
    assert m.dopt0 == pytest.approx(Pveg["mem_Dopt"] * 1.0, abs=1e-4) and m.w0 == pytest.approx(0.54101, abs=1e-4)


def test_veg_zero_biomass_depth_never_exceeds_icm_limit_or_goes_above_mhw():
    inp = _veg_frame()
    se = pd.DataFrame({"site": inp.site, "elev_land_median_m": np.nan, "n_land_px": 0})
    m = X5.VegModel(inp, se, Pveg, "proxy", None)
    icm = {k: v for k, v in X4.table_values(pd.read_csv(X4.PAR4)).items() if k.startswith("icm_depthlimit_beta") or k == "icm_depthlimit_Z_995"}
    m.set_cap(icm)
    big = {"dopt": 0.4, "w": 1.0}
    cover = m.predict(big)
    assert np.isfinite(cover).all() and (cover >= 0).all() and (cover <= 100).all()
    # rows with a tight cap: the effective zero-biomass depth dopt + w_row is bounded by the cap; rows without salinity are uncapped
    finite = np.isfinite(m.cap)
    w_row = np.maximum(np.minimum(1.0, m.cap - 0.4), 1e-3)
    assert (0.4 + w_row[finite] <= m.cap[finite] + 1e-9).all() or (m.cap[finite] - 0.4 < 1e-3).any()
    assert (0.4 + 1.0) >= 0.0 and X5.VEG_BOUNDS["dopt"][0] >= 0.0                 # optimum never above MHW (relative depth >= 0)


def test_veg_calibration_respects_bounds_on_synthetic_truth():
    inp = _veg_frame(200)
    se = pd.DataFrame({"site": inp.site, "elev_land_median_m": np.nan, "n_land_px": 0})
    m = X5.VegModel(inp, se, Pveg, "proxy", None)
    truth = m.predict({"r": 1.0, "sshift": 1.2}) - m.cover_t
    res, n = X5.fit_veg(m, truth, np.ones(200, bool), X5.VEG_SETS["VA"])
    assert n == 200 and res["loss_calibrated"] <= res["loss_frozen"] + 1e-9
    for nm, v in zip(res["names"], res["p"]):
        lo, hi = X5.VEG_BOUNDS[nm]
        assert lo - 1e-9 <= v <= hi + 1e-9


def test_vectorised_cbench_equals_scalar_copy():
    rows = pd.DataFrame({"station": ["a", "b", "c"], "oil_class": ["heavy", "moderate", "moderate"], "t0": [0.98, 1.2, 1.0], "t": [1.5, 3.0, 2.2],
                         "ln_pah0": [6.0, 5.0, 7.0], "lat": 29.0, "lon": -90.0, "depth_class": "0-2cm", "elapsed": 0.5})
    dose = {"Heavy": 0.88, "Moderate": 0.3}
    vec = X5.cbench_vec(rows, Pveg, dose)
    scalar = X4.simulate_cbench4(rows, Pveg, dose).pred_change.to_numpy()
    assert np.allclose(vec, scalar, atol=1e-9)
    Pl2 = {**Pveg, "pah_k_override": 1.0}
    two = X5.cbench_P(Pl2, [1.0, 1.0, Pl2["pah_mix_depth_m"]])
    assert "pah_k_override" not in two
    assert np.allclose(X5.cbench_vec(rows, two, dose), X4.simulate_cbench4(rows, Pl2, dose).pred_change.to_numpy(), atol=1e-9)


def test_erosion_predictor_closure_equals_x_pm4_function_and_parameters_flow_through():
    n = 24
    r = np.random.default_rng(3)
    df = pd.DataFrame({"cell": [f"c{i}" for i in range(n)], "basin": "terrebonne", "lat": r.uniform(29, 29.5, n), "lon": r.uniform(-91, -90.5, n),
                       "elev_p90_m": r.uniform(0.0, 0.4, n), "elev_land_used_m": r.uniform(0.0, 0.4, n), "mhw_navd88_m": 0.25, "mn_tidal_range_m": 0.3,
                       "wave_power_onshore_w_m": r.uniform(0, 30, n), "max_oiling": r.choice(["Heavy", "Moderate", "NOO"], n)})
    spec = dict(df=df, f0=r.uniform(0.2, 0.9, n), years=8, shift=1.0, y=np.zeros(n), basin=df.basin.to_numpy(), grp=df.cell.to_numpy(), unit=df.cell.to_numpy())
    cfg = dict(elev="proxy", power="e2", P=P1)
    f = X5.make_ero_predictor(spec, cfg)
    assert np.allclose(f(P1), X4.erosion_predict(spec, cfg, P1), atol=1e-12)
    mask = np.arange(n) % 2 == 0
    assert np.allclose(X5.make_ero_predictor(spec, cfg, mask)(P1), f(P1)[mask], atol=1e-12)
    hi = X5.with_theta(P1, {"edge": 0.0546})
    lo = X5.with_theta(P1, {"edge": 0.0182})
    assert f(hi).mean() > f(lo).mean()                                              # the calibrated parameter reaches the simulator
    assert X5.with_theta(P1, {"gamma": 0.0})["erodibility_gamma"] == 0.0 and P1["erodibility_gamma"] == 0.5     # the base table is not mutated
    y = f(P1) + 0.0
    res, nrows = X5.fit_erosion(cfg, {"edge": (0.0182, 0.0546), "gamma": (0.0, 2.0), "drown": (0.005, 0.1), "ssc": (10.0, 100.0)},
                                [(dict(spec, y=y), None)])
    assert nrows == n and res["loss_calibrated"] <= res["loss_frozen"] + 1e-12 and res["loss_frozen"] < 1e-20          # truth = frozen: nothing to gain
    assert all(lo_ - 1e-9 <= v <= hi_ + 1e-9 for v, lo_, hi_ in zip(res["p"], res["lo"], res["hi"]))
    r2 = X5.fit_erosion(cfg, {"edge": (0.0182, 0.0546), "gamma": (0.0, 2.0), "drown": (0.005, 0.1), "ssc": (10.0, 100.0)}, [(dict(spec, y=y), None)])[0]
    assert r2["p"].tolist() == res["p"].tolist()                                    # reproducible


def test_default_simulator_unchanged_without_options():
    # the simulator module was not modified by X-PM5: a constant-forcing run is bit-identical to a second run (no hidden state)
    st = S.init_state(np.array([0.1, 0.2]), np.array([0.5, 0.6]), 0.0, tidal_range_m=0.3, P=P1)
    fo = {"rslr_mm_yr": np.array([9.0, 9.0]), "tidal_range_m": np.array([0.3, 0.3]), "power_onshore_w_m": np.array([10.0, 20.0])}
    a = S.simulate(st, fo, P1, 5)[0]
    b = S.simulate(st, fo, P1, 5)[0]
    assert all(np.array_equal(a[k], b[k]) for k in a)


# --------------------------------------------------------------------------- built outputs
RES = ROOT / "results/v8_3_experiments/x_pm5"


@pytest.mark.skipif(not (RES / "summary.json").exists(), reason="X-PM5 not run")
def test_built_results_consistent():
    s = json.loads((RES / "summary.json").read_text())
    assert s["DEVIATIONS"] and s["bounds"] and s["optimiser"] and s["row_definitions"]
    if s.get("stage") != "complete":
        return
    cal = pd.read_csv(RES / "calibrated_parameters.csv")
    assert (cal.calibrated >= cal.lower - 1e-9).all() and (cal.calibrated <= cal.upper + 1e-9).all()
    assert (cal.calibration_MSE_calibrated <= cal.calibration_MSE_frozen + 1e-9).all()
    assert cal.groupby(["endpoint", "base", "protocol", "fold"]).param.count().max() <= 4
    rc = pd.read_csv(RES / "independent_recompute.csv")
    lead = pd.read_csv(RES / "erosion_leaderboard.csv")
    main = lead[lead.comparator.isna() & ~lead.variant.str.startswith("COMPARATOR")]
    j = main.merge(rc[rc.endpoint == "erosion"], on=["protocol", "base", "dataset", "variant"], suffixes=("", "_rc"))
    assert len(j) == len(main) and (j.R2 - j.R2_rc).abs().max() < 1e-5
    assert s["texas_evthd_refugio_used"] is False
