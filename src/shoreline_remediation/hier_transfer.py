"""HT-1.0 shared-physics, locally calibrated marsh-edge retreat model (DEVELOPMENT; not scored, not registered).

Protocol (draft, not frozen): docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md. Runner: validation/hier_transfer_dev.py.

Structure, for cell i at site s (m/yr, positive = land lost):

    r_is = a_s + gamma_s * [b1*log(fetch_is + c) + b2*water_1km_is + b3*water_250m_is + lambda*trend_is] + e_is

- The slopes b1..b3 and the local-trend weight lambda (bounded to [0, 1]) are SHARED. They are fitted once, on Louisiana in-scope
  cells, by median (L1) regression with one fixed intercept per basin, so that the loss matches the MAE used for scoring and the
  heavy-tailed single-cell errors do not drive the slopes (CLAUDE.md, V6 rules).
- The site term a_s is LOCAL. At a new site it is calibrated only from that site's own calibration-period cells: the median of
  their residuals from the shared structure, shrunk towards the Louisiana mean intercept mu_a with weight
  w = n / (n + (scale / tau_a)^2), where scale is the robust (1.4826 * MAD) residual scale and tau_a the spread of the Louisiana
  basin intercepts. `shrink=False` gives the unshrunk sensitivity.
- Revision 2 (8 December 2026): the structure weight gamma_s in [0, 1] is LOCAL too. It is chosen on the site's own
  calibration cells (grid of 0.05, L1, site term profiled out, ties to the larger weight), so a site where the Louisiana
  physics has no skill falls back towards its own median rate instead of adding noise. In Louisiana held-out basins it is
  0.8 to 1.0. The shrinkage target becomes mu_a + (1 - gamma_s) * mean(core), which is mu_a when gamma_s = 1.
- `trend` is the Landsat pre-period rate in every tier (Louisiana fit, Texas calibration and Texas test), so the feature
  the shared lambda was fitted on keeps one definition.
- The 90% interval is split-conformal: the 5th and 95th percentiles (finite-sample corrected) of cross-fitted calibration
  residuals, grouped by 2 km block so no block informs its own offsets.

Leakage guards: `assert_no_test_outcomes` refuses any frame that carries a test-period outcome column (2019 or later), and the
Texas calibration frame reads only the TXY-3.0 2012-2018 rate, which was opened before this module was written. Nothing here reads
2020-or-later imagery or outcomes. Not wired into run_decision(), the registry or the dashboard.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from src.shoreline_remediation.ml_benchmark import grouped_folds

ROOT = Path(__file__).resolve().parents[2]
CARD_PATH = ROOT / "models" / "p5_edge_loss_v1.json"
SITES_PATH = ROOT / "data" / "demo" / "p5_sites.csv"
TXY_CELLS_PATH = ROOT / "results" / "txy_edge_v3" / "cell_results.csv"

MODEL_ID = "hier_transfer_v1"
SLOPES = ("log_fetch", "water_1km", "water_250m")
TREND = "trend"
LAMBDA_BOUNDS = (0.0, 1.0)
LEVEL = 0.90
K_FOLDS = 5
MAD_TO_SD = 1.4826
SPEC_REVISION = 2          # 1: shared structure + shrunk site term; 2: adds the local structure weight gamma (8 Dec 2026)
GAMMA_GRID = np.round(np.linspace(0.0, 1.0, 21), 2)
# Any outcome column from 2019 on belongs to the future test period of HT-1.0 and must not reach development code.
_TEST_OUTCOME = re.compile(r"(rate|fraction|land_fraction|date|valid|reason)_?(2019|20[2-9]\d)")


def assert_no_test_outcomes(df: pd.DataFrame) -> None:
    bad = [c for c in df.columns if _TEST_OUTCOME.search(str(c))]
    if bad:
        raise ValueError(f"test-period columns must not be used before the HT-1.0 freeze: {bad}")


def fetch_offset() -> float:
    return float(json.loads(CARD_PATH.read_text(encoding="utf-8"))["fetch_offset_m"])


def _frame(site, rate, fetch, w1, w250, trend, block, extra: dict | None = None) -> pd.DataFrame:
    off = fetch_offset()
    df = pd.DataFrame({"site": site, "rate": rate, "log_fetch": np.log(np.asarray(fetch, dtype=float) + off),
                       "water_1km": w1, "water_250m": w250, TREND: trend, "block": block, **(extra or {})})
    return df.reset_index(drop=True)


def louisiana_frame(sites: pd.DataFrame | None = None) -> pd.DataFrame:
    """Louisiana in-scope cells: 2010 inputs, Landsat 1999-2008 trend, NAIP 2010-2015 observed rate, basin as the site."""
    d = pd.read_csv(SITES_PATH) if sites is None else sites
    d = d[d.status == "in_scope"].dropna(subset=["observed_rate", "water_1km_2010", "water_250m_2010", "fetch_mean_m", "pre_rate"])
    return _frame(d.basin.values, d.observed_rate.values, d.fetch_mean_m.values, d.water_1km_2010.values, d.water_250m_2010.values,
                  d.pre_rate.values, d.cell_2km.astype(str).values, {"edge_loss_v1_lobo": d.lobo_pred.values,
                                                                      "cell_id": d.cell.astype(str).values})


def texas_calibration_frame(cells: pd.DataFrame | None = None) -> pd.DataFrame:
    """TXY-3.0 cells, calibration period only: 2012 inputs, Landsat pre-period trend, observed 2012-2018 rate (opened in TXY-3.0)."""
    t = pd.read_csv(TXY_CELLS_PATH) if cells is None else cells
    keep = ["water_1km_t0", "water_250m_t0", "fetch_mean_m", "pre_rate", "rate_2018", "block", "M1", "cell_id"]
    t = t[keep].dropna(subset=["rate_2018", "water_1km_t0", "water_250m_t0", "fetch_mean_m", "pre_rate"])
    df = _frame("texas_upper_coast", t.rate_2018.values, t.fetch_mean_m.values, t.water_1km_t0.values, t.water_250m_t0.values,
                t.pre_rate.values, t.block.astype(str).values, {"edge_loss_v1": t.M1.values, "cell_id": t.cell_id.values})
    assert_no_test_outcomes(df)
    return df


REV3_PATH = ROOT / "data" / "external" / "ht_rev3" / "cell_covariates.csv"
REV3_SLOPES = {"C1": ("log_fetch_wind", "water_1km", "water_250m"),
               "C2": ("log_fetch", "water_1km", "water_250m", "elev_rel_site"),
               "C3": ("log_fetch_wind", "water_1km", "water_250m", "elev_rel_site")}


def with_rev3_covariates(df: pd.DataFrame, cov: pd.DataFrame | None = None, complete: bool = True) -> pd.DataFrame:
    """Add the revision-3 candidate covariates (protocol section 10): log wind-weighted fetch and within-site relative
    elevation. `complete` keeps only cells that have both."""
    c = pd.read_csv(REV3_PATH, dtype={"cell": str}) if cov is None else cov
    c = c.assign(log_fetch_wind=np.log(c.fetch_wind_weighted_m + fetch_offset()), elev_rel_site=c.elev_rel_site_m)
    out = df.assign(cell_id=df.cell_id.astype(str)).merge(
        c[["cell", "log_fetch_wind", "elev_rel_site"]].rename(columns={"cell": "cell_id"}), on="cell_id", how="left")
    if complete:
        out = out.dropna(subset=["log_fetch_wind", "elev_rel_site"])
    assert_no_test_outcomes(out)
    return out.reset_index(drop=True)


# ---------------------------------------------------------------------------------------------------------------
# Shared structure

@dataclass
class Structure:
    slopes: dict                 # log_fetch, water_1km, water_250m, trend (= lambda)
    site_terms: dict             # fitted intercept per training site
    mu_a: float                  # mean training-site intercept (prior centre for a new site)
    tau_a: float                 # spread (SD) of training-site intercepts (prior scale)
    lambda_clipped: bool
    n_by_site: dict = field(default_factory=dict)
    loss: str = "L1 (median regression)"

    def core(self, df: pd.DataFrame) -> np.ndarray:
        """Shared part of the prediction (everything except the site term)."""
        return sum(v * df[k].to_numpy(dtype=float) for k, v in self.slopes.items())

    def to_dict(self) -> dict:
        return asdict(self)


def _median_fit(y: np.ndarray, sites: np.ndarray, X: np.ndarray) -> tuple:
    from statsmodels.regression.quantile_regression import QuantReg
    names = sorted(pd.unique(sites))
    D = (sites[:, None] == np.array(names)[None, :]).astype(float)
    res = QuantReg(y, np.column_stack([D, X])).fit(q=0.5, max_iter=10000, p_tol=1e-8)
    return dict(zip(names, map(float, res.params[:len(names)]))), [float(v) for v in res.params[len(names):]]


def _l2_fit(y: np.ndarray, sites: np.ndarray, X: np.ndarray) -> tuple:
    names = sorted(pd.unique(sites))
    D = (sites[:, None] == np.array(names)[None, :]).astype(float)
    coef, *_ = np.linalg.lstsq(np.column_stack([D, X]), y, rcond=None)
    return dict(zip(names, map(float, coef[:len(names)]))), [float(v) for v in coef[len(names):]]


def fit_structure(df: pd.DataFrame, loss: str = "l1", slopes: tuple = SLOPES) -> Structure:
    """Fit the shared slopes and lambda with one intercept per site. lambda outside [0, 1] is set to the nearest bound and the
    other coefficients are refitted with lambda fixed (an offset)."""
    assert_no_test_outcomes(df)
    fitter = _median_fit if loss == "l1" else _l2_fit
    y, s = df.rate.to_numpy(dtype=float), df.site.to_numpy()
    terms, coef = fitter(y, s, df[[*slopes, TREND]].to_numpy(dtype=float))
    lam, clipped = coef[-1], False
    if not LAMBDA_BOUNDS[0] <= lam <= LAMBDA_BOUNDS[1]:
        lam, clipped = float(np.clip(lam, *LAMBDA_BOUNDS)), True
        terms, coef3 = fitter(y - lam * df[TREND].to_numpy(dtype=float), s, df[list(slopes)].to_numpy(dtype=float))
        coef = [*coef3, lam]
    slopes = dict(zip((*slopes, TREND), coef))
    a = np.array(list(terms.values()))
    tau = float(np.std(a, ddof=1)) if len(a) > 1 else float("nan")
    return Structure(slopes, terms, float(a.mean()), tau, clipped, {k: int(v) for k, v in df.site.value_counts().items()},
                     "L1 (median regression)" if loss == "l1" else "L2 (least squares)")


# ---------------------------------------------------------------------------------------------------------------
# Local calibration and prediction

@dataclass
class SiteTerm:
    a: float              # the site term used for prediction
    a_raw: float          # unshrunk local estimate (median, or mean for L2, of calibration residuals)
    weight: float         # shrinkage weight on a_raw (1 = no shrinkage)
    scale: float          # robust residual scale of the calibration cells
    n: int
    gamma: float = 1.0    # local structure weight: how much of the shared structure applies at this site (revision 2)
    prior_centre: float = float("nan")   # value a_raw is shrunk towards (mu_a when gamma = 1)


def _loss(res: np.ndarray, loss: str) -> float:
    return float(np.mean(np.abs(res - np.median(res)))) if loss == "l1" else float(np.mean((res - np.mean(res)) ** 2))


def structure_weight(structure: Structure, df_cal: pd.DataFrame, loss: str = "l1") -> float:
    """Local structure weight gamma on GAMMA_GRID, chosen on the site's own calibration cells by the fitting loss (with the
    site term profiled out). The grid is searched from 1 down to 0, so a tie keeps the larger weight (the shared structure
    is the prior). gamma = 1 is the shared model unchanged; gamma = 0 means the shared structure explains nothing at this
    site and the prediction falls back to the site's own median rate."""
    rate, core = df_cal.rate.to_numpy(dtype=float), structure.core(df_cal)
    best_g, best = 1.0, np.inf
    for g in GAMMA_GRID[::-1]:
        v = _loss(rate - g * core, loss)
        if v < best - 1e-12:
            best_g, best = float(g), v
    return best_g


