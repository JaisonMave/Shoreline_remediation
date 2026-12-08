"""Replay baseline date attribution and score the frozen TXY-3.0 cohort."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import planetary_computer as pc
import pystac_client
import rasterio
from pyproj import Geod
from rasterio.enums import Resampling
from rasterio.warp import transform_geom
from scipy.stats import rankdata
from shapely.geometry import shape

from naip_edge_extract import land_of, ndvi_of, otsu, read_on_grid

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "external" / "txy_marsh_v2"
OUT = ROOT / "results" / "txy_edge_v3"
EXPECTED = "38b0667ad952df4fadbfc3a5987918a639a09c84aed927fc187591aa64eed3e1"


def verify_freezes():
    for folder in ("txy_edge_v3", "external_chem_v3"):
        record = dict(line.split(": ", 1) for line in
                      (ROOT / "results" / folder / "protocol_freeze.txt").read_text(
                          encoding="utf-8").splitlines())
        content = (ROOT / record["file"]).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(content).hexdigest() != record["sha256_lf"]:
            raise RuntimeError(f"Freeze mismatch: {folder}")
    path = SOURCE / "eligible_prefeatures.csv"
    if hashlib.sha256(path.read_bytes()).hexdigest() != EXPECTED:
        raise RuntimeError("Frozen cohort digest mismatch")


def points(cells, transform, width, height):
    offset = (np.arange(10) + 0.5) * 10
    xs = cells.ix.to_numpy()[:, None] * 100 + offset
    ys = cells.iy.to_numpy()[:, None] * 100 + offset
    cols = np.clip(((xs - transform.c) / 16).astype(int), 0, width - 1)
    rows = np.clip(((transform.f - ys) / 16).astype(int), 0, height - 1)
    return (np.repeat(rows, 10, axis=1), np.tile(cols, (1, 10)))


def classify_year(items, cell_rows, cell_cols, transform, year, inventory=None):
    n = len(cell_rows)
    values = np.full((n, 100), np.nan, dtype=np.float32)
    dates = np.full((n, 100), "", dtype="U10")
    records = []
    for item in items:
        if item.datetime is None or item.datetime.year != year:
            raise ValueError(f"Invalid {year} scene date: {item.id}")
        geom = shape(transform_geom("EPSG:4326", "EPSG:32615", item.geometry))
        minx, miny, maxx, maxy = geom.bounds
        x = transform.c + (cell_cols + .5) * 16
        y = transform.f - (cell_rows + .5) * 16
        hit = (x >= minx - 16) & (x <= maxx + 16) & (y >= miny - 16) & (y <= maxy + 16)
        need = hit & ~np.isfinite(values)
        if not need.any():
            continue
        row0, row1 = int(cell_rows[need].min()), int(cell_rows[need].max()) + 1
        col0, col1 = int(cell_cols[need].min()), int(cell_cols[need].max()) + 1
        grid = transform * rasterio.Affine.translation(col0, row0)
        href = pc.sign(item.assets["image"].href)
        if inventory is None:
            with rasterio.open(href) as src:
                factor = max(1, int(16 / abs(src.transform.a)))
                red, nir = src.read([1, 4], out_shape=(2, src.height // factor,
                                                       src.width // factor),
                                    resampling=Resampling.average)
            ndvi = ndvi_of(red, nir)
            valid = np.isfinite(ndvi)
            if not valid.any():
                raise RuntimeError(f"No valid Otsu pixels in {item.id}")
            t_ndvi = otsu(ndvi[valid])
            t_nir = otsu(nir[valid].astype("float32"), value_range=(0, 256))
        else:
            t_ndvi = float(inventory.loc[item.id, "t_ndvi"])
            t_nir = float(inventory.loc[item.id, "t_nir"])
        bands = read_on_grid(href, grid, col1 - col0, row1 - row0, bands=(1, 4))
        raster = land_of(bands[0], bands[1], t_ndvi, t_nir)
        rr = np.clip(cell_rows - row0, 0, row1 - row0 - 1)
        cc = np.clip(cell_cols - col0, 0, col1 - col0 - 1)
        sampled = raster[rr, cc]
        take = need & np.isfinite(sampled)
        values[take] = sampled[take]
        dates[take] = item.datetime.date().isoformat()
        records.append({"item_id": item.id, "date": item.datetime.date().isoformat(),
                        "t_ndvi": t_ndvi, "t_nir": t_nir,
                        "filled_sample_positions": int(take.sum())})
        print(f"{year} {item.id}: {int(take.sum())} positions", flush=True)
    return values, dates, records


def summarize_samples(values, dates):
    fraction = np.full(len(values), np.nan)
    coverage = np.isfinite(values).mean(axis=1)
    date = np.full(len(values), "", dtype="U10")
    reason = []
    for i, row in enumerate(values):
        finite = np.isfinite(row)
        unique = np.unique(dates[i, finite])
        if coverage[i] < .90:
            reason.append("coverage_below_0.90")
        elif len(unique) != 1 or unique[0] == "":
            reason.append("mixed_or_missing_date")
        else:
            fraction[i] = row[finite].mean()
            date[i] = unique[0]
            reason.append("eligible")
    return fraction, coverage, date, reason


def metrics(df):
    obs = df.obs.to_numpy(float)
    result = {"n": len(obs)}
    for model in ["M1", "M0", "Zero"]:
        pred = df[model].to_numpy(float)
        err = pred - obs
        den = np.sum((obs - obs.mean()) ** 2)
        rho = None
        rank_obs = np.round(obs, 12)
        rank_pred = np.round(pred, 12)
        if len(obs) > 1 and np.ptp(rank_obs) > 0 and np.ptp(rank_pred) > 0:
            rho = float(np.corrcoef(rankdata(rank_obs), rankdata(rank_pred))[0, 1])
        result[model] = {
            "mae": float(np.mean(np.abs(err))),
            "rmse": float(np.sqrt(np.mean(err ** 2))),
            "bias": float(np.mean(err)),
            "rho": rho,
            "r2": float(1 - np.sum(err ** 2) / den)
            if np.ptp(rank_obs) > 0 else None}
    for model in ["M0", "Zero"]:
        denom = result[model]["mae"]
        result[f"skill_vs_{model}"] = (1 - result["M1"]["mae"] / denom
                                        if denom > 0 else None)
    result["M1_coverage"] = float(np.mean(
        (obs >= df.M1.to_numpy() - 3.1589064743499446)
        & (obs <= df.M1.to_numpy() + 2.8815380261563366)))
    return result


def flatten(metrics_result):
    out = {}
    for k, v in metrics_result.items():
        if isinstance(v, dict):
            out.update({f"{k}_{name}": val for name, val in v.items()})
        else:
            out[k] = v
    return out


def score_with_bootstrap(df):
    grouped = [g for _, g in df.groupby("block", sort=True)]
    blocks = pd.DataFrame([g[["obs", "M1", "M0", "Zero"]].mean() for g in grouped])
    summary = {"n_blocks": len(grouped), "unstable_fewer_than_10": len(grouped) < 10}
    summary["cell"] = metrics(df)
    summary["block"] = metrics(blocks)
    draws = {"cell": [], "block": []}
    rng = np.random.default_rng(20261207)
    for _ in range(1000):
        ix = rng.integers(0, len(grouped), len(grouped))
        draws["cell"].append(flatten(metrics(pd.concat([grouped[i] for i in ix],
                                                        ignore_index=True))))
        draws["block"].append(flatten(metrics(blocks.iloc[ix])))
    for level in draws:
        table = pd.DataFrame(draws[level])
        cis = {}
        for col in table:
            vals = pd.to_numeric(table[col], errors="coerce").dropna()
            cis[col] = {"lower": float(vals.quantile(.05)) if len(vals) else None,
                        "upper": float(vals.quantile(.95)) if len(vals) else None,
                        "finite_draws": len(vals)}
        summary[level + "_bootstrap_90"] = cis
    return summary


def self_test():
    v = np.ones((3, 100))
    dates = np.full((3, 100), "2012-06-01", dtype="U10")
    dates[1, 0] = "2012-05-22"
    v[2, :11] = np.nan
    _, coverage, _, reason = summarize_samples(v, dates)
    assert reason == ["eligible", "mixed_or_missing_date", "coverage_below_0.90"]
    assert coverage[2] == .89
    d = pd.DataFrame({"obs": [1., 2., 3.], "M1": [1., 2., 3.],
                      "M0": [0., 0., 0.], "Zero": [0., 0., 0.]})
    m = metrics(d)
    assert m["M1"]["mae"] == 0 and m["M1"]["r2"] == 1
    assert m["M0"]["rho"] is None and m["skill_vs_M0"] == 1
    d["M0"] = [.5712866414618777, .5712866414618776, .5712866414618777]
    assert metrics(d)["M0"]["rho"] is None


def rescore_saved_cells():
    verify_freezes()
    cells = pd.read_csv(OUT / "cell_results.csv")
    original = pd.read_csv(SOURCE / "eligible_prefeatures.csv")
    results_path = OUT / "txy_results.json"
    results = json.loads(results_path.read_text(encoding="utf-8"))
    if len(cells) != 279 or cells.cell_id.nunique() != 279:
        raise ValueError("Saved cell results do not contain the frozen cohort")
    fields = ["ix", "iy", "center_lon", "center_lat", "land_fraction_2012",
              "water_1km_t0", "water_250m_t0", "log_fetch", "pre_rate"]
    if (not cells.cell_id.equals(original.cell_id)
            or not np.allclose(cells[fields], original[fields], rtol=0, atol=1e-12)):
        raise ValueError("Saved cells differ from frozen cohort")
    card = json.loads((ROOT / "models" / "p5_edge_loss_v1.json").read_text(encoding="utf-8"))
    predictors = ["water_1km_t0", "water_250m_t0", "log_fetch", "pre_rate"]
    predicted = np.column_stack([np.ones(len(cells)), cells[predictors]]) @ card["coefficients"]
    if (not np.allclose(cells.M1, predicted, rtol=0, atol=1e-12)
            or not np.allclose(cells.M0, .5712866414618777, rtol=0, atol=1e-12)
            or not np.allclose(cells.Zero, 0, rtol=0, atol=0)):
        raise ValueError("Saved predictions differ from frozen models")
    for year in ("2018", "2016"):
        rate = f"rate_{year}"
        selected = cells.loc[cells[rate].notna()].copy().rename(columns={rate: "obs"})
        if len(selected) != results[year]["eligible"]:
            raise ValueError(f"{year} saved scoring count differs from extraction")
        if len(selected):
            days = (pd.to_datetime(selected[f"date_{year}"])
                    - pd.to_datetime(selected.baseline_date)).dt.days
            expected = ((selected.land_fraction_2012 - selected[f"fraction_{year}"])
                        * 100 / (days / 365.25))
            if (days.le(0).any()
                    or not np.allclose(selected.obs, expected, rtol=0, atol=1e-12)):
                raise ValueError(f"{year} saved rates disagree with dated fractions")
            results[year]["metrics"] = score_with_bootstrap(selected)
    results_path.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n",
                            encoding="utf-8")


def main():
    verify_freezes()
    cells = pd.read_csv(SOURCE / "eligible_prefeatures.csv")
    predictors = ["water_1km_t0", "water_250m_t0", "log_fetch", "pre_rate"]
    if (len(cells) != 279 or cells.cell_id.nunique() != 279
            or not cells.prefeature_eligible.all()
            or not np.isfinite(cells[predictors].to_numpy()).all()):
        raise ValueError("Invalid frozen TXY cohort")
    card = json.loads((ROOT / "models" / "p5_edge_loss_v1.json").read_text(encoding="utf-8"))
    cells["M1"] = np.column_stack([np.ones(len(cells)), cells[predictors]]) @ np.array(card["coefficients"])
    cells["M0"], cells["Zero"] = .5712866414618777, 0.
    cells["block"] = (cells.ix // 20).astype(str) + "_" + (cells.iy // 20).astype(str)
    with rasterio.open(ROOT / "data" / "raw" / "txy_v2" / "land16.tif") as src:
        transform = src.transform
        rows, cols = points(cells, transform, src.width, src.height)
        saved = src.read(1)[rows, cols]
    inv = pd.read_csv(SOURCE / "naip_2012_scene_inventory.csv").set_index("item_id")
    catalog = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")
    bbox = [cells.center_lon.min() - .003, cells.center_lat.min() - .003,
            cells.center_lon.max() + .003, cells.center_lat.max() + .003]
    searches = {}
    for year in [2012, 2016, 2018]:
        found = list(catalog.search(collections=["naip"], bbox=bbox,
                                    datetime=f"{year}-01-01/{year}-12-31").items())
        searches[year] = {item.id: item for item in found}
        if not found:
            raise RuntimeError(f"No {year} NAIP items cover cohort")
    baseitems = [searches[2012][i] for i in inv.index if i in searches[2012]]
    if set(searches[2012]) - set(inv.index):
        raise RuntimeError("Catalog returns 2012 scene not in frozen inventory")
    baseline, bdates, brecord = classify_year(baseitems, rows, cols, transform, 2012, inv)
    same = np.all((np.isnan(baseline) & np.isnan(saved)) | (baseline == saved), axis=1)
    bf, bv, bd, br = summarize_samples(baseline, bdates)
    same &= np.isclose(bf, cells.land_fraction_2012.to_numpy(), atol=1e-6, equal_nan=False)
    cells["baseline_reproduced"] = same
    cells["baseline_reason"] = np.where(same, br, "baseline_replay_mismatch")
    cells["baseline_date"] = bd
    all_results = {}
    inventory = {2012: brecord}
    _, _, distance = Geod(ellps="WGS84").inv(
        np.full(len(cells), -94.7975), np.full(len(cells), 29.3635),
        cells.center_lon.to_numpy(), cells.center_lat.to_numpy())
    cells["distance_km"] = distance / 1000
    for year in [2018, 2016]:
        items = [searches[year][k] for k in sorted(searches[year])]
        value, date, records = classify_year(items, rows, cols, transform, year)
        inventory[year] = records
        frac, valid, endpoint, reason = summarize_samples(value, date)
        cells[f"valid_{year}"] = valid
        cells[f"fraction_{year}"] = frac
        cells[f"date_{year}"] = endpoint
        cells[f"reason_{year}"] = reason
        days = (pd.to_datetime(endpoint, errors="coerce")
                - pd.to_datetime(bd, errors="coerce")).days.to_numpy()
        ok = same & (np.array(br) == "eligible") & (np.array(reason) == "eligible") & (days > 0)
        cells[f"rate_{year}"] = np.where(ok, (bf - frac) * 100 / (days / 365.25), np.nan)
        selected = cells.loc[ok].copy().rename(columns={f"rate_{year}": "obs"})
        summary = {"eligible": len(selected), "baseline_replay_mismatch": int((~same).sum()),
                   "baseline_reasons": pd.Series(br).value_counts().to_dict(),
                   "endpoint_reasons": pd.Series(reason).value_counts().to_dict()}
        if not selected.empty:
            summary["metrics"] = score_with_bootstrap(selected)
            selected["distance_bin_km"] = pd.cut(selected.distance_km, [0, 10, 25, 50, np.inf],
                                                right=False)
            selected["residual"] = selected.M1 - selected.obs
            summary["exploratory_distance"] = selected.groupby(
                "distance_bin_km", observed=True).agg(
                    n=("obs", "size"), mean_distance_km=("distance_km", "mean"),
                    mean_residual=("residual", "mean")).reset_index().astype(
                        {"distance_bin_km": str}).to_dict(orient="records")
        all_results[str(year)] = summary
    cells.to_csv(OUT / "cell_results.csv", index=False)
    (OUT / "scene_inventory.json").write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    (OUT / "txy_results.json").write_text(json.dumps(all_results, indent=2, allow_nan=False)
                                           + "\n", encoding="utf-8")
    print(json.dumps({year: {"eligible": r["eligible"]} for year, r in all_results.items()}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--rescore", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        print("TXY-3.0 self-test passed")
    elif args.rescore:
        rescore_saved_cells()
        print("TXY-3.0 saved cells rescored")
    else:
        main()
