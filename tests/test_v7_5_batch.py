"""V7.5-2: batch applicability is reproducible, consistent with the site table, and fills nothing."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "validation"))

import v7_5_batch_applicability as B  # noqa: E402
from src.shoreline_remediation import applicability as A  # noqa: E402
from src.shoreline_remediation import site_evidence as se  # noqa: E402

SUMMARY = json.loads((ROOT / "results/v7_5_batch/summary.json").read_text(encoding="utf-8"))


def test_committed_summary_matches_source_and_status():
    sites = se.load_sites()
    assert SUMMARY["n_cells"] == len(sites)
    edge = SUMMARY["applicability_counts"]["edge_loss_v1"]
    assert edge["validated_in_scope"] == int((sites.status == "in_scope").sum())   # only fitted cells are validated
    assert sum(edge.values()) == len(sites)


def test_missing_inputs_abstain_and_out_of_scope_is_extrapolation():
    states = {m: "validated" for m in B.MODELS}
    base = {"cell": "x", "basin": "b", "cell_2km": "k", "lat": 29.45, "lon": -89.9, "esi_main": "10A", "max_oiling": "Heavy",
            "water_1km_2010": 0.4, "water_250m_2010": 0.5, "fetch_mean_m": 800.0, "pre_rate": 1.0, "status": "in_scope"}
    assert B.assess_cell(base, states)["edge_loss_v1"] == A.VALIDATED
    assert B.assess_cell({**base, "pre_rate": float("nan")}, states)["edge_loss_v1"] == A.ABSTAIN
    assert B.assess_cell({**base, "status": "image_quality"}, states)["edge_loss_v1"] == A.EXTRAPOLATION
    r = B.assess_cell({**base, "status": "not_salt_marsh"}, states)
    assert r["edge_loss_v1"] == A.ABSTAIN and r["pah_decline_v1"] == A.ABSTAIN


def test_summary_stores_no_prediction():
    text = (ROOT / "results/v7_5_batch/by_block.csv").read_text(encoding="utf-8").splitlines()[0]
    assert "pred" not in text and "rate" not in text


def test_priorities_cover_every_cell_without_value_of_information_claims():
    import v7_5_priorities as P
    s = json.loads((ROOT / "results/v7_5_priorities/summary.json").read_text(encoding="utf-8"))
    assert sum(s["action_counts"].values()) == SUMMARY["n_cells"] and "other" not in s["action_counts"]
    assert s["action_counts"]["none"] == SUMMARY["applicability_counts"]["edge_loss_v1"]["validated_in_scope"]
    assert "not computed" in s["value_of_information"] and "display convention" in s["order_note"]
    assert P.action_of("river_delta", A.ABSTAIN, "missing or invalid essential input(s): pre_rate") == "outside_model_domain"
