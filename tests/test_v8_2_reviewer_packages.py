"""V8.2 WP15: reviewer packages and agreement logic. Fixtures built here are SYNTHETIC and TEST-ONLY; they are not labels."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

from src.shoreline_remediation import review_agreement as R
from src.shoreline_remediation.human_review import hq11 as H

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("v8_2_build", ROOT / "scripts" / "v8_2_build_reviewer_packages.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out1, out2 = tmp_path_factory.mktemp("p1"), tmp_path_factory.mktemp("p2")
    res = []
    for o in (out1, out2):
        B.OUT = o
        B.main()
        res.append(o)
    return res


def _hash_tree(d):
    return {str(p.relative_to(d)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.rglob("*")) if p.is_file()}


def test_deterministic(built):
    assert _hash_tree(built[0]) == _hash_tree(built[1])


def test_frozen_sample_unchanged(built):
    assert H.verify_sample() == []
    m = json.loads((built[0] / "frozen_inputs_manifest.json").read_text())
    assert m["frozen_sample_intact"] and m["n_sample_cells"] == 335 and m["n_chips"] == 92
    for name, digest in m["chip_sha256"].items():
        assert hashlib.sha256((B.SAMPLE / "chips" / name).read_bytes()).hexdigest() == digest


def test_reviewer_packages_blind_and_independent(built):
    a = pd.read_csv(built[0] / "reviewer_A" / "response_template.csv", dtype=str, keep_default_na=False)
    b = pd.read_csv(built[0] / "reviewer_B" / "response_template.csv", dtype=str, keep_default_na=False)
    assert len(a) == len(b) == 92
    assert set(a.chip_id) == set(b.chip_id) and list(a.chip_id) != list(b.chip_id)
    for df in (a, b):
        assert not any(t in c.lower() for c in df.columns for t in B.FORBIDDEN_TOKENS)
        assert (df.primary_label == "").all() and (df.reviewer_id == "").all()
    for d in ("reviewer_A", "reviewer_B", "adjudicator"):
        txt = "".join(p.read_text() for p in (built[0] / d).glob("*.csv"))
        assert "land_fraction" not in txt and "tm_share" not in txt


def test_adjudicator_has_no_answers(built):
    adj = pd.read_csv(built[0] / "adjudicator" / "adjudication_template.csv")
    assert adj.empty and list(adj.columns) == H.ADJ_COLUMNS


def test_treatment_order(built):
    t = pd.read_csv(built[0] / "treatment" / "rows_to_review.csv", keep_default_na=False)
    assert len(t) == 318
    assert (t.evidence_kind.iloc[:100] == "ai_extracted").all()
    assert (t.evidence_kind.iloc[100:] != "ai_extracted").all()
    assert "notes" not in t.columns and "verification_status" not in t.columns


def _resp(rid, items, labels):
    return pd.DataFrame({"reviewer_id": rid, "chip_id": items, "primary_label": labels})


ITEMS = [f"T-{i:02d}" for i in range(10)]   # synthetic, test-only


def test_agreement_synthetic():
    la = ["EDGE"] * 5 + ["NOT_MARSH"] * 5
    lb = ["EDGE"] * 4 + ["UNCLEAR"] + ["NOT_MARSH"] * 5
    r = R.compare_reviewers(_resp("rA", ITEMS, la), _resp("rB", ITEMS[::-1], lb[::-1]), ITEMS)
    assert r["raw_agreement_pct"] == 90.0 and list(r["disagreements"].chip_id) == ["T-04"]
    assert 0 < r["kappa"] < 1
    assert R.cohens_kappa(["x", "y"], ["x", "y"])[2] == 1.0


def test_pending_when_absent(tmp_path):
    r = R.compare_reviewers(tmp_path / "no.csv", None, ITEMS)
    assert r["status"] == R.PENDING and r["kappa"] is None
    blank = _resp("rA", ITEMS, [""] * 10)
    assert R.compare_reviewers(blank, blank, ITEMS)["status"] == R.PENDING


def test_refusals():
    lab = ["EDGE"] * 10
    with pytest.raises(R.AgreementError, match="same reviewer_id"):
        R.compare_reviewers(_resp("rA", ITEMS, lab), _resp("rA", ITEMS, lab), ITEMS)
    with pytest.raises(R.AgreementError, match="unanswered|differ"):
        R.compare_reviewers(_resp("rA", ITEMS, lab), _resp("rB", ITEMS[:8], lab[:8]), ITEMS)
    with pytest.raises(R.AgreementError, match="outside"):
        R.compare_reviewers(_resp("rA", ITEMS, lab), _resp("rB", ITEMS[:9] + ["X-1"], lab), ITEMS)
    with pytest.raises(R.AgreementError, match="Missing columns"):
        R.load_responses(pd.DataFrame({"chip_id": ITEMS}))
