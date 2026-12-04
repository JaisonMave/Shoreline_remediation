"""Scenario Studio Stage S7: evaluation artifacts, the run-folder contract and verification against downloaded files.

Pure: no Streamlit, dashboard or Evidence Assessment import, and no network. The page (ui_scenario_studio) and the command line
(python -m src.shoreline_remediation.scenario_studio) both build their downloadable files with artifacts(), so a browser download
and a command-line replay of the same snapshot are comparable file by file. Every value is recomputed from the validated saved
inputs with the existing runners (retreat.run, sensitivity.run, compare.compare / aggregate); exported rows are never inputs.

Run folder (format RUN_FORMAT), written into a new directory that must not exist:

    manifest.json           written first with status 'running'; replaced at the end with 'completed' or 'failed'
    input.json              the exact input bytes as given (workspace, workspace export or analysis export)
    workspace.json          canonical workspace (workspace.dumps)                                   deterministic
    analysis.json           canonical analysis configuration (analysis.dumps)                        deterministic
    results.csv             central rows (retreat.run_csv_text)                                       deterministic
    results_manifest.json   retreat.result_record(..)                                     runtime_provenance block
    sensitivity.json        sensitivity.record(..)  (only with active ranges)              runtime_provenance block
    sensitivity.csv         sensitivity.csv_text(..) (only with active ranges)                         deterministic
    analysis_results.json   comparisons and weighted summaries (ANALYSIS_RESULTS_VERSION)              deterministic
    analysis_export.json    analysis.export_record(..): the replayable configuration      runtime_provenance block
    report.html             report.build_html(..)                          runtime and source-recheck blocks
    outcomes.json           bundle.json_text(..)  (V6 S7; only with >= 2 of the 3 endpoints)  runtime_provenance block
    outcomes.csv            bundle.csv_text(..)   (V6 S7; only with >= 2 of the 3 endpoints)            deterministic
    outcomes.html           bundle.html_text(..)  (V6 S7; only with >= 2 of the 3 endpoints)  runtime and source blocks
    verification.json       only when reference files are given

Serialisation (data files):
- CSV: UTF-8 without BOM, LF line endings, header row first, floats '%.6f' (retreat.CSV_FLOAT_FORMAT), empty cell for a missing
  value. results.csv columns are retreat.COLUMNS, rows ordered by scenario_id, point_id, date and arm; on an instantaneous
  chemistry event date the intervention rows are 'intervention_pre' then 'intervention_post'. sensitivity.csv columns are
  sensitivity.CSV_COLUMNS, ordered by scenario_id, point_id, then the central run, then each evaluated run in range_id order
  (low before high), each in the central row order. outcomes.csv columns are bundle.CSV_COLUMNS, one row per point, arm and
  synchronized checkpoint date, the three endpoints side by side (empty cells where an endpoint has no value).
- JSON: UTF-8, two-space indent, LF, trailing newline, no NaN or Infinity; floats are Python's shortest round-trip repr.
  analysis_results.json sorts keys. Records produced by earlier stages keep their key order.

A run is 'completed' only after every artifact and the final manifest are written. An exception gives 'failed' with the error;
an interruption leaves 'running'. Neither can be mistaken for a completed run. 'completed' carries an outcome, 'complete' or
'incomplete': a scenario that was not calculated, a perturbation that was not evaluated, a comparison that was not made or a
summary that was withheld makes the outcome incomplete, with every reason listed.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import platform
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

from src.shoreline_remediation import integrity as IG
from src.shoreline_remediation.scenario_studio import (analysis as AN, bundle as BD, compare as CP, editor as ED,
                                                       equations as EQ, report as RP, retreat as RT, screening as SC,
                                                       sensitivity as SE, workspace as WS)

RUN_FORMAT = "shoreline-scenario-run/1"
ANALYSIS_RESULTS_VERSION = "shoreline-scenario-analysis-results/1"
VERIFICATION_VERSION = "shoreline-scenario-verification/1"
DEPENDENCIES = ("pandas", "numpy")
MAX_REFERENCE_BYTES = RT.MAX_RECORD_BYTES
PACKAGE = Path(__file__).resolve().parent
# Runtime fields that legitimately differ between two renderings of the same snapshot. Every other field must match.
RUNTIME_FIELDS = ("python", "exported_at", "git_commit", "source_tree", "source_tree_changes", "source_tree_scope",
                  "source_tree_note")
REPRODUCIBILITY_NOTE = ("A matching verification shows that this code reproduced the downloaded files from the saved inputs. "
                        "A clean working tree or a recorded commit is not proof of full reproducibility: dependency versions, "
                        "the platform's floating-point library and Git-ignored local files also matter.")
LIMITATIONS = (WS.HYPOTHETICAL_LABEL, WS.SCOPE_NOTE, AN.ENVELOPE_NOTE, CP.AGG_LABEL, REPRODUCIBILITY_NOTE,
               "Adopted values are replayed from the saved input whether or not their sources can be re-verified here; the "
               "source recheck is reported separately and never changes a value.")
ARTIFACT_ROLES = {
    "workspace.json": "canonical workspace input",
    "analysis.json": "canonical analysis configuration",
    "results.csv": "central scenario rows",
    "results_manifest.json": "central result record with inputs, origins and statuses",
    "sensitivity.json": "sensitivity configuration, per-run statuses and summary",
    "sensitivity.csv": "central and perturbed rows at each varied point",
    "analysis_results.json": "comparisons and weighted summaries",
    "analysis_export.json": "replayable workspace and analysis export",
    "report.html": "standalone report of the snapshot",
    "outcomes.json": "three-outcome bundle: per-endpoint statuses, checkpoints and provenance ledger",
    "outcomes.csv": "three-outcome bundle: synchronized checkpoint rows, endpoints side by side",
    "outcomes.html": "three-outcome bundle: standalone side-by-side page",
}


class OutputExistsError(FileExistsError):
    pass


@dataclass(frozen=True)
class Evaluation:
    run: RT.WorkspaceRun
    sensitivity: object | None                  # sensitivity.SensitivityResult or None (no active range)
    comparisons: tuple = ()                     # (Comparison, ComparisonResult)
    summaries: tuple = ()                       # (Aggregation, AggregationResult)


def evaluate(ws: WS.Workspace, a: AN.Analysis) -> Evaluation:
    """Recalculate everything from the validated inputs. Raises AnalysisError when the sensitivity plan exceeds the limits."""
    wrun = RT.run(ws)
    sres = SE.run(ws, a) if a.active_ranges else None
    comps, aggs = RP.snapshot(ws, a, wrun, sres)
    return Evaluation(wrun, sres, tuple(comps), tuple(aggs))


def outcome(ev: Evaluation) -> dict:
    """Requested versus completed work, and every reason the outcome is incomplete."""
    failures = [f"scenario {r.scenario_id}: {r.status} ({'; '.join(r.reasons) or RT.STATUSES[r.status]})"
                for r in ev.run.results if not r.calculated]
    s = ev.sensitivity
    if s is not None:
        failures += [f"perturbation {p.run_id}: {p.status}" + (f" ({p.reasons[0]})" if p.reasons else "")
                     for p in s.perturbations if not p.evaluated]
    failures += [f"comparison {c.comparison_id}: {r.status} ({'; '.join(r.reasons)})" for c, r in ev.comparisons
                 if r.status != "compared"]
    failures += [f"summary {g.aggregation_id}: {r.status} ({'; '.join(r.reasons)})" for g, r in ev.summaries if not r.shown]
    work = {"scenarios": {"requested": len(ev.run.results), "calculated": sum(r.calculated for r in ev.run.results)},
            "perturbations": {"requested": s.requested if s else 0, "evaluated": s.evaluated if s else 0},
            "comparisons": {"requested": len(ev.comparisons),
                            "compared": sum(r.status == "compared" for _c, r in ev.comparisons)},
            "summaries": {"requested": len(ev.summaries), "shown": sum(r.shown for _g, r in ev.summaries)}}
    return {"complete": not failures, "status": "complete" if not failures else "incomplete", "work": work,
            "failures": failures}


def _jdump(obj, sort: bool = False) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False, sort_keys=sort) + "\n"


def _cmp_dict(c: AN.Comparison, r: CP.ComparisonResult) -> dict:
    return {"config": AN._comparison_dict(c), "status": r.status, "status_meaning": CP.COMPARISON_STATUSES[r.status],
            "reasons": list(r.reasons), "notes": list(r.notes), "unit": r.unit, "difference_unit": r.difference_unit,
            "temporal_support": r.temporal_support, "pairs": [list(p) for p in r.pairs],
            "excluded_points": list(r.excluded_points), "rows": [dict(x) for x in r.rows]}


def _agg_dict(g: AN.Aggregation, r: CP.AggregationResult) -> dict:
    return {"config": AN._aggregation_dict(g), "status": r.status, "status_meaning": CP.AGG_STATUSES[r.status],
            "reasons": list(r.reasons), "notes": list(r.notes), "unit": r.unit, "weights": [dict(w) for w in r.weights],
            "temporal_support": r.temporal_support, "rows": [dict(x) for x in r.rows],
            "sensitivity": [dict(x) for x in r.sensitivity], "sensitivity_note": r.sensitivity_note}


def analysis_results_text(ws: WS.Workspace, a: AN.Analysis, ev: Evaluation) -> str:
    """Comparisons and weighted summaries as deterministic JSON (no runtime field)."""
    return _jdump({"record_version": ANALYSIS_RESULTS_VERSION, "label": WS.HYPOTHETICAL_LABEL,
                   "workspace_identity": WS.input_identity(ws), "analysis_identity": AN.identity(ws, a),
                   "comparison_label": CP.COMPARISON_LABEL, "common_time_rule": CP.COMMON_TIME_RULE,
                   "aggregation_label": CP.AGG_LABEL,
                   "comparisons": [_cmp_dict(c, r) for c, r in ev.comparisons],
                   "summaries": [_agg_dict(g, r) for g, r in ev.summaries]}, sort=True)


def artifacts(ws: WS.Workspace, a: AN.Analysis, ev: Evaluation, runtime: dict, source_checks: list) -> dict:
    """{file name: text} for one snapshot, in ARTIFACT_ROLES order. The same function serves the page and the CLI."""
    out = {"workspace.json": WS.dumps(ws), "analysis.json": AN.dumps(a), "results.csv": RT.run_csv_text(ev.run),
           "results_manifest.json": json.dumps(RT.result_record(ev.run, runtime), indent=2, allow_nan=False) + "\n"}
    if ev.sensitivity is not None:
        out["sensitivity.json"] = SE.record_text(ev.sensitivity, ws, runtime)
        out["sensitivity.csv"] = SE.csv_text(ev.sensitivity)
    out["analysis_results.json"] = analysis_results_text(ws, a, ev)
    out["analysis_export.json"] = AN.export_text(ws, a, runtime)
    out["report.html"] = RP.build_html(ws, a, ev.run, ev.sensitivity, ev.comparisons, ev.summaries, source_checks, runtime)
    out.update(BD.artifacts(ws, ev.run, runtime))          # V6 S7: only when the workspace has >= 2 of the 3 endpoints
    return out


def source_checks(ws: WS.Workspace, evidence_root: Path | None = None) -> list:
    """Re-verification of adopted evidence records against the repository's frozen sources (or `evidence_root`). Opens only
    the evidence adapter's own files, never a path taken from the input. Separate from calculation reproducibility."""
    try:
        return ED.reverify(WS.to_dict(ws), evidence_root)
    except Exception as exc:                    # the recheck can never block or change a replay
        return [{"where": "all adopted values", "candidate_id": "", "status": "unavailable",
                 "detail": f"source recheck failed ({type(exc).__name__}); the saved values are still used"}]


