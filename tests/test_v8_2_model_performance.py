"""V8.2 WP13: model performance transparency (data layer and one render test)."""
import json
import math
import sys
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import model_performance as P  # noqa: E402
from src.shoreline_remediation import model_validation_data as MV  # noqa: E402


def _independent_read(ref):
    """Re-read a cited value with plain json / pandas (no use of P.resolve)."""
    if ref["kind"] in ("json", "json_len"):
        v = json.loads((ROOT / ref["source"]).read_text(encoding="utf-8"))
        for k in ref["path"]:
            v = v[k]
        return len(v) if ref["kind"] == "json_len" else v
    df = pd.read_csv(ROOT / ref["source"], encoding="utf-8-sig")
    mask = pd.Series(True, index=df.index)
    for c, val in ref["where"].items():
        mask &= df[c].astype(str) == str(val)
    assert mask.sum() == 1, ref
    return df.loc[mask, ref["col"]].iloc[0]


def test_entries_cover_registry_and_v3():
    ids = [e["model_id"] for e in P.entries()]
    assert ids[:-1] == [m["model_id"] for m in MV.inventory()]
    assert ids[-1] == "process_model_v3"


def test_every_metric_equals_its_cited_source():
    ms = P.all_metrics()
    assert len(ms) >= 80
    for m in ms:
        assert (ROOT / m["source"]).exists(), m["source"]
        assert m["locator"]["source"] == m["source"]
        raw = _independent_read(m["locator"])
        if m["value"] is None:
            assert raw is None or (isinstance(raw, float) and math.isnan(raw))
        else:
            assert float(raw) == pytest.approx(m["value"], rel=0, abs=0), (m["model_id"], m["metric"], m["source"])
        for key in ("n_independent", "n_rows"):
            assert m[key] is None or isinstance(m[key], (int, float))


def test_key_values_match_registry_text_and_cards():
    em = {(m["metric"], m["role"], m["subgroup"], m["evaluation_set"]): m["value"] for m in P.entry("edge_loss_v1")["metrics"]}
    card = json.loads((ROOT / "models/p5_edge_loss_v1.json").read_text())
    lbset = "Leave-one-basin-out, 3 Louisiana basins (12,696 cells)"
    assert em[("MAE", "model", None, lbset)] == pytest.approx(card["lobo_mae"], abs=1e-5)
    assert em[("MAE", "baseline", None, lbset)] == pytest.approx(card["lobo_mae_no_predictor"], abs=1e-5)
    pah = {(m["metric"], m["role"]): m["value"] for m in P.entry("pah_hgbr_l1_mono_v1")["metrics"] if not m["subgroup"]}
    c = json.loads((ROOT / "models/pah_hgbr_l1_mono_v1.json").read_text())["core_metrics"]
    assert pah[("MAE", "model")] == c["HGBR_L1_Mono_ClassMean"]["MAE"]
    assert pah[("MAE", "baseline")] == c["B_emp_fold"]["MAE"]


def test_no_group_mixes_units_quantities_or_sets():
    groups = P.comparable_groups()
    assert groups
    for g in groups:
        for m in g["metrics"]:
            assert (m["quantity"], m["metric"], m["unit"], m["evaluation_set"]) == (
                g["quantity"], g["metric"], g["unit"], g["evaluation_set"])
        assert len({m["unit"] for m in g["metrics"]}) == 1
    keys = [(g["quantity"], g["metric"], g["unit"], g["evaluation_set"]) for g in groups]
    assert len(keys) == len(set(keys))
    # edge-retreat (m/yr) and ln-unit quantities never share a group
    for g in groups:
        if g["quantity"] == "marsh-edge retreat rate":
            assert g["unit"] in ("m/yr", "fraction", "fraction (1 - MAE_model / MAE_baseline)")
        else:
            assert g["unit"] != "m/yr"
    # the three PAH-set models do share a group (same quantity, unit and set), and nothing else crosses models
    shared = [g for g in groups if g["metric"] == "MAE" and len(g["models"]) > 1]
    assert any({"pah_hgbr_l1_mono_v1", "process_model_v3"} <= set(g["models"]) for g in shared)


def test_registry_status_preserved_and_not_overstated():
    inv = {m["model_id"]: m["state"] for m in MV.inventory()}
    for e in P.entries():
        if e["model_id"] in inv:
            assert e["status"] == inv[e["model_id"]]
        else:
            assert e["model_id"] == "process_model_v3" and "not in the registry" in e["status"]
        if not e["status"].startswith("validated"):
            assert "Kept as the registry's validated model" not in e["selection"]["text"]
    validated = {e["model_id"] for e in P.entries() if e["status"] == "validated"}
    assert validated == {k for k, v in inv.items() if v == "validated"}
    assert P.entry("hier_transfer_v1")["status"] == "experimental"


def test_missing_values_are_none_not_invented():
    e = P.entry("pah_decline_v1")
    assert "90% interval width" in e["not_reported"] and "RMSE" in e["not_reported"]
    assert not any(m["metric"] in ("RMSE", "90% interval width") for m in e["metrics"])
    assert P.entry("composer_natural_recovery_v1")["metrics"] == []
    assert P.fmt(None) == "not reported"


def test_failed_alternatives_carry_gate_result_from_file():
    alts = P.entry("edge_loss_v1")["failed_alternatives"]
    assert alts and all(a["gate_result"] != "reference" and a["source"] for a in alts)
    df = pd.read_csv(ROOT / "results/ml_benchmarks/edge_loss_leaderboard.csv").set_index("model")
    for a in alts:
        assert df.loc[a["name"], "verdict"] == a["gate_result"]
        assert df.loc[a["name"], "mae_pooled_3basin"] == pytest.approx(a["value"], abs=0)
    assert any(r["model_id"] == "edge_loss_v2" and not r["gates"][0]["passed"] for r in P.entry("edge_loss_v1")["related_not_adopted"])


def _app():
    import sys as _s
    from pathlib import Path as _P
    _s.path.insert(0, str(_P(__file__).resolve().parents[1]) if "__file__" in globals() else "")
    from src.shoreline_remediation import ui_model_performance as U
    U.render_model_performance()


def test_render_every_model_without_exception():
    at = AppTest.from_function(_app, default_timeout=60)
    at.run()
    assert not at.exception
    ids = [e["model_id"] for e in P.entries()]
    for mid in ids:
        at.selectbox(key="mp_model").set_value(mid).run()
        assert not at.exception, mid
    at.toggle(key="mp_subgroups").set_value(False).run() if at.toggle else None
    assert not at.exception
