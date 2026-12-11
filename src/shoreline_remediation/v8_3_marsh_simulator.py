"""V8.3 X-PM1/X-PM3 coupled mechanistic marsh simulator (research experiment; NOT wired into the dashboard or run_decision()).

Per marsh unit (vectorised over cells, annual step) the state is
  D   depth of the platform below MHW (m; D = MHW - z, so dD/dt = RSLR - accretion),
  B   vegetation biomass (kg m-2, MEM units),
  C   sediment PAH concentration in the mixing layer (mg kg-1),
  f   land fraction of the unit (0..1),
  clk consecutive years with D > Dmax (drowning clock).

Processes (D17, docs/autonomous_v8_3/DECISION_LOG.md):
  accretion      dz = mineral (Krone-type, depth-capped) + organic (proportional to B / Bmax) ; RSLR from gauge trend.
  vegetation     B relaxes to B_eq(D) x salinity factor x oil-toxicity factor (Morris-type parabola, Dmin..Dmax).
  edge           retreat R = alpha/h * P_onshore * (1 + gamma (1 - B/Bmax)), land-fraction loss = R*L_edge/A_cell.
  drowning       if D > Dmax for >= N years the remaining interior converts to water at rate r.
  PAH            first-order biodegradation + burial dilution (dz/mixing depth) ; edge/drowning loss exports the sediment inventory.
Couplings (each can be switched off): oil_to_veg, veg_to_erosion, veg_to_accretion, burial, export, biodeg.
With C = 0 every oil coupling is inert.  No parameter is fitted to outcomes here.  Parameters come from CSV tables (name, value,
low, high, ...) whose sha256 can be pinned.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Mapping

import numpy as np
import pandas as pd

CELL_AREA_M2 = 100.0 * 100.0
COUPLINGS = ("oil_to_veg", "veg_to_erosion", "veg_to_accretion", "burial", "export", "biodeg")
DEFAULT_FLAGS = {k: True for k in COUPLINGS}
STATE_KEYS = ("D", "B", "C", "f", "clk")


# ------------------------------------------------------------------ parameters
def sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_params(paths, expected_sha256: Mapping[str, str] | None = None) -> tuple[dict, dict, dict]:
    """Merge parameter tables (later tables override earlier ones by name).  Returns (values, ranges, shas)."""
    vals, rng, shas = {}, {}, {}
    for p in paths:
        p = Path(p)
        sha = sha256_file(p)
        if expected_sha256 and p.name in expected_sha256 and expected_sha256[p.name] != sha:
            raise ValueError(f"parameter table {p.name} changed after freezing: {sha} != {expected_sha256[p.name]}")
        shas[p.name] = sha
        t = pd.read_csv(p)
        t["value"] = pd.to_numeric(t["value"], errors="coerce")       # text-only rows (definitions, notes) are skipped
        t["low"] = pd.to_numeric(t.get("low", np.nan), errors="coerce")
        t["high"] = pd.to_numeric(t.get("high", np.nan), errors="coerce")
        for r in t[t.value.notna()].itertuples():
            vals[r.name] = float(r.value)
            rng[r.name] = (float(r.low), float(r.high))
    return vals, rng, shas


def with_values(params: Mapping[str, float], **over) -> dict:
    out = dict(params)
    out.update(over)
    return out


# ------------------------------------------------------------------ elementary relations
def mem_dmax(tidal_range_m, P) -> np.ndarray:
    return P["mem_dmax_slope_per_tidal_range"] * np.asarray(tidal_range_m, float) + P["mem_dmax_offset_m"]


def mem_biomass(D, dmin, dmax, bmax) -> np.ndarray:
    """Morris-type parabola in depth D below MHW: zero at dmin and dmax, peak bmax at the midpoint, 0 outside."""
    D = np.asarray(D, float)
    dmax = np.maximum(np.asarray(dmax, float), dmin + 1e-6)
    x = (D - dmin) * (dmax - D) / (0.25 * (dmax - dmin) ** 2)
    return bmax * np.clip(x, 0.0, 1.0)


def flood_stats(D, tidal_range_m):
    """Sinusoidal tide of amplitude TR/2 about MSL = MHW - TR/2.  Returns (flooded fraction p, max flood depth h_max)."""
    amp = np.maximum(np.asarray(tidal_range_m, float) / 2.0, 1e-6)
    zr = amp - np.asarray(D, float)                      # platform relative to MSL (MHW - MSL = TR/2)
    s = np.clip(zr / amp, -1.0, 1.0)
    p = np.arccos(s) / np.pi
    hmax = np.maximum(amp - zr, 0.0)
    return p, hmax


def mineral_accretion(D, tidal_range_m, P) -> np.ndarray:
    """Krone-type: deposition per tide = SSC * min(ws * t_flooded, h_max); annual = cycles * per-tide / bulk density (m yr-1)."""
    p, hmax = flood_stats(D, tidal_range_m)
    ssc = P["ssc_mg_l"] / 1000.0                          # kg m-3
    ws = P["settling_velocity_mm_s"] / 1000.0             # m s-1
    per_tide = ssc * np.minimum(ws * p * P["tide_period_s"], hmax)   # kg m-2
    return P["tide_cycles_per_yr"] * per_tide / P["dry_bulk_density_kg_m3"]


def organic_accretion(B, P, veg_coupled=True) -> np.ndarray:
    if not veg_coupled:                                   # accretion at the reference (full-biomass) organic rate
        return np.full_like(np.asarray(B, float), P["org_accretion_m_yr_at_bmax"])
    return P["org_accretion_m_yr_at_bmax"] * np.clip(np.asarray(B, float) / P["mem_bmax_kg_m2"], 0.0, 1.0)


def oil_toxicity_factor(C, P) -> np.ndarray:
    """Dose-response multiplier on equilibrium biomass: 1 at C = 0, 0.5 at EC50 (Hill)."""
    C = np.maximum(np.asarray(C, float), 0.0)
    return 1.0 / (1.0 + (C / P["oil_ec50_mg_kg"]) ** P["oil_hill_n"])


def salinity_factor(S, P) -> np.ndarray:
    return 1.0 / (1.0 + (np.maximum(np.asarray(S, float), 0.0) / P["salinity_s50_ppt"]) ** 2)


def erodibility_multiplier(B, P, veg_coupled=True) -> np.ndarray:
    if not veg_coupled:
        return np.ones_like(np.asarray(B, float))
    return 1.0 + P["erodibility_gamma"] * (1.0 - np.clip(np.asarray(B, float) / P["mem_bmax_kg_m2"], 0.0, 1.0))


def edge_retreat_m_yr(power_onshore_w_m, B, P, veg_coupled=True) -> np.ndarray:
    """Marani et al. 2011 linear law R = (alpha / h) * P_i, times the vegetation erodibility multiplier."""
    base = P["alpha_marani_m2_yr_per_w_m"] / P["scarp_height_m"] * np.maximum(np.asarray(power_onshore_w_m, float), 0.0)
    base = base + P.get("edge_intercept_m_yr", 0.0)      # X-PM4 hook (empirical regression laws R = a + b P); absent = PM-L (0)
    return base * erodibility_multiplier(B, P, veg_coupled)


# ------------------------------------------------------------------ one annual step
def mem_alizad(D, tidal_range_m, P) -> np.ndarray:
    """Alizad et al. 2016 form of the MEM parabola in RELATIVE depth Dr = D / (MHW - MLW) (MHW - MLW taken as the mean
    tidal range): B = a Dr + b Dr^2 + c (g m-2), clipped at 0; returned in kg m-2.  Used when P['use_alizad'] == 1."""
    dr = np.asarray(D, float) / np.maximum(np.asarray(tidal_range_m, float), 1e-6)
    return np.maximum(P["mem_a"] * dr + P["mem_b"] * dr ** 2 + P["mem_c"], 0.0) / 1000.0


def mem_equilibrium(D, tidal_range_m, P) -> np.ndarray:
    """Equilibrium biomass (kg m-2) of the MEM selected by P['use_alizad'] (0 = Morris-type window Dmin..Dmax, the PM-L erosion
    parameterisation; 1 = Alizad relative-depth parabola, the PM-L vegetation parameterisation)."""
    if P.get("use_alizad", 0.0) == 1.0:
        return mem_alizad(D, tidal_range_m, P)
    return mem_biomass(D, P["mem_dmin_m_below_mhw"], mem_dmax(tidal_range_m, P), P["mem_bmax_kg_m2"])


def mem_drowning_depth(tidal_range_m, P) -> np.ndarray:
    """Depth below MHW (m) of the zero-biomass lower limit of the selected MEM (drowning clock threshold)."""
    if P.get("use_alizad", 0.0) == 1.0 and "mem_D_zero_biomass_high" in P and P.get("shared_mem_drowning", 0.0) == 1.0:
        return P["mem_D_zero_biomass_high"] * np.asarray(tidal_range_m, float)
    return mem_dmax(tidal_range_m, P)


def apply_shared_mem(P: Mapping[str, float], mem: str) -> dict:
    """ONE switch for the MEM parameterisation used by BOTH erosion and vegetation (X-PM4).  mem = 'window' returns P unchanged
    (PM-L erosion: Morris-type window, linear relaxation); mem = 'alizad' sets the Alizad parabola in relative depth, its Bmax and
    drowning depth, logistic regrowth (Zengel 2022 rate) and the shared organic share, i.e. exactly the parameterisation the PM-L
    vegetation/PAH runs used.  The default (never calling this function) is the unchanged PM-L behaviour."""
    out = dict(P)
    if mem == "window":
        return out
    if mem != "alizad":
        raise ValueError(f"unknown MEM parameterisation {mem!r}")
    for k in ("mem_a", "mem_b", "mem_c", "mem_Bmax", "mem_D_zero_biomass_high", "regrowth_rate_logistic_spartina_alterniflora"):
        if k not in out:
            raise KeyError(f"shared MEM needs parameter {k!r} (load the PM2 parameter table)")
    out.update(use_alizad=1.0, use_logistic=1.0, shared_mem_drowning=1.0, mem_bmax_kg_m2=out["mem_Bmax"] / 1000.0,
               organic_share_of_accretion=out.get("organic_share_of_accretion", 0.4))
    return out


def logistic_relax(B, beq, r, dt) -> np.ndarray:
    """Exact logistic growth of B toward beq over dt (rate r, yr-1); B decays as exp(-r dt) where beq <= 0."""
    B = np.asarray(B, float)
    beq = np.asarray(beq, float)
    grow = np.exp(r * dt)
    with np.errstate(divide="ignore", invalid="ignore"):
        up = beq * B * grow / (beq + B * (grow - 1.0))
    return np.where(beq > 0, np.where(B > 0, up, 0.0), B * np.exp(-r * dt))


def step(state: Mapping[str, np.ndarray], forcing: Mapping[str, np.ndarray], P: Mapping[str, float],
         flags: Mapping[str, bool] | None = None, dt: float = 1.0) -> tuple[dict, dict]:
    """Advance dt years (default one year; dt < 1 for PAH/vegetation runs).  forcing: rslr_mm_yr, tidal_range_m, power_onshore_w_m, salinity_ppt (optional).  Returns (state, diag)."""
    fl = dict(DEFAULT_FLAGS)
    if flags:
        fl.update(flags)
    D, B, C, f, clk = (np.asarray(state[k], float) for k in STATE_KEYS)
    tr = np.asarray(forcing["tidal_range_m"], float)
    sal = np.asarray(forcing.get("salinity_ppt", P["salinity_default_ppt"]), float)
    rslr = np.asarray(forcing["rslr_mm_yr"], float) / 1000.0
    pw = np.asarray(forcing["power_onshore_w_m"], float)

    dmax = mem_drowning_depth(tr, P)
    # accretion (uses the start-of-year state)
    d_min = mineral_accretion(D, tr, P)
    d_org = organic_accretion(B, P, fl["veg_to_accretion"])
    dz = d_min + d_org
    if "accretion_ref_m_yr" in forcing:      # observed/literature accretion (PAH burial runs): organic share follows B
        phi = P.get("organic_share_of_accretion", 0.4)
        bratio = np.clip(B / P["mem_bmax_kg_m2"], 0.0, 1.0) if fl["veg_to_accretion"] else 1.0
        dz = np.asarray(forcing["accretion_ref_m_yr"], float) * ((1.0 - phi) + phi * bratio)
        d_min, d_org = dz * (1.0 - phi), dz * phi
    D_new = D + dt * (rslr - dz)

    # vegetation
    if P.get("use_alizad", 0.0) == 1.0:
        beq = mem_alizad(D, tr, P)
    else:
        beq = mem_biomass(D, P["mem_dmin_m_below_mhw"], dmax, P["mem_bmax_kg_m2"])
    if "beq_multiplier" in forcing:                # X-PM4 hook: externally supplied boundary mask (e.g. CPRA ICM depth limit)
        beq = beq * np.asarray(forcing["beq_multiplier"], float)
    beq = beq * (np.asarray(forcing["salinity_factor"], float) if "salinity_factor" in forcing else salinity_factor(sal, P))
    if not fl["oil_to_veg"]:
        tox = np.ones_like(beq)
    elif "oil_peak_reduction" in forcing:       # X-PM4 hook: SCAT-class peak reduction, relaxing with the remaining oil C / C_ref
        red = np.asarray(forcing["oil_peak_reduction"], float)
        cref = np.maximum(np.asarray(forcing["oil_c_ref"], float), 1e-12)
        tox = 1.0 - red * np.clip(C / cref, 0.0, 1.0) * np.ones_like(beq)
    elif "oil_toxicity_factor" in forcing:      # X-PM4 hook: externally supplied dose-class factor (replaces the PAH-EC50 Hill factor)
        tox = np.asarray(forcing["oil_toxicity_factor"], float) * np.ones_like(beq)
    else:
        tox = oil_toxicity_factor(C, P)
    if P.get("use_logistic", 0.0) == 1.0:
        B_new = np.maximum(logistic_relax(B, beq * tox, P["regrowth_rate_logistic_spartina_alterniflora"], dt), 0.0)
    else:
        B_new = np.maximum(B + dt * P["biomass_relax_per_yr"] * (beq * tox - B), 0.0)

    # land: edge retreat then interior drowning
    R = edge_retreat_m_yr(pw, B, P, fl["veg_to_erosion"])
    loss_edge = np.minimum(dt * R * P["edge_length_per_cell_m"] / CELL_AREA_M2, f)
    f1 = f - loss_edge
    drowned = D > dmax
    clk_new = np.where(drowned, clk + dt, 0.0)
    active = clk_new >= P["drown_persistence_yr"]
    loss_drown = np.where(active, (1.0 - (1.0 - P["drown_rate_per_yr"]) ** dt) * f1, 0.0)
    f_new = f1 - loss_drown

    # PAH (concentration in the mixing layer; inventory M = C * rho * delta per land area)
    delta = P["pah_mix_depth_m"]
    k_bio = forcing.get("pah_k_bio_per_yr", P["pah_k_bio_per_yr"]) if fl["biodeg"] else 0.0
    b_rate = np.where(fl["burial"], dz / delta, 0.0)
    C1 = C * np.exp(-(k_bio + b_rate) * dt)
    rho = P["dry_bulk_density_kg_m3"]
    M0 = C * rho * delta                                  # mg m-2 of land
    M1 = C1 * rho * delta
    lost = (M0 - M1) * f * CELL_AREA_M2                   # mg removed by decay + burial in this cell
    tot = k_bio + b_rate
    with np.errstate(divide="ignore", invalid="ignore"):
        share_decay = np.where(tot > 0, k_bio / tot, 0.0)
    decay_mg = lost * share_decay
    burial_mg = lost - decay_mg
    # Edge/drowning loss exports the oiled sediment of the lost land.  C is intensive, so export does not change the
    # concentration of the remaining sediment; the 'export' flag only controls whether the exported mass is reported.
    export_mg = M1 * (f - f_new) * CELL_AREA_M2 if fl["export"] else np.zeros_like(f)
    inv_new = M1 * f_new * CELL_AREA_M2
    new = {"D": D_new, "B": B_new, "C": C1, "f": f_new, "clk": clk_new}
    diag = {"dz_mineral": d_min, "dz_organic": d_org, "dz": dz, "retreat_m_yr": R, "loss_edge": loss_edge,
            "loss_drown": loss_drown, "beq": beq, "tox": tox, "dmax": dmax, "decay_mg": decay_mg, "burial_mg": burial_mg,
            "export_mg": export_mg, "inventory_start_mg": M0 * f * CELL_AREA_M2, "inventory_end_mg": inv_new}
    return new, diag


def init_state(D0, f0, C0=0.0, B0=None, tidal_range_m=None, P=None, salinity_ppt=None) -> dict:
    """Initial state from observations: D0 (MHW - elevation), f0 (2010 NAIP land fraction), C0 (oil class -> mg/kg).
    B0 defaults to the MEM equilibrium at D0 (unoiled, salinity-stressed if given)."""
    D0 = np.asarray(D0, float)
    f0 = np.asarray(f0, float)
    C0 = np.broadcast_to(np.asarray(C0, float), D0.shape).copy()
    if B0 is None:
        B0 = mem_equilibrium(D0, tidal_range_m, P)
        if salinity_ppt is not None:
            B0 = B0 * salinity_factor(salinity_ppt, P)
    return {"D": D0, "B": np.broadcast_to(np.asarray(B0, float), D0.shape).copy(), "C": C0, "f": f0.copy(),
            "clk": np.zeros_like(D0)}


def simulate(state0, forcing, P, n_years: int, flags=None, keep_trajectory=False, dt: float = 1.0):
    """Run n_years annual steps (constant forcing).  Returns (final_state, totals dict[, trajectory list])."""
    st = {k: np.asarray(v, float).copy() for k, v in state0.items()}
    tot = {k: np.zeros_like(st["f"]) for k in ("loss_edge", "loss_drown", "decay_mg", "burial_mg", "export_mg")}
    traj = [st] if keep_trajectory else None
    for _ in range(int(round(n_years / dt))):
        st, dg = step(st, forcing, P, flags, dt)
        for k in tot:
            tot[k] = tot[k] + dg[k]
        if keep_trajectory:
            traj.append(st)
    tot["f_start"] = np.asarray(state0["f"], float)
    return (st, tot, traj) if keep_trajectory else (st, tot)


def predicted_rate_m_yr(f_start, f_end, years) -> np.ndarray:
    """Land-fraction loss per year x 100 = retreat rate in m/yr for a 100 m cell (the unit of P-BENCH / LT / T3 targets)."""
    return (np.asarray(f_start, float) - np.asarray(f_end, float)) * 100.0 / float(years)
