"""V8.3 WP9 structured diagnostics for the physical pillar (erosion, P-BENCH and the X-P0 common cohort).

All residuals are held-out (leave-one-basin-out) residuals already written by WP3/X-P0; nothing here selects a model.
  1. Empirical semivariogram of the observed target and of held-out residuals (OLS_M1, E2 OLS), lags 100 m - 10 km on the
     100 m cell grid (ix, iy). gamma(100 m) / variance is the share of variance that differs between adjacent cells; it
     is a rough, labelled indicator of an upper bound for predictors smoother than one cell, not a formal noise ceiling.
  2. Moran's I of held-out residuals with neighbours within 300 m, per basin (permutation p-value).
  3. Learning curve: E2 OLS LOBO R2 with the training basins subsampled by 2 km blocks (10, 25, 50, 100%; 5 seeds).
  4. Breakdown of held-out R2/RMSE/bias by basin x oiling class for OLS_M1 and E2 OLS on the same cells.
  5. Multicollinearity: variance inflation factors of the E2 predictors (whole cohort, descriptive only).
Outputs: results/v8_3_experiments/diagnostics/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(p))
import v8_3_physical_experiments as X  # noqa: E402
from shoreline_remediation import v8_3_metrics as M  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "diagnostics"
CELL_M = 100.0
LAGS_M = np.array([100, 200, 300, 500, 750, 1000, 1500, 2000, 3000, 5000, 7500, 10000], float)


def semivariogram(xy, v, n_sample=6000, seed=0):
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(v), min(n_sample, len(v)), replace=False)
    p, z = xy[idx], v[idx]
    edges = np.concatenate([[0.0], (LAGS_M[:-1] + LAGS_M[1:]) / 2, [LAGS_M[-1] * 1.25]])
    s = np.zeros(len(LAGS_M))
    n = np.zeros(len(LAGS_M))
    for i in range(len(z) - 1):
        d = np.hypot(*(p[i + 1:] - p[i]).T)
        b = np.digitize(d, edges) - 1
        ok = (b >= 0) & (b < len(LAGS_M)) & (d > 0)
        np.add.at(s, b[ok], 0.5 * (z[i + 1:][ok] - z[i]) ** 2)
        np.add.at(n, b[ok], 1)
    # the 100 m lag uses all adjacent pairs (exact neighbours on the grid), not a sample
    key = {(a, b): k for k, (a, b) in enumerate(map(tuple, (xy / CELL_M).round().astype(int)))}
    adj = [0.5 * (v[k] - v[key[(a + 1, b)]]) ** 2 for (a, b), k in key.items() if (a + 1, b) in key] + \
          [0.5 * (v[k] - v[key[(a, b + 1)]]) ** 2 for (a, b), k in key.items() if (a, b + 1) in key]
    s[0], n[0] = float(np.sum(adj)), len(adj)
    var = float(np.var(v))
    return pd.DataFrame({"lag_m": LAGS_M, "gamma": s / np.maximum(n, 1), "n_pairs": n.astype(int),
                         "gamma_over_variance": s / np.maximum(n, 1) / var})


def morans_i(xy, r, radius=300.0, n_perm=199, seed=0):
    from scipy.spatial import cKDTree
    t = cKDTree(xy)
    pairs = t.query_pairs(radius, output_type="ndarray")
    if len(pairs) == 0:
        return {"I": None, "p_perm": None, "n_pairs": 0}
    z = r - r.mean()

    def stat(zz):
        return len(zz) / (2 * len(pairs)) * 2 * float(np.sum(zz[pairs[:, 0]] * zz[pairs[:, 1]])) / float(zz @ zz)

    obs = stat(z)
    rng = np.random.default_rng(seed)
    perm = [stat(rng.permutation(z)) for _ in range(n_perm)]
    return {"I": obs, "p_perm": float((1 + np.sum(np.array(perm) >= obs)) / (n_perm + 1)), "n_pairs": int(len(pairs))}


def learning_curve(d, feats, fracs=(0.10, 0.25, 0.50, 1.0), seeds=range(5)):
    rows = []
    for frac in fracs:
        for s in (seeds if frac < 1 else [0]):
            rng = np.random.default_rng(s)
            pred = np.full(len(d), np.nan)
            for b in X.BASINS:
                te = d.basin.eq(b).to_numpy()
                tr = d[~te]
                blocks = tr.cell_2km.unique()
                keep = rng.choice(blocks, max(1, int(round(frac * len(blocks)))), replace=False)
                tr = tr[tr.cell_2km.isin(keep)]
                m = make_pipeline(StandardScaler(), LinearRegression()).fit(tr[feats], tr.rate)
                pred[te] = m.predict(d.loc[te, feats])
            r = M.regression_metrics(d.rate, pred)
            rows.append({"train_block_fraction": frac, "seed": s, "r2": r["r2"], "rmse": r["rmse"]})
    t = pd.DataFrame(rows)
    return t.groupby("train_block_fraction").agg(r2_mean=("r2", "mean"), r2_min=("r2", "min"), r2_max=("r2", "max"),
                                                 rmse_mean=("rmse", "mean"), n_seeds=("r2", "size")).reset_index()


def vif(df):
    Z = StandardScaler().fit_transform(df)
    out = {}
    for j, c in enumerate(df.columns):
        o = np.delete(Z, j, axis=1)
        r2 = LinearRegression().fit(o, Z[:, j]).score(o, Z[:, j])
        out[c] = float(1 / max(1e-12, 1 - r2))
    return out


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    d = X.load()
    w = pd.read_csv(ROOT / "results/v8_3_validation/erosion/edge_loss_heldout_predictions_wide.csv.gz")
    x = pd.read_csv(ROOT / "results/v8_3_experiments/physical/heldout_predictions_wide.csv.gz")
    full = d[["cell", "ix", "iy", "basin", "max_oiling", "rate"]].merge(
        w[["observation_id", "observed", "OLS_M1"]], left_on="cell", right_on="observation_id", validate="1:1")
    assert np.allclose(full.rate, full.observed, atol=1e-6)
    coh = full.merge(x[["observation_id", "E2:OLS", "E0:OLS"]], on="observation_id", validate="1:1")
    summary = {}
    vg = []
    for name, frame, col in (("observed_P-BENCH", full, None), ("resid_OLS_M1_P-BENCH", full, "OLS_M1"),
                             ("observed_cohort", coh, None), ("resid_E2_OLS_cohort", coh, "E2:OLS")):
        for b, g in frame.groupby("basin"):
            v = g.rate.to_numpy() - (g[col].to_numpy() if col else 0.0)
            t = semivariogram(g[["ix", "iy"]].to_numpy(float) * CELL_M, v)
            t.insert(0, "basin", b)
            t.insert(0, "series", name)
            vg.append(t)
    vg = pd.concat(vg)
    vg.to_csv(OUT / "semivariogram.csv", index=False, lineterminator="\n", float_format="%.6g")
    mi = []
    for name, frame, col in (("OLS_M1", full, "OLS_M1"), ("E2_OLS", coh, "E2:OLS")):
        for b, g in frame.groupby("basin"):
            res = morans_i(g[["ix", "iy"]].to_numpy(float) * CELL_M, g.rate.to_numpy() - g[col].to_numpy())
            mi.append({"model": name, "basin": b, "n": len(g), **res})
    pd.DataFrame(mi).to_csv(OUT / "morans_i_300m.csv", index=False, lineterminator="\n", float_format="%.6g")
    br = []
    for col in ("OLS_M1", "E2:OLS"):
        for (b, o), g in coh.groupby(["basin", "max_oiling"]):
            r = M.regression_metrics(g.rate, g[col])
            br.append({"model": col, "basin": b, "oiling": o, "n": len(g), "r2": r["r2"], "rmse": r["rmse"],
                       "mae": r["mae"], "bias": r["bias"]})
    pd.DataFrame(br).to_csv(OUT / "breakdown_basin_oiling.csv", index=False, lineterminator="\n", float_format="%.6g")
    feats = X.FAMILIES["E2"]
    dd = d.dropna(subset=feats + ["rate"])
    dd = dd[dd.cell.isin(x.observation_id)]
    lc = learning_curve(dd, feats)
    lc.to_csv(OUT / "learning_curve_E2_OLS.csv", index=False, lineterminator="\n", float_format="%.6g")
    v = vif(dd[feats])
    summary["vif_E2"] = v
    summary["n_cohort"] = int(len(dd))
    summary["note"] = ("gamma_over_variance at 100 m: share of variance differing between adjacent 100 m cells; an "
                       "indicator, not a formal measurement-error estimate. Learning curve and VIF are descriptive.")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    return vg, pd.DataFrame(mi), pd.DataFrame(br), lc, v


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    vg, mi, br, lc, v = run()
    print(vg[vg.lag_m.isin([100, 300, 1000, 5000])].round(3).to_string(index=False))
    print(mi.round(4).to_string(index=False))
    print(br.round(3).to_string(index=False))
    print(lc.round(4).to_string(index=False))
    print({k: round(x, 1) for k, x in v.items()})
