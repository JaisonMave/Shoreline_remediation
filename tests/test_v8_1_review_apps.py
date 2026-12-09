"""V8.1 W81-2/W81-3: the two human-review apps start, show only blinded content, and the frozen sample is intact."""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation.human_review import hq11 as H  # noqa: E402
from src.shoreline_remediation.human_review import treatment_review as T  # noqa: E402

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest


def test_frozen_sample_intact_and_sizes():
    assert H.verify_sample() == []
    s = pd.read_csv(H.SAMPLE_DIR / "sample.csv", keep_default_na=False)
    assert len(s) == 335 and s.set.value_counts().to_dict() == {"development": 170, "evaluation": 92, "calibration": 73}
    assert (s[s.set == "evaluation"].chip_id != "").all() and (s[s.set != "evaluation"].chip_id == "").all()
    assert len(H.evaluation_chips()) == 92


def test_hq10_blocks_excluded_and_no_texas():
    s = pd.read_csv(H.SAMPLE_DIR / "sample.csv", keep_default_na=False)
    hq = pd.read_csv(ROOT / "results/v6_2_habitat_eval/split.csv")
    used = set(zip(hq.location_id, hq.block))
    assert not any((loc, b) in used for loc, b in zip(s.location_id, s.block))
    assert not s.location_id.str.contains("TX|GALV", case=False).any()


def test_evaluation_chips_are_blinded():
    cols = set(H.evaluation_chips().columns)
    assert not cols & {"location_id", "lat", "lon", "cell_key", "cell_id", "tm_share_land", "land_fraction_wc2021"}


def test_annotation_app_starts_on_registration(tmp_path, monkeypatch):
    monkeypatch.setenv("HQ11_LABEL_DIR", str(tmp_path))
    at = AppTest.from_file(str(ROOT / "apps/hq11_annotation_app.py"), default_timeout=60).run()
    assert not at.exception
    assert any("Reviewer id" in t.label for t in at.text_input)


def test_annotation_app_label_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("HQ11_LABEL_DIR", str(tmp_path))
    at = AppTest.from_file(str(ROOT / "apps/hq11_annotation_app.py"), default_timeout=60).run()
    at.text_input[0].input("apptest_rev")
    at.text_input[1].input("software test")
    next(r for r in at.radio if "experience" in r.label).set_value("no")
    at.checkbox[0].check()
    at.button[0].click().run()
    assert not at.exception
    assert at.session_state["reviewer_id"] == "apptest_rev"
    html = " ".join(str(m.value) for m in at.markdown)
    assert "GB-1.0" not in html and "Grand Bay" not in html     # no location shown
    assert at.radio and any(r.label == "Primary label" for r in at.radio)   # first chip shown for labelling


def test_treatment_package_order_and_join():
    p = T.load_package()
    assert len(p) == 318
    assert (p.evidence_kind.iloc[:100] == "ai_extracted").all()
    assert (p.loc[p.evidence_kind == "ai_extracted", "lit_citation"] != "").all()


def test_treatment_decisions_append_and_validate(tmp_path):
    p = T.load_package()
    r = p.iloc[0].to_dict()
    with pytest.raises(T.ReviewError):
        T.save_decision(tmp_path, {"reviewer_id": "rv1", "decision": "accept", "source_checked": ""}, r)
    with pytest.raises(T.ReviewError):
        T.save_decision(tmp_path, {"reviewer_id": "rv1", "decision": "correct", "source_checked": "Table 3",
                                   "reason": "typo"}, r)
    with pytest.raises(T.ReviewError):
        T.save_decision(tmp_path, {"reviewer_id": "rv1", "decision": "accept", "source_checked": "Table 3",
                                   "corrected_value": "2"}, r)
    T.save_decision(tmp_path, {"reviewer_id": "rv1", "decision": "accept", "source_checked": "Table 3"}, r)
    T.save_decision(tmp_path, {"reviewer_id": "rv1", "decision": "correct", "source_checked": "Table 3",
                               "reason": "value is 24 months", "corrected_value": "24"}, r)
    h = T.load_decisions(tmp_path, "rv1")
    assert len(h) == 2 and h.original_value.iloc[1] == str(r["value_original"])   # original preserved
    v = T.verified_view(p, h)
    assert set(v.human_review_status) == {"human_row_verified", "automated_check_only"}
    assert v.loc[v.row_id == r["row_id"], "decision"].tolist() == ["correct"]


def test_automated_checks_never_called_verification():
    p = T.load_package()
    v = T.verified_view(p, pd.DataFrame(columns=T.DECISION_COLUMNS))
    assert set(v.human_review_status) == {"automated_check_only"}
    assert "owner_verified_blanket_2026-12-09" in set(v.verification_status)   # package status shown unchanged


def test_treatment_app_starts(tmp_path, monkeypatch):
    monkeypatch.setenv("TREATMENT_REVIEW_DIR", str(tmp_path))
    at = AppTest.from_file(str(ROOT / "apps/treatment_review_app.py"), default_timeout=60).run()
    assert not at.exception


def test_package_unchanged():
    import hashlib
    d = hashlib.sha256((ROOT / "results/v6_3/treatment_audit/human_review_package.csv").read_bytes()).hexdigest()
    import subprocess
    old = subprocess.run(["git", "show", "31ce711:results/v6_3/treatment_audit/human_review_package.csv"], cwd=ROOT,
                         capture_output=True).stdout
    assert hashlib.sha256(old).hexdigest() == d
