"""Scenario Studio command line (Stage S7). From the repository root:

    python -m src.shoreline_remediation.scenario_studio validate --input examples/scenario_studio/custom_location_no_evidence.json
    python -m src.shoreline_remediation.scenario_studio run --input examples/scenario_studio/grand_bay_three_hypothetical_points.json --output runs/gb_demo
    python -m src.shoreline_remediation.scenario_studio run --input my__analysis.json --output runs/replay1 --reference my__report.html my__sensitivity.csv
    python -m src.shoreline_remediation.scenario_studio verify --run runs/replay1 --reference my__results.csv my__sensitivity.json
    python -m src.shoreline_remediation.scenario_studio run --input quick_scenario_workspace.json --output runs/q1 --reference quick_scenario__outcomes.csv quick_scenario__outcomes.html

--input accepts a workspace file, a workspace export or an analysis export downloaded from the Scenario Studio page (a file
without an analysis replays with an empty one). Everything is recalculated from the validated saved inputs with the same
runners as the page; downloaded result files given with --reference are only compared, never used as input. Evidence is
optional: adopted values are replayed from the saved input, and the recheck of their sources (--evidence-root to point it
elsewhere) is reported separately from calculation reproducibility. No network access, no Streamlit, no dashboard and no
Evidence Assessment import. Source references are inert text.

Exit codes:
    0  completed: every requested scenario, perturbation, comparison and summary was produced (and references match)
    1  the run failed (manifest.json records status 'failed' and the error)
    2  invalid input, unreadable reference file or a workload above the limits (nothing written)
    3  completed but incomplete: something requested was not produced; every reason is in manifest.json -> outcome
    4  the output path already exists (left untouched)
    5  verification mismatch: a reference file differs from the replay (see verification.json)
Precedence when several apply: 1, then 5, then 3.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

EXIT_OK, EXIT_FAILED, EXIT_INVALID, EXIT_INCOMPLETE, EXIT_EXISTS, EXIT_MISMATCH = 0, 1, 2, 3, 4, 5


def _read(path: str, limit: int) -> bytes:
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"{p.name}: not a readable file")
    if p.stat().st_size > limit:
        raise ValueError(f"{p.name}: {p.stat().st_size:,} bytes; the limit is {limit:,} bytes")
    return p.read_bytes()


def _problems(exc) -> str:
    return "\n".join(f"  - {p}: {m}" for p, m in getattr(exc, "problems", [])) or f"  - {exc}"


def main(argv: list | None = None) -> int:
    from src.shoreline_remediation.scenario_studio import analysis as AN, replay as RP, sensitivity as SE, workspace as WS
    ap = argparse.ArgumentParser(prog="python -m src.shoreline_remediation.scenario_studio",
                                 description="Scenario Studio replay (hypothetical scenarios: not forecasts, validated "
                                             "predictions or recommendations).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate", help="check a workspace or analysis export and its workload without writing anything")
    v.add_argument("--input", required=True)
    r = sub.add_parser("run", help="recalculate a workspace or analysis export into a new run folder")
    r.add_argument("--input", required=True)
    r.add_argument("--output", required=True, help="new directory; an existing path is refused")
    r.add_argument("--reference", nargs="*", default=[], help="downloaded files to verify against (compared, never used)")
    r.add_argument("--evidence-root", default=None, help="repository root for the adopted-evidence source recheck")
    c = sub.add_parser("verify", help="compare a completed run folder with downloaded files (writes nothing)")
    c.add_argument("--run", required=True)
    c.add_argument("--reference", nargs="+", required=True)
    args = ap.parse_args(argv)

    try:
        if args.cmd == "verify":
            refs = [(p, _read(p, RP.MAX_REFERENCE_BYTES)) for p in args.reference]
            files = RP.read_run(args.run)
            ver = RP.verify(files, refs)
            print(json.dumps({k: ver[k] for k in ("status", "tolerance")}))
            for f in ver["files"]:
                print(f"  {f['reference']} -> {f.get('compared_with', f['kind'])}: {f['status']}"
                      + (f"; runtime fields differing: {', '.join(f.get('runtime_fields_differing') or [])}"
                         if f.get("runtime_fields_differing") else "")
                      + (f"; source recheck {f['source_recheck']}" if f.get("source_recheck") not in (None, "not_applicable")
                         else ""))
                for d in f.get("details", [])[:5]:
                    print(f"      {d}")
            return EXIT_OK if ver["status"] == "matches" else EXIT_MISMATCH
        data = _read(args.input, AN.MAX_IMPORT_BYTES)
        if args.cmd == "validate":
            imp = RP.load_input(data)
            ws, a = imp.workspace, imp.analysis
            pl = SE.plan(ws, a)
            print(f"VALID {RP.input_kind(data)}: workspace {ws.workspace_id}, input ID {imp.workspace_identity['input_id']}, "
                  f"analysis ID {imp.analysis_identity['analysis_id']}")
            for rd in WS.readiness(ws):
                print(f"  scenario {rd.scenario_id}: {rd.status}" + (f" ({len(rd.missing)} missing)" if rd.missing else ""))
            print(f"  sensitivity: {len(a.active_ranges)} active range(s), {pl.requested} perturbations, "
                  f"{pl.runs_to_calculate} to calculate, {pl.not_evaluable} not evaluable; about {pl.estimated_rows:,} rows")
            print(f"  comparisons: {len(a.comparisons)}; weighted summaries: {len(a.aggregations)}")
            for note in imp.notes:
                print(f"  note: {note}")
            return EXIT_OK
        refs = tuple((p, _read(p, RP.MAX_REFERENCE_BYTES)) for p in args.reference)
        print(f"Recalculating {Path(args.input).name} ...", flush=True)
        res = RP.write_run(data, args.output, input_name=args.input, references=refs,
                           evidence_root=Path(args.evidence_root) if args.evidence_root else None)
    except (WS.WorkspaceError, AN.AnalysisError) as exc:
        print(f"INVALID: nothing was written.\n{_problems(exc)}", file=sys.stderr)
        return EXIT_INVALID
    except RP.OutputExistsError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_EXISTS
    except (ValueError, OSError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return EXIT_INVALID
    except Exception as exc:  # the manifest already records status 'failed'
        print(f"FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_FAILED
    print(RP.summary_text(res.manifest, res.verification))
    print(f"WROTE {res.output_dir}")
    if res.verification is not None and res.verification["status"] != "matches":
        return EXIT_MISMATCH
    return EXIT_OK if res.complete else EXIT_INCOMPLETE


if __name__ == "__main__":
    sys.exit(main())
