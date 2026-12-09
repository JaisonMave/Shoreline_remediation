"""E-V64-2a stored results: internal consistency and the preregistered verdicts (no refit; the script takes minutes)."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/v6_4_retreat"


def test_ols_reproduces_edge_loss_card():
    t = pd.read_csv(OUT / "leaderboard.csv").set_index("model")
    card = json.loads((ROOT / "models/p5_edge_loss_v1.json").read_text(encoding="utf-8"))
    assert abs(t.loc["OLS_M1", "MAE"] - 1.2955798504036) < 1e-5
    assert (t.n == 12696).all()


def test_no_candidate_passes_all_gates_and_registry_unchanged():
    s = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    for k in ("MIX_RI", "MIX_RI_OIL", "OLS_OIL"):
        g = s["gates"][k]
        assert not (g["G_pt"] and g["G_bias"] and g["G_int"])
    from src.shoreline_remediation import registry
    assert {m.model_id for m in registry.validated_only()} == {"edge_loss_v1", "pah_decline_v1"}
