"""X-PM4 tests: software-only synthetic fixtures (no observation is scored) plus checks of the built outputs when present."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "scripts"), str(ROOT / "validation")]
from shoreline_remediation import v8_3_marsh_simulator as S  # noqa: E402
import v8_3_pm4_inputs as I4  # noqa: E402

PM1 = ROOT / "data/external/v8_3_pm_params/parameters.csv"
PM2 = ROOT / "data/external/v8_3_pm2_params/parameters.csv"
P1, _, _ = S.load_params([PM1])
P2, _, _ = S.load_params([PM2])
MEM_KEYS = ("mem_a", "mem_b", "mem_c", "mem_Bmax", "mem_D_zero_biomass_high", "regrowth_rate_logistic_spartina_alterniflora")


class _T:           # minimal affine transform stand-in: x = c + col*16, y = f - row*16
    c, f = 0.0, 160.0


def test_land_only_median_ignores_water_pixels():
    w = np.array([[0.2, 0.3], [-1.5, -2.0]])
    land = np.array([[True, True], [False, False]])
    med, n_land, n_valid, n_known = I4.land_median(w, land, np.ones_like(land))
    assert med == pytest.approx(0.25) and n_land == 2 and n_valid == 4 and n_known == 4
    med2, n2, *_ = I4.land_median(w, np.zeros_like(land), np.ones_like(land))
    assert np.isnan(med2) and n2 == 0


def test_land_median_ignores_nan_and_unknown_mask():
    w = np.array([[0.2, np.nan, 0.4]])
    med, n, nv, nk = I4.land_median(w, np.array([[True, True, True]]), np.array([[True, True, False]]))
    assert med == pytest.approx(0.2) and n == 1 and nv == 2 and nk == 1


def test_mosaic_land_mask_threshold_and_unknown():
    land = np.array([[1.0, 0.0], [np.nan, 0.5]])
    x = np.array([8.0, 24.0, 8.0, 24.0, 500.0])
    y = np.array([152.0, 152.0, 136.0, 136.0, 152.0])     # rows 0,0,1,1 ; last is outside the raster
    lm, km = I4.mosaic_land_mask(land, _T, x, y)
    assert lm.tolist() == [True, False, False, True, False]
    assert km.tolist() == [True, True, False, True, False]


def test_platform_elevation_fallback_flag():
    z, flag = I4.select_platform_elevation(np.array([0.3, 0.3, np.nan]), np.array([500, 10, 0]), np.array([0.5, 0.5, 0.5]))
    assert z.tolist() == [0.3, 0.5, 0.5] and flag.tolist() == [0, 1, 1]


def test_wind_class_mapping():
    c = I4.wind_class(np.array([0.2, 3.1, 100.0]), np.array([0.0, 90.0, 359.0]))
    assert c.tolist() == [0 * I4.NBIN + 0, 4 * I4.NBIN + 6, 0 * I4.NBIN + (I4.NBIN - 1)]


def _gate_fixture():
    rng = np.random.default_rng(0)
    H = 2000
    cls = rng.integers(0, 16 * I4.NBIN, H)
    wl = rng.normal(0.0, 0.3, H)
    P = rng.uniform(0, 5, (3, 16 * I4.NBIN))
    return P, cls, wl


def test_gated_power_matches_brute_force():
    P, cls, wl = _gate_fixture()
    zr = np.array([-0.2, 0.1, 0.4])
    g, u, fr = I4.gated_power(P, zr, cls, wl)
    for i in range(3):
        on = wl > zr[i]
        assert g[i] == pytest.approx((P[i, cls] * on).sum() / len(cls))
        assert u[i] == pytest.approx(P[i, cls].sum() / len(cls))
        assert fr[i] == pytest.approx(on.mean())


def test_gated_power_limits_and_monotonicity():
    P, cls, wl = _gate_fixture()
    zr = np.linspace(-1.5, 1.5, 7)
    g, u, fr = I4.gated_power(np.repeat(P[:1], 7, axis=0), zr, cls, wl)
    assert g[0] == pytest.approx(u[0])                        # platform below every water level: gate always open
    assert g[-1] == 0.0 and fr[-1] == 0.0                     # platform above every water level: no power at all
    assert np.all(np.diff(g) <= 1e-12) and np.all(g <= u + 1e-12)


def test_shared_mem_switch_default_unchanged_and_alizad_consistent():
    Q = {**P1, **{k: P2[k] for k in MEM_KEYS}}
    assert S.apply_shared_mem(Q, "window") == Q
    A = S.apply_shared_mem(Q, "alizad")
    assert A["use_alizad"] == 1.0 and A["use_logistic"] == 1.0 and A["mem_bmax_kg_m2"] == pytest.approx(1.08824)
    with pytest.raises(ValueError):
        S.apply_shared_mem(Q, "other")
    with pytest.raises(KeyError):
        S.apply_shared_mem(P1, "alizad")
    D = np.array([0.0, 0.05, 0.1, 0.3])
    tr = np.full(4, 0.3)
    st = S.init_state(D, np.ones(4), 0.0, tidal_range_m=tr, P=A)
    assert np.allclose(st["B"], S.mem_alizad(D, tr, A))       # erosion initial biomass uses the SAME MEM as vegetation
    st0 = S.init_state(D, np.ones(4), 0.0, tidal_range_m=tr, P=P1)
    assert np.allclose(st0["B"], S.mem_biomass(D, P1["mem_dmin_m_below_mhw"], S.mem_dmax(tr, P1), P1["mem_bmax_kg_m2"]))   # PM-L unchanged


def test_shared_mem_drowning_depth_follows_selected_mem():
    Q = {**P1, **{k: P2[k] for k in MEM_KEYS}}
    tr = np.array([0.3])
    assert S.mem_drowning_depth(tr, Q) == pytest.approx(S.mem_dmax(tr, Q))
    A = S.apply_shared_mem(Q, "alizad")
    assert S.mem_drowning_depth(tr, A) == pytest.approx(P2["mem_D_zero_biomass_high"] * 0.3)


def test_oil_toxicity_forcing_hook_overrides_hill_factor_and_default_unchanged():
    n = 3
    st = S.init_state(np.full(n, 0.1), np.ones(n), np.full(n, 40.0), tidal_range_m=0.3, P=P1)
    fo = {"rslr_mm_yr": np.zeros(n), "tidal_range_m": np.full(n, 0.3), "power_onshore_w_m": np.zeros(n)}
    _, d0 = S.step(st, fo, P1)
    assert np.allclose(d0["tox"], S.oil_toxicity_factor(np.full(n, 40.0), P1))
    _, d1 = S.step(st, {**fo, "oil_toxicity_factor": np.array([1.0, 0.5, 0.0])}, P1)
    assert d1["tox"].tolist() == [1.0, 0.5, 0.0]
    _, d2 = S.step(st, {**fo, "oil_toxicity_factor": np.zeros(n)}, P1, {"oil_to_veg": False})
    assert np.all(d2["tox"] == 1.0)


def test_hydrology_depth_definitions_and_fallbacks():
    import v8_3_x_pm4 as X4
    inp = pd.DataFrame({"site": ["a", "b", "c", "d"], "mn_tidal_range_m": 0.3, "mhw_navd88_m": 0.2, "elev_median_m": [-0.3, -0.3, -0.3, np.nan],
                        "wlm_gs_mean_t": [0.1, np.nan, np.nan, np.nan], "flood_gs_pct_t": [50.0, 50.0, np.nan, np.nan]})
    site_elev = pd.DataFrame({"site": ["a", "b", "c", "d"], "elev_land_median_m": [np.nan, np.nan, 0.05, np.nan], "n_land_px": [0, 0, 900, 0]})
    D, src = X4.veg_depth(inp, site_elev, "hyd")
    assert D[0] == pytest.approx(0.1 + 0.15) and src[0] == "wlm"
    assert D[1] == pytest.approx(0.15 * (1 - np.cos(np.pi * 0.5))) and src[1] == "flood"           # p = 0.5 -> D = TR/2
    assert D[2] == pytest.approx(0.2 - 0.05) and src[2] == "land"
    assert np.isnan(D[3]) and src[3] == "none"
    p, hmax = S.flood_stats(np.array([D[1]]), 0.3)
    assert p[0] == pytest.approx(0.5)                          # the inversion is the simulator's own flood_stats inverted
    Dp, sp = X4.veg_depth(inp, site_elev, "proxy")
    assert Dp[0] == pytest.approx(0.5) and np.isnan(Dp[3])


BUILT = ROOT / "data/external/v8_3_pm4_inputs"


@pytest.mark.skipif(not (BUILT / "cell_land_elevation.csv.gz").exists(), reason="inputs not built")
def test_built_land_elevation_table():
    e = pd.read_csv(BUILT / "cell_land_elevation.csv.gz", dtype={"cell": str})
    assert len(e) == 30102 and not e.duplicated(["cell", "basin"]).any()
    assert (e.n_land_px <= e.n_valid_px).all() and (e.n_valid_px <= 10000).all()
    ok = e.n_land_px >= I4.MIN_LAND_PX
    assert e.loc[ok, "elev_land_median_m"].notna().all() and e.loc[ok, "elev_land_median_m"].between(-5, 10).mean() > 0.99
    assert ok.mean() > 0.5


@pytest.mark.skipif(not (BUILT / "cell_gated_wave_power.csv.gz").exists(), reason="inputs not built")
def test_built_gated_power_invariants():
    g = pd.read_csv(BUILT / "cell_gated_wave_power.csv.gz", dtype={"cell": str})
    h = g.dropna(subset=["p_onshore_gated_w_m", "p_onshore_ungated_hourly_w_m"])
    assert (h.p_onshore_gated_w_m <= h.p_onshore_ungated_hourly_w_m + 1e-6).all()
    assert g.flooded_hours_frac.between(0, 1).all() and g.p_onshore_gated_w_m.dropna().ge(0).all()
    assert set(g.window) == {"w2010_2025", "w2010_2014"}
    assert g.groupby("window").size().nunique() == 1


RES = ROOT / "results/v8_3_experiments/x_pm4"


@pytest.mark.skipif(not (RES / "summary.json").exists(), reason="X-PM4 not run")
def test_built_results_consistent():
    s = json.loads((RES / "summary.json").read_text())
    assert s["DEVIATIONS"] and s["param_sha256"]["v8_3_pm_params/parameters.csv"].startswith("f601400f")
    assert s["param_sha256"]["v8_3_pm2_params/parameters.csv"].startswith("ae8fc747")
    if s.get("stage") == "complete":
        assert all(v["max_abs_diff"] < 1e-4 for k, v in s["reproduction_of_PM_L"].items() if "max_abs_diff" in v)
        lead = pd.read_csv(RES / "erosion_leaderboard.csv")
        rec = pd.read_csv(RES / "independent_recompute.csv")
        main = lead[(lead.comparator.isna()) & (lead.variant.isin(rec.variant))]
        for r in main.itertuples():
            q = rec[(rec.endpoint == "erosion:" + r.dataset) & (rec.variant == r.variant)]
            assert len(q) == 1 and q.R2.iloc[0] == pytest.approx(r.R2, rel=1e-4, abs=1e-5)
