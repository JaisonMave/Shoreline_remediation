"""Unit tests of the V8.3 coupled marsh simulator (science logic only; no observation is read)."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from shoreline_remediation import v8_3_marsh_simulator as S  # noqa: E402

PM = ROOT / "data" / "external" / "v8_3_pm_params"
P, RNG, SHAS = S.load_params([PM / "parameters.csv"])
FROZEN = {"parameters.csv": "f601400f1b5994e91e93776c21bef6e742940684e76560f4b0cedc494786e495"}


def forcing(n, rslr=6.0, tr=0.3, pw=3.0):
    return {"rslr_mm_yr": np.full(n, rslr), "tidal_range_m": np.full(n, tr), "power_onshore_w_m": np.full(n, pw)}


def test_params_frozen_hash():
    S.load_params([PM / "parameters.csv"], FROZEN)
    with pytest.raises(ValueError):
        S.load_params([PM / "parameters.csv"], {"parameters.csv": "0" * 64})


def test_marani_alpha_value():
    assert P["alpha_marani_m2_yr_per_w_m"] == 0.0364


def test_elevation_balance():
    st = S.init_state(np.array([0.05, 0.1]), np.array([0.5, 0.5]), 0.0, tidal_range_m=0.3, P=P)
    fo = forcing(2)
    new, dg = S.step(st, fo, P)
    assert np.allclose(new["D"], st["D"] + fo["rslr_mm_yr"] / 1000 - dg["dz_mineral"] - dg["dz_organic"])


def test_zero_forcing_steady_state():
    Q = S.with_values(P, org_accretion_m_yr_at_bmax=0.0, ssc_mg_l=0.0)
    st = S.init_state(np.full(3, 0.05), np.full(3, 0.6), 0.0, tidal_range_m=0.4, P=Q)
    fo = forcing(3, rslr=0.0, tr=0.4, pw=0.0)
    s2, _ = S.simulate(st, fo, Q, 20)
    for k in ("D", "f", "C"):
        assert np.allclose(s2[k], st[k])
    assert np.allclose(s2["B"], st["B"])          # B started at equilibrium


def test_monotone_in_wave_power_and_rslr():
    """Loss is monotone in wave power (default parameters) and in RSLR (accretion switched off and vegetation-erosion
    coupling off, so deeper flooding can only drown more).  With default accretion the MEM parabola is two-sided: where the
    platform builds above the biomass optimum, B falls and slow RSLR can give MORE edge loss (documented property)."""
    n = 50
    pw = np.linspace(0, 30, n)
    st = S.init_state(np.full(n, 0.12), np.full(n, 0.6), 0.0, tidal_range_m=0.4, P=P)
    s2, _ = S.simulate(st, {"rslr_mm_yr": np.full(n, 6.0), "tidal_range_m": np.full(n, 0.4), "power_onshore_w_m": pw}, P, 15)
    assert np.all(np.diff(st["f"] - s2["f"]) >= -1e-12)
    Q = S.with_values(P, ssc_mg_l=0.0, org_accretion_m_yr_at_bmax=0.0)
    loss = []
    for r in (3.0, 9.0, 15.0, 30.0):
        s3, _ = S.simulate(st, {"rslr_mm_yr": np.full(n, r), "tidal_range_m": np.full(n, 0.4), "power_onshore_w_m": np.full(n, 3.0)},
                           Q, 15, flags={"veg_to_erosion": False})
        loss.append(st["f"] - s3["f"])
    for a_, b_ in zip(loss[:-1], loss[1:]):
        assert np.all(b_ >= a_ - 1e-12)
    assert np.all(loss[-1] > loss[0])


def test_vectorised_equals_scalar_loop():
    rng = np.random.default_rng(1)
    n = 8
    D0, f0, C0 = rng.uniform(-0.05, 0.2, n), rng.uniform(0.2, 0.9, n), rng.choice([0.0, 20.0, 100.0], n)
    fo = {"rslr_mm_yr": rng.uniform(4, 10, n), "tidal_range_m": rng.uniform(0.2, 0.4, n), "power_onshore_w_m": rng.uniform(0, 20, n)}
    st = S.init_state(D0, f0, C0, tidal_range_m=fo["tidal_range_m"], P=P)
    vec, _ = S.simulate(st, fo, P, 12)
    for i in range(n):
        si = {k: v[i:i + 1] for k, v in st.items()}
        fi = {k: v[i:i + 1] for k, v in fo.items()}
        r, _ = S.simulate(si, fi, P, 12)
        for k in S.STATE_KEYS:
            assert np.allclose(r[k][0], vec[k][i])


def test_pah_mass_balance():
    st = S.init_state(np.array([0.05, 0.12]), np.array([0.7, 0.7]), np.array([100.0, 50.0]), tidal_range_m=0.35, P=P)
    new, dg = S.step(st, forcing(2, pw=10.0, tr=0.35), P)
    assert np.allclose(dg["inventory_start_mg"], dg["inventory_end_mg"] + dg["decay_mg"] + dg["burial_mg"] + dg["export_mg"], rtol=1e-9)


def test_oil_zero_switches_couplings_off():
    n = 6
    D0, f0 = np.linspace(0.0, 0.2, n), np.full(n, 0.6)
    fo = forcing(n, pw=8.0, tr=0.35)
    st = S.init_state(D0, f0, 0.0, tidal_range_m=0.35, P=P)
    ref, _ = S.simulate(st, fo, P, 10, flags={c: True for c in S.COUPLINGS})
    off, _ = S.simulate(st, fo, P, 10, flags={"oil_to_veg": False, "burial": False, "export": False, "biodeg": False})
    for k in S.STATE_KEYS:
        assert np.allclose(ref[k], off[k])
    assert np.all(ref["C"] == 0.0)


def test_oil_reduces_biomass_and_raises_loss():
    n = 4
    fo = forcing(n, pw=8.0, tr=0.35)
    D0 = np.full(n, 0.1)
    clean = S.init_state(D0, np.full(n, 0.6), 0.0, tidal_range_m=0.35, P=P)
    oiled = S.init_state(D0, np.full(n, 0.6), 200.0, B0=clean["B"], tidal_range_m=0.35, P=P)
    a, _ = S.simulate(clean, fo, P, 5)
    b, _ = S.simulate(oiled, fo, P, 5)
    assert np.all(b["B"] <= a["B"] + 1e-12) and np.all(b["f"] <= a["f"] + 1e-12)


def test_vegetation_coupling_gamma_zero_and_flag_agree():
    n = 3
    fo = forcing(n, pw=8.0, tr=0.35)
    st = S.init_state(np.full(n, 0.1), np.full(n, 0.6), 50.0, tidal_range_m=0.35, P=P)
    a, _ = S.simulate(st, fo, S.with_values(P, erodibility_gamma=0.0), 8)
    b, _ = S.simulate(st, fo, P, 8, flags={"veg_to_erosion": False})
    assert np.allclose(a["f"], b["f"])


def test_drowning_requires_persistence_and_land_fraction_bounds():
    Q = S.with_values(P, drown_persistence_yr=3.0, drown_rate_per_yr=0.1)
    dmax = S.mem_dmax(0.3, Q)
    st = S.init_state(np.array([float(dmax) + 0.05]), np.array([0.8]), 0.0, tidal_range_m=0.3, P=Q)
    fo = forcing(1, pw=0.0, rslr=20.0, tr=0.3)
    s2, _ = S.simulate(st, fo, Q, 2)
    assert s2["f"][0] == pytest.approx(0.8)
    s3, _ = S.simulate(st, fo, Q, 6)
    assert 0.0 <= s3["f"][0] < 0.8


def test_mem_parabola_shape():
    D = np.array([-0.1, 0.0, 0.05, 0.1, 0.5])
    b = S.mem_biomass(D, 0.0, 0.1, 1.0)
    assert b[0] == 0 and b[1] == 0 and b[2] == pytest.approx(1.0) and b[3] == 0 and b[4] == 0


def test_predicted_rate_units():
    assert S.predicted_rate_m_yr(0.5, 0.4, 5) == pytest.approx(2.0)   # 0.02/yr x 100 m = 2 m/yr


def test_logistic_relax_limits():
    assert S.logistic_relax(np.array([0.5]), np.array([1.0]), 1.0, 0.0)[0] == pytest.approx(0.5)
    assert 0.5 < S.logistic_relax(np.array([0.5]), np.array([1.0]), 1.0, 5.0)[0] <= 1.0
    assert S.logistic_relax(np.array([0.5]), np.array([0.0]), 1.0, 1.0)[0] == pytest.approx(0.5 * np.exp(-1.0))
    assert S.logistic_relax(np.array([0.0]), np.array([1.0]), 1.0, 1.0)[0] == 0.0


def test_alizad_mem_zero_outside_roots_and_peak():
    Q = S.with_values(P, mem_a=1000.0, mem_b=-3718.0, mem_c=1021.0)
    tr = 0.3
    peak = float(S.mem_alizad(0.13448 * tr, tr, Q))
    assert peak == pytest.approx(1.088, abs=0.01)
    assert float(S.mem_alizad(-0.5 * tr, tr, Q)) == 0.0 and float(S.mem_alizad(0.8 * tr, tr, Q)) == 0.0


def test_dt_scaling_of_pah_decay_and_oil_off():
    st = S.init_state(np.array([0.05]), np.array([0.5]), np.array([10.0]), tidal_range_m=0.3, P=P)
    fo = forcing(1, rslr=0.0, tr=0.3, pw=0.0)
    one, _ = S.simulate(st, fo, P, 1, dt=1.0)
    ten, _ = S.simulate(st, fo, P, 1, dt=0.1)
    assert one["C"][0] == pytest.approx(ten["C"][0], rel=0.02)   # exponential decay composes exactly (accretion nearly constant)
