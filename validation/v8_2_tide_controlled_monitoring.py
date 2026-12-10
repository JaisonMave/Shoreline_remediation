"""E-V82-11a (pre-registered: docs/V8_2_TIDE_CONTROLLED_MONITORING_PROTOCOL.md): tide-controlled water-fraction indicators.

Stage 1 `extract`: re-read exactly the scenes of the V7.5 pilot (results/v7_5_monitoring/scenes_used.csv, fetched by id) with
the V7.5 reader and grid, and cache per-scene MNDWI on the block grid in data/raw/v8_2_tide_cache/ (git-ignored).
Stage 2 `analyse`: controls C0-C5 and the sensitivity runs from the cache and the V8.1 scene tide levels; writes
results/v8_2_tide/. Descriptive research only: no forecast, no marsh-loss or sea-level inference.

Run: python validation/v8_2_tide_controlled_monitoring.py extract    (public data via Microsoft Planetary Computer)
     python validation/v8_2_tide_controlled_monitoring.py analyse
"""
from __future__ import annotations

import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "validation"))

import v7_5_monitoring_pilot as V  # noqa: E402

CACHE = ROOT / "data/raw/v8_2_tide_cache"
OUT = ROOT / "results/v8_2_tide"
TIDE = ROOT / "results/v8_1_dashboard/scene_tide_stage.csv"
BAND, SEASON, SEED, N_BOOT = 0.15, (7, 8, 9), 20261210, 2000
SENS_BANDS = (0.10, 0.20)
MIN_YEARS, MIN_SCENES, MIN_SCENES_C5 = 6, 3, 2
C4_MIN_SCENES, C4_MIN_CLEAR = 15, 0.5
USABLE_CELL_SHARE = 0.70


def _sites() -> pd.DataFrame:
    sites = pd.read_csv(ROOT / "data/demo/p5_sites.csv", dtype={"cell": str, "cell_2km": str})
    sites = sites[(sites.status == "in_scope") & sites.cell_2km.isin(V.BLOCKS)].copy()
    ij = sites.cell.str.split("_", expand=True).astype(int)
    sites["ix"], sites["iy"] = ij[0], ij[1]
    return sites


def _grid(cells: pd.DataFrame):
    T, W, H, bounds = V.block_grid(cells)
    px = (np.arange(W) + 0.5) * V.RES + bounds[0]
    py = bounds[3] - (np.arange(H) + 0.5) * V.RES
    cx, cy = np.meshgrid(np.floor(px / V.CELL).astype(int), np.floor(py / V.CELL).astype(int))
    cell_of = np.char.add(np.char.add(cx.astype(str), "_"), cy.astype(str))
    return T, W, H, cell_of


def extract() -> None:
    import planetary_computer as pc
    import pystac_client
    cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1", modifier=pc.sign_inplace)
    sites, scenes = _sites(), pd.read_csv(ROOT / "results/v7_5_monitoring/scenes_used.csv", dtype={"block": str})
    CACHE.mkdir(parents=True, exist_ok=True)
    for b in V.BLOCKS:
        f = CACHE / f"{b}.npz"
        if f.exists():
            print(b, "cached", flush=True)
            continue
        T, W, H, cell_of = _grid(sites[sites.cell_2km == b])
        ids = list(scenes[scenes.block == b].scene)
        items = {it.id: it for chunk in range(0, len(ids), 50)
                 for it in cat.search(collections=["landsat-c2-l2"], ids=ids[chunk:chunk + 50]).items()}
        order = [i for i in ids if i in items]
        with ThreadPoolExecutor(6) as ex:
            res = list(ex.map(lambda i: V.read_scene(items[i], T, W, H), order))
        keep = [(i, r[0]) for i, r in zip(order, res) if r is not None]
        np.savez_compressed(f, scene=np.array([k for k, _ in keep]), mndwi=np.stack([m for _, m in keep]).astype("float32"),
                            cell_of=cell_of)
        print(b, len(keep), "of", len(ids), "scenes cached", flush=True)


def _theil_sen(years, values) -> float | None:
    years, values = np.asarray(years, float), np.asarray(values, float)
    if len(np.unique(years)) < MIN_YEARS:
        return None
    s = [(values[j] - values[i]) / (years[j] - years[i]) for i in range(len(years)) for j in range(i + 1, len(years))
         if years[j] != years[i]]
    return float(np.median(s))