def calibrate_site(structure: Structure, df_cal: pd.DataFrame, shrink: bool = True, loss: str = "l1",
                   local_weight: bool = True) -> SiteTerm:
    """Site term (and, with `local_weight`, the structure weight gamma) from the target site's own calibration cells only.

    The shrinkage target is the site term the pooled prior implies for this gamma: mu_a + (1 - gamma) * mean(core), so that
    a + gamma * core has the same calibration-cell mean as mu_a + core. With gamma = 1 it is mu_a (revision 1 behaviour)."""
    assert_no_test_outcomes(df_cal)
    n = len(df_cal)
    if n == 0:
        raise ValueError("no calibration cells: the site term cannot be estimated")
    g = structure_weight(structure, df_cal, loss) if local_weight else 1.0
    core = structure.core(df_cal)
    res = df_cal.rate.to_numpy(dtype=float) - g * core
    a_raw = float(np.median(res)) if loss == "l1" else float(np.mean(res))
    scale = float(MAD_TO_SD * np.median(np.abs(res - np.median(res)))) if loss == "l1" else float(np.std(res, ddof=1))
    centre = structure.mu_a + (1 - g) * float(np.mean(core))
    if not shrink or not np.isfinite(structure.tau_a) or structure.tau_a <= 0:
        w = 1.0 if not shrink or not np.isfinite(structure.tau_a) else 0.0
    else:
        w = n / (n + (scale / structure.tau_a) ** 2) if scale > 0 else 1.0
    return SiteTerm(w * a_raw + (1 - w) * centre, a_raw, float(w), scale, n, g, centre)


