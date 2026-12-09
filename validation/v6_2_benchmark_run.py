"""V6.2 Session 3, Task B: marsh-edge retreat benchmark comparison on already-opened, stored per-unit results.

Run:  python -m validation.v6_2_benchmark_run
Reads only stored files (listed with SHA-256 in the manifest); no imagery, no network, no refit of any model.
Every analysis here is a POST-HOC re-analysis of outcomes opened under their own protocols, not a new test.
Writes results/v6_2_regional/benchmarks/{summary.csv, by_group.csv, by_breakdown.csv, drops.csv, manifest.json}.
Sign convention: m/yr, retreat > 0; errors = predicted - observed.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import benchmark_compare as BC  # noqa: E402
from src.shoreline_remediation import point_forecasts as PF  # noqa: E402

OUT = ROOT / "results" / "v6_2_regional" / "benchmarks"
P2_PRED = ROOT / "results" / "p2_basin_holdout" / "predictions.csv"
P5_SITES = ROOT / "data" / "demo" / "p5_sites.csv"
TXY_CELLS = ROOT / "results" / "txy_edge_v3" / "cell_results.csv"
MPX_UNITS = ROOT / "results" / "map_point_external_check_v1" / "unit_forecasts.csv"
MPX_TRANSECTS = ROOT / "results" / "map_point_external_check_v1" / "transect_rates_GB-1.0.csv"
MPX_ATTRITION = ROOT / "results" / "map_point_external_check_v1" / "attrition.csv"
CARD = ROOT / "models" / "p5_edge_loss_v1.json"
HT_CARD = ROOT / "models" / "hier_transfer_v1.json"
INPUTS = [P2_PRED, P5_SITES, TXY_CELLS, MPX_UNITS, MPX_TRANSECTS, MPX_ATTRITION, CARD, HT_CARD]


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _offsets() -> tuple[float, float]:
    off = json.loads(CARD.read_text(encoding="utf-8"))["interval_offsets"]
    return float(off[0]), float(off[1])


def build_louisiana() -> BC.Dataset:
    """Held-out basins of P2 (Barataria, Breton; Terrebonne is training-only). edge_loss_v1 = P2 model M1 refitted on the
    other basins (leave-one-basin-out), read from the stored predictions."""
    p = pd.read_csv(P2_PRED)
    s = pd.read_csv(P5_SITES)
    s = s[s.status == "in_scope"][["cell", "water_1km_2010", "water_250m_2010", "fetch_mean_m", "pre_rate", "observed_rate",
                                   "p2_heldout_M1", "lat", "lon"]]
    u = p.merge(s, on="cell", how="left", validate="one_to_one")
    assert np.allclose(u.rate, u.observed_rate, atol=1e-4), "P2 predictions and p5_sites disagree on the observed rate"
    assert np.allclose(u.M1, u.p2_heldout_M1, atol=1e-4), "P2 predictions and p5_sites disagree on M1"
    u = u.rename(columns={"cell": "unit_id", "water_1km_2010": "water_1km", "water_250m_2010": "water_250m",
                          "rate": "observed", "M1": "edge_loss_v1_lobo", "M0": "p2_M0_training_mean"})
    u["group"] = u.cell_2km.astype(str)
    u["fold"] = u.basin
    u["region"] = "louisiana_northern_gulf_salt_marsh"
    u["eligible"] = True            # P2 in_scope = 10A salt-marsh edge cell in the 2010 edge band with valid inputs
    u["horizon_yr"] = 5.0
    u["period"] = "NAIP 2010-2015"
    return BC.Dataset(
        "LA_P2_heldout_basins", u,
        estimand="NAIP 2010-2015 land-loss rate per 100 m edge cell (m/yr, retreat>0), 5 yr; unit = edge cell; "
                 "held-out basins Barataria and Breton; blocks = cell_2km",
        protocol="P2 (validation/p2_basin_holdout.py; results/p2_basin_holdout/)", post_hoc=True,
        notes="Outcomes opened in P2. B2/B2m for Barataria use Breton only and vice versa (Terrebonne is not in the "
              "evaluation set); P2's own M0 (training-basin mean incl. Terrebonne) is kept as predictor P2_M0.")


def _el(lo_off, hi_off, col, label, in_sample=False, name="edge_loss_v1"):
    return BC.stored(name, col, lo_offset=lo_off, hi_offset=hi_off, label=label, in_sample=in_sample)


def louisiana_predictors() -> list[BC.Predictor]:
    lo, hi = _offsets()
    return BC.standard_baselines() + [
        _el(lo, hi, "edge_loss_v1_lobo", "edge_loss_v1, P2 leave-one-basin-out REFIT (stored, not the all-data fit); interval = deployed "
            "card offsets, calibrated on pooled LOBO residuals that include these cells (in-sample interval)"),
        BC.stored("P2_M0", "p2_M0_training_mean", label="P2 M0: mean rate of the other training basins (stored; includes Terrebonne)"),
        BC.ht_rev2("HT-1.0r2_prior", None, "HT-1.0 rev. 2 predict function, prior site term (mu_a is the mean of all three Louisiana "
                   "basin terms, so it includes the held-out basins: IN-SAMPLE)", in_sample=True),
        BC.ht_rev2("HT-1.0r2_site", lambda r: f"louisiana:{r['basin']}", "HT-1.0 rev. 2, Louisiana basin site term and shared slopes "
                   "fitted on these cells (IN-SAMPLE)", in_sample=True),
    ]


def build_texas(period: str) -> BC.Dataset:
    """TXY-3.0 cells; period '2018' (2012 -> 2018) or '2016' (2012 -> 2016). Outcomes opened and stored in results/txy_edge_v3/."""
    t = pd.read_csv(TXY_CELLS)
    y = f"rate_{period}"
    u = pd.DataFrame({"unit_id": t.cell_id, "group": t.block.astype(str), "fold": t.block.astype(str),
                      "region": "texas_upper_coast", "observed": t[y], "pre_rate": t.pre_rate,
                      "water_1km": t.water_1km_t0, "water_250m": t.water_250m_t0, "fetch_mean_m": t.fetch_mean_m,
                      "edge_loss_v1_card": t.M1, "txy_M0_training_mean": t.M0})
    ok_rows = (t.prefeature_eligible & t.baseline_reproduced & (t[f"reason_{period}"] == "eligible"))
    u["eligible"] = ok_rows.to_numpy()
    u["ineligible_reason"] = np.where(ok_rows, "", t[f"reason_{period}"].where(t[f"reason_{period}"] != "eligible", t.eligibility_reason))
    d0 = pd.to_datetime(t.baseline_date, errors="coerce")
    d1 = pd.to_datetime(t[f"date_{period}"], errors="coerce")
    hz = ((d1 - d0).dt.days / 365.25)[ok_rows]
    u["horizon_yr"] = (d1 - d0).dt.days / 365.25
    u["period"] = f"2012 -> {period}"
    return BC.Dataset(
        f"TX_TXY3_{period}", u,
        estimand=f"NAIP land-fraction rate, baseline ~2012-06 -> {period} (median horizon {hz.median():.2f} yr), m/yr retreat>0; "
                 "unit = 100 m edge cell; blocks = 2 km cells (53 in 2018 set)",
        protocol="TXY-3.0 (results/txy_edge_v3/; scored under that protocol)", post_hoc=True,
        notes="Texas outcomes already opened and stored; this is a post-hoc diagnostic, not a new test. No post-2018 "
              "outcome is used or requested (HT-1.0 Tier 2 is unspent).")


def texas_predictors() -> list[BC.Predictor]:
    lo, hi = _offsets()
    return BC.standard_baselines() + [
        _el(lo, hi, "edge_loss_v1_card", "edge_loss_v1 as-is: all-data Louisiana fit applied to Texas (stored M1; no refit); interval = deployed "
            "card offsets (Louisiana-calibrated)"),
        BC.stored("TXY_M0", "txy_M0_training_mean", label="TXY-3.0 M0: Louisiana training-mean rate (stored)"),
        BC.ht_rev2("HT-1.0r2_prior", None, "HT-1.0 rev. 2 predict function, prior (uncalibrated) site term; slopes were fitted on "
                   "Louisiana and gamma on Texas 2012-2018 cells, so not independent of the 2018 outcome"),
        BC.ht_rev2("HT-1.0r2_site", "texas", "HT-1.0 rev. 2 with the Texas site term calibrated on Texas 2012-2018 observed rates "
                   "(IN-SAMPLE; not the block cross-fitted Tier 1 figure)", in_sample=True),
    ]


def build_grand_bay() -> BC.Dataset:
    """MPX-1.0 Grand Bay 300 m map units (identical set), stored forecasts of edge_loss_v1 and HT-1.0 rev. 2 (prior site term)."""
    u = pd.read_csv(MPX_UNITS)
    u = u[u.location_id == "GB-1.0"].copy()
    tr = pd.read_csv(MPX_TRANSECTS)
    site = tr.groupby("unit_id").group.first()
    yrs = tr.groupby("unit_id").years.median()
    u["group"] = u.unit_id.map(site)
    u["fold"] = u["group"]
    u["region"] = "grand_bay_ms"
    u["horizon_yr"] = u.unit_id.map(yrs)
    u["period"] = "origin survey 2013-2015 -> last USED survey <= 2020-11-13"
    u["eligible"] = u.identical_set.astype(bool)
    u["ineligible_reason"] = u.reason.fillna("")
    u = u.rename(columns={"observed": "observed"})
    return BC.Dataset(
        "GB1_MPX_units", u,
        estimand="USGS RTK-GPS vegetation-water boundary retreat rate, origin survey (2013-15) -> last used survey "
                 "(<= 2020-11-13), >= 4 yr (median horizon %.2f yr); unit = 300 m unit (median of >= 3 transects), m/yr "
                 "retreat>0; groups = GB-1.0 sites" % yrs.reindex(u[u.eligible].unit_id).median(),
        protocol="GB-1.0 observations (results/grand_bay_gps/); forecasts from MPX-1.0 (results/map_point_external_check_v1/)",
        post_hoc=True,
        notes="GB-1.0 observations were opened before; MPX-1.0 forecasts and the unit set are stored. B1 = the MPX-1.0 "
              "Landsat pre-period trend (pre_rate) of each unit. The GB-1.0 pair-level rules A/B/C use a different "
              "estimand (displacement per cutoff/target pair, Bay Jimmy B1 transfer) and are not mixed in.")


def grand_bay_predictors() -> list[BC.Predictor]:
    return BC.standard_baselines() + [
        BC.stored("edge_loss_v1", "edge_loss_v1", "edge_loss_v1_lo", "edge_loss_v1_hi",
                  label="edge_loss_v1 as-is (Louisiana all-data fit, extrapolation; stored MPX-1.0 forecast and 90% interval)"),
        BC.stored("HT-1.0r2_prior", "ht_rev2", "ht_rev2_lo", "ht_rev2_hi",
                  label="HT-1.0 rev. 2 as-is, prior site term (stored MPX-1.0 forecast; slopes fitted on Louisiana/Texas)"),
    ]


NOT_BUILT = [
    {"dataset": "MA_IV2_pairs", "reason": "results/intl_validation_iv2/pairs.csv holds 4 Massachusetts sites with rule outputs "
     "A (no change), B (Bay Jimmy B1 transfer, a field-plot rate, not edge_loss_v1) and C (local calibration) in metres over "
     "12-14 yr leads, with 1 interval per site-period. edge_loss_v1 and HT-1.0 inputs are not stored for these units, so the "
     "common predictor set cannot be evaluated; B2 would be a 4-site pool of mixed shorelines."},
    {"dataset": "MA_MPX_units", "reason": "MPX-1.0 stores 1 Ram Island unit with forecasts and 0 Wild Harbor units "
     "(n < 8 in results/map_point_external_check_v1/location_metrics.csv); no group-level comparison is possible."},
    {"dataset": "GV1_Guadalete", "reason": "MPX-1.0 identical set has 0 Guadalete units (52 units failed the cell-validity gate, 6 had "
     "< 3 transects)."},
    {"dataset": "GB1_pair_level_ABC", "reason": "GB-1.0 pairs (results/grand_bay_gps/pairs.csv) are overlapping cutoff/target displacement "
     "pairs scored in metres; rule B is the Bay Jimmy B1 transfer rate and edge_loss_v1/HT-1.0 are not stored for them. Different "
     "estimand from the unit-rate dataset built above; not approximated."},
]


def run(n_boot: int = BC.N_BOOT, seed: int = BC.SEED) -> dict:
    specs = [(build_louisiana(), louisiana_predictors(), ("max_oiling", "basin")),
             (build_texas("2018"), texas_predictors(), ()),
             (build_texas("2016"), texas_predictors(), ()),
             (build_grand_bay(), grand_bay_predictors(), ())]
    out = {}
    for ds, preds, bd in specs:
        out[ds.name] = (ds, BC.compare(ds, preds, breakdowns=bd, n_boot=n_boot, seed=seed))
    return out


def write(out: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    res = [r for _, r in out.values()]
    pd.concat([r.summary for r in res]).to_csv(OUT / "summary.csv", index=False)
    pd.concat([r.by_group for r in res]).to_csv(OUT / "by_group.csv", index=False)
    pd.concat([r.by_breakdown for r in res]).to_csv(OUT / "by_breakdown.csv", index=False)
    pd.concat([r.drops for r in res]).to_csv(OUT / "drops.csv", index=False)
    manifest = {
        "task": "V6.2 Session 3 Task B: benchmark comparison, marsh-edge retreat", "seed": BC.SEED, "n_boot": BC.N_BOOT,
        "bootstrap": "resample whole groups with replacement; 95% percentile interval; paired across predictors",
        "sign_convention": "m/yr, retreat > 0; error = predicted - observed",
        "statement": "All datasets are post-hoc re-analyses of outcomes already opened under their own protocols; none is a new test. "
                     "No model was fitted, refitted or promoted. Software tests are not validation.",
        "datasets": {n: {"estimand": ds.estimand, "protocol": ds.protocol, "post_hoc_reanalysis_of_opened_data": ds.post_hoc,
                         "notes": ds.notes, "n_input_units": r.n_input, "n_units_scored": r.n_units, "n_groups": r.n_groups}
                     for n, (ds, r) in out.items()},
        "not_built": NOT_BUILT,
        "input_files_sha256": {str(p.relative_to(ROOT)): sha256(p) for p in INPUTS},
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")


def main() -> None:
    out = run()
    write(out)
    cols = ["predictor", "n_units", "n_groups", "MAE", "skill_vs_B0", "skill_vs_B0_lo95", "skill_vs_B0_hi95", "skill_vs_B1",
            "skill_vs_B1_lo95", "skill_vs_B1_hi95", "interval_coverage"]
    for n, (ds, r) in out.items():
        print(f"\n{n}: input {r.n_input}, scored {r.n_units}, groups {r.n_groups}")
        print(r.summary[cols].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
