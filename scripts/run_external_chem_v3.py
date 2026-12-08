"""Frozen CHEM-3.0 EVTHD transfer test; GRIIDC remains held."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "external" / "evthd_goa"
OUT = ROOT / "results" / "external_chem_v3"
KEY = ["location", "LAT", "LONG"]
RATES = {"M1": 0.1470, "M0": 0.0, "very_light": 0.0876,
         "light": 0.2422, "moderate": 0.3780, "heavy": 0.4302}


def verify_freezes():
    for folder in ("txy_edge_v3", "external_chem_v3"):
        record = dict(line.split(": ", 1) for line in
                      (ROOT / "results" / folder / "protocol_freeze.txt").read_text(
                          encoding="utf-8").splitlines())
        data = (ROOT / record["file"]).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != record["sha256_lf"]:
            raise RuntimeError(f"Protocol freeze mismatch: {folder}")


def read_csv(name):
    return pd.read_csv(SOURCE / name, encoding="cp1252", dtype=str,
                       keep_default_na=False)


def qualified_samples():
    sample = read_csv("Sample.csv")
    if sample.Sin.duplicated().any():
        raise ValueError("Sample metadata contains nonunique SINs")
    non_evos = read_csv("Non-EVOS_SINs.csv")
    if "Sin" not in non_evos:
        raise ValueError("Non-EVOS SIN header missing")
    excluded = set(non_evos.Sin)
    sample = sample[~sample.Sin.isin(excluded)].copy()
    sample["date"] = pd.to_datetime(sample.DateCollected, format="%d-%b-%y",
                                    errors="coerce")
    selected = (sample.date.between("1989-04-30", "1999-03-24")
                & sample.matrix.str.strip().str.lower().eq("sediment"))
    for col in KEY:
        selected &= sample[col].str.strip().ne("")
    sample = sample.loc[selected].copy()
    groups = sample.groupby(KEY, sort=True).agg(
        dates=("date", "nunique"), depths=("depth", "nunique"),
        missing_depth=("depth", lambda x: x.str.strip().eq("").any()))
    groups = groups[(groups.dates >= 2) & (groups.depths == 1)
                    & ~groups.missing_depth].reset_index()
    if len(groups) != 100:
        raise RuntimeError(f"Expected 100 qualified groups, got {len(groups)}")
    sample = sample.merge(groups[KEY], on=KEY, how="inner", validate="many_to_one")
    return sample


def score(observations, rate):
    error = observations.y0 - rate * observations.dt - observations.y
    return {"ln_mae": float(np.mean(np.abs(error))),
            "ln_rmse": float(np.sqrt(np.mean(error ** 2))),
            "bias": float(np.mean(error))}


def bootstraps(observations):
    clusters = [g for _, g in observations.groupby("station", sort=True)]
    rng = np.random.default_rng(20261207)
    records = []
    for _ in range(1000):
        indices = rng.integers(0, len(clusters), len(clusters))
        draw = pd.concat([clusters[i] for i in indices], ignore_index=True)
        m1, m0 = score(draw, RATES["M1"]), score(draw, RATES["M0"])
        records.append({**{f"M1_{k}": v for k, v in m1.items()},
                        **{f"M0_{k}": v for k, v in m0.items()},
                        "paired_ln_mae_difference": m1["ln_mae"] - m0["ln_mae"]})
    return pd.DataFrame(records)


def self_test():
    d = pd.DataFrame({"station": ["a", "a", "b"], "y0": [1., 1., 2.],
                      "y": [0.853, 0.706, 1.853], "dt": [1., 2., 1.]})
    assert score(d, 0.147)["ln_mae"] < 1e-12
    assert score(d, 0.)["ln_mae"] > 0
    b = bootstraps(d)
    assert b.shape == (1000, 7) and b.M1_ln_mae.max() < 1e-12


def main():
    verify_freezes()
    sample = qualified_samples()
    results = read_csv("Total_Aromatic_Alkanes_PWS.csv")
    duplicate_sins = set(results.loc[results.Sin.duplicated(keep=False), "Sin"])
    results = results[~results.Sin.isin(duplicate_sins)]
    columns = ["Sin", "Units", "QCERROR", "TtlAromatic"]
    merged = sample.merge(results[columns], on="Sin", how="left",
                          validate="one_to_one", indicator=True, suffixes=("", "_result"))
    counts = {
        "qualified_groups": 100, "qualified_metadata_rows": len(sample),
        "ambiguous_result_sins_excluded": len(set(sample.Sin) & duplicate_sins),
        "matched_result_rows": int(merged["_merge"].eq("both").sum()),
        "units": merged.Units.fillna("<no unambiguous result>").value_counts().to_dict(),
        "result_qc": merged.QCERROR_result.fillna("<no unambiguous result>").value_counts().to_dict(),
    }
    merged["value"] = pd.to_numeric(merged.TtlAromatic, errors="coerce")
    counts["censored_rows"] = int(merged.TtlAromatic.fillna("").str.strip().str.startswith("<").sum())
    counts["missing_or_nonnumeric_rows"] = int(merged.value.isna().sum())
    counts["nonpositive_rows"] = int((merged.value <= 0).sum())
    merged["basis"] = merged.Units.fillna("").str.strip().str.lower()
    allowed = merged.basis.isin(["ng/g wet", "ng/g dry"])
    valid = merged[allowed & merged.value.gt(0)].copy()
    counts["positive_explicit_basis_rows"] = len(valid)
    valid = valid.groupby(KEY + ["date", "basis"], as_index=False).agg(
        value=("value", "median"), aliquots=("Sin", "count"))
    first = sample.groupby(KEY, as_index=False).date.min().rename(columns={"date": "baseline_date"})
    first["station"] = range(len(first))
    valid = valid.merge(first, on=KEY, validate="many_to_one")
    baseline = valid[valid.date.eq(valid.baseline_date)].copy()
    ambiguous = set(baseline.loc[baseline.station.duplicated(keep=False), "station"])
    baseline = baseline[~baseline.station.isin(ambiguous)]
    counts["stations_with_explicit_positive_baseline"] = len(baseline)
    baseline = baseline[["station", "baseline_date", "basis", "value"]].rename(
        columns={"value": "baseline_value"})
    scored = valid.merge(baseline, on=["station", "baseline_date", "basis"],
                         validate="many_to_one")
    scored = scored[scored.date.gt(scored.baseline_date)].copy()
    scored["dt"] = (scored.date - scored.baseline_date).dt.days / 365.25
    scored["y0"] = np.log(scored.baseline_value)
    scored["y"] = np.log(scored.value)
    counts["scored_followup_dates"] = len(scored)
    counts["scored_stations"] = scored.station.nunique()
    output = {"counts": counts, "rate_interval": [np.log(2) / 7.29, np.log(2) / 3.47],
              "caveats": ["MLLW depth is not a core horizon", "MDL correction unverified",
                          "station keys are inferred", "GRIIDC held after pre-freeze exposure"]}
    if counts["scored_stations"] < 10:
        output["caveats"].append(
            "Fewer than 10 stations: bootstrap intervals are unstable and not inferential")
    if scored.empty:
        output["status"] = "BLOCKED: no later positive station dates with a verified matching basis"
    else:
        estimates = {name: score(scored, rate) for name, rate in RATES.items()}
        draws = bootstraps(scored)
        output["status"] = "SCORED: cross-spill exploratory transfer"
        output["estimates"] = estimates
        output["paired_ln_mae_difference"] = estimates["M1"]["ln_mae"] - estimates["M0"]["ln_mae"]
        output["bootstrap_90"] = {
            col: {"lower": float(draws[col].quantile(.05)),
                  "upper": float(draws[col].quantile(.95)),
                  "finite_draws": int(np.isfinite(draws[col]).sum())}
            for col in draws}
        scored.to_csv(OUT / "evthd_scored_station_dates.csv", index=False)
    (OUT / "evthd_results.json").write_text(json.dumps(output, indent=2, allow_nan=False)
                                           + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        print("CHEM-3.0 self-test passed")
    else:
        main()
