"""MPX-1.0 external check (docs/MAP_POINT_EXTERNAL_CHECK_PROTOCOL.md): software checks on the saved single run.

These tests never rerun the scoring. They check the files, the protocol digest, the arithmetic of the saved metrics
from the saved unit table, the pass rule on hand-made numbers, and the write guard. They test software, not the
scientific result.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from validation import map_point_external_check as M

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "map_point_external_check_v1"
REC = OUT / "evaluation_record.json"

pytestmark = pytest.mark.skipif(not REC.exists(), reason="MPX-1.0 has not been scored in this checkout")


@pytest.fixture(scope="module")
def rec():
    return json.loads(REC.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def units():
    return pd.read_csv(OUT / "unit_forecasts.csv")


@pytest.fixture(scope="module")
def metrics():
    return pd.read_csv(OUT / "location_metrics.csv")


def test_protocol_digest_is_the_committed_one(rec):
    digest = hashlib.sha256((ROOT / "docs" / "MAP_POINT_EXTERNAL_CHECK_PROTOCOL.md").read_bytes()).hexdigest()
    assert digest == M.PROTOCOL_SHA256 == rec["protocol_sha256"]
    assert rec["protocol_id"] == "MPX-1.0" and rec["seed"] == 20261208 and rec["n_boot"] == 2000
    assert rec["min_units"] == 8 and rec["improve_factor"] == 0.90 and rec["block_m"] == 300.0


def test_outputs_exist_and_not_tested_locations_are_listed(rec):
    for f in ("unit_forecasts.csv", "location_metrics.csv", "attrition.csv", "evaluation_record.json"):
        assert (OUT / f).exists(), f
    assert set(rec["not_tested"]) == {"INTL-AMOCO-ILEGRANDE", "INTL-HEBEI-TAEAN"}
    assert set(rec["per_location"]) == set(M.LOCATIONS)


def test_scoring_refuses_a_second_run():
    with pytest.raises(SystemExit, match="already been scored"):
        M.score()


def test_write_guard_refuses_protected_paths(tmp_path):
    for p in ("results/grand_bay_gps/x.csv", "results/guadalete_gv/x.csv", "models/registry.json",
              "results/intl_validation/x.csv"):
        with pytest.raises(PermissionError):
            M.safe_out(ROOT / p)
    assert M.safe_out(OUT / "x.csv") == OUT / "x.csv"


def test_observed_rates_follow_the_sign_conventions():
    for loc in M.LOCATIONS:
        f = OUT / f"transect_rates_{loc}.csv"
        if not f.exists():
            continue
        t = pd.read_csv(f)
        assert np.allclose(t.rate, (t.v_end - t.v_start) / t.years)
        assert (t.years > 0).all()
        if loc == "GB-1.0":
            assert (t.years >= 4.0).all()
        if loc == "GV-1.0":
            assert np.allclose(t.years, 9.0)
        if loc.startswith("INTL-"):
            assert (t.v_start == 0.0).all() and t.sign.str.contains("Distance_2009 - Distance_1994").all()


def test_unit_observed_value_is_the_median_of_its_transects(units):
    for loc in M.LOCATIONS:
        f = OUT / f"transect_rates_{loc}.csv"
        if not f.exists():
            continue
        t = pd.read_csv(f)
        med = t.groupby("unit_id").rate.median()
        u = units[units.location_id == loc].set_index("unit_id")
        common = u.index.intersection(med.index)
        assert np.allclose(u.loc[common, "observed"], med.loc[common], equal_nan=True)
        assert (u[u.reason.fillna("") == ""].n_transects >= 3).all()


def test_saved_metrics_match_the_unit_table(units, metrics, rec):
    for loc, met in rec["per_location"].items():
        if "n_units" not in met:
            continue
        e = units[(units.location_id == loc) & units.identical_set]
        assert len(e) == met["n_units"]
        if not len(e):
            continue
        obs = e.observed.to_numpy()
        assert met["no_change"]["mae"] == pytest.approx(np.abs(obs).mean())
        for m in ("edge_loss_v1", "ht_rev2"):
            err = e[m].to_numpy() - obs
            assert met[m]["mae"] == pytest.approx(np.abs(err).mean())
            assert met[m]["median_signed_error"] == pytest.approx(np.median(err))
            cov = ((obs >= e[m + "_lo"]) & (obs <= e[m + "_hi"])).mean()
            assert met[m]["coverage_90"] == pytest.approx(cov)
            row = metrics[(metrics.location_id == loc) & (metrics.model == m)].iloc[0]
            assert row.mae == pytest.approx(met[m]["mae"]) and row.verdict == met[m]["verdict"]
            lo, hi = met[m]["ci90_mae_diff"]
            assert lo <= hi
            assert met[m]["verdict"] == M.verdict(met[m]["mae"], met["no_change"]["mae"], hi, met["n_units"])


def test_pooled_is_the_equal_weight_mean_of_assessed_locations(rec):
    pooled = rec["pooled"]
    assessed = [k for k, v in rec["per_location"].items() if v.get("assessed")]
    assert pooled["locations"] == assessed
    for m in ("edge_loss_v1", "ht_rev2"):
        if assessed:
            assert pooled[m]["mae"] == pytest.approx(np.mean([rec["per_location"][k][m]["mae"] for k in assessed]))


def test_pass_rule_on_hand_made_numbers():
    assert M.verdict(0.89, 1.0, -0.01, 10) == "beats no change"
    assert M.verdict(0.90, 1.0, -0.01, 10) == "beats no change"           # exactly 10% better
    assert M.verdict(0.91, 1.0, -0.01, 10) == "does not beat no change"   # < 10% better
    assert M.verdict(0.50, 1.0, 0.00, 10) == "does not beat no change"    # CI touches 0
    assert M.verdict(0.50, 1.0, -0.20, 7) == "not assessed (n < 8)"
    assert M.verdict(0.50, 1.0, -0.20, 8) == "beats no change"


def test_bootstrap_is_paired_and_seeded():
    e = pd.DataFrame({"observed": [1.0, 2.0, 0.5, 1.5], "edge_loss_v1": [1.0, 2.0, 0.5, 1.5],
                      "edge_loss_v1_lo": [0.0] * 4, "edge_loss_v1_hi": [3.0] * 4, "ht_rev2": [0.0] * 4,
                      "ht_rev2_lo": [-1.0] * 4, "ht_rev2_hi": [1.0] * 4})
    a, _ = M.location_metrics(e, np.random.default_rng(M.SEED))
    b, _ = M.location_metrics(e, np.random.default_rng(M.SEED))
    assert a == b
    assert a["edge_loss_v1"]["mae"] == 0.0 and a["edge_loss_v1"]["coverage_90"] == 1.0
    assert a["ht_rev2"]["mae"] == pytest.approx(a["no_change"]["mae"])   # forecasting 0 equals no change
    assert a["ht_rev2"]["ci90_mae_diff"] == [0.0, 0.0]
    assert a["ht_rev2"]["coverage_90"] == pytest.approx(0.5)


def test_hier_transfer_is_uncalibrated_at_every_scored_unit(units):
    s = units[units.identical_set]
    assert (s.ht_calibration == "uncalibrated").all()
    assert (s.edge_loss_v1_grade == "Extrapolation (outside the validated scope)").all()