def predict(structure: Structure, term: SiteTerm | float, df: pd.DataFrame) -> np.ndarray:
    if isinstance(term, SiteTerm):
        return term.a + term.gamma * structure.core(df)
    return float(term) + structure.core(df)


def conformal_offsets(residuals: np.ndarray, level: float = LEVEL) -> tuple[float, float]:
    """Lower and upper offsets (added to a prediction) from signed residuals (observed - predicted): finite-sample corrected
    lower (1 - level)/2 and upper (1 + level)/2 quantiles."""
    r = np.sort(np.asarray(residuals, dtype=float))
    n = len(r)
    if n < 2:
        raise ValueError("at least two residuals are needed for conformal offsets")
    alpha = (1 - level) / 2
    eps = 1e-9                                  # (1 - 0.90) / 2 is 0.04999... in binary floating point
    k_hi = min(n, int(np.ceil((n + 1) * (1 - alpha) - eps)))
    k_lo = max(1, int(np.floor((n + 1) * alpha + eps)))
    return float(r[k_lo - 1]), float(r[k_hi - 1])


def cross_fit(structure: Structure, df_cal: pd.DataFrame, k: int = K_FOLDS, shrink: bool = True, loss: str = "l1",
              local_weight: bool = True) -> pd.DataFrame:
    """Out-of-fold predictions at the calibration site, grouped by 2 km block: the site term of each fold is calibrated on the
    other folds' blocks only, and the interval offsets of each fold come from the other folds' out-of-fold residuals."""
    folds = grouped_folds(df_cal.block.to_numpy(), k)
    oof = np.full(len(df_cal), np.nan)
    fold_of = np.empty(len(df_cal), dtype=int)
    gammas = []
    for f, (tr, te) in enumerate(folds):
        term = calibrate_site(structure, df_cal.iloc[tr], shrink=shrink, loss=loss, local_weight=local_weight)
        oof[te] = predict(structure, term, df_cal.iloc[te])
        fold_of[te] = f
        gammas.append(term.gamma)
    resid = df_cal.rate.to_numpy(dtype=float) - oof
    lo = np.empty(len(df_cal))
    hi = np.empty(len(df_cal))
    for f in range(len(folds)):
        mask = fold_of == f
        d_lo, d_hi = conformal_offsets(resid[~mask])
        lo[mask], hi[mask] = oof[mask] + d_lo, oof[mask] + d_hi
    return pd.DataFrame({"pred": oof, "lo90": lo, "hi90": hi, "fold": fold_of, "block": df_cal.block.to_numpy(),
                         "rate": df_cal.rate.to_numpy(dtype=float), "gamma": np.array(gammas)[fold_of]})


