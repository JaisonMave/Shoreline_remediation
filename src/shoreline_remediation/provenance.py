"""Source provenance for decision reports: the Git commit plus the working-tree status of the files a report depends on.

A commit alone does not identify the implementation when the checkout has uncommitted changes, so every report records:

- `git_commit`: `git rev-parse HEAD`, or None (unchanged field).
- `source_tree`: "clean", "modified" or "unknown".
  - **modified:** at least one relevant change, counted in `source_tree_changes`.
    - Tracked files: staged or unstaged changes under any path in TRACKED_SCOPE.
    - Untracked, not Git-ignored files: only under UNTRACKED_SCOPE (code, data and model cards, which can be read or
      globbed). The pipeline reads fixed, tracked paths under results/, so an untracked results artifact cannot change
      a report and does not count.
    - Git-ignored files (for example data/raw/ local stores) never count. Files outside these paths (editor settings,
      notes, bundles) do not count.
  - **unknown:** Git is missing, this is not a Git checkout, or a Git command failed or timed out. Never reported as clean.
- `source_tree_changes`: counts {"staged", "unstaged", "untracked"}, or None when unknown. No path, file name or file
  content is exported.
- `source_tree_scope`: the rule above in words.

A clean status does not make a report fully reproducible. Dependency versions, Git-ignored local data and the run
inputs also matter, and a modified status means the commit does not identify the code or data used.

Not cached: each report reads the current state (about 0.05 s), so a changed working tree is never reported stale.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[2]
CLEAN, MODIFIED, UNKNOWN = "clean", "modified", "unknown"
TRACKED_SCOPE = ("src/shoreline_remediation", "data", "models", "results")
UNTRACKED_SCOPE = ("src/shoreline_remediation", "data", "models")
SCOPE_TEXT = ("tracked changes under src/shoreline_remediation, data, models and results; untracked files under "
              "src/shoreline_remediation, data and models; Git-ignored files excluded")
NOT_REPRODUCIBLE = ("The commit alone does not identify the code and data that produced this report, so the report cannot be "
                    "reproduced from the commit.")

GitRunner = Callable[[list], "str | None"]


def run_git(args: list, root: Path = ROOT, timeout: float = 10.0) -> str | None:
    """stdout of `git <args>` in the repository, or None if Git is missing, fails or times out."""
    try:
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def _in(path: str, scope: tuple) -> bool:
    return any(path == s or path.startswith(s + "/") for s in scope)


def parse_status(porcelain_z: str) -> dict:
    """Count relevant changes in `git status --porcelain=v1 -z` output. Rename and copy entries carry a second path,
    which is skipped. Returns counts only."""
    counts = {"staged": 0, "unstaged": 0, "untracked": 0}
    tokens = porcelain_z.split("\0")
    i = 0
    while i < len(tokens):
        entry = tokens[i]
        i += 1
        if len(entry) < 4:
            continue
        x, y, path = entry[0], entry[1], entry[3:]
        if x in "RC":
            i += 1                                  # the original path of a rename or copy
        if x == "?" and y == "?":
            counts["untracked"] += _in(path, UNTRACKED_SCOPE)
            continue
        if x == "!":
            continue                                # ignored (only listed if asked for)
        if not _in(path, TRACKED_SCOPE):
            continue
        counts["staged"] += x not in " ?"
        counts["unstaged"] += y not in " ?"
    return counts


def source_provenance(git: GitRunner | None = None) -> dict:
    """The provenance fields for a report version block. Never raises."""
    git = git or run_git
    try:
        commit = git(["rev-parse", "HEAD"])
        status = git(["status", "--porcelain=v1", "--untracked-files=all", "-z", "--", *TRACKED_SCOPE])
    except Exception:                               # a broken runner must not break report export
        commit, status = None, None
    commit = commit.strip() if isinstance(commit, str) and commit.strip() else None
    if commit is None or status is None:
        why = "Git or repository information unavailable" if commit is None else "working-tree status unavailable"
        return {"git_commit": commit, "source_tree": UNKNOWN, "source_tree_changes": None,
                "source_tree_scope": SCOPE_TEXT, "source_tree_note": why}
    counts = parse_status(status)
    state = MODIFIED if any(counts.values()) else CLEAN
    return {"git_commit": commit, "source_tree": state, "source_tree_changes": counts, "source_tree_scope": SCOPE_TEXT}


def revision_text(version) -> str:
    """One plain sentence for reports and the dashboard. Accepts a dict or an object with attributes; tolerates reports
    made before these fields existed."""
    get = (version.get if isinstance(version, dict) else (lambda k, d=None: getattr(version, k, d))) if version else (lambda k, d=None: d)
    commit = get("git_commit") or "unavailable"
    state = get("source_tree")
    if state == CLEAN:
        return (f"Source revision: {commit} — no uncommitted changes in the relevant files ({SCOPE_TEXT}). This does not "
                "by itself make the report reproducible: dependency versions, Git-ignored local data and run inputs also matter.")
    if state == MODIFIED:
        c = get("source_tree_changes") or {}
        parts = ", ".join(f"{int(c.get(k, 0))} {k}" for k in ("staged", "unstaged", "untracked") if c.get(k))
        return f"Source revision: {commit} — uncommitted changes present ({parts} relevant files). {NOT_REPRODUCIBLE}"
    if state == UNKNOWN:
        return (f"Source revision: {commit} — working-tree status unknown ({get('source_tree_note') or 'unavailable'}). "
                "Do not assume the commit identifies the code that produced this report.")
    return (f"Source revision: {commit} — working-tree status not recorded (report made before this field existed). "
            "Do not assume the commit identifies the code that produced this report.")
