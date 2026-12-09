"""V7.0-3: evidence filters are deterministic, traceable to a source record, and need no LLM or paid API."""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import evidence_catalog as ec  # noqa: E402

PAID_OR_LLM = ("openai", "anthropic", "cohere", "mistralai", "google.generativeai", "langchain")


def test_every_record_traces_to_an_existing_source_file_and_unique_id():
    df = ec.load_catalog()
    assert len(df) > 0 and df.record_id.is_unique
    assert (df.source_id != "").all()
    assert all((ROOT / f).exists() for f in df.source_file.unique())


def test_filters_are_deterministic_and_compose():
    df = ec.load_catalog()
    a = ec.filter_catalog(df, habitat_classes=["marsh"], text="oil")
    b = ec.filter_catalog(df, habitat_classes=["marsh"], text="oil")
    assert list(a.record_id) == list(b.record_id)
    marsh = ec.filter_catalog(df, habitat_classes=["marsh"])
    assert 0 < len(a) < len(marsh) and set(a.record_id) <= set(marsh.record_id)
    assert len(ec.filter_catalog(df)) == len(df)          # empty selection = no restriction


def test_no_module_imports_an_llm_or_paid_api_client():
    for path in (ROOT / "src").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        for node in ast.walk(tree):
            names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                     else [node.module or ""] if isinstance(node, ast.ImportFrom) else [])
            for n in names:
                assert not n.startswith(PAID_OR_LLM), f"{path}: imports {n}"