def metrics(obs: np.ndarray, pred: np.ndarray) -> dict:
    obs, pred = np.asarray(obs, dtype=float), np.asarray(pred, dtype=float)
    err = pred - obs
    rho = float(pd.Series(pred).corr(pd.Series(obs), method="spearman")) if np.ptp(pred) > 0 and np.ptp(obs) > 0 else float("nan")
    return {"n": int(len(obs)), "mae": float(np.mean(np.abs(err))), "median_bias": float(np.median(err)),
            "bias": float(np.mean(err)), "spearman": rho}


def block_bootstrap_skill(obs, pred, comp, blocks, n_boot: int = 2000, seed: int = 20261208) -> dict:
    """1 - MAE(pred)/MAE(comp) with a 90% interval from resampling whole blocks."""
    obs, pred, comp, blocks = map(np.asarray, (obs, pred, comp, blocks))
    ub = pd.unique(blocks)
    idx = {b: np.flatnonzero(blocks == b) for b in ub}
    rng = np.random.default_rng(seed)
    point = 1 - np.mean(np.abs(pred - obs)) / np.mean(np.abs(comp - obs))
    reps = []
    for _ in range(n_boot):
        take = np.concatenate([idx[b] for b in rng.choice(ub, size=len(ub), replace=True)])
        reps.append(1 - np.mean(np.abs(pred[take] - obs[take])) / np.mean(np.abs(comp[take] - obs[take])))
    lo, hi = np.percentile(reps, [5, 95])
    return {"skill": float(point), "lo90": float(lo), "hi90": float(hi)}


