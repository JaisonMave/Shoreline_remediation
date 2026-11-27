"""Current-status documentation agrees with committed result artifacts, and its relative links resolve."""
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CURRENT_DOCS = ["README.md", "docs/ROADMAP_STATUS.md", "docs/V5_5_UPGRADE_HANDOFF.md", "docs/HASH_POLICY.md",
                "docs/CWV_QUALIFICATION_MATRIX.md"]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


@pytest.mark.parametrize("doc", CURRENT_DOCS + ["CHANGELOG.md", "docs/REGIONAL_EXPANSION_HANDOFF.md", "docs/ROADMAP.md"])
def test_relative_markdown_links_resolve(doc):
    base = (ROOT / doc).parent
    missing = []
    for target in re.findall(r"\]\(([^)\s]+)\)", _read(doc)):
        if re.match(r"[a-z]+:", target) or target.startswith("#"):
            continue
        path = target.split("#", 1)[0]
        if path and not (base / path).exists() and not _git_ignored(base / path):
            missing.append(target)
    assert not missing, missing


def _git_ignored(p: Path) -> bool:
    """Links to deliberately Git-ignored local stores (e.g. restricted raw archives) are not expected in every checkout."""
    try:
        return subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", str(p)], capture_output=True).returncode == 0
    except OSError:
        return False


# (artifact, text that must appear in it, text that must appear in each listed doc)
FIGURES = [
    ("results/grand_bay_gps/summary.txt", "A MAE 4.45", "4.45"),
    ("results/grand_bay_gps/summary.txt", "B MAE 2.42", "2.42"),
    ("results/grand_bay_gps/summary.txt", "C MAE 3.90", "3.90"),
    ("results/grand_bay_gps/summary.txt", "pairs identical 996, two-survey 100", "996"),
    ("results/grand_bay_gps/summary.txt", "sites scored 11 of 11", "11 sites"),
    ("results/guadalete_gv/summary.txt", "A MAE 0.26", "0.26"),
    ("results/guadalete_gv/summary.txt", "B MAE 6.30", "6.30"),
    ("results/intl_validation/summary.txt", "MAE 1.0270", "1.027"),
]


@pytest.mark.parametrize("artifact, source_text, doc_text", FIGURES)
@pytest.mark.parametrize("doc", ["README.md", "docs/ROADMAP_STATUS.md"])
def test_headline_figures_match_their_artifacts(artifact, source_text, doc_text, doc):
    assert source_text in _read(artifact)
    assert doc_text in _read(doc)


def test_grand_bay_transect_and_date_counts():
    import pandas as pd
    pos = pd.read_csv(ROOT / "results/grand_bay_gps/positions.csv")
    pairs = pd.read_csv(ROOT / "results/grand_bay_gps/pairs.csv")
    assert pos.date.nunique() == 26 and len(pairs) == 1096
    assert pos.transect_id.nunique() >= 155  # all cast transects; 155 were used (summary.txt)
    assert "transects 155 of 194" in _read("results/grand_bay_gps/summary.txt")
    assert "155 transects and 26 survey dates" in _read("README.md")


def test_current_docs_do_not_overstate_benchmarks():
    for doc in ("README.md", "docs/ROADMAP_STATUS.md"):
        text = _read(doc)
        assert "not validation of" in text, doc
        assert not re.search(r"GB-1\.0[^.\n]*\b(validated|passed)\b", text), doc
        assert not re.search(r"GV-1\.0[^.\n]*\b(validated|passed)\b", text), doc


def test_status_docs_point_to_the_current_handoff_and_no_stale_failure_baseline():
    for doc in ("README.md", "docs/ROADMAP_STATUS.md", "docs/ROADMAP.md", "docs/REGIONAL_EXPANSION_HANDOFF.md"):
        assert "V5_5_UPGRADE_HANDOFF.md" in _read(doc), doc
    assert "1,093 passed, 3 failed" not in _read("README.md")
    assert "## Open task register" in _read("docs/V5_5_UPGRADE_HANDOFF.md")
