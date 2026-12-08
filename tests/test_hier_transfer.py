"""HT-1.0 shared-physics model (development): fitting, calibration, intervals, leakage guard and result files.

These are software checks. Passing them says nothing about whether the model transfers; that is protocol stage T.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import hier_transfer as H  # noqa: E402
from src.shoreline_remediation.integrity import PORTABLE_TEXT_V1, file_sha256  # noqa: E402

RESULTS = ROOT / "results" / "hier_transfer_v1"
TRUE = {"log_fetch": 0.4, "water_1km": 0.3, "water_250m": -0.2, "trend": 0.35}
SITES = {"a": -2.5, "b": -2.8, "c": -2.2}


def synthetic(n_per_site=600, lam=TRUE["trend"], noise="laplace", seed=7, sites=SITES):
    rng = np.random.default_rng(seed)
    rows = []
    for s, a in sites.items():
        fetch = rng.uniform(50, 3000, n_per_site)
        w1, w250 = rng.uniform(0, 1, n_per_site), rng.uniform(0, 1, n_per_site)
        trend = rng.normal(1.0, 1.5, n_per_site)
        e = rng.laplace(0, 0.25, n_per_site) if noise == "laplace" else rng.normal(0, 0.25, n_per_site)
        block = rng.integers(0, 40, n_per_site).astype(str)
        rows.append(H._frame(s, 0, fetch, w1, w250, trend, [f"{s}-{b}" for b in block]))
        df = rows[-1]
        df["rate"] = (a + TRUE["log_fetch"] * df.log_fetch + TRUE["water_1km"] * df.water_1km
                      + TRUE["water_250m"] * df.water_250m + lam * df.trend + e)
    return pd.concat(rows, ignore_index=True)


def test_l1_structure_recovers_shared_slopes_and_site_terms():
    s = H.fit_structure(synthetic())
    for k, v in TRUE.items():
        assert s.slopes[k] == pytest.approx(v, abs=0.06), k
    for k, v in SITES.items():
        assert s.site_terms[k] == pytest.approx(v, abs=0.3), k
    assert s.mu_a == pytest.approx(np.mean(list(s.site_terms.values())))
    assert not s.lambda_clipped


def test_l2_sensitivity_recovers_slopes_under_gaussian_noise():
    s = H.fit_structure(synthetic(noise="normal"), loss="l2")
    for k, v in TRUE.items():
        assert s.slopes[k] == pytest.approx(v, abs=0.06), k
    assert s.loss.startswith("L2")


@pytest.mark.parametrize("lam,bound", [(1.6, 1.0), (-0.5, 0.0)])
def test_lambda_is_clipped_to_its_bounds_and_the_rest_refitted(lam, bound):
    s = H.fit_structure(synthetic(lam=lam))
    assert s.lambda_clipped
    assert s.slopes["trend"] == bound
    assert np.isfinite(list(s.slopes.values())).all()


def test_site_calibration_uses_only_the_site_and_shrinks_towards_the_prior():
    train = synthetic()
    s = H.fit_structure(train)
    new = synthetic(n_per_site=30, sites={"new": -3.4}, seed=11)
    unshrunk = H.calibrate_site(s, new, shrink=False)
    shrunk = H.calibrate_site(s, new)
    assert unshrunk.weight == 1.0 and unshrunk.a == unshrunk.a_raw
    assert unshrunk.a_raw == pytest.approx(-3.4, abs=0.35)
    assert 0 < shrunk.weight < 1
    assert min(unshrunk.a, s.mu_a) <= shrunk.a <= max(unshrunk.a, s.mu_a)
    big = H.calibrate_site(s, synthetic(n_per_site=3000, sites={"new": -3.4}, seed=12))
    assert big.weight > shrunk.weight          # more local data, less pooling
    with pytest.raises(ValueError):
        H.calibrate_site(s, new.iloc[:0])


def test_conformal_offsets_are_finite_sample_quantiles():
    r = np.arange(1, 20, dtype=float)          # n = 19: ranks 1 and 19 at level 0.90
    assert H.conformal_offsets(r) == (1.0, 19.0)
    lo, hi = H.conformal_offsets(np.arange(1, 200, dtype=float))
    assert lo == 10.0 and hi == 190.0
    with pytest.raises(ValueError):
        H.conformal_offsets(np.array([1.0]))


def test_cross_fit_intervals_cover_near_nominal_on_exchangeable_synthetic_data():
    s = H.fit_structure(synthetic())
    new = synthetic(n_per_site=1500, sites={"new": -3.0}, seed=21)
    cf = H.cross_fit(s, new)
    assert cf.pred.notna().all()
    cov = float(np.mean((cf.rate >= cf.lo90) & (cf.rate <= cf.hi90)))
    assert 0.86 <= cov <= 0.94
    # block grouping: no block appears in more than one fold
    assert cf.groupby("block").fold.nunique().max() == 1


def test_leakage_guard_refuses_test_period_columns():
    df = synthetic(n_per_site=20)
    for col in ("rate_2020", "land_fraction_2022", "date2024", "valid_2019"):
        with pytest.raises(ValueError, match="freeze"):
            H.fit_structure(df.assign(**{col: 0.0}))
    H.assert_no_test_outcomes(df.assign(rate_2018=0.0, rate_2016=0.0))   # calibration periods are allowed
    s = H.fit_structure(df)
    with pytest.raises(ValueError):
        H.calibrate_site(s, df.assign(rate_2022=0.0))


def test_real_frames_carry_no_test_outcomes_and_texas_is_calibration_only():
    L, T = H.louisiana_frame(), H.texas_calibration_frame()
    assert len(L) == 12696 and set(L.site) == {"barataria", "breton", "terrebonne"}
    assert set(T.site) == {"texas_upper_coast"} and len(T) == 278 and T.block.nunique() == 53
    cells = pd.read_csv(H.TXY_CELLS_PATH).dropna(subset=["rate_2018"]).set_index("cell_id")
    assert np.allclose(T.set_index("cell_id").rate, cells.loc[T.cell_id, "rate_2018"])


def test_metrics_and_skill_are_deterministic():
    obs = np.array([0.0, 1.0, 2.0, 3.0, 4.0, 5.0])
    m = H.metrics(obs, obs + 1)
    assert m["mae"] == 1.0 and m["bias"] == 1.0 and m["median_bias"] == 1.0 and m["spearman"] == pytest.approx(1.0)
    skew = H.metrics(np.array([0.0, 0.0, 0.0, -6.0]), np.zeros(4))
    assert skew["median_bias"] == 0.0 and skew["bias"] == 1.5      # the pass rule uses the median signed error
    assert np.isnan(H.metrics(obs, np.zeros(6))["spearman"])
    blocks = np.array(list("aabbcc"))
    a = H.block_bootstrap_skill(obs, obs + 0.5, np.zeros(6), blocks, n_boot=200)
    assert a == H.block_bootstrap_skill(obs, obs + 0.5, np.zeros(6), blocks, n_boot=200)
    assert a["skill"] == pytest.approx(1 - 0.5 / 2.5)


def test_result_files_match_the_current_code_and_inputs():
    """results/hier_transfer_v1/ must be regenerated (python validation/hier_transfer_dev.py) whenever the code changes."""
    meta = json.loads((RESULTS / "model_development.json").read_text(encoding="utf-8"))
    for rel, digest in {**meta["code_sha256_portable_text_v1"], **meta["input_sha256_portable_text_v1"]}.items():
        assert file_sha256(ROOT / rel, PORTABLE_TEXT_V1) == digest, f"{rel} changed since the development run"
    assert meta["state"].startswith("development")
    s = H.fit_structure(H.louisiana_frame())
    for k, v in s.slopes.items():
        assert meta["shared_structure"]["slopes"][k] == pytest.approx(v, abs=1e-9)
    summary = (RESULTS / "summary.txt").read_text(encoding="utf-8")
    assert "DEVELOPMENT RUN" in summary and "not a test" in summary


def test_model_is_a_card_only_experimental_entry_and_stays_out_of_the_decision_path():
    """Owner decision (8 Dec 2026, V6.1): HT-1.0 rev. 2 is shown next to edge_loss_v1 on the map and in Scenario Studio,
    registered as card only (no adapter), experimental, with its readiness gate failed. It is never used by
    run_decision(), and it is not frozen."""
    from src.shoreline_remediation import registry
    card = json.loads((ROOT / "models" / "hier_transfer_v1.json").read_text(encoding="utf-8"))
    assert card["spec_revision"] == H.SPEC_REVISION == 2 and card["state"] == "experimental" and "NOT READY" in card["readiness"]
    row = next(m for m in registry.governance_table() if m["model_id"] == H.MODEL_ID)
    assert row["state"] == "experimental" and not row["has_adapter"]
    assert all(not g["passed"] for g in row["gates"]) and any(g["gate_id"] == "HT-R6" for g in row["gates"])
    assert not (RESULTS / "protocol_freeze.txt").exists() or "HT-1.0" in (RESULTS / "protocol_freeze.txt").read_text()
    for rel in ("src/shoreline_remediation/decision_pipeline.py", "src/shoreline_remediation/model_registry.py",
                "src/shoreline_remediation/site_view.py", "src/shoreline_remediation/ui_pipeline.py"):
        p = ROOT / rel
        if p.exists():
            text = p.read_text(encoding="utf-8")
            assert "hier_transfer" not in text and "point_forecasts" not in text, rel


def test_model_card_reproduces_the_library_fit():
    """The card's numbers are the revision-2 fit: the runtime formula equals hier_transfer.predict on Louisiana cells."""
    from src.shoreline_remediation import point_forecasts as PF
    L = H.louisiana_frame()
    S = H.fit_structure(L)
    card = PF.ht_card()
    assert card["mu_a"] == pytest.approx(S.mu_a, abs=1e-5)
    sub = L[L.site == "breton"].head(50)
    lib = S.site_terms["breton"] + S.core(sub)
    off = card["fetch_offset_m"]
    vals = [{"water_1km": r.water_1km, "water_250m": r.water_250m, "fetch_mean_m": np.exp(r.log_fetch) - off,
             "pre_rate": r.trend} for r in sub.itertuples()]
    got = [PF.ht_forecast(v, "louisiana:breton")["rate"] for v in vals]
    assert np.allclose(got, lib, atol=1e-4)