# ---------------------------------------------------------------------------------------------------------------
# Freeze: readiness gate and digests (protocol section 6)

PROTOCOL_PATH = ROOT / "docs" / "HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md"
RESULTS_DIR = ROOT / "results" / "hier_transfer_v1"
FREEZE_PATH = RESULTS_DIR / "protocol_freeze.txt"
FROZEN_CODE = ("src/shoreline_remediation/hier_transfer.py", "src/shoreline_remediation/ml_benchmark.py",
               "validation/hier_transfer_dev.py")
FROZEN_INPUTS = ("data/demo/p5_sites.csv", "results/txy_edge_v3/cell_results.csv", "models/p5_edge_loss_v1.json")
READINESS_RULE = ("Tier 1 (block cross-fitted, calibration period) point skill of the primary specification above 0 against "
                  "no change (B0) and against the local trend (B1). A model that cannot beat them on its own calibration "
                  "period is not frozen, so the one blind test is not spent on it.")


def freeze_readiness(skill_vs_no_change: float, skill_vs_trend: float) -> dict:
    ready = bool(skill_vs_no_change > 0 and skill_vs_trend > 0)
    reasons = [] if ready else [f"{name} skill {v:+.3f} is not above 0" for name, v in
                                (("no-change (B0)", skill_vs_no_change), ("local-trend (B1)", skill_vs_trend)) if not v > 0]
    return {"ready": ready, "rule": READINESS_RULE, "skill_vs_no_change": float(skill_vs_no_change),
            "skill_vs_local_trend": float(skill_vs_trend), "reasons": reasons}


def freeze_digests() -> dict:
    """SHA-256 (portable-text-v1) of the protocol, the model code and its inputs: what a freeze fixes."""
    from src.shoreline_remediation.integrity import PORTABLE_TEXT_V1, file_sha256
    rels = ("docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md", *FROZEN_CODE, *FROZEN_INPUTS)
    return {r: file_sha256(ROOT / r, PORTABLE_TEXT_V1) for r in rels}


def verify_freeze(path: Path = FREEZE_PATH) -> dict:
    """For the Tier 2 scoring script: the freeze record must exist and every digest in it must match the files now.
    Raises RuntimeError otherwise, before any test-period file is opened."""
    if not Path(path).exists():
        raise RuntimeError("HT-1.0 is not frozen: Tier 2 scoring is not authorised")
    rec = json.loads(Path(path).read_text(encoding="utf-8"))
    now = freeze_digests()
    changed = [r for r, d in rec["sha256_portable_text_v1"].items() if now.get(r) != d]
    if changed or set(now) != set(rec["sha256_portable_text_v1"]):
        raise RuntimeError(f"HT-1.0 freeze broken: changed since the freeze: {changed or sorted(set(now) ^ set(rec['sha256_portable_text_v1']))}")
    return rec