def _cell_years_median(stack, cell_of, wanted, years, mask_scenes, min_scenes):
    """Per cell-year water fraction from the pixel median of the selected scenes (V7.5 rule)."""
    rows = []
    flat_cells = cell_of.ravel()
    sel_cells = np.isin(flat_cells, list(wanted))
    for y in np.unique(years):
        idx = np.where((years == y) & mask_scenes)[0]
        if len(idx) == 0:
            continue
        m = stack[idx].reshape(len(idx), -1)[:, sel_cells]
        n = np.sum(~np.isnan(m), axis=0)
        with np.errstate(all="ignore"):
            med = np.nanmedian(m, axis=0)
        ok = n >= min_scenes
        df = pd.DataFrame({"cell": flat_cells[sel_cells][ok], "water": (med[ok] > 0).astype(float)})
        for cell, g in df.groupby("cell"):
            rows.append({"cell": cell, "year": int(y), "wf": float(g.water.mean()), "n_pixels": len(g)})
    return pd.DataFrame(rows)


def _cell_years_matched(stack, cell_of, wanted, years, tide, ref, band):
    """C2: per pixel-year, the clear observation of the scene whose tide is nearest ref (within band)."""
    rows = []
    flat_cells = cell_of.ravel()
    sel_cells = np.isin(flat_cells, list(wanted))
    for y in np.unique(years):
        idx = np.where((years == y) & np.isfinite(tide) & (np.abs(tide - ref) <= band))[0]
        if len(idx) == 0:
            continue
        idx = idx[np.argsort(np.abs(tide[idx] - ref), kind="stable")]
        m = stack[idx].reshape(len(idx), -1)[:, sel_cells]
        first = np.argmax(~np.isnan(m), axis=0)
        val = m[first, np.arange(m.shape[1])]
        ok = ~np.isnan(val)
        df = pd.DataFrame({"cell": flat_cells[sel_cells][ok], "water": (val[ok] > 0).astype(float)})
        for cell, g in df.groupby("cell"):
            rows.append({"cell": cell, "year": int(y), "wf": float(g.water.mean()), "n_pixels": len(g)})
    return pd.DataFrame(rows)


def _scene_cell_wf(stack, cell_of, wanted):
    """C4 input: per scene and cell, share of clear pixels with MNDWI > 0 (cell used if >= 50 % of its pixels are clear)."""
    flat = cell_of.ravel()
    out = []
    for cell in wanted:
        px = np.where(flat == cell)[0]
        if len(px) == 0:
            continue
        v = stack.reshape(stack.shape[0], -1)[:, px]
        clear = ~np.isnan(v)
        share = clear.mean(axis=1)
        with np.errstate(all="ignore"):
            wf = np.where(clear.sum(axis=1) > 0, np.nansum(v > 0, axis=1) / np.maximum(clear.sum(axis=1), 1), np.nan)
        out.append((cell, wf, share))
    return out


def _ols_year_tide(year, tide, wf, with_tide=True):
    X = np.column_stack([np.ones_like(year), year - 2019.0] + ([tide] if with_tide else []))
    beta, *_ = np.linalg.lstsq(X, wf, rcond=None)
    resid = wf - X @ beta
    dof = len(wf) - X.shape[1]
    if dof <= 0:
        return None
    s2 = resid @ resid / dof
    cov = s2 * np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(cov))
    from scipy.stats import t as tdist
    p = [float(2 * tdist.sf(abs(b / s), dof)) if s > 0 else float("nan") for b, s in zip(beta, se)]
    return beta, p


def _trends(cy: pd.DataFrame) -> dict:
    return {cell: _theil_sen(g.year, g.wf) for cell, g in cy.groupby("cell")}


