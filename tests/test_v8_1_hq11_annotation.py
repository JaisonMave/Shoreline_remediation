"""V8.1 W81-2: HQ-1.1 annotation logic. Test fixtures only; no label is written to the real label store."""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation.human_review import hq11 as H  # noqa: E402

BASE = {"contact_length": "25-100 m", "continuity": "continuous", "connectivity": "connected", "engineered": "no",
        "managed": "no", "tidal_stage": "mid", "confidence": "high", "image_source": "NAIP 1 m",
        "image_date": "2021-07-01", "note": ""}


def _lab(rid, chip, lab, **kw):
    return {"reviewer_id": rid, "chip_id": chip, "primary_label": lab, **BASE, **kw}


def test_kappa_known_values():
    assert H.cohens_kappa(["EDGE"] * 4, ["EDGE"] * 4)[2] is None          # no variation: kappa undefined
    po, pe, k = H.cohens_kappa(["EDGE", "EDGE", "NOT_MARSH", "NOT_MARSH"], ["EDGE", "NOT_MARSH", "NOT_MARSH", "NOT_MARSH"])
    assert po == 0.75 and pe == pytest.approx(0.5) and k == pytest.approx(0.5)


def test_presentation_order_differs_by_reviewer_and_is_stable():
    ids = [f"H-{i:03d}" for i in range(1, 41)]
    a1, a2, b = H.presentation_order(ids, "rev_a"), H.presentation_order(ids, "rev_a"), H.presentation_order(ids, "rev_b")
    assert a1 == a2 and a1 != b and sorted(a1) == ids


def test_validation_rejects_bad_input():
    with pytest.raises(H.AnnotationError):
        H.validate_label(_lab("rev_a", "H-001", "edge"))                  # wrong case / unknown label
    with pytest.raises(H.AnnotationError):
        H.validate_label({**_lab("rev_a", "H-001", "EDGE"), "tidal_stage": ""})
    with pytest.raises(H.AnnotationError):
        H.validate_reviewer_id("someone@example.org")


def test_registration_requires_human_declaration(tmp_path):
    with pytest.raises(H.AnnotationError):
        H.register_reviewer(tmp_path, "rev_a", "ecologist", "yes", False)
    H.register_reviewer(tmp_path, "rev_a", "ecologist", "yes", True)
    assert (tmp_path / "reviewers.csv").exists()


def test_append_only_history_and_current_label(tmp_path):
    H.save_label(tmp_path, _lab("rev_a", "H-001", "EDGE"))
    H.save_label(tmp_path, _lab("rev_a", "H-001", "MARSH_INTERIOR", saved_utc="2099-01-01T00:00:00Z"))
    hist = H.load_history(tmp_path, "rev_a")
    assert len(hist) == 2                                                  # earlier answer kept
    cur = H.current_labels(hist)
    assert list(cur.primary_label) == ["MARSH_INTERIOR"]


def test_reviewer_sees_only_own_file(tmp_path):
    H.save_label(tmp_path, _lab("rev_a", "H-001", "EDGE"))
    H.save_label(tmp_path, _lab("rev_b", "H-001", "NOT_MARSH"))
    assert set(H.load_history(tmp_path, "rev_a").primary_label) == {"EDGE"}


def test_import_own_export_only_and_no_duplicates(tmp_path):
    H.save_label(tmp_path, _lab("rev_a", "H-001", "EDGE"))
    exp = H.to_csv_bytes(H.load_history(tmp_path, "rev_a"))
    other = tmp_path / "other"
    assert H.import_history(other, "rev_a", exp) == 1
    assert H.import_history(other, "rev_a", exp) == 0
    with pytest.raises(H.AnnotationError):
        H.import_history(other, "rev_b", exp)


def test_compare_adjudicate_reference(tmp_path):
    for c, a, b in (("H-001", "EDGE", "EDGE"), ("H-002", "EDGE", "WATER_FRINGE"), ("H-003", "NOT_MARSH", "NOT_MARSH")):
        H.save_label(tmp_path, _lab("rev_a", c, a))
        H.save_label(tmp_path, _lab("rev_b", c, b))
    hist, _, _ = H.load_all(tmp_path)
    ag = H.compare(H.current_labels(hist), "rev_a", "rev_b")
    assert ag.n_common == 3 and list(ag.disagreements.chip_id) == ["H-002"]
    with pytest.raises(H.AnnotationError):
        H.save_adjudication(tmp_path, "rev_a", ag, "H-002", "EDGE")        # not a third person
    with pytest.raises(H.AnnotationError):
        H.save_adjudication(tmp_path, "rev_c", ag, "H-001", "EDGE")        # agreed chips are not adjudicated
    ref0 = H.reference_labels(H.current_labels(hist), ag, None)
    assert ref0.set_index("chip_id").loc["H-002", "reference_label"] == "PENDING"
    H.save_adjudication(tmp_path, "rev_c", ag, "H-002", "EDGE", "fringe > 25 m")
    hist2, adj, _ = H.load_all(tmp_path)
    ref = H.reference_labels(H.current_labels(hist2), ag, adj).set_index("chip_id")
    assert ref.loc["H-002", "reference_label"] == "EDGE" and ref.loc["H-002", "basis"] == "adjudication"
    assert set(H.load_history(tmp_path, "rev_b").primary_label) == {"EDGE", "WATER_FRINGE", "NOT_MARSH"}  # raw kept


def test_no_label_files_committed():
    """The repository holds no HQ-1.1 labels: labels come only from people using the app."""
    assert not any((ROOT / "data" / "labels").glob("**/*.csv")) if (ROOT / "data" / "labels").exists() else True
