"""V7.0 WP1: the dashboard has one decision engine. Locks the call graph of run_decision() (AST, not text search)."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "src/shoreline_remediation"

# Modules allowed to call run_decision(), and why (docs/V7_0_TRACE.md):
ALLOWED = {
    "decision_pipeline.py": "the engine; run_case() for historical case replay",
    "ui_pipeline.py": "the authoritative dashboard wrapper (site_view -> ui_pipeline -> decision_pipeline)",
    "assessment_screening.py": "read-only screening annotations for Scenario Studio (never assigns categories)",
    "evidence_catalog.py": "pipeline_context(): re-shapes a run_decision() report for the evidence explorer",
    "multisite.py": "V8.2 WP05 batch export: runs the engine unchanged for at most 25 mapped Louisiana sites (never assigns "
                    "categories itself; reformats the reports)",
}
ENGINE_SYMBOLS = {"CATEGORY_LABELS"}


def _calls(path: Path, name: str) -> list:
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    return [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Call) and (
        (isinstance(n.func, ast.Name) and n.func.id == name) or (isinstance(n.func, ast.Attribute) and n.func.attr == name))]


def test_run_decision_called_only_by_allowed_modules():
    found = {str(p.relative_to(PKG)) for p in PKG.rglob("*.py") if _calls(p, "run_decision")}
    assert found == set(ALLOWED), found


def test_no_second_engine_defines_recommendation_categories():
    """Only decision_pipeline assigns CATEGORY_LABELS; other modules may only read them."""
    owners = []
    for p in PKG.rglob("*.py"):
        tree = ast.parse(p.read_text(encoding="utf-8-sig"))
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ENGINE_SYMBOLS for t in n.targets):
                owners.append(str(p.relative_to(PKG)))
    assert owners == ["decision_pipeline.py"], owners


def test_applicability_interface_computes_no_forecast():
    src = (PKG / "applicability.py").read_text(encoding="utf-8")
    assert "run_decision(" not in src and ".predict(" not in src
