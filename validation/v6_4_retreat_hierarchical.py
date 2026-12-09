"""E-V64-2a (preregistered in docs/autonomous/EXPERIMENT_REGISTER.csv before this script was run).

Leave-one-basin-out comparison on the 12,696 in-scope Louisiana edge cells (outcomes opened earlier: post-hoc):
  B0 no change (0 m/yr), B1 local trend (pre_rate), OLS_M1 (edge_loss_v1 spec, refit per fold, 90% split-conformal
  offsets from inner leave-one-training-basin-out residuals), Quantile_L1, MIX_RI (cell_2km random intercept),
  MIX_RI_OIL and OLS_OIL (grouped SCAT oiling dummies).
Writes results/v6_4_retreat/. Deterministic (seed 20261209).
"""
from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.linear_model import QuantileRegressor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/v6_4_retreat"
SEED, NBOOT, Z90 = 20261209, 2000, 1.6448536269514722
FETCH_OFFSET = 16.0
BASE = "y ~ water_1km_2010 + water_250m_2010 + log_fetch + pre_rate"
OIL = " + oil_heavy + oil_moderate + oil_light"


def load() -> pd.DataFrame:
    d = pd.read_csv(ROOT / "data/demo/p5_sites.csv")
    d = d[d.status == "in_scope"].copy()
    d["y"] = d.observed_rate
    d["log_fetch"] = np.log(d.fetch_mean_m + FETCH_OFFSET)
    oil = d.max_oiling.fillna("NOO")
    d["oil_class"] = np.where(oil == "Heavy", "heavy", np.where(oil == "Moderate", "moderate",
                              np.where(oil == "Light", "light", "very_light_or_none")))
    for k in ("heavy", "moderate", "light"):
        d[f"oil_{k}"] = (d.oil_class == k).astype(float)
    return d.reset_index(drop=True)


def ols(train, test, formula):
    m = smf.ols(formula, train).fit()
    return m.predict(test).to_numpy(), m


def conformal_lohi(train, formula, test_pred):
    """90% symmetric split-conformal offset from inner leave-one-training-basin-out absolute residuals."""
    res = []
    for b in train.basin.unique():
        tr, ca = train[train.basin != b], train[train.basin == b]
        p, _ = ols(tr, ca, formula)
        res.append(np.abs(ca.y.to_numpy() - p))
    r = np.concatenate(res)
    q = np.quantile(r, np.ceil((len(r) + 1) * 0.9) / len(r), method="higher")
    return test_pred - q, test_pred + q


COVS = ("water_1km_2010", "water_250m_2010", "log_fetch", "pre_rate", "oil_heavy", "oil_moderate", "oil_light")


def mixed(train, test, formula):
    """Deviation DV-1 (before any mixed-model result was recorded): covariates are centred on training-fold means and
    the REML fit uses BFGS. The first run used L-BFGS on raw covariates, which in two folds stopped at intercept 0 and
    block variance 0 while reporting convergence (a numerical failure, checked against Powell)."""
    train, test = train.copy(), test.copy()
    for c in COVS:
        mu = train[c].mean()
        train[c], test[c] = train[c] - mu, test[c] - mu
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = smf.mixedlm(formula, train, groups=train.cell_2km).fit(reml=True, method="bfgs")
    if not (m.converged and float(m.cov_re.iloc[0, 0]) > 1e-6):
        raise RuntimeError("mixed model fit failed (no convergence or zero block variance)")
    fe = m.fe_params
    X = pd.DataFrame({"Intercept": 1.0}, index=test.index)
    for c in fe.index:
        if c != "Intercept":
            X[c] = test[c]
    pred = (X[fe.index] * fe).sum(axis=1).to_numpy()
    sd = float(np.sqrt(m.scale + float(m.cov_re.iloc[0, 0])))
    return pred, pred - Z90 * sd, pred + Z90 * sd, {"scale": float(m.scale), "tau2": float(m.cov_re.iloc[0, 0])}


