"""V8.2 WP18: public snapshot manifest (documentation only; no snapshot is created)."""
import csv
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("v82_snap", ROOT / "scripts" / "v8_2_public_snapshot_manifest.py")
M = importlib.util.module_from_spec(spec)
sys.modules["v82_snap"] = M
spec.loader.exec_module(M)


@pytest.fixture(scope="module")
def rows():
    return M.build_rows()


def test_manifest_is_deterministic(rows):
    again = M.build_rows()
    assert rows == again
    assert [r["path"] for r in rows] == sorted(r["path"] for r in rows)


def test_every_tracked_pdf_matches_pdf_manifest(rows):
    dec = M.load_pdf_decisions()
    pdfs = {r["path"]: r["decision"] for r in rows if r["path"].lower().endswith(".pdf")}
    # PDFs present in the working tree must follow the audited manifest exactly
    for p, d in pdfs.items():
        assert p in dec, f"unaudited PDF {p}"
        assert d == dec[p]
    assert set(dec.values()) <= {"include", "replace_with_citation", "exclude"}
    with open(M.PDF_MANIFEST, newline="", encoding="utf-8") as f:
        assert len(list(csv.DictReader(f))) == 48


def test_excluded_paths_never_included(rows):
    for r in rows:
        d, _ = M.classify(r["path"], M.load_pdf_decisions())
        if r["path"].startswith("data/raw/") or "__pycache__" in r["path"] or ".env" in r["path"].split("/")[-1]:
            assert d == "exclude"
        for pre in M.EXCLUDE_PREFIXES:
            if r["path"] == pre or (pre.endswith("/") and r["path"].startswith(pre)):
                assert r["decision"] == "exclude", r["path"]
    for p in ("docs/V8_1_COLLABORATION_DRAFTS.md", "docs/CWV_QUALIFICATION_MATRIX.md", "data/raw/x.csv",
              "keys/server.pem", "config/.env", "a/__pycache__/m.pyc"):
        assert M.classify(p, {})[0] == "exclude"
    assert M.classify("src/shoreline_remediation/dashboard.py", {})[0] == "include"
    assert M.classify("docs/reference/new.pdf", {})[0] == "exclude"


def test_decisions_valid_and_no_secret_values_stored(tmp_path):
    f = tmp_path / "x.py"
    f.write_text('password = "hunter2hunter2"\n')
    hits = M.secrets_scan(["x.py"], root=tmp_path)
    assert hits == [{"path": "x.py", "line": 1, "pattern": "password_assignment"}]
    assert "hunter2" not in str(hits)


def test_refuses_to_write_outside_output_dir(tmp_path):
    with pytest.raises(ValueError):
        M._safe_out(tmp_path / "m.csv")
    with pytest.raises(ValueError):
        M._safe_out(ROOT / "results" / "other" / "m.csv")
    with pytest.raises(ValueError):
        M._safe_out(M.OUT_DIR / ".." / "m.csv")
    assert M._safe_out(M.OUT_DIR / "ok.csv").parent == M.OUT_DIR.resolve()