# ---------------------------------------------------------------------------------------------------------------
# Revision 2: local structure weight

def test_structure_weight_is_one_where_the_shared_physics_holds():
    s = H.fit_structure(synthetic())
    new = synthetic(n_per_site=400, sites={"new": -2.6}, seed=31)
    term = H.calibrate_site(s, new)
    assert term.gamma >= 0.9
    assert H.calibrate_site(s, new, local_weight=False).prior_centre == pytest.approx(s.mu_a)


def test_structure_weight_falls_to_zero_where_the_physics_has_no_skill_and_predicts_the_local_median():
    s = H.fit_structure(synthetic())
    rng = np.random.default_rng(5)
    new = synthetic(n_per_site=400, sites={"new": -2.6}, seed=32)
    new["rate"] = rng.laplace(0.3, 1.0, len(new))                   # outcome unrelated to the inputs
    term = H.calibrate_site(s, new, shrink=False)
    assert term.gamma <= 0.1
    pred = H.predict(s, term, new)
    assert np.median(pred) == pytest.approx(np.median(new.rate), abs=0.15)
    assert np.mean(np.abs(new.rate - pred)) <= np.mean(np.abs(new.rate - H.predict(s, H.calibrate_site(s, new, local_weight=False), new)))
    assert H.structure_weight(s, new) == term.gamma and term.gamma in set(H.GAMMA_GRID)


