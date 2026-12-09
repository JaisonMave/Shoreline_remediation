"""E-V64-4a (preregistered, docs/autonomous/EXPERIMENT_REGISTER.csv, commit 28ba17d): two-pool PAH decline.

Reads results/pah_decline/station_campaign.csv read-only. Writes results/v6_4_pah/.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/v6_4_pah"
SEED, NBOOT, K = 20261209, 2000, 5
KGRID = np.geomspace(0.01, 10.0, 200)
CLASSES = ("heavy", "moderate", "light")


def load() -> pd.DataFrame:
    s = pd.read_csv(ROOT / "results/pah_decline/station_campaign.csv")
    s = s[(s.depth_class == "0-2cm") & s.oil_class.isin(CLASSES) & (s.pah_sum > 0)].copy()
    s = s.sort_values(["station", "t"])
    first = s.groupby("station").first()[["t", "pah_sum"]].rename(columns={"t": "t0", "pah_sum": "c0"})
    s = s.join(first, on="station")
    s["dt"], s["y"] = s.t - s.t0, np.log(s.pah_sum / s.c0)
    s = s[s.groupby("station").station.transform("size") >= 2]
    return s[s.dt > 0].reset_index(drop=True)          # first campaign is the reference, not an outcome


def fit_exp(dt, y):
    k = max(0.0, -(dt @ y) / max(dt @ dt, 1e-12))
    return lambda x: -k * x


def fit_rp(dt, y):
    best = (np.inf, 0.0, 1.0)
    for k in KGRID:
        e = np.exp(-k * dt)
        for f in np.linspace(0.0, 1.0, 101):
            r = y - np.log(f * e + 1.0 - f + 1e-12)
            sse = float(r @ r)
            if sse < best[0]:
                best = (sse, f, k)
    _, f, k = best
    return lambda x: np.log(f * np.exp(-k * x) + 1.0 - f + 1e-12)


def run() -> dict:
    d = load()
    stations = np.array(sorted(d.station.unique()))
    fold_of = {s: i % K for i, s in enumerate(stations)}
    d["fold"] = d.station.map(fold_of)
    for m in ("M0", "EXP1", "RP2"):
        d[m] = np.nan
    for k in range(K):
        tr, te = d.fold != k, d.fold == k
        for c in CLASSES:
            a, b = tr & (d.oil_class == c), te & (d.oil_class == c)
            if b.sum() == 0:
                continue
            d.loc[b, "M0"] = 0.0
            d.loc[b, "EXP1"] = fit_exp(d.dt[a].to_numpy(), d.y[a].to_numpy())(d.dt[b].to_numpy())
            d.loc[b, "RP2"] = fit_rp(d.dt[a].to_numpy(), d.y[a].to_numpy())(d.dt[b].to_numpy())
    rows = []
    for c in CLASSES + ("heavy+moderate",):
        sub = d[d.oil_class.isin(["heavy", "moderate"])] if c == "heavy+moderate" else d[d.oil_class == c]
        for m in ("M0", "EXP1", "RP2"):
            e = sub[m] - sub.y
            rows.append({"class": c, "model": m, "n_cells": int(len(sub)), "n_stations": int(sub.station.nunique()),
                         "MAE": float(e.abs().mean()), "bias": float(e.mean()), "RMSE": float(np.sqrt((e ** 2).mean()))})
    tab = pd.DataFrame(rows)
    hm = d[d.oil_class.isin(["heavy", "moderate"])]
    diff = (hm.RP2 - hm.y).abs() - (hm.EXP1 - hm.y).abs()
    st = hm.station.to_numpy()
    us, inv = np.unique(st, return_inverse=True)
    sums, cnt = np.bincount(inv, diff.to_numpy()), np.bincount(inv)
    rng = np.random.default_rng(SEED)
    boots = [sums[i].sum() / cnt[i].sum() for i in (rng.integers(0, len(us), len(us)) for _ in range(NBOOT))]
    ci = {"diff": float(diff.mean()), "lo90": float(np.quantile(boots, 0.05)), "hi90": float(np.quantile(boots, 0.95))}
    t = tab.set_index(["class", "model"])
    bias_ok = all(abs(t.loc[(c, "RP2"), "bias"]) <= abs(t.loc[(c, "EXP1"), "bias"]) + 0.05 for c in ("heavy", "moderate"))
    res = {"experiment": "E-V64-4a", "post_hoc": True, "mae_diff_RP2_minus_EXP1_heavy_moderate": ci,
           "gate_point": bool(ci["hi90"] < 0), "gate_bias": bool(bias_ok), "pass": bool(ci["hi90"] < 0 and bias_ok)}
    OUT.mkdir(parents=True, exist_ok=True)
    tab.to_csv(OUT / "leaderboard.csv", index=False, lineterminator="\n", float_format="%.6f")
    (OUT / "summary.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    return res


if __name__ == "__main__":
    r = run()
    print(json.dumps(r, indent=1))
    print(pd.read_csv(OUT / "leaderboard.csv").round(3).to_string(index=False))
