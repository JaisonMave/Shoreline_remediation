"""Cross-shore advection-dispersion-reaction (ADR) model of stranded oil on beaches and marshes.

Framework: the reactive-transport formulation used for oiled beaches (first-order / Monod kinetics with
oxygen and nutrient limitation; Geng et al. 2021, Curr. Opin. Chem. Eng. 35:100751, and the BIOB family,
Geng and Boufadel) with a linear retardation term for oil retained by marsh vegetation and soil. It replaces the
earlier DHI open-water structure, which describes slicks on the sea surface rather than oil in sediment.

Every parameter is listed in PARAMETER_TABLE as SOURCED (value taken from a document read for this project)
or ASSUMED (a screening placeholder that must be calibrated to SCAT observations).
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
from scipy.integrate import solve_ivp

MODEL_VERSION = "adr_shoreline_transport_v1_1"  # v1_1: mass-conserving dispersion
N_CELLS = 40
DX_M = 1.0
SEGMENT_LENGTH_M = 100.0
OIL_DENSITY = 900.0
THICK_OIL_MM = 10.0  # Michel et al. 2013: marsh endpoint "no thick (>1 cm) oil on the marsh platform"
TREATMENT_DAYS = 60.0
MARSH_TYPES = {"marsh", "mudflat", "peat", "tundra"}
HARD_TYPES = {"bedrock", "boulder"}

PARAMETER_TABLE = [
    ("Biodegradation form", "first-order with multiplicative Monod O2 and N terms", "SOURCED", "Geng et al. 2021 (supplied): first-order, instantaneous and Monod kinetics; multiplicative Monod most common"),
    ("Oxygen limit for efficient degradation", "> 1.5 mg/L in situ (0.1 mg/L lab minimum)", "SOURCED", "Geng et al. 2021, 'Environmental conditions'"),
    ("Nitrogen half-saturation K_N", "0.1 - 1.0 mg/L (0.5 used)", "SOURCED", "Geng et al. 2021, nutrient limitation paragraph"),
    ("Marsh oil spreading distance", "10 - 15 m from the marsh edge", "SOURCED", "Michel et al. 2013, Discussion"),
    ("Marsh platform oil thickness (heavy oiling)", "2 - 3 cm", "SOURCED", "Michel et al. 2013, Discussion"),
    ("Marsh tidal range", "about 0.5 m", "SOURCED", "Michel et al. 2013, Discussion"),
    ("Marsh endpoint: no thick oil", "10 mm threshold", "SOURCED", "Michel et al. 2013, Results (no flushable oil, no sheen, no >1 cm oil)"),
    ("Surface oil definition", "oil on the surface down to 5 cm depth", "SOURCED", "NOAA Shoreline Assessment Manual (supplied), Appendix I"),
    ("Retardation factor R by zone", "1.0 - 8.0", "ASSUMED", "Linear-equilibrium retention form; magnitudes unpublished for marsh oil - calibrate"),
    ("Effective dispersion D by zone", "0.1 - 5.0 m2/day", "ASSUMED", "Order-of-magnitude tidal/swash mixing - calibrate"),
    ("Oxygen by zone", "marsh platform 0.5, beach 3-8 mg/L", "ASSUMED", "Chosen consistent with the 1.5 mg/L threshold and anoxic marsh soils - calibrate"),
    ("Oxygen half-saturation K_O", "1.0 mg/L", "ASSUMED", "Not given numerically in the supplied review"),
    ("Biodegradation base rate", "0.01 /day labile, 0.0005 /day recalcitrant at 20 C", "ASSUMED", "Screening values - calibrate"),
    ("Temperature factor Q10", "2.0", "ASSUMED", "Common biokinetic convention"),
    ("Evaporation rate by oil category", "0.01 - 0.10 /day", "ASSUMED", "Screening values - calibrate"),
    ("Labile oil fraction by category", "0.25 - 0.80", "ASSUMED", "Screening values - calibrate to oil assay"),
    ("Infiltration rate by zone", "0 - 0.02 /day", "ASSUMED", "Low in marsh (Michel: little penetration), higher in permeable sand - calibrate"),
    ("Treatment removal rates", "see TREATMENT_PARAMETERS in process_model", "ASSUMED", "Engineering placeholders; NOAA gives applicability, not rate constants"),
    ("Treatment duration", "60 days", "ASSUMED", "Operational placeholder"),
]


def _zone_arrays(scenario) -> dict[str, np.ndarray]:
    n = N_CELLS
    shore = scenario.shoreline_type
    index = np.arange(n)
    R, D, oxygen, nutrient, k_inf, v_out = (np.ones(n) for _ in range(6))
    if shore in MARSH_TYPES:
        zones = [(index < 3, 1.5, 2.0, 4.0, 0.5, 0.002, 0.05), ((index >= 3) & (index < 18), 8.0, 0.3, 0.5, 0.3, 0.0005, 0.0),
                 (index >= 18, 6.0, 0.1, 1.0, 0.3, 0.001, 0.0)]
    elif shore in HARD_TYPES:
        zones = [(index < 15, 1.0, 3.0, 8.0, 0.5, 0.0, 0.8), (index >= 15, 1.2, 1.0, 8.0, 0.5, 0.0, 0.0)]
    else:
        zones = [(index < 10, 1.2, 5.0, 6.0, 0.5, 0.02, 0.5), ((index >= 10) & (index < 25), 1.5, 1.0, 3.0, 0.4, 0.015, 0.0),
                 (index >= 25, 2.0, 0.2, 4.0, 0.3, 0.01, 0.0)]
    for mask, r, d, o, nn, ki, vo in zones:
        R[mask], D[mask], oxygen[mask], nutrient[mask], k_inf[mask], v_out[mask] = r, d, o, nn, ki, vo
    wave = {"low": 0.6, "moderate": 1.0, "high": 1.6, "very_high": 2.0}.get(scenario.wave_exposure, 1.0)
    perm = {"low": 0.5, "moderate": 1.0, "high": 1.5}.get(scenario.substrate_permeability, 1.0)
    tide = {"low": 0.7, "moderate": 1.0, "high": 1.4}.get(scenario.tidal_range, 1.0)
    return dict(R=R, D=D * wave * tide, oxygen=oxygen, nutrient=nutrient, k_inf=k_inf * perm, v_out=v_out * wave)


# ASSUMED Gulf-coast seasonal set-points. Used only when season is passed; scenario.season stays ignored.
SEASON_TEMPERATURE_C = {"winter": 12.0, "spring": 20.0, "summer": 28.0, "fall": 22.0, "autumn": 22.0}
SURFACE_OIL_CM = 5.0  # NOAA Shoreline Assessment Manual, Appendix I
THICKNESS_REF_MM = 10.0  # ASSUMED: a 10 mm film keeps the screening surface-loss rates


def _initial_state(scenario, thickness_mm: float | None = None, labile_fraction: float | None = None,
                   band_m: float | None = None) -> tuple[np.ndarray, float, int, int]:
    labile = {"light": 0.80, "medium": 0.55, "heavy": 0.35, "solid": 0.25}[scenario.oil_category]
    if labile_fraction is not None:
        labile = float(labile_fraction)
    if band_m is None:
        band = int(round(np.clip(3 + scenario.oil_coverage / 100.0 * 12, 3, 15)))
    else:
        band = int(round(np.clip(band_m, 3, 15)))
    start = 0 if scenario.shoreline_type in MARSH_TYPES else (10 if scenario.shoreline_type not in HARD_TYPES else 0)
    stop = min(start + band, N_CELLS)
    thickness_m = max(scenario.oil_thickness if thickness_mm is None else thickness_mm, 0.1) / 1000.0
    surface = np.zeros(N_CELLS)
    surface[start:stop] = thickness_m * OIL_DENSITY * (scenario.oil_coverage / 100.0)
    state = np.concatenate([surface * labile, surface * (1 - labile), np.zeros(N_CELLS), np.zeros(N_CELLS)])
    return state, labile, start, stop


def _apply_penetration(state: np.ndarray, penetration_depth_cm: float | None) -> np.ndarray:
    """Move the below-5 cm share of the initial oil into the subsurface. None leaves the state unchanged."""
    if penetration_depth_cm is None or penetration_depth_cm <= SURFACE_OIL_CM:
        return state
    sub_frac = (float(penetration_depth_cm) - SURFACE_OIL_CM) / float(penetration_depth_cm)
    n = N_CELLS
    out = state.copy()
    out[2 * n:3 * n] += sub_frac * state[:n]
    out[3 * n:] += sub_frac * state[n:2 * n]
    out[:n] *= 1.0 - sub_frac
    out[n:2 * n] *= 1.0 - sub_frac
    return out


def simulate_transect(scenario, treatment: str = "no_cleanup", survey_days: list[int] | None = None,
                      return_profiles: bool = False, oil_thickness: float | None = None,
                      penetration_depth_cm: float | None = None, season: str | None = None,
                      parameter_overrides: dict | None = None, process_options: dict | None = None):
    """Default (process_options None): adr_shoreline_transport_v1_1, unchanged. Any dict, even an empty one, runs the
    opt-in v1_2 path with full sink accounting; see simulate_transect_v1_2."""
    if process_options is not None:
        return simulate_transect_v1_2(scenario, treatment, survey_days, return_profiles, oil_thickness,
                                      penetration_depth_cm, season, parameter_overrides, process_options)
    days = sorted(set(survey_days or [0, 7, 14, 30, 60, 90, 180, 365]))
    c = _coefficients(scenario, treatment, oil_thickness, penetration_depth_cm, season, parameter_overrides)
    state0, params, treatment_days, access = c["state0"], c["params"], c["treatment_days"], c["access"]
    surface_evap, k_bio_labile, k_bio_recalcitrant = c["surface_evap"], c["k_bio_labile"], c["k_bio_recalcitrant"]
    d_eff, k_inf, v_out, k_up = c["d_eff"], c["k_inf"], c["v_out"], c["k_up"]
    n = N_CELLS
    dispersion = _dispersion_operator(d_eff)

    def rhs(t: float, y: np.ndarray) -> np.ndarray:
        sl, sr, bl, br = y[:n], y[n:2 * n], y[2 * n:3 * n], y[3 * n:]
        treat = (params["surface_removal"] * access) if t <= treatment_days else 0.0
        treat_sub = (params["subsurface_removal"] * access) if t <= treatment_days else 0.0
        outflux_l = np.zeros(n)
        outflux_r = np.zeros(n)
        outflux_l[0] = v_out[0] * sl[0] / DX_M
        outflux_r[0] = v_out[0] * sr[0] / DX_M
        d_sl = dispersion(sl) - (surface_evap + k_inf + k_bio_labile + treat) * sl + k_up * bl - outflux_l
        d_sr = dispersion(sr) - (k_inf + k_bio_recalcitrant + treat) * sr + k_up * br - outflux_r
        d_bl = k_inf * sl - (k_bio_labile * 0.5 + k_up + treat_sub) * bl
        d_br = k_inf * sr - (k_bio_recalcitrant * 0.5 + k_up + treat_sub) * br
        return np.concatenate([d_sl, d_sr, d_bl, d_br])

    solution = solve_ivp(rhs, (0, max(days)), state0, t_eval=days, method="BDF", rtol=1e-6, atol=1e-9)
    initial_mass = float(state0.sum() * DX_M * SEGMENT_LENGTH_M)
    x_axis = (np.arange(n) + 0.5) * DX_M
    rows, profiles = [], []
    for column, day in enumerate(solution.t):
        y = np.clip(solution.y[:, column], 0.0, None)
        sl, sr, bl, br = y[:n], y[n:2 * n], y[2 * n:3 * n], y[3 * n:]
        row, surface = _summary_row(scenario, treatment, params, day, sl, sr, bl, br, initial_mass, x_axis,
                                    MODEL_VERSION, date.today())
        rows.append(row)
        profiles.append(surface / OIL_DENSITY * 1000.0)
    frame = pd.DataFrame(rows)
    if return_profiles:
        return frame, x_axis, np.array(profiles)
    return frame


def _dispersion_operator(d_eff: np.ndarray):
    # Dispersion is written in flux form so that it conserves mass. The earlier form, d_eff times a plain
    # Laplacian, is not conservative where d_eff changes between zones: with every sink switched off it raised
    # total oil mass by 49% in 30 days on a sand beach. Face values use the harmonic mean, the standard choice
    # for a coefficient that jumps between cells.
    d_face = 2.0 * d_eff[:-1] * d_eff[1:] / (d_eff[:-1] + d_eff[1:])

    def dispersion(field: np.ndarray) -> np.ndarray:
        flux = d_face * np.diff(field) / DX_M  # flux across each interior face; the two ends are no-flux
        return np.diff(flux, prepend=0.0, append=0.0) / DX_M

    return dispersion


def _summary_row(scenario, treatment: str, params: dict, day: float, sl, sr, bl, br, initial_mass: float,
                 x_axis: np.ndarray, version: str, day_zero: date) -> tuple[dict, np.ndarray]:
    platform = slice(3, 18) if scenario.shoreline_type in MARSH_TYPES else slice(0, N_CELLS)
    surface = sl + sr
    surface_kg = float(surface.sum() * DX_M * SEGMENT_LENGTH_M)
    subsurface_kg = float((bl + br).sum() * DX_M * SEGMENT_LENGTH_M)
    residual = surface_kg + subsurface_kg
    thickness_mm = surface / OIL_DENSITY * 1000.0 / max(scenario.oil_coverage / 100.0, 0.05)
    max_platform_mm = float(thickness_mm[platform].max())
    centroid = float((surface * x_axis).sum() / surface.sum()) if surface.sum() > 1e-12 else np.nan
    oil_reduction = max(0.0, 1.0 - residual / initial_mass) if initial_mass > 0 else 1.0
    penalty = params["disturbance"] * (1.6 if scenario.shoreline_type in MARSH_TYPES else 1.0) * np.exp(-day / 90.0)
    habitat = float(np.clip(0.7 * oil_reduction + 0.3 * (1.0 - penalty), 0.0, 1.0))
    surface_pct = 100.0 * surface_kg / initial_mass if initial_mass > 0 else 0.0
    if scenario.shoreline_type in MARSH_TYPES:
        meets = max_platform_mm <= THICK_OIL_MM and surface_pct <= 20.0
    else:
        meets = surface_pct <= 5.0  # proxy for the "<1% visible oil" beach endpoint (Michel et al. 2013)
    endpoint = "Meets cleanup endpoints" if (meets and day > 0) else "Continued monitoring required"
    row = {
        "survey_date": day_zero + timedelta(days=int(day)), "survey_day": int(day),
        "surface_oil_mass_kg": round(surface_kg, 3), "subsurface_oil_mass_kg": round(subsurface_kg, 3),
        "residual_oil_kg": round(residual, 3),
        "residual_oil_pct_of_initial": round(100.0 * residual / initial_mass, 2) if initial_mass > 0 else 0.0,
        "habitat_recovery_index": round(habitat, 3), "max_platform_thickness_mm": round(max_platform_mm, 2),
        "oil_centroid_m": round(centroid, 2) if centroid == centroid else np.nan,
        "endpoint_decision": endpoint, "continued_monitoring": not (meets and day > 0),
        "treatment_applied": treatment, "model_version": version,
    }
    return row, surface


def _coefficients(scenario, treatment: str, oil_thickness: float | None, penetration_depth_cm: float | None,
                  season: str | None, parameter_overrides: dict | None) -> dict:
    """Initial state and rate coefficients shared by v1_1 and v1_2 (the arithmetic of v1_1, unchanged)."""
    from src.shoreline_remediation.process_model import TREATMENT_PARAMETERS

    zones = _zone_arrays(scenario)
    ov = parameter_overrides or {}
    # Default path uses the screening literals below. Overrides are applied only when a draw is supplied,
    # so an omitted argument cannot change an existing trajectory.
    if ov:
        for key, field in (("R_scale", "R"), ("D_scale", "D"), ("oxygen_scale", "oxygen"),
                           ("k_inf_scale", "k_inf"), ("v_out_scale", "v_out")):
            if key in ov:
                zones[field] = zones[field] * float(ov[key])
    state0, _, start, stop = _initial_state(
        scenario, thickness_mm=oil_thickness, labile_fraction=ov.get("labile_fraction"), band_m=ov.get("band_m"))
    state0 = _apply_penetration(state0, penetration_depth_cm)
    params = TREATMENT_PARAMETERS.get(treatment, TREATMENT_PARAMETERS["no_cleanup"])
    access = {"good": 1.0, "moderate": 0.7, "restricted": 0.4}.get(scenario.accessibility, 0.7)
    if "treatment_scale" in ov:
        params = {k: (v * float(ov["treatment_scale"]) if k != "disturbance" else v) for k, v in params.items()}
    treatment_days = float(ov.get("treatment_duration_days", TREATMENT_DAYS))
    temperature_c = scenario.temperature_c if season is None else SEASON_TEMPERATURE_C[season.strip().lower()]
    if "temperature_c" in ov:
        temperature_c = float(ov["temperature_c"])
    q10 = float(ov.get("q10", 2.0))
    temperature_factor = q10 ** ((temperature_c - 20.0) / 10.0)
    evap = float(ov.get("evap", {"light": 0.10, "medium": 0.03, "heavy": 0.01, "solid": 0.005}[scenario.oil_category]))
    k_o, k_n = float(ov.get("k_o", 1.0)), float(ov.get("k_n", 0.5))
    monod = (zones["oxygen"] / (k_o + zones["oxygen"])) * (zones["nutrient"] / (k_n + zones["nutrient"]))
    k_bio_labile = float(ov.get("k_bio_labile", 0.01)) * temperature_factor * monod
    k_bio_recalcitrant = float(ov.get("k_bio_recalcitrant", 0.0005)) * temperature_factor * monod
    d_eff = zones["D"] / zones["R"]
    k_inf, v_out = zones["k_inf"], zones["v_out"]
    k_up = float(ov.get("k_up", 0.002))
    surface_evap = evap * (1.0 if scenario.shoreline_type not in MARSH_TYPES else 0.6)
    if oil_thickness is not None:
        # Thicker oil: a smaller fraction of the mass is at the air and oxygen interface.
        loss_scale = float(np.clip(THICKNESS_REF_MM / max(float(oil_thickness), 1.0), 0.2, 5.0))
        surface_evap = surface_evap * loss_scale
        k_bio_labile = k_bio_labile * loss_scale
    return {"state0": state0, "params": params, "treatment_days": treatment_days, "access": access,
            "surface_evap": surface_evap, "k_bio_labile": k_bio_labile, "k_bio_recalcitrant": k_bio_recalcitrant,
            "d_eff": d_eff, "k_inf": k_inf, "v_out": v_out, "k_up": k_up, "band": (start, stop),
            "temperature_c": temperature_c, "q10": q10}


# --------------------------------------------------------------------------------------------------------------
# adr_shoreline_transport_v1_2 (opt-in, experimental; V6 Session 4). Never used by the decision path.
# --------------------------------------------------------------------------------------------------------------
MODEL_VERSION_V1_2 = "adr_shoreline_transport_v1_2"
DAYS_PER_YEAR = 365.25
PROCESS_OPTION_KEYS = {
    "retreat_rate_m_per_yr",      # marsh-edge retreat; eroded oil leaves through the moving edge (marsh types only)
    "burial_rate_cm_per_yr",      # sediment accretion; moves surface oil below the 0-5 cm surface horizon
    "seasonal_start_date",        # calendar date of day 0; switches on seasonal temperature forcing
    "seasonal_amplitude_c",       # ASSUMED default 8.0 C half-range
    "seasonal_peak_day_of_year",  # ASSUMED default 201 (about 20 July)
    "seasonal_mean_c",            # default: the run temperature (scenario, season or override)
}
SEASONAL_DEFAULT_AMPLITUDE_C = 8.0
SEASONAL_DEFAULT_PEAK_DOY = 201.0


def validate_process_options(options: dict, shoreline_type: str) -> dict:
    """Return a normalised copy of the v1_2 options or raise ValueError."""
    unknown = set(options) - PROCESS_OPTION_KEYS
    if unknown:
        raise ValueError(f"unknown process_options keys: {sorted(unknown)}")
    out = {"retreat_rate_m_per_yr": float(options.get("retreat_rate_m_per_yr", 0.0)),
           "burial_rate_cm_per_yr": float(options.get("burial_rate_cm_per_yr", 0.0))}
    for key in ("retreat_rate_m_per_yr", "burial_rate_cm_per_yr"):
        if not np.isfinite(out[key]) or out[key] < 0.0:
            raise ValueError(f"{key} must be a finite non-negative number")
    if out["retreat_rate_m_per_yr"] > 0.0 and shoreline_type not in MARSH_TYPES:
        raise ValueError("retreat_rate_m_per_yr applies to marsh-type shorelines only")
    seasonal_keys = {"seasonal_amplitude_c", "seasonal_peak_day_of_year", "seasonal_mean_c"} & set(options)
    start = options.get("seasonal_start_date")
    if start is None:
        if seasonal_keys:
            raise ValueError(f"{sorted(seasonal_keys)} need seasonal_start_date")
        out["seasonal_start_date"] = None
        return out
    out["seasonal_start_date"] = date.fromisoformat(start) if isinstance(start, str) else start
    if not isinstance(out["seasonal_start_date"], date):
        raise ValueError("seasonal_start_date must be a date or an ISO date string")
    out["seasonal_amplitude_c"] = float(options.get("seasonal_amplitude_c", SEASONAL_DEFAULT_AMPLITUDE_C))
    out["seasonal_peak_day_of_year"] = float(options.get("seasonal_peak_day_of_year", SEASONAL_DEFAULT_PEAK_DOY))
    if not np.isfinite(out["seasonal_amplitude_c"]) or out["seasonal_amplitude_c"] < 0.0:
        raise ValueError("seasonal_amplitude_c must be a finite non-negative number")
    if not 1.0 <= out["seasonal_peak_day_of_year"] <= 366.0:
        raise ValueError("seasonal_peak_day_of_year must lie in [1, 366]")
    if "seasonal_mean_c" in options:
        out["seasonal_mean_c"] = float(options["seasonal_mean_c"])
    return out


def band_average(field: np.ndarray, lo_m: float, hi_m: float) -> float:
    """Mean of a per-cell field over [lo_m, hi_m) metres, weighting cells by fractional overlap."""
    edges = np.arange(len(field) + 1) * DX_M
    weights = np.clip(np.minimum(edges[1:], hi_m) - np.maximum(edges[:-1], lo_m), 0.0, None)
    total = weights.sum()
    return float((weights * field).sum() / total) if total > 0 else 0.0


def sampled_band_m(start_cell: int, stop_cell: int, retreat_m: float) -> tuple[float, float]:
    """Original oiled band in the moving-edge frame after retreat_m of erosion. A station whose band has been
    eroded away is read at the current edge (the next 0.5 m), as a field crew re-sampling the edge would."""
    lo = max(start_cell * DX_M - retreat_m, 0.0)
    hi = max(stop_cell * DX_M - retreat_m, lo + 0.5 * DX_M)
    return lo, hi


def simulate_transect_v1_2(scenario, treatment: str = "no_cleanup", survey_days: list[int] | None = None,
                           return_profiles: bool = False, oil_thickness: float | None = None,
                           penetration_depth_cm: float | None = None, season: str | None = None,
                           parameter_overrides: dict | None = None, process_options: dict | None = None):
    """v1_2: v1_1 plus opt-in marsh-edge erosion, sediment burial and seasonal temperature forcing, with every sink
    integrated as a state so that mass balance closes exactly.

    State: five per-cell pools (surface labile/recalcitrant, subsurface labile/recalcitrant, buried) plus five
    cumulative sinks (evaporated, biodegraded, exported, treatment-removed, eroded).
    Erosion: the grid is in the frame of the moving marsh edge. Retreat at r m/yr advects every pool toward cell 0 at
    u = r/365.25 m/day (first-order upwind, clean marsh enters at the landward boundary); the flux through cell 0 is
    eroded and leaves the transect. Zone properties stay attached to the edge.
    Burial: accretion a cm/yr moves surface oil out of the 0-5 cm surface horizon at k_b = (a/365.25)/5 per day into a
    buried pool. ASSUMED: buried oil is anoxic and isolated (no degradation, no upwelling) but is lost if eroded.
    Seasonal forcing: T(t) = mean + A*cos(2*pi*(doy(t) - peak)/365.25) scales both biodegradation rates by
    q10**((T(t) - T_run)/10); evaporation is not temperature-forced.
    Sampled-horizon observation: sampled_pah_0_2cm_kg_m2 is the mean recalcitrant surface density over the original
    oiled band in the edge frame (the PAH-bearing pool: DIVER PAH/hopane shows no decline in heavy marsh, so PAH loss
    is physical); sampled_pah_deeper_kg_m2 adds the recalcitrant subsurface pool.
    """
    opts = validate_process_options(dict(process_options or {}), scenario.shoreline_type)
    days = sorted(set(survey_days or [0, 7, 14, 30, 60, 90, 180, 365]))
    c = _coefficients(scenario, treatment, oil_thickness, penetration_depth_cm, season, parameter_overrides)
    state0, params, treatment_days, access = c["state0"], c["params"], c["treatment_days"], c["access"]
    surface_evap, k_bl0, k_br0 = c["surface_evap"], c["k_bio_labile"], c["k_bio_recalcitrant"]
    k_inf, v_out, k_up, q10, run_t = c["k_inf"], c["v_out"], c["k_up"], c["q10"], c["temperature_c"]
    n = N_CELLS
    dispersion = _dispersion_operator(c["d_eff"])
    u = opts["retreat_rate_m_per_yr"] / DAYS_PER_YEAR
    k_bur = opts["burial_rate_cm_per_yr"] / DAYS_PER_YEAR / SURFACE_OIL_CM
    start_date = opts["seasonal_start_date"]
    if start_date is not None:
        amp, peak = opts["seasonal_amplitude_c"], opts["seasonal_peak_day_of_year"]
        mean_t = opts.get("seasonal_mean_c", run_t)
        doy0 = float(start_date.timetuple().tm_yday)

        def temperature(t: float) -> float:
            return mean_t + amp * np.cos(2.0 * np.pi * (doy0 + t - peak) / DAYS_PER_YEAR)
    else:
        def temperature(t: float) -> float:
            return run_t

    def upwind(field: np.ndarray) -> np.ndarray:
        return u / DX_M * (np.append(field[1:], 0.0) - field)

    def rhs(t: float, y: np.ndarray) -> np.ndarray:
        sl, sr, bl, br, bur = (y[i * n:(i + 1) * n] for i in range(5))
        factor = q10 ** ((temperature(t) - run_t) / 10.0)
        k_bl, k_br = k_bl0 * factor, k_br0 * factor
        treat = (params["surface_removal"] * access) if t <= treatment_days else 0.0
        treat_sub = (params["subsurface_removal"] * access) if t <= treatment_days else 0.0
        out_l = np.zeros(n)
        out_r = np.zeros(n)
        out_l[0] = v_out[0] * sl[0] / DX_M
        out_r[0] = v_out[0] * sr[0] / DX_M
        d_sl = dispersion(sl) - (surface_evap + k_inf + k_bl + treat + k_bur) * sl + k_up * bl - out_l
        d_sr = dispersion(sr) - (k_inf + k_br + treat + k_bur) * sr + k_up * br - out_r
        d_bl = k_inf * sl - (k_bl * 0.5 + k_up + treat_sub) * bl
        d_br = k_inf * sr - (k_br * 0.5 + k_up + treat_sub) * br
        d_bur = k_bur * (sl + sr)
        if u > 0.0:
            d_sl, d_sr, d_bl, d_br, d_bur = (d + upwind(p) for d, p in
                                             ((d_sl, sl), (d_sr, sr), (d_bl, bl), (d_br, br), (d_bur, bur)))
        sinks = np.array([
            (surface_evap * sl).sum(),
            (k_bl * sl + k_br * sr + 0.5 * k_bl * bl + 0.5 * k_br * br).sum(),
            out_l[0] + out_r[0],
            (treat * (sl + sr) + treat_sub * (bl + br)).sum(),
            u / DX_M * (sl[0] + sr[0] + bl[0] + br[0] + bur[0]),
        ])
        return np.concatenate([d_sl, d_sr, d_bl, d_br, d_bur, sinks])

    y0 = np.concatenate([state0, np.zeros(n), np.zeros(5)])
    solution = solve_ivp(rhs, (0, max(days)), y0, t_eval=days, method="BDF", rtol=1e-6, atol=1e-9)
    if not solution.success:
        raise RuntimeError(f"v1_2 integration failed: {solution.message}")
    to_kg = DX_M * SEGMENT_LENGTH_M
    initial_mass = float(state0.sum() * to_kg)
    x_axis = (np.arange(n) + 0.5) * DX_M
    start_cell, stop_cell = c["band"]
    day_zero = start_date if start_date is not None else date.today()
    rows, profiles = [], []
    for column, day in enumerate(solution.t):
        raw = solution.y[:, column]
        y = np.clip(raw[:5 * n], 0.0, None)
        sl, sr, bl, br, bur = (y[i * n:(i + 1) * n] for i in range(5))
        row, surface = _summary_row(scenario, treatment, params, day, sl, sr, bl, br, initial_mass, x_axis,
                                    MODEL_VERSION_V1_2, day_zero)
        sinks = raw[5 * n:] * to_kg
        retreat_m = u * float(day)
        lo, hi = sampled_band_m(start_cell, stop_cell, retreat_m)
        row.update({
            "initial_oil_kg": initial_mass,
            "evaporated_oil_kg": float(sinks[0]), "biodegraded_oil_kg": float(sinks[1]),
            "exported_oil_kg": float(sinks[2]), "treatment_removed_oil_kg": float(sinks[3]),
            "eroded_oil_kg": float(sinks[4]), "buried_oil_kg": float(raw[4 * n:5 * n].sum() * to_kg),
            "mass_balance_error_kg": float(raw.sum() * to_kg - initial_mass),
            "edge_retreat_m": retreat_m, "temperature_c": float(temperature(float(day))),
            "sampled_pah_0_2cm_kg_m2": band_average(sr, lo, hi),
            "sampled_pah_deeper_kg_m2": band_average(sr + br, lo, hi),
        })
        rows.append(row)
        profiles.append(surface / OIL_DENSITY * 1000.0)
    frame = pd.DataFrame(rows)
    if return_profiles:
        return frame, x_axis, np.array(profiles)
    return frame
