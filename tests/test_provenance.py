"""Report provenance: commit plus relevant working-tree status (provenance.py). Git is mocked; the repository is not touched."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import decision_pipeline as dp, provenance as P, ui_evidence as E, ui_report  # noqa: E402

COMMIT = "0123456789abcdef0123456789abcdef01234567"


def git(status: str | None, commit: str | None = COMMIT):
    def run(args):
        if args[0] == "rev-parse":
            return None if commit is None else commit + "\n"
        return status
    return run


def z(*entries):                                     # porcelain v1 -z output
    return "".join(e + "\0" for e in entries)


def test_clean_checkout():
    v = P.source_provenance(git(""))
    assert v["git_commit"] == COMMIT and v["source_tree"] == P.CLEAN
    assert v["source_tree_changes"] == {"staged": 0, "unstaged": 0, "untracked": 0}
    assert "no uncommitted changes" in P.revision_text(v) and "does not by itself make the report reproducible" in P.revision_text(v)


@pytest.mark.parametrize("entries, expected", [
    (("M  src/shoreline_remediation/decision_pipeline.py",), {"staged": 1, "unstaged": 0, "untracked": 0}),
    ((" M data/knowledge/tables/habitat.csv",), {"staged": 0, "unstaged": 1, "untracked": 0}),
    (("MM models/registry.json",), {"staged": 1, "unstaged": 1, "untracked": 0}),
    ((" M results/pah_decline/by_oiling_class.csv",), {"staged": 0, "unstaged": 1, "untracked": 0}),
    (("?? src/shoreline_remediation/new_module.py",), {"staged": 0, "unstaged": 0, "untracked": 1}),
    (("?? data/knowledge/extra.csv",), {"staged": 0, "unstaged": 0, "untracked": 1}),
    (("A  data/new_table.csv",), {"staged": 1, "unstaged": 0, "untracked": 0}),
    ((" D models/old_card.json",), {"staged": 0, "unstaged": 1, "untracked": 0}),
])
def test_relevant_staged_unstaged_and_untracked_changes_mark_the_tree_modified(entries, expected):
    v = P.source_provenance(git(z(*entries)))
    assert v["source_tree"] == P.MODIFIED and v["source_tree_changes"] == expected
    text = P.revision_text(v)
    assert text.startswith(f"Source revision: {COMMIT} — uncommitted changes present") and P.NOT_REPRODUCIBLE in text


def test_rename_entries_count_once_and_skip_their_original_path():
    v = P.source_provenance(git(z("R  src/shoreline_remediation/new.py", "src/shoreline_remediation/old.py", " M data/a.csv")))
    assert v["source_tree_changes"] == {"staged": 1, "unstaged": 1, "untracked": 0}


def test_unrelated_untracked_artifacts_do_not_mark_the_tree_modified():
    # Untracked results artifacts cannot change a report (the pipeline reads fixed tracked paths); files outside the
    # scope never count. Git would not list paths outside the pathspec, but the parser also refuses them.
    v = P.source_provenance(git(z("?? results/projection_baseline_session6/summary.json", "?? AGENTS.md", "?? .vscode/x.json",
                                  " M docs/README_notes.md")))
    assert v["source_tree"] == P.CLEAN


@pytest.mark.parametrize("runner, note", [
    (git(None, commit=None), "Git or repository information unavailable"),          # git missing or not a checkout
    (git(None), "working-tree status unavailable"),                                 # commit known, status failed
    (git("", commit=""), "Git or repository information unavailable"),
])
def test_unavailable_git_is_unknown_never_clean(runner, note):
    v = P.source_provenance(runner)
    assert v["source_tree"] == P.UNKNOWN and v["source_tree_changes"] is None and v["source_tree_note"] == note
    assert "working-tree status unknown" in P.revision_text(v) and "no uncommitted changes" not in P.revision_text(v)


def test_a_failing_runner_does_not_raise():
    def boom(args):
        raise RuntimeError("git exploded")
    assert P.source_provenance(boom)["source_tree"] == P.UNKNOWN


def test_missing_git_executable_returns_none(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))                  # no git on PATH
    assert P.run_git(["rev-parse", "HEAD"], root=tmp_path) is None


def test_outside_a_git_checkout_is_unknown(tmp_path):
    v = P.source_provenance(lambda args: P.run_git(args, root=tmp_path))
    assert v["source_tree"] == P.UNKNOWN and v["git_commit"] is None


def test_exported_provenance_has_counts_but_no_paths_or_contents():
    v = P.source_provenance(git(z(" M src/shoreline_remediation/secret_name.py", "?? data/private/notes.csv")))
    text = json.dumps(v) + P.revision_text(v)
    assert "secret_name" not in text and "private" not in text and "notes.csv" not in text


def test_reports_made_before_the_field_existed_say_not_recorded():
    assert "working-tree status not recorded" in P.revision_text({"git_commit": COMMIT})
    assert "Source revision: unavailable" in P.revision_text({})


# --- through the decision pathway and report export --------------------------------------------------------------

@pytest.fixture(scope="module")
def unsupported_report_factory():
    def make():
        return dp.run_decision({}, habitat="coral_reef", oil="light", season=None, n_draws=50)   # fast refusal path
    return make


def test_version_block_is_read_fresh_for_every_report(monkeypatch, unsupported_report_factory):
    monkeypatch.setattr(P, "run_git", git(""))
    first = unsupported_report_factory().version
    monkeypatch.setattr(P, "run_git", git(z(" M src/shoreline_remediation/x.py")))
    second = unsupported_report_factory().version
    assert first["source_tree"] == P.CLEAN and second["source_tree"] == P.MODIFIED      # no stale cache
    assert first["git_commit"] == second["git_commit"] == COMMIT and "pipeline_version" in second


@pytest.mark.parametrize("runner, expected", [
    (git(""), "no uncommitted changes"),
    (git(z("M  src/shoreline_remediation/a.py", " M data/b.csv", "?? models/c.json")),
     "uncommitted changes present (1 staged, 1 unstaged, 1 untracked relevant files)"),
    (git(None, commit=None), "working-tree status unknown"),
])
def test_report_export_succeeds_and_states_provenance_in_each_state(monkeypatch, unsupported_report_factory, runner, expected):
    monkeypatch.setattr(P, "run_git", runner)
    report = unsupported_report_factory()
    html = ui_report.build_html(E.report_view(report), title="t", habitat="beach")
    assert "Source revision:" in html and expected in html
    assert "pipeline_version" in html                           # the existing version line is kept


def test_scientific_outputs_do_not_depend_on_provenance(monkeypatch, unsupported_report_factory):
    monkeypatch.setattr(P, "run_git", git(""))
    a = unsupported_report_factory()
    monkeypatch.setattr(P, "run_git", git(None, commit=None))
    b = unsupported_report_factory()
    strip = lambda r: {k: v for k, v in r.__dict__.items() if k != "version"}                # noqa: E731
    assert json.dumps(strip(a), default=str, sort_keys=True) == json.dumps(strip(b), default=str, sort_keys=True)