def run() -> dict:
    d = load()
    preds = {k: np.full(len(d), np.nan) for k in ("B0", "B1", "OLS_M1", "Quantile_L1", "MIX_RI", "MIX_RI_OIL", "OLS_OIL")}
    los = {k: np.full(len(d), np.nan) for k in ("OLS_M1", "MIX_RI", "MIX_RI_OIL", "OLS_OIL")}
    his = {k: np.full(len(d), np.nan) for k in los}
    fold_info = {}
    for b in sorted(d.basin.unique()):
        te = d.basin == b
        train, test = d[~te], d[te]
        idx = np.where(te)[0]
        preds["B0"][idx] = 0.0
        preds["B1"][idx] = test.pre_rate.to_numpy()
        p, _ = ols(train, test, BASE)
        preds["OLS_M1"][idx] = p
        los["OLS_M1"][idx], his["OLS_M1"][idx] = conformal_lohi(train, BASE, p)
        p, _ = ols(train, test, BASE + OIL)
        preds["OLS_OIL"][idx] = p
        los["OLS_OIL"][idx], his["OLS_OIL"][idx] = conformal_lohi(train, BASE + OIL, p)
        X = ["water_1km_2010", "water_250m_2010", "log_fetch", "pre_rate"]
        q = QuantileRegressor(quantile=0.5, alpha=0.0, solver="highs").fit(train[X], train.y)
        preds["Quantile_L1"][idx] = q.predict(test[X])
        p, lo, hi, info = mixed(train, test, BASE)
        preds["MIX_RI"][idx], los["MIX_RI"][idx], his["MIX_RI"][idx] = p, lo, hi
        p, lo, hi, info2 = mixed(train, test, BASE + OIL)
        preds["MIX_RI_OIL"][idx], los["MIX_RI_OIL"][idx], his["MIX_RI_OIL"][idx] = p, lo, hi
        fold_info[b] = {"n_test": int(te.sum()), "MIX_RI": info, "MIX_RI_OIL": info2}

    y = d.y.to_numpy()
    heavy = (d.oil_class == "heavy").to_numpy()
    rows = []
    for k, p in preds.items():
        e = p - y
        r = {"model": k, "n": int(len(y)), "MAE": float(np.mean(np.abs(e))), "RMSE": float(np.sqrt(np.mean(e ** 2))),
             "MedAE": float(np.median(np.abs(e))), "bias": float(np.mean(e)), "bias_heavy": float(np.mean(e[heavy])),
             "MAE_heavy": float(np.mean(np.abs(e[heavy]))), "n_heavy": int(heavy.sum())}
        for b in sorted(d.basin.unique()):
            m = (d.basin == b).to_numpy()
            r[f"MAE_{b}"] = float(np.mean(np.abs(e[m])))
        if k in los:
            lo, hi = los[k], his[k]
            cov = (y >= lo) & (y <= hi)
            wink = (hi - lo) + (2 / 0.1) * ((lo - y) * (y < lo) + (y - hi) * (y > hi))
            r.update({"coverage90": float(cov.mean()), "width90": float(np.mean(hi - lo)), "winkler90": float(wink.mean())})
            for b in sorted(d.basin.unique()):
                m = (d.basin == b).to_numpy()
                r[f"coverage90_{b}"] = float(cov[m].mean())
            for c in ("heavy", "moderate", "light", "very_light_or_none"):
                m = (d.oil_class == c).to_numpy()
                r[f"coverage90_{c}"] = float(cov[m].mean())
        rows.append(r)
    table = pd.DataFrame(rows)
    mae_b0 = table.set_index("model").loc["B0", "MAE"]
    table["skill_vs_B0"] = 1 - table.MAE / mae_b0

    # cell_2km block bootstrap of MAE difference vs OLS_M1
    rng = np.random.default_rng(SEED)
    blocks = d.cell_2km.to_numpy()
    ub, inv = np.unique(blocks, return_inverse=True)
    ref = np.abs(preds["OLS_M1"] - y)
    diffs = {}
    for k in ("Quantile_L1", "MIX_RI", "MIX_RI_OIL", "OLS_OIL"):
        dk = np.abs(preds[k] - y) - ref
        sums, cnt = np.bincount(inv, dk), np.bincount(inv)
        boots = []
        for _ in range(NBOOT):
            s = rng.integers(0, len(ub), len(ub))
            boots.append(sums[s].sum() / cnt[s].sum())
        diffs[k] = {"diff": float(dk.mean()), "lo95": float(np.quantile(boots, 0.025)),
                    "hi95": float(np.quantile(boots, 0.975))}

    ols_row = table.set_index("model").loc["OLS_M1"]
    verdict = {}
    for k in ("MIX_RI", "MIX_RI_OIL", "OLS_OIL", "Quantile_L1"):
        r = table.set_index("model").loc[k]
        g_pt = diffs[k]["hi95"] < 0
        g_bias = abs(r.bias_heavy) < abs(-0.446) - 0.10
        g_int = (all(0.85 <= r.get(f"coverage90_{b}", np.nan) <= 0.95 for b in sorted(d.basin.unique()))
                 and r.get("winkler90", np.inf) <= ols_row.winkler90) if "winkler90" in r and pd.notna(r.winkler90) else None
        verdict[k] = {"G_pt": bool(g_pt), "G_bias": bool(g_bias), "G_int": None if g_int is None else bool(g_int)}
    OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT / "leaderboard.csv", index=False, lineterminator="\n", float_format="%.6f")
    summary = {"experiment": "E-V64-2a", "post_hoc": True, "n_cells": int(len(d)), "n_blocks": int(len(ub)),
               "folds": fold_info, "mae_diff_vs_OLS_M1": diffs, "gates": verdict,
               "ols_m1_reference_mae_card": 1.2955798504036}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    s = run()
    print(json.dumps(s["mae_diff_vs_OLS_M1"], indent=1))
    print(json.dumps(s["gates"], indent=1))
    print(pd.read_csv(OUT / "leaderboard.csv").set_index("model")[
        ["MAE", "RMSE", "MedAE", "bias", "bias_heavy", "skill_vs_B0", "coverage90", "winkler90"]].round(3).to_string())