# ---------------------------------------------------------------------------------------------------------------------
# Run folder

def _versions() -> dict:
    out = {"python": platform.python_version()}
    for name in DEPENDENCIES:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = None
    return out


def code_identity() -> dict:
    """sha256 over the Scenario Studio package sources (portable-text policy, so line endings do not matter)."""
    import hashlib
    h = hashlib.sha256()
    files = sorted(p for p in PACKAGE.glob("*.py"))
    for p in files:
        h.update(p.name.encode("utf-8") + b"\0" + IG.sha256_bytes(p.read_bytes(), IG.PORTABLE_TEXT_V1).encode() + b"\n")
    return {"scenario_studio_sha256": h.hexdigest(), "hash_policy": IG.PORTABLE_TEXT_V1, "files": [p.name for p in files]}


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(text.encode("utf-8"))
    os.replace(tmp, path)


def input_kind(data: bytes) -> str:
    try:
        raw = json.loads(bytes(data).decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        return "unreadable"
    if isinstance(raw, dict):
        if raw.get("export_version") == AN.EXPORT_VERSION:
            return "analysis_export"
        if raw.get("export_version") == WS.EXPORT_VERSION:
            return "workspace_export"
        if raw.get("schema_version") == WS.SCHEMA_VERSION:
            return "workspace"
    return "unknown"


def load_input(data: bytes) -> AN.AnalysisImport:
    """Validate an input file (raises WorkspaceError / AnalysisError) and its sensitivity workload (AnalysisError)."""
    imp = AN.parse_text(data)
    pl = SE.plan(imp.workspace, imp.analysis)
    if not pl.within_limits:
        raise AN.AnalysisError([("sensitivity", m) for m in pl.limit_reasons])
    return imp


@dataclass(frozen=True)
class RunResult:
    output_dir: Path
    manifest: dict
    verification: dict | None = None

    @property
    def complete(self) -> bool:
        return self.manifest.get("outcome", {}).get("complete") is True


def write_run(data: bytes, output, *, input_name: str = "", references: tuple = (), evidence_root: Path | None = None,
              runtime: dict | None = None) -> RunResult:
    """Validate, evaluate and write one run folder. Invalid input or an over-limit workload raises before anything is written;
    an existing output path raises OutputExistsError and is left untouched. `references` are (name, bytes) pairs read by the
    caller (browser downloads) and are compared, never used as input."""
    data = bytes(data)
    imp = load_input(data)
    out = Path(output)
    if out.exists():
        raise OutputExistsError(f"Output path already exists and was left untouched: {out.name}. Choose a new directory.")
    out.mkdir(parents=True)
    ws, a = imp.workspace, imp.analysis
    runtime = runtime if runtime is not None else WS.runtime_provenance()
    prov = {k: runtime.get(k) for k in ("git_commit", "source_tree", "source_tree_changes", "source_tree_scope",
                                         "source_tree_note") if k in runtime}
    manifest = {
        "run_format": RUN_FORMAT, "status": "running", "started_at": _now(), "completed_at": None,
        "label": WS.HYPOTHETICAL_LABEL, "command": "run",
        "input": {"name": Path(input_name).name if input_name else "", "kind": input_kind(data), "bytes": len(data),
                  "sha256": IG.sha256_bytes(data, IG.RAW_BYTES), "hash_policy": IG.RAW_BYTES,
                  "recorded_identities_match": imp.identity_matches, "notes": list(imp.notes)},
        "identities": {"workspace": imp.workspace_identity, "analysis": imp.analysis_identity},
        "versions": {"run_format": RUN_FORMAT, "workspace_schema": WS.SCHEMA_VERSION, "analysis_schema": AN.SCHEMA_VERSION,
                     "analysis_method": AN.METHOD, "calculation_policy": RT.CALCULATION_POLICY,
                     "equations": {k: c.runner_version for k, c in sorted(EQ.CONTRACTS.items())},
                     "result_record": RT.RECORD_VERSION, "sensitivity_record": SE.RECORD_VERSION,
                     "analysis_results": ANALYSIS_RESULTS_VERSION, "report": RP.REPORT_VERSION,
                     "screening_record": SC.RECORD_VERSION},
        "code": {**prov, **code_identity()}, "dependencies": _versions(),
        "limits": {"max_ranges": AN.MAX_RANGES, "max_runs": AN.MAX_RUNS, "max_rows": AN.MAX_ROWS,
                   "max_import_bytes": AN.MAX_IMPORT_BYTES},
        "artifacts": [], "limitations": list(LIMITATIONS),
    }
    _write(out / "manifest.json", _jdump(manifest))
    try:
        (out / "input.json").write_bytes(data)
        ev = evaluate(ws, a)
        checks = source_checks(ws, evidence_root)
        files = artifacts(ws, a, ev, runtime, checks)
        for name, text in files.items():
            _write(out / name, text)
        res = outcome(ev)
        manifest["identities"]["scenarios"] = {r.scenario_id: {"status": r.status, "calculation_id": r.calculation_id,
                                                               "scenario_input_sha256": r.scenario_input_sha256}
                                               for r in ev.run.results}
        if ev.sensitivity is not None:
            manifest["identities"]["sensitivity_sha256"] = ev.sensitivity.sensitivity_sha256
        manifest["sources"] = {"recheck": checks, "note": "Source revalidation is reported separately from calculation "
                               "reproducibility; adopted values are replayed from the saved input whatever this says."}
        # V6 S2: read-only Evidence Assessment annotations; outside "identities" and never an input.
        manifest["screening"] = SC.record(ws)
        if "outcomes.json" in files:                      # V6 S7: derived view; outside "identities" and "versions"
            counts = json.loads(files["outcomes.json"])["status_counts"]
            manifest["bundle"] = {"bundle_version": BD.BUNDLE_VERSION, "record_version": BD.RECORD_VERSION,
                                  "files": ["outcomes.json", "outcomes.csv", "outcomes.html"], "cell_status_counts": counts,
                                  "coupling": BD.COUPLING_NOTE}
        manifest["work"], manifest["outcome"] = res["work"], {"status": res["status"], "complete": res["complete"],
                                                              "failures": res["failures"]}
        manifest["artifacts"] = [{"path": "input.json", "sha256": IG.sha256_bytes(data), "bytes": len(data),
                                  "role": "exact input bytes"}] + [
            {"path": n, "sha256": IG.sha256_bytes(t.encode("utf-8")), "bytes": len(t.encode("utf-8")),
             "role": ARTIFACT_ROLES[n]} for n, t in files.items()]
        ver = None
        if references:
            ver = verify(files, references)
            _write(out / "verification.json", _jdump(ver))
            manifest["verification"] = {"status": ver["status"], "file": "verification.json",
                                        "references": len(ver["files"])}
        else:
            manifest["verification"] = {"status": "not_requested"}
        manifest["status"], manifest["completed_at"] = "completed", _now()
        _write(out / "manifest.json", _jdump(manifest))
        return RunResult(out, manifest, ver)
    except Exception as exc:
        manifest["status"], manifest["completed_at"] = "failed", _now()
        manifest["error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        _write(out / "manifest.json", _jdump(manifest))
        raise


def read_run(run_dir) -> dict:
    """{file name: text} of a completed run folder, after checking every artifact against the manifest checksums."""
    d = Path(run_dir)
    m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    if m.get("run_format") != RUN_FORMAT:
        raise ValueError(f"not a {RUN_FORMAT} run folder")
    if m.get("status") != "completed":
        raise ValueError(f"the run status is '{m.get('status')}', not 'completed'; it cannot be verified")
    files = {}
    for art in m["artifacts"]:
        b = (d / art["path"]).read_bytes()
        if IG.sha256_bytes(b) != art["sha256"]:
            raise ValueError(f"{art['path']} does not match its manifest checksum; the run folder was changed")
        if art["path"] != "input.json":
            files[art["path"]] = b.decode("utf-8")
    return files


# ---------------------------------------------------------------------------------------------------------------------
# Verification against downloaded reference files

def reference_kind(name: str, data: bytes) -> str:
    """Which artifact a downloaded file corresponds to, decided from its content (browser file names vary)."""
    try:
        text = bytes(data).decode("utf-8")
    except UnicodeDecodeError:
        return "unrecognised"
    head = text.split("\n", 1)[0]
    if head == ",".join(RT.COLUMNS):
        return "results.csv"
    if head == ",".join(SE.CSV_COLUMNS):
        return "sensitivity.csv"
    if head == ",".join(BD.CSV_COLUMNS):
        return "outcomes.csv"
    if text.startswith("<!DOCTYPE html>") and BD.BUNDLE_VERSION in text:
        return "outcomes.html"
    if text.startswith("<!DOCTYPE html>") and RP.REPORT_VERSION in text:
        return "report.html"
    try:
        raw = json.loads(text)
    except (json.JSONDecodeError, RecursionError):
        return "unrecognised"
    if not isinstance(raw, dict):
        return "unrecognised"
    if raw.get("export_version") == AN.EXPORT_VERSION:
        return "analysis_export.json"
    if raw.get("export_version") == WS.EXPORT_VERSION:
        return "workspace_export"
    if raw.get("schema_version") == WS.SCHEMA_VERSION:
        return "workspace.json"
    if raw.get("schema_version") == AN.SCHEMA_VERSION:
        return "analysis.json"
    return {RT.RECORD_VERSION: "results_manifest.json", SE.RECORD_VERSION: "sensitivity.json",
            ANALYSIS_RESULTS_VERSION: "analysis_results.json",
            BD.RECORD_VERSION: "outcomes.json"}.get(raw.get("record_version"), "unrecognised")


def _paths(a, b, path="", out=None, limit=20) -> list:
    out = [] if out is None else out
    if len(out) >= limit:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            _paths(a.get(k, "<absent>"), b.get(k, "<absent>"), f"{path}.{k}" if path else str(k), out, limit)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: {len(a)} vs {len(b)} items")
        for i, (x, y) in enumerate(zip(a, b)):
            _paths(x, y, f"{path}[{i}]", out, limit)
    elif a != b or type(a) is not type(b):
        out.append(f"{path}: {a!r} vs {b!r}"[:300])
    return out


def _lines_diff(ref: str, gen: str) -> list:
    ra, rb = ref.split("\n"), gen.split("\n")
    out = [f"{len(ra) - 1} vs {len(rb) - 1} lines"] if len(ra) != len(rb) else []
    out += [f"line {i + 1}: {x[:160]!r} vs {y[:160]!r}" for i, (x, y) in enumerate(zip(ra, rb)) if x != y][:10]
    return out


def _runtime_split(ref: dict, gen: dict) -> tuple:
    """(calculation/content differences, runtime fields that differ, unexpected runtime fields)."""
    ra, rb = dict(ref), dict(gen)
    ta, tb = ra.pop("runtime_provenance", None), rb.pop("runtime_provenance", None)
    content = _paths(ra, rb)
    if not isinstance(ta, dict) or not isinstance(tb, dict):
        return content + ["runtime_provenance block missing"], [], []
    unexpected = sorted((set(ta) | set(tb)) - set(RUNTIME_FIELDS))
    differing = sorted(k for k in set(ta) | set(tb) if k in RUNTIME_FIELDS and ta.get(k) != tb.get(k))
    return content, differing, unexpected


def _html_blocks(text: str) -> tuple:
    """(main content, runtime block, source block, marker problems)."""
    problems = []
    for b, e in ((RP.RUNTIME_BEGIN, RP.RUNTIME_END), (RP.SOURCE_BEGIN, RP.SOURCE_END)):
        if text.count(b) != 1 or text.count(e) != 1 or text.index(b) > text.index(e):
            problems.append(f"block markers {b} / {e} are not present exactly once")
    if problems:
        return text, "", "", problems
    def cut(t, b, e):
        i, j = t.index(b), t.index(e) + len(e)
        return t[:i] + b + e + t[j:], t[i:j]
    main, rt = cut(text, RP.RUNTIME_BEGIN, RP.RUNTIME_END)
    main, src = cut(main, RP.SOURCE_BEGIN, RP.SOURCE_END)
    return main, rt, src, []


def verify_file(kind: str, ref: str, gen: str | None) -> dict:
    """Compare one reference text with the regenerated text of the same kind. Categories: 'calculation' (data and records),
    'display' (report content and labels), 'runtime' (only RUNTIME_FIELDS may differ) and 'source_recheck' (reported
    separately; it never makes a calculation mismatch)."""
    r = {"kind": kind, "status": "matches", "calculation": "matches", "display": "not_applicable",
         "runtime_fields_differing": [], "source_recheck": "not_applicable", "details": []}
    if gen is None:
        r.update(status="differs", calculation="missing", details=[f"the replay produced no {kind}"])
        return r
    if kind in ("results.csv", "sensitivity.csv", "workspace.json", "analysis.json", "analysis_results.json",
                "outcomes.csv"):
        if ref != gen:
            r.update(status="differs", calculation="differs", details=_lines_diff(ref, gen))
        return r
    if kind in ("report.html", "outcomes.html"):
        ma, ta, sa, pa = _html_blocks(ref)
        mb, tb, sb, pb = _html_blocks(gen)
        r["display"] = "matches"
        if pa or pb:
            r.update(status="differs", display="differs", details=pa + pb)
            return r
        if ma != mb:
            r.update(status="differs", display="differs", details=_lines_diff(ma, mb))
        r["source_recheck"] = "matches" if sa == sb else "differs"
        r["runtime_fields_differing"] = ["report runtime block"] if ta != tb else []
        r["calculation"] = "see the data files (the report repeats them)"
        return r
    a, b = json.loads(ref), json.loads(gen)
    if kind == "workspace_export":
        b = {"export_version": WS.EXPORT_VERSION, "label": WS.HYPOTHETICAL_LABEL, "workspace": json.loads(gen),
             "identity": WS.input_identity(WS.from_dict(json.loads(gen))), "runtime_provenance": a.get("runtime_provenance")}
    content, differing, unexpected = _runtime_split(a, b)
    r["runtime_fields_differing"] = differing
    if content or unexpected:
        r.update(status="differs", calculation="differs",
                 details=content + [f"unexpected runtime field(s): {', '.join(unexpected)}"] * bool(unexpected))
    return r


def verify(generated: dict, references) -> dict:
    """Compare regenerated files (name -> text) with downloaded reference files [(name, bytes)]. No tolerance is applied: every
    compared value must be identical (CSV at its declared precision, JSON at full precision). A difference is reported with
    its location; nothing is rounded to make it pass."""
    out = []
    for name, data in references:
        kind = reference_kind(name, data)
        entry = {"reference": Path(name).name, "bytes": len(data), "sha256": IG.sha256_bytes(bytes(data))}
        if kind == "unrecognised":
            out.append({**entry, "kind": kind, "status": "differs", "calculation": "unrecognised",
                        "details": ["not a Scenario Studio download this version recognises"]})
            continue
        gen = generated.get("workspace.json" if kind == "workspace_export" else kind)
        out.append({**entry, **verify_file(kind, bytes(data).decode("utf-8"), gen),
                    "compared_with": "workspace.json" if kind == "workspace_export" else kind})
    ok = bool(out) and all(f["status"] == "matches" for f in out)
    return {"verification_version": VERIFICATION_VERSION, "status": "matches" if ok else "differs", "files": out,
            "source_recheck": ("differs" if any(f.get("source_recheck") == "differs" for f in out) else "matches_or_not_compared"),
            "tolerance": "none: identical values required (CSV at '%.6f', JSON at full precision)",
            "runtime_fields_permitted_to_differ": list(RUNTIME_FIELDS),
            "report_blocks_permitted_to_differ": [f"{RP.RUNTIME_BEGIN}...{RP.RUNTIME_END}"],
            "reported_separately": [f"{RP.SOURCE_BEGIN}...{RP.SOURCE_END} (adopted-evidence source recheck)"],
            "limitation": REPRODUCIBILITY_NOTE}


def summary_text(manifest: dict, ver: dict | None) -> str:
    """Short plain-text summary for the console (never a data table)."""
    w = manifest.get("work", {})
    lines = [f"run format {manifest['run_format']}; status {manifest['status']}; outcome "
             f"{manifest.get('outcome', {}).get('status', '-')}",
             "scenarios {calculated}/{requested} calculated".format(**w.get("scenarios", {"calculated": 0, "requested": 0})),
             "perturbations {evaluated}/{requested} evaluated".format(**w.get("perturbations", {"evaluated": 0, "requested": 0})),
             "comparisons {compared}/{requested} made; summaries {s}/{r} shown".format(
                 **w.get("comparisons", {"compared": 0, "requested": 0}), s=w.get("summaries", {}).get("shown", 0),
                 r=w.get("summaries", {}).get("requested", 0))]
    for f in manifest.get("outcome", {}).get("failures", [])[:10]:
        lines.append(f"  not complete: {f[:200]}")
    if ver is not None:
        lines.append(f"verification {ver['status']} ({len(ver['files'])} reference files)")
        for f in ver["files"]:
            extra = f" runtime fields differing: {', '.join(f.get('runtime_fields_differing') or []) or 'none'}"
            src = f"; source recheck {f['source_recheck']}" if f.get("source_recheck") not in (None, "not_applicable") else ""
            lines.append(f"  {f['reference']} -> {f.get('compared_with', f['kind'])}: {f['status']};{extra}{src}")
            for d in f.get("details", [])[:5]:
                lines.append(f"      {d}")
    return "\n".join(lines)
