"""V6.2 Session 4, Task E: treatment evidence matrix (software tests, not validation)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/build_treatment_evidence_matrix_v6_2.py"
MATRIX = ROOT / "results/v6_2_treatment/evidence_matrix.csv"


def _load():
    spec = importlib.util.spec_from_file_location("evidence_matrix_v6_2", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    mod = _load()
    out = tmp_path_factory.mktemp("matrix")
    mod.OUT, mod.MANIFEST = out / "m.csv", out / "m.json"
    mod.main()
    return mod, pd.read_csv(mod.OUT), json.loads(mod.MANIFEST.read_text())


def test_rebuild_matches_stored_matrix(built):
    _, df, _ = built
    assert df.equals(pd.read_csv(MATRIX))


def test_every_catalogue_cell_present_and_unranked(built):
    mod, df, _ = built
    cat = json.loads(mod.SCREEN.read_text(encoding="utf-8"))
    keys = set(zip(df.habitat_esi, df.technique_code))
    for esi, h in cat["habitats"].items():
        for code in h["techniques"]:
            assert (esi, code) in keys
    assert df.ranking.str.startswith("not ranked").all()
    assert not df.duplicated(["habitat_esi", "technique_code"]).any()


def test_every_table_habitat_has_an_explicit_mapping():
    mod = _load()
    table = pd.read_csv(mod.TABLE, dtype=str)
    assert set(table.habitat.dropna()) <= set(mod.HABITAT_MAP)


def test_no_effect_estimate_or_validation_claim(built):
    _, df, _ = built
    text = " ".join(str(v) for v in df.to_numpy().ravel()).lower()
    for word in ("recommended", "validated effect", "p-value", "odds ratio"):
        assert word not in text
    assert (df.counted_independent_studies_max <= 2).all()           # no cell reaches M3 (5) or M4 (3 sites)


def test_matrix_is_built_from_table_v2_and_v1_matrix_is_kept(built):
    mod, df, man = built
    assert mod.TABLE_VERSION == "v2" and man["table_version"] == "v2"
    assert set(man["inputs_sha256"]) >= {"results/v6_2_treatment/feasibility_matrix_v2.csv", "results/v6_2_treatment/treatment_response_v2.csv"}
    v1 = pd.read_csv(ROOT / "results/v6_2_treatment/evidence_matrix_v1.csv")
    assert len(v1) == len(df) and (v1.counted_independent_studies_max > 0).sum() == 3


def test_ai_extracted_counts_are_flagged_as_owner_blanket_attested(built):
    _, df, _ = built
    ai = df[df.observed_effect_evidence.str.contains("AI-extracted literature rows counted")]
    assert len(ai) > 0 and (ai.counted_independent_studies_max > 0).all()
    assert ai.observed_effect_evidence.str.contains("not a row-level source check, not an expert review").all()


def test_screening_exclusion_is_carried_through(built):
    _, df, _ = built
    r = df[(df.habitat_esi == "10A") & (df.technique_code == "mechanical_removal")].iloc[0]
    assert r.feasibility_screening.startswith("excluded")
    assert "not observed" in r.outcome_specific_uncertainty


def test_matrix_not_read_by_decision_pipeline():
    src = (ROOT / "src/shoreline_remediation/decision_pipeline.py").read_text(encoding="utf-8")
    for name in ("evidence_matrix.csv", "treatment_response", "v6_2_treatment", "treatment_feasibility"):
        assert name not in src
