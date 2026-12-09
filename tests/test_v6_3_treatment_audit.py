"""V6.3 WP5/6: the treatment audit reproduces the verified count and classifies every row."""
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/v6_3/treatment_audit"


def test_audit_regenerates_identically(tmp_path):
    before = {p.name: p.read_bytes() for p in OUT.iterdir()}
    subprocess.run([sys.executable, str(ROOT / "scripts/v6_3_treatment_audit.py")], check=True, capture_output=True)
    after = {p.name: p.read_bytes() for p in OUT.iterdir()}
    assert before == after


def test_count_and_provenance():
    c = json.loads((OUT / "count_check.json").read_text(encoding="utf-8"))
    assert c["rows"] == 1824 and c["matches_report"]
    assert sum(c["rows_by_provenance"].values()) == 1824
    prov = pd.read_csv(OUT / "row_provenance.csv")
    assert len(prov) == 1824 and prov.row_id.is_unique
    assert set(prov.provenance_class) <= {"original_measurement", "derived_from_original", "ai_extracted", "study_summary"}
    review = pd.read_csv(OUT / "human_review_package.csv")
    # every row not parsed from a source file is in the review package
    assert set(prov[prov.verification_status != "source_file_parsed"].row_id) <= set(review.row_id)


def test_salt_marsh_cells_are_single_study():
    cells = pd.read_csv(OUT / "independence_by_cell.csv")
    sm = cells[(cells.habitat_class == "salt_marsh") & cells.technique_code.isin(
        ["manual_removal", "mechanical_removal", "planting (after mechanical cleanup)"])]
    assert (sm.independent_studies == 1).all() and (sm.sites == 1).all()