def test_shrinkage_target_follows_the_structure_weight():
    s = H.fit_structure(synthetic())
    new = synthetic(n_per_site=200, sites={"new": -2.6}, seed=33)
    new["rate"] = np.random.default_rng(6).laplace(0.0, 1.0, len(new))
    term = H.calibrate_site(s, new)
    assert term.prior_centre == pytest.approx(s.mu_a + (1 - term.gamma) * float(np.mean(s.core(new))))
    assert min(term.a_raw, term.prior_centre) <= term.a <= max(term.a_raw, term.prior_centre)


def test_cross_fit_reports_the_fold_weights():
    s = H.fit_structure(synthetic())
    cf = H.cross_fit(s, synthetic(n_per_site=300, sites={"new": -2.6}, seed=34))
    assert cf.groupby("fold").gamma.nunique().max() == 1 and cf.gamma.between(0, 1).all()


# ---------------------------------------------------------------------------------------------------------------
# Freeze: readiness gate, record and verification

def test_readiness_needs_positive_skill_against_no_change_and_trend():
    assert H.freeze_readiness(0.01, 0.2)["ready"]
    r = H.freeze_readiness(-0.007, 0.12)
    assert not r["ready"] and "no-change" in r["reasons"][0] and len(r["reasons"]) == 1
    assert not H.freeze_readiness(0.05, 0.0)["ready"]


