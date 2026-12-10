"""V8.3 WP3 verification of the reconstructed PAH held-out predictions (reads outputs only)."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.shoreline_remediation import v8_3_metrics as VM

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "v8_3_validation" / "pah"
FROZEN = ROOT / "results" / "ml_benchmarks" / "pah_hybrid_leaderboard.csv"
PRED = OUT / "pah_hybrid_predictions.csv"

pytestmark = pytest.mark.skipif(
    not (PRED.exists() and FROZEN.exists()),
    reason="run validation/v8_3_reconstruct_pah.py first (outputs under results/v8_3_validation/pah/ missing)")


@pytest.fixture(scope="module")
def pred():
    return pd.read_csv(PRED, dtype={"station": str})


def _split(p):
    return p.protocol.str.rsplit("/", n=1).str[-1]


def test_required_columns(pred):
    for c in VM.PREDICTION_EXPORT_COLUMNS:
        assert c in pred.columns
    assert (pred.pillar == "chemical").all()
    assert (pred.group_type == "station").all()
    assert pred.baseline.notna().all()


def test_mae_matches_frozen_leaderboard(pred):
    """Independent recomputation from the exported frames. Models recorded as reproducing must match the frozen
    leaderboard to 1e-6; known non-reproducing models (library-version drift) must be flagged, not hidden."""
    fz = pd.read_csv(FROZEN)
    rep = pd.read_csv(OUT / "pah_reproduction_check.csv").set_index(["set", "model"])
    p = pred.assign(set=_split(pred))
    n_ok = n_flagged = 0
    for (s, m), sub in p[p.set.isin(["core", "extended"])].groupby(["set", "model_id"]):
        ref = fz[(fz.set == s) & (fz.model == m)]
        assert len(ref) == 1, (s, m)
        e = (sub.predicted - sub.observed).abs()
        got = float(e.groupby(sub.station).mean().mean())   # station-weighted MAE (F5 convention)
        diff = abs(got - float(ref.MAE.iloc[0]))
        flagged_pass = bool(rep.loc[(s, m), "pass"])
        assert flagged_pass == (diff <= 1e-6), (s, m, diff)    # the flag is truthful
        n_ok += flagged_pass
        n_flagged += (not flagged_pass)
    assert n_ok >= 30            # 30 of 38 (19 models x 2 sets) reproduce at the time of writing
    assert n_ok + n_flagged == 38


def test_change_scale_rmse_equals_absolute_but_r2_differs(pred):
    sub = pred[(pred.protocol.str.endswith("/core")) & (pred.model_id == "B_emp_fold")]
    init = sub.baseline.to_numpy()
    res = VM.log_change_metrics(sub.observed, sub.predicted, init, baseline=init)
    assert res["absolute"]["rmse"] == pytest.approx(res["change"]["rmse"], abs=1e-12)
    assert res["absolute"]["mae"] == pytest.approx(res["change"]["mae"], abs=1e-12)
    assert res["absolute"]["r2"] != pytest.approx(res["change"]["r2"], abs=1e-3)
    assert res["absolute"]["r2"] > res["change"]["r2"]   # anchor inflates absolute R^2


def test_metrics_csv_consistent(pred):
    met = pd.read_csv(OUT / "pah_metrics.csv")
    row = met[(met.set == "core") & (met.model == "B_emp_fold") & (met.oil_class == "all")].iloc[0]
    assert row.abs_obsw_rmse == pytest.approx(row.chg_obsw_rmse, abs=1e-5)
    assert row.abs_obsw_r2 > row.chg_obsw_r2
    sub = pred[(pred.protocol.str.endswith("/core")) & (pred.model_id == "B_emp_fold")]
    assert int(row.n_cells) == len(sub) == 130
    assert int(row.n_stations) == sub.station.nunique() == 61


def test_decline_v1_reproduces_frozen_summary():
    rep = pd.read_csv(OUT / "pah_reproduction_check.csv")
    d = rep[rep.set == "decline_v1"]
    assert len(d) == 2 and d["pass"].all()