def analyse() -> dict:
    sites = _sites()
    tide_all = pd.read_csv(TIDE, dtype={"block": str})
    scenes = pd.read_csv(ROOT / "results/v7_5_monitoring/scenes_used.csv", dtype={"block": str})
    v75 = pd.read_csv(ROOT / "results/v7_5_monitoring/cell_year_indicators.csv", dtype={"block": str, "cell": str})
    rng = np.random.default_rng(SEED)
    trend_rows, cy_rows, retention, c4_rows = [], [], [], []
    repro = {"max_abs_diff": 0.0, "n_compared": 0, "missing": 0}
    for b in V.BLOCKS:
        z = np.load(CACHE / f"{b}.npz")
        stack, sc, cell_of = z["mndwi"], z["scene"], z["cell_of"]
        meta = scenes[scenes.block == b].drop_duplicates("scene").set_index("scene").loc[sc]
        tide = tide_all[tide_all.block == b].drop_duplicates("scene").set_index("scene")
        years = meta.year.to_numpy()
        month = pd.to_datetime(meta.datetime, format="ISO8601").dt.month.to_numpy()
        tl = tide.reindex(sc).water_level_m_mllw.to_numpy(dtype=float)
        ref = float(np.nanmedian(tl))
        wanted = set(sites[sites.cell_2km == b].cell)
        season = np.isin(month, SEASON)
        controls = {"C0": _cell_years_median(stack, cell_of, wanted, years, np.ones(len(sc), bool), MIN_SCENES),
                    "C1": _cell_years_median(stack, cell_of, wanted, years, np.abs(tl - ref) <= BAND, MIN_SCENES),
                    "C2": _cell_years_matched(stack, cell_of, wanted, years, tl, ref, BAND),
                    "C3": _cell_years_median(stack, cell_of, wanted, years, season, MIN_SCENES),
                    "C5": _cell_years_median(stack, cell_of, wanted, years, season & (np.abs(tl - ref) <= BAND), MIN_SCENES_C5)}
        for bw in SENS_BANDS:
            controls[f"C1_band{bw:.2f}"] = _cell_years_median(stack, cell_of, wanted, years, np.abs(tl - ref) <= bw, MIN_SCENES)
            controls[f"C2_band{bw:.2f}"] = _cell_years_matched(stack, cell_of, wanted, years, tl, ref, bw)
        # C0 must reproduce V7.5 exactly (software check)
        ref75 = v75[v75.block == b].set_index(["cell", "year"]).water_fraction
        c0 = controls["C0"].set_index(["cell", "year"]).wf.round(4)
        both = ref75.index.intersection(c0.index)
        repro["n_compared"] += len(both)
        repro["missing"] += len(ref75.index.difference(c0.index)) + len(c0.index.difference(ref75.index))
        if len(both):
            repro["max_abs_diff"] = max(repro["max_abs_diff"], float((ref75.loc[both] - c0.loc[both]).abs().max()))
        for name, cy in controls.items():
            tr = _trends(cy) if len(cy) else {}
            for cell, t in tr.items():
                trend_rows.append({"block": b, "control": name, "cell": cell, "trend": t})
            cy_rows += [{"block": b, "control": name, **r} for r in cy.to_dict("records")] if name in ("C0", "C1", "C2", "C3", "C5") else []
            retention.append({"block": b, "control": name, "cell_years": int(len(cy)),
                              "cells_with_trend": int(sum(t is not None for t in tr.values())),
                              "years_with_data": int(cy.year.nunique()) if len(cy) else 0,
                              "scenes_selected": int({"C0": len(sc), "C1": np.sum(np.abs(tl - ref) <= BAND),
                                                      "C3": season.sum(), "C5": np.sum(season & (np.abs(tl - ref) <= BAND))}
                                                     .get(name, np.sum(np.abs(tl - ref) <= (BAND if name == "C2" else
                                                          float(name.split("band")[-1]) if "band" in name else BAND))))})
        ok_t = np.isfinite(tl)
        for cell, wf, share in _scene_cell_wf(stack[ok_t], cell_of, wanted):
            use = (share >= C4_MIN_CLEAR) & np.isfinite(wf)
            yy, tt, ww = years[ok_t][use].astype(float), tl[ok_t][use], wf[use]
            if use.sum() < C4_MIN_SCENES or len(np.unique(yy)) < MIN_YEARS:
                continue
            full, red = _ols_year_tide(yy, tt, ww), _ols_year_tide(yy, tt, ww, with_tide=False)
            if full is None or red is None:
                continue
            c4_rows.append({"block": b, "cell": cell, "n_scenes": int(use.sum()), "n_years": int(len(np.unique(yy))),
                            "trend_adj": float(full[0][1]), "p_year": full[1][1], "tide_coef": float(full[0][2]),
                            "p_tide": full[1][2], "trend_year_only": float(red[0][1]), "ref_level_m": round(ref, 3)})
    trends = pd.DataFrame(trend_rows)
    c4 = pd.DataFrame(c4_rows)
    for r in c4.to_dict("records"):
        trends = pd.concat([trends, pd.DataFrame([{"block": r["block"], "control": "C4", "cell": r["cell"], "trend": r["trend_adj"]},
                                                  {"block": r["block"], "control": "C4_no_tide", "cell": r["cell"],
                                                   "trend": r["trend_year_only"]}])], ignore_index=True)
    for b in V.BLOCKS:
        n4 = int((c4.block == b).sum()) if len(c4) else 0
        retention += [{"block": b, "control": "C4", "cell_years": None, "cells_with_trend": n4,
                       "years_with_data": int(c4[c4.block == b].n_years.min()) if n4 else 0, "scenes_selected": None}]
    ret = pd.DataFrame(retention)
    c0_cells = trends[(trends.control == "C0") & trends.trend.notna()]
    n_c0 = len(c0_cells)

    def boot(v):
        v = np.asarray(v, float)
        if len(v) < 3:
            return (None, None)
        bs = [np.median(rng.choice(v, len(v))) for _ in range(N_BOOT)]
        return tuple(round(float(x), 5) for x in np.percentile(bs, [5, 95]))

    block_sum, paired = [], []
    base = c0_cells.set_index(["block", "cell"]).trend
    for (b, ctl), g in trends[trends.trend.notna()].groupby(["block", "control"]):
        lo, hi = boot(g.trend)
        block_sum.append({"block": b, "control": ctl, "n_cells": len(g), "median_trend": round(float(g.trend.median()), 5),
                          "ci90_lo": lo, "ci90_hi": hi})
        if ctl != "C0":
            j = g.set_index(["block", "cell"]).trend
            common = j.index.intersection(base.index)
            if len(common):
                d = j.loc[common] - base.loc[common]
                sign = (np.sign(j.loc[common]) != np.sign(base.loc[common])) & (base.loc[common] != 0)
                paired.append({"block": b, "control": ctl, "n_paired": len(common), "median_change": round(float(d.median()), 5),
                               "share_sign_change": round(float(sign.mean()), 3)})
    usable = {}
    for ctl in ("C1", "C2", "C3", "C4", "C5"):
        r = ret[ret.control == ctl]
        share = r.cells_with_trend.sum() / n_c0 if n_c0 else 0
        usable[ctl] = {"cells_with_trend": int(r.cells_with_trend.sum()), "share_of_c0_cells": round(float(share), 3),
                       "min_years_any_block": int(r.years_with_data.min()),
                       "usable": bool(share >= USABLE_CELL_SHARE and r.years_with_data.min() >= MIN_YEARS)}
    tide_eff = []
    for b, g in c4.groupby("block") if len(c4) else []:
        tide_eff.append({"block": b, "n_cells": len(g), "median_tide_coef": round(float(g.tide_coef.median()), 4),
                         "share_pos_sig": round(float(((g.tide_coef > 0) & (g.p_tide < 0.05)).mean()), 3)})
    tide_eff = pd.DataFrame(tide_eff)
    n_blocks_tide = int((tide_eff.share_pos_sig >= 0.5).sum()) if len(tide_eff) else 0
    if usable["C4"]["usable"] and n_blocks_tide >= 4:
        decision = "SHOW_C4_NEXT_TO_C0"
    elif usable["C1"]["usable"]:
        decision = "SHOW_C1_NEXT_TO_C0"
    else:
        decision = "KEEP_C0_DESCRIPTIVE_WITH_UPDATED_CAVEAT"
    from scipy.stats import spearmanr
    obs = sites.set_index("cell").observed_rate
    rho = {}
    for ctl in ("C0", "C1", "C4"):
        t = trends[(trends.control == ctl) & trends.trend.notna()].set_index("cell").trend
        o = obs.reindex(t.index)
        ok = o.notna()
        if ok.sum() > 5:
            r = spearmanr(t[ok], o[ok])
            rho[ctl] = {"rho": round(float(r.statistic), 3), "p": float(f"{r.pvalue:.3g}"), "n": int(ok.sum())}
    OUT.mkdir(parents=True, exist_ok=True)
    trends.to_csv(OUT / "cell_trends_by_control.csv", index=False, lineterminator="\n")
    pd.DataFrame(cy_rows).to_csv(OUT / "cell_year_by_control.csv", index=False, lineterminator="\n")
    c4.to_csv(OUT / "c4_regressions.csv", index=False, lineterminator="\n")
    ret.to_csv(OUT / "retention.csv", index=False, lineterminator="\n")
    pd.DataFrame(block_sum).to_csv(OUT / "block_summary.csv", index=False, lineterminator="\n")
    pd.DataFrame(paired).to_csv(OUT / "paired_change.csv", index=False, lineterminator="\n")
    tide_eff.to_csv(OUT / "tide_effect.csv", index=False, lineterminator="\n")
    summary = {"experiment_id": "E-V82-11a", "status": "DESCRIPTIVE", "protocol": "docs/V8_2_TIDE_CONTROLLED_MONITORING_PROTOCOL.md",
               "c0_reproduces_v7_5": repro, "n_c0_cells_with_trend": n_c0, "usable": usable,
               "blocks_with_majority_positive_significant_tide_coef": n_blocks_tide, "decision": decision,
               "spearman_trend_vs_2010_2015_observed_rate": rho,
               "caveats": ["descriptive; spatially dependent cells; bootstrap intervals under-cover",
                           "gauges 19-49 km away", "MNDWI > 0 threshold unvalidated",
                           "no marsh-loss or sea-level inference"]}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    files = sorted(p.name for p in OUT.glob("*") if p.name != "SHA256SUMS.txt")
    (OUT / "SHA256SUMS.txt").write_text("".join(f"{hashlib.sha256((OUT / f).read_bytes()).hexdigest()}  {f}\n" for f in files),
                                        encoding="utf-8")
    return summary


if __name__ == "__main__":
    {"extract": extract, "analyse": lambda: print(json.dumps(analyse(), indent=2))}[sys.argv[1]]()