def test_current_model_is_not_ready_and_is_not_frozen():
    meta = json.loads((RESULTS / "model_development.json").read_text(encoding="utf-8"))
    assert meta["spec_revision"] == H.SPEC_REVISION == 2
    assert meta["freeze_readiness"]["ready"] is False
    assert not H.FREEZE_PATH.exists()
    with pytest.raises(RuntimeError, match="not frozen"):
        H.verify_freeze()


def _freeze(tmp_path, *extra):
    sys.path.insert(0, str(ROOT / "scripts"))
    import freeze_hier_transfer as F
    out = tmp_path / "protocol_freeze.txt"
    args = ["--out", str(out), "--approve-pass-rule", "--test-years", "2020,2022", "--naip-metadata", "catalogue metadata only",
            "--scorer", "named scorer", *extra]
    return F.main(args), out


def test_freeze_script_refuses_while_the_readiness_gate_fails(tmp_path, capsys):
    code, out = _freeze(tmp_path)
    assert code == 2 and not out.exists()
    assert "readiness gate not met" in capsys.readouterr().out


def test_freeze_script_refuses_without_owner_decisions(tmp_path, capsys):
    sys.path.insert(0, str(ROOT / "scripts"))
    import freeze_hier_transfer as F
    out = tmp_path / "f.txt"
    assert F.main(["--out", str(out), "--override-readiness", "x", "--test-years", "2016"]) == 2 and not out.exists()
    text = capsys.readouterr().out
    assert "pass rule" in text and "later than 2018" in text and "--scorer" in text and "--naip-metadata" in text


def test_freeze_with_a_recorded_override_writes_digests_that_verify_and_detect_change(tmp_path):
    code, out = _freeze(tmp_path, "--override-readiness", "owner accepts spending the test on a model at parity")
    assert code == 0
    rec = H.verify_freeze(out)
    assert rec["readiness_override"].startswith("owner accepts") and rec["owner_decisions"]["test_years"] == [2020, 2022]
    assert set(rec["sha256_portable_text_v1"]) >= {"src/shoreline_remediation/hier_transfer.py", "docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md"}
    assert _freeze(tmp_path, "--override-readiness", "again")[0] == 2           # frozen once
    rec["sha256_portable_text_v1"]["src/shoreline_remediation/hier_transfer.py"] = "0" * 64
    out.write_text(json.dumps(rec), encoding="utf-8")
    with pytest.raises(RuntimeError, match="freeze broken"):
        H.verify_freeze(out)


def test_protocol_records_the_owner_decisions_on_bias_and_unspent_test_data():
    text = H.PROTOCOL_PATH.read_text(encoding="utf-8")
    assert "absolute **median** signed error" in text and "keep the Tier 2 data unspent" in text
    meta = json.loads((RESULTS / "model_development.json").read_text(encoding="utf-8"))
    assert not meta["freeze_readiness"]["ready"] and not H.FREEZE_PATH.exists()
    assert "no override" in (RESULTS / "summary.txt").read_text(encoding="utf-8")



# ---------------------------------------------------------------------------------------------------------------
# Revision-3 candidate (pre-registered, protocol section 10): covariate builder and recorded outcome

def _rev3_script():
    sys.path.insert(0, str(ROOT / "scripts"))
    import ht_rev3_covariates as R
    return R


def test_directional_fetch_uses_compass_bearings_and_the_exposure_metrics_rule():
    from types import SimpleNamespace
    R = _rev3_script()
    land = np.ones((60, 60))
    land[30, 31:51] = 0.0                                  # 20 water pixels due east of the cell, then land again
    T = SimpleNamespace(c=0.0, f=60 * R.RES)
    x, y = 30 * R.RES + R.RES / 2, 60 * R.RES - (30 * R.RES + R.RES / 2)
    cells = pd.DataFrame({"ix": [(x - R.CELL / 2) / R.CELL], "iy": [(y - R.CELL / 2) / R.CELL]})
    f = R.directional_fetch(land, T, cells)[0]
    by = dict(zip(R.BEARINGS, f))
    assert by[90.0] == pytest.approx(20 * R.RES)          # east: water run up to the next land pixel
    assert by[270.0] == 0 and by[0.0] == 0 and by[180.0] == 0


def test_flattened_values_flag_only_blanket_values():
    R = _rev3_script()
    rng = np.random.default_rng(0)
    arr = np.concatenate([rng.normal(1.0, 0.3, 900), np.full(100, 0.0837)])
    assert list(R.flattened_values(arr)) == [pytest.approx(0.0837)]
    assert R.flattened_values(rng.normal(1.0, 0.3, 1000)).size == 0 and R.flattened_values(np.array([np.nan])).size == 0


def test_with_rev3_covariates_merges_on_cell_and_drops_incomplete_rows():
    df = pd.DataFrame({"cell_id": ["1_1", "1_2", "1_3"], "rate": [0.1, 0.2, 0.3]})
    cov = pd.DataFrame({"cell": ["1_1", "1_2", "9_9"], "fetch_wind_weighted_m": [100.0, 200.0, 5.0],
                        "elev_rel_site_m": [0.1, np.nan, 0.0]})
    out = H.with_rev3_covariates(df, cov)
    assert list(out.cell_id) == ["1_1"]
    assert out.log_fetch_wind.iloc[0] == pytest.approx(np.log(100.0 + H.fetch_offset()))
    assert len(H.with_rev3_covariates(df, cov, complete=False)) == 3


def test_rev3_covariate_file_matches_its_checksums_and_reproduces_the_stored_fetch():
    out = ROOT / "data" / "external" / "ht_rev3"
    import hashlib
    for line in (out / "SHA256SUMS.txt").read_text(encoding="utf-8").split("\n"):
        if line.strip():
            digest, name = line.split()
            assert hashlib.sha256((out / name).read_bytes()).hexdigest() == digest, name
    c = pd.read_csv(out / "cell_covariates.csv", dtype={"cell": str})
    la = H.louisiana_frame().merge(c.rename(columns={"cell": "cell_id"}), on="cell_id")
    assert len(la) == len(H.louisiana_frame()) and np.allclose(np.exp(la.log_fetch) - H.fetch_offset(), la.fetch_mean16_m, atol=0.5)
    assert c.elev_rel_site_m.notna().groupby(c.site).mean()["barataria"] > 0.7


def test_rev3_outcome_is_recorded_as_not_adopted_and_follows_the_pre_registered_rule():
    s = json.loads((RESULTS / "rev3_summary.json").read_text(encoding="utf-8"))
    t0 = pd.read_csv(RESULTS / "rev3_tier0.csv").set_index(["held_out_basin", "model"]).mae
    wins = sum(t0[(b, "C3")] < t0[(b, "revision 2 (same cells)")] for b in ("barataria", "breton", "terrebonne"))
    assert s["tier0_basin_wins"] == wins and s["adopted"] is bool(wins >= 2) and s["adopted"] is False
    for rel, digest in {**s["inputs_sha256_portable_text_v1"], **s["code_sha256_portable_text_v1"]}.items():
        assert file_sha256(ROOT / rel, PORTABLE_TEXT_V1) == digest, rel
    assert H.SPEC_REVISION == 2
    text = H.PROTOCOL_PATH.read_text(encoding="utf-8")
    assert "### Revision 3 result" in text and "**Not adopted.**" in text


def test_protocol_records_that_development_stopped_at_revision_2_unfrozen():
    text = H.PROTOCOL_PATH.read_text(encoding="utf-8")
    assert "Development stopped at revision 2" in text and H.SPEC_REVISION == 2 and not H.FREEZE_PATH.exists()
