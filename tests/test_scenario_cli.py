"""Scenario Studio Stage S7: command-line replay, run-folder contract and verification against downloaded files.

All runs go to temporary directories. These are software tests of replay and verification, not scientific validation; every
workspace is a labelled synthetic fixture.
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

import pytest

from src.shoreline_remediation.scenario_studio import (__main__ as CLI, analysis as AN, compare as CP, editor as ED,
                                                       equations as EQ, replay as RY, report as RP, retreat as RT,
                                                       sensitivity as SE, workspace as WS)

ROOT = Path(__file__).resolve().parents[1]
GRAND_BAY = ROOT / "examples" / "scenario_studio" / "grand_bay_three_hypothetical_points.json"
CUSTOM = ROOT / "examples" / "scenario_studio" / "custom_location_no_evidence.json"
GB = "gb-retreat-temporary-change"
N, W, S = "gb-pt-north", "gb-pt-west", "gb-pt-south"
RT_A = {"python": "3.11.0", "exported_at": "2026-11-27T10:00:00+00:00", "git_commit": "abc", "source_tree": "modified",
        "source_tree_changes": {"staged": 0, "unstaged": 1, "untracked": 2}, "source_tree_scope": "test scope"}
RT_B = {**RT_A, "exported_at": "2026-11-28T11:00:00+00:00", "python": "3.11.9"}


def rng(rid, pid, param, low, high, sid=GB, unit="m/yr"):
    return {"range_id": rid, "scenario_id": sid, "point_id": pid, "parameter": param, "unit": unit, "low": low, "high": high,
            "origin": "user_assumption", "basis": "test", "active": True}


def agg(gid, weights, policy="withhold", sid=GB, arm="intervention", q="change_from_initial"):
    return {"aggregation_id": gid, "scenario_id": sid, "arm": arm, "quantity": q,
            "weights": [{"point_id": p, "weight": w} for p, w in weights], "weight_basis": "equal_points", "explanation": "",
            "normalization": AN.NORMALIZATION, "missing_policy": policy, "shared_datum": ""}


def cmp(cid, s1, a1, s2, a2):
    return {"comparison_id": cid, "first": {"scenario_id": s1, "arm": a1}, "second": {"scenario_id": s2, "arm": a2},
            "quantity": "value", "note": ""}


def export(d_or_ws, ranges=(), comparisons=(), aggregations=(), runtime=RT_A) -> str:
    ws = d_or_ws if isinstance(d_or_ws, WS.Workspace) else ED.check(d_or_ws)[0]
    a = AN.from_dict({**AN.empty(ws.workspace_id), "sensitivity": {"method": AN.METHOD, "ranges": list(ranges)},
                      "comparisons": list(comparisons), "aggregations": list(aggregations)})
    return AN.export_text(ws, a, runtime)


def gb_ws() -> WS.Workspace:
    return WS.parse_text(GRAND_BAY.read_bytes()).workspace


def gb_full_export(runtime=RT_A) -> str:
    d = ED.import_text(GRAND_BAY.read_bytes())
    v = ED.add_scenario(d, "Variant", copy_from=GB)
    ED.set_input(d, v, "intervention", N, "rate_change", value=-1.0)
    return export(d, [rng("r1", N, "retreat_rate", 0.5, 2.0), rng("r2", W, "rate_change", -2.0, 0.0)],
                  [cmp("c1", GB, "intervention", v, "intervention")], [agg("g1", [(N, 1), (W, 1), (S, 1)])], runtime)


def browser_files(export_text: str, runtime=RT_B) -> dict:
    """What the page would offer for the same snapshot (same builder, different runtime), as the 'downloads'."""
    imp = AN.parse_text(export_text)
    ev = RY.evaluate(imp.workspace, imp.analysis)
    return RY.artifacts(imp.workspace, imp.analysis, ev, runtime, RY.source_checks(imp.workspace))


def run_cli(tmp_path, *args) -> int:
    return CLI.main([str(a) for a in args])


def write(tmp_path, name, text) -> Path:
    p = tmp_path / name
    p.write_bytes(text.encode("utf-8") if isinstance(text, str) else text)
    return p


def manifest(out: Path) -> dict:
    return json.loads((out / "manifest.json").read_text(encoding="utf-8"))


# =====================================================================================================================
# Runs

def test_workspace_only_run_of_a_custom_location_without_evidence(tmp_path, capsys):
    out = tmp_path / "run"
    assert run_cli(tmp_path, "run", "--input", CUSTOM, "--output", out) == CLI.EXIT_OK
    m = manifest(out)
    assert m["status"] == "completed" and m["outcome"]["complete"] and m["input"]["kind"] == "workspace"
    assert m["verification"] == {"status": "not_requested"}
    assert not (out / "sensitivity.json").exists() and (out / "report.html").exists()
    files = RY.read_run(out)                                  # every artifact matches its manifest checksum
    assert set(files) == {"workspace.json", "analysis.json", "results.csv", "results_manifest.json", "analysis_results.json",
                          "analysis_export.json", "report.html"}
    assert files["workspace.json"] == WS.dumps(WS.parse_text(CUSTOM.read_bytes()).workspace)
    assert (out / "input.json").read_bytes() == CUSTOM.read_bytes()
    assert "status completed; outcome complete" in capsys.readouterr().out


def test_full_analysis_replay_matches_the_browser_files(tmp_path):
    text = gb_full_export()
    inp = write(tmp_path, "gb__analysis_export.json", text)
    refs = []
    for name, body in browser_files(text).items():
        refs.append(write(tmp_path, f"dl__{name}", body))
    out = tmp_path / "replay"
    assert run_cli(tmp_path, "run", "--input", inp, "--output", out, "--reference", *refs) == CLI.EXIT_OK
    ver = json.loads((out / "verification.json").read_text(encoding="utf-8"))
    assert ver["status"] == "matches" and len(ver["files"]) == 9
    kinds = {f["kind"]: f for f in ver["files"]}
    assert kinds["results.csv"]["calculation"] == "matches"
    differing = set(kinds["sensitivity.json"]["runtime_fields_differing"])
    assert "exported_at" in differing and differing <= set(RY.RUNTIME_FIELDS)
    assert kinds["report.html"]["display"] == "matches" and kinds["report.html"]["source_recheck"] == "matches"
    m = manifest(out)
    assert m["work"] == {"scenarios": {"requested": 2, "calculated": 2}, "perturbations": {"requested": 4, "evaluated": 4},
                         "comparisons": {"requested": 1, "compared": 1}, "summaries": {"requested": 1, "shown": 1}}
    assert m["identities"]["scenarios"][GB]["calculation_id"] == RT.run(gb_ws()).result(GB).calculation_id
    assert m["input"]["recorded_identities_match"] is True
    # The standalone verify command gives the same answer and writes nothing.
    before = sorted(p.name for p in out.iterdir())
    assert run_cli(tmp_path, "verify", "--run", out, "--reference", *refs) == CLI.EXIT_OK
    assert sorted(p.name for p in out.iterdir()) == before


def test_cli_runs_in_a_fresh_process_without_ui_or_assessment_imports(tmp_path):
    out = tmp_path / "fresh"
    code = ("import sys; from src.shoreline_remediation.scenario_studio.__main__ import main; "
            f"rc = main(['run', '--input', {str(GRAND_BAY)!r}, '--output', {str(out)!r}]); "
            "bad = sorted(m for m in sys.modules if m.split('.')[0] == 'streamlit' or m.endswith(('.dashboard', "
            "'.decision_pipeline', '.assessment_screening', '.site_view', '.ui_pipeline')) or '.ui_' in m); "
            "print('BAD', bad); sys.exit(rc if not bad else 9)")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    assert manifest(out)["status"] == "completed"
    r2 = subprocess.run([sys.executable, "-m", "src.shoreline_remediation.scenario_studio", "validate", "--input", str(CUSTOM)],
                        cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r2.returncode == 0 and "VALID workspace" in r2.stdout


def test_stored_adopted_value_replays_when_its_source_is_unavailable(tmp_path):
    d = ED.import_text(GRAND_BAY.read_bytes())
    d["evidence_refs"].append({"ref_id": "ev1", "kind": "citation", "citation": "Example", "target": "", "locator": "",
                               "url": ""})
    ED.get_input(d, GB, "reference", N, "retreat_rate").update(origin="evidence_adopted", source_ref="ev1", adoption={
        "candidate_id": "gb-x", "adapter": "grand-bay-gb1/1", "source_artifact": "results/x.csv", "source_sha256": "0" * 64,
        "hash_policy": "raw-bytes", "adopted": {"value": 1.0, "unit": "m/yr"}, "status": "as_adopted", "transfer": []})
    text = export(d)
    inp = write(tmp_path, "adopted.json", text)
    with_src = tmp_path / "with_src"
    no_src = tmp_path / "no_src"
    empty_root = tmp_path / "no_evidence_here"
    empty_root.mkdir()
    assert run_cli(tmp_path, "run", "--input", inp, "--output", with_src) == CLI.EXIT_OK
    ref = write(tmp_path, "dl_report.html", (with_src / "report.html").read_text(encoding="utf-8"))
    ref_csv = write(tmp_path, "dl_results.csv", (with_src / "results.csv").read_text(encoding="utf-8"))
    rc = run_cli(tmp_path, "run", "--input", inp, "--output", no_src, "--evidence-root", empty_root,
                 "--reference", ref, ref_csv)
    assert rc == CLI.EXIT_OK                                   # the calculation reproduces; the recheck differs separately
    m = manifest(no_src)
    assert m["sources"]["recheck"][0]["status"] == "unavailable"
    ver = json.loads((no_src / "verification.json").read_text(encoding="utf-8"))
    assert ver["status"] == "matches" and ver["source_recheck"] == "differs"
    assert (no_src / "results.csv").read_bytes() == (with_src / "results.csv").read_bytes()


def test_existing_output_directory_is_refused_and_left_untouched(tmp_path):
    out = tmp_path / "exists"
    out.mkdir()
    (out / "keep.txt").write_text("mine")
    assert run_cli(tmp_path, "run", "--input", CUSTOM, "--output", out) == CLI.EXIT_EXISTS
    assert [p.name for p in out.iterdir()] == ["keep.txt"]


@pytest.mark.parametrize("body", [b"{not json", b'{"schema_version": "shoreline-scenario-workspace/9"}',
                                  b'{"export_version": "shoreline-scenario-analysis-export/9", "workspace": {}}',
                                  b'{"export_version": "shoreline-scenario-analysis-export/1", "x": NaN}',
                                  b"[1, 2, 3]"])
def test_malformed_or_unsupported_input_writes_nothing(tmp_path, body):
    inp = write(tmp_path, "bad.json", body)
    out = tmp_path / "never"
    assert run_cli(tmp_path, "run", "--input", inp, "--output", out) == CLI.EXIT_INVALID
    assert not out.exists()
    assert run_cli(tmp_path, "validate", "--input", inp) == CLI.EXIT_INVALID


def test_oversized_input_and_workload_limits_are_enforced_before_writing(tmp_path, monkeypatch):
    big = write(tmp_path, "big.json", b" " * (AN.MAX_IMPORT_BYTES + 1))
    assert run_cli(tmp_path, "run", "--input", big, "--output", tmp_path / "o1") == CLI.EXIT_INVALID
    inp = write(tmp_path, "gb.json", gb_full_export())
    monkeypatch.setattr(AN, "MAX_RUNS", 3)
    assert run_cli(tmp_path, "validate", "--input", inp) == CLI.EXIT_INVALID
    assert run_cli(tmp_path, "run", "--input", inp, "--output", tmp_path / "o2") == CLI.EXIT_INVALID
    assert not (tmp_path / "o1").exists() and not (tmp_path / "o2").exists()


def test_invalid_perturbations_make_the_run_explicitly_incomplete(tmp_path):
    d = ED.import_text(GRAND_BAY.read_bytes())
    ED.set_input(d, GB, "reference", S, "retreat_rate", value=None)          # a missing central value
    text = export(d, [rng("r1", N, "retreat_rate", 0.0, 1e308), rng("r2", S, "retreat_rate", 0.0, 1.0)])
    out = tmp_path / "inc"
    assert run_cli(tmp_path, "run", "--input", write(tmp_path, "inc.json", text), "--output", out) == CLI.EXIT_INCOMPLETE
    m = manifest(out)
    assert m["status"] == "completed" and m["outcome"]["status"] == "incomplete" and not m["outcome"]["complete"]
    fails = " ".join(m["outcome"]["failures"])
    assert f"scenario {GB}: missing_inputs" in fails
    for run_id in ("r1:low", "r1:high", "r2:low", "r2:high"):
        assert f"perturbation {run_id}" in fails                             # central unavailable: every run listed
    sens = json.loads((out / "sensitivity.json").read_text(encoding="utf-8"))
    assert sens["complete"] is False and len(sens["runs"]) == 4
    assert "INCOMPLETE" in (out / "report.html").read_text(encoding="utf-8")


def test_failed_and_interrupted_runs_never_appear_completed(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("disk full (simulated)")
    monkeypatch.setattr(RY, "artifacts", boom)
    out = tmp_path / "failed"
    assert run_cli(tmp_path, "run", "--input", CUSTOM, "--output", out) == CLI.EXIT_FAILED
    m = manifest(out)
    assert m["status"] == "failed" and m["error"]["type"] == "RuntimeError" and "outcome" not in m
    with pytest.raises(ValueError, match="not 'completed'"):
        RY.read_run(out)

    def interrupt(*a, **k):
        raise KeyboardInterrupt
    monkeypatch.setattr(RY, "artifacts", interrupt)
    out2 = tmp_path / "interrupted"
    with pytest.raises(KeyboardInterrupt):
        RY.write_run(CUSTOM.read_bytes(), out2)
    assert manifest(out2)["status"] == "running"


def test_outputs_are_deterministic_and_follow_the_declared_format(tmp_path):
    d, pids = _chem_workspace()
    sid = ED.scenario_ids(d)[0]
    text = export(d, [rng("bg", pids[0], "background", 10.0, 30.0, sid=sid, unit="mg/kg")])
    inp = write(tmp_path, "chem.json", text)
    for name in ("a", "b"):
        assert run_cli(tmp_path, "run", "--input", inp, "--output", tmp_path / name) == CLI.EXIT_OK
    for f in ("results.csv", "sensitivity.csv", "analysis_results.json", "workspace.json", "analysis.json"):
        assert (tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes(), f
    raw = (tmp_path / "a" / "results.csv").read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf") and b"\r\n" not in raw
    lines = raw.decode("utf-8").splitlines()
    assert lines[0] == ",".join(RT.COLUMNS)
    event = [ln for ln in lines if ",2027-01-01," in ln and pids[0] in ln]
    assert [ln.split(",")[4] for ln in event] == ["reference", "intervention", "intervention"]
    assert ["intervention_pre" in event[1], "intervention_post" in event[2]] == [True, True]
    assert all(len(v.split(".")[-1]) == 6 for v in lines[1].split(",")[9:10])           # '%.6f'


def _chem_workspace():
    d = ED.blank("Chem shore", 10.0, 20.0, token="c", today=dt.date(2026, 5, 1))
    pids = [ED.add_point(d, "A", 10.01, 20.0, "salt_marsh"), ED.add_point(d, "B", 10.02, 20.0, "salt_marsh")]
    sid = ED.add_scenario(d, "Chem", endpoint=EQ.CONC_ENDPOINT)
    ED.set_scenario_field(d, sid, "cadence", "annual")
    for k, v in (("analyte", "total PAH (43)"), ("matrix", "marsh soil"), ("depth_top", 0.0), ("depth_bottom", 10.0),
                 ("depth_unit", "cm"), ("mass_basis", "dry"), ("decay", "first_order_half_life")):
        ED.set_metadata(d, sid, k, v)
    ED.set_intervention(d, sid, True)
    ED.set_intervention_field(d, sid, "start_date", "2027-01-01")
    for pid in pids:
        ED.set_input(d, sid, "initial", pid, "initial_concentration", value=100.0)
        ED.set_input(d, sid, "reference", pid, "background", value=20.0)
        ED.set_input(d, sid, "reference", pid, "half_life", value=2.0)
        ED.set_input(d, sid, "intervention", pid, "reduction_fraction", value=0.5)
    ED.remove_scenario(d, "sc-1")
    return d, pids


# =====================================================================================================================
# Verification detects every kind of change

def _replay_with(tmp_path, refs: dict) -> dict:
    text = gb_full_export()
    paths = [write(tmp_path, f"ref__{n}", b) for n, b in refs.items()]
    out = tmp_path / "verify_out"
    rc = run_cli(tmp_path, "run", "--input", write(tmp_path, "in.json", text), "--output", out, "--reference", *paths)
    return rc, json.loads((out / "verification.json").read_text(encoding="utf-8"))


def _corrupt(name, fn):
    files = browser_files(gb_full_export())
    return {name: fn(files[name])}


@pytest.mark.parametrize("name,fn,what", [
    ("results.csv", lambda t: t.replace("10.000000", "10.000001", 1), "changed value"),
    ("results.csv", lambda t: "\n".join(t.split("\n")[:-2]) + "\n", "missing row"),
    ("results.csv", lambda t: t.replace(",m,", ",cm,", 1), "changed unit"),
    ("results.csv", lambda t: t.replace("gb-pt-north", "gb-pt-n0rth", 1), "changed point identity"),
    ("sensitivity.csv", lambda t: t.replace(",r1,", ",r9,", 1), "changed parameter range identity"),
    ("sensitivity.json", lambda t: json.dumps({**json.loads(t), "runs": json.loads(t)["runs"][:-1]}), "omitted run"),
    ("analysis_results.json", lambda t: t.replace('"weight": 1.0', '"weight": 2.0', 1), "changed weight"),
    ("analysis_results.json", lambda t: t.replace('"included": true', '"included": false', 1), "changed included point"),
    ("analysis_export.json", lambda t: t.replace('"value": 2.5', '"value": 2.6', 1), "changed assumption"),
    ("results_manifest.json", lambda t: t.replace('"retreat_piecewise_rate/1"', '"retreat_piecewise_rate/2"', 1),
     "changed equation"),
    ("report.html", lambda t: t.replace("Equal-point mean", "Area-weighted mean", 1), "changed report wording"),
])
def test_verification_detects_deliberate_corruption(tmp_path, name, fn, what):
    rc, ver = _replay_with(tmp_path, _corrupt(name, fn))
    assert rc == CLI.EXIT_MISMATCH, what
    assert ver["status"] == "differs" and ver["files"][0]["status"] == "differs", what
    assert ver["files"][0]["details"], what


def test_only_listed_runtime_fields_may_differ(tmp_path):
    files = browser_files(gb_full_export())
    ok_rec = json.loads(files["sensitivity.json"])
    ok_rec["runtime_provenance"]["git_commit"] = "different-commit"
    rc, ver = _replay_with(tmp_path, {"sensitivity.json": json.dumps(ok_rec)})
    assert rc == CLI.EXIT_OK and "git_commit" in ver["files"][0]["runtime_fields_differing"]
    bad = json.loads(files["sensitivity.json"])
    bad["runtime_provenance"]["hostname"] = "my-laptop"
    (tmp_path / "b").mkdir()
    rc, ver = _replay_with(tmp_path / "b", {"sensitivity.json": json.dumps(bad)})
    assert rc == CLI.EXIT_MISMATCH and "unexpected runtime field" in ver["files"][0]["details"][-1]


def test_chemistry_event_order_change_is_detected(tmp_path):
    d, pids = _chem_workspace()
    text = export(d)
    files = browser_files(text)
    lines = files["results.csv"].split("\n")
    i = next(k for k, ln in enumerate(lines) if "intervention_pre" in ln)
    lines[i], lines[i + 1] = lines[i + 1], lines[i]                     # post before pre
    ref = write(tmp_path, "r.csv", "\n".join(lines))
    rc = run_cli(tmp_path, "run", "--input", write(tmp_path, "c.json", text), "--output", tmp_path / "o", "--reference", ref)
    assert rc == CLI.EXIT_MISMATCH


def test_unrecognised_reference_and_tampered_run_folder(tmp_path):
    out = tmp_path / "run"
    assert run_cli(tmp_path, "run", "--input", CUSTOM, "--output", out) == CLI.EXIT_OK
    assert run_cli(tmp_path, "verify", "--run", out, "--reference", write(tmp_path, "x.txt", "hello")) == CLI.EXIT_MISMATCH
    (out / "results.csv").write_text("tampered\n", encoding="utf-8")
    assert run_cli(tmp_path, "verify", "--run", out, "--reference", write(tmp_path, "y.csv", "a")) == CLI.EXIT_INVALID


def test_report_and_manifest_provenance_without_absolute_paths(tmp_path):
    out = tmp_path / "prov"
    assert run_cli(tmp_path, "run", "--input", GRAND_BAY, "--output", out) == CLI.EXIT_OK
    text = (out / "manifest.json").read_text(encoding="utf-8")
    m = json.loads(text)
    assert str(tmp_path) not in text and str(ROOT) not in text and "\\\\Users\\\\" not in text
    assert m["input"]["name"] == GRAND_BAY.name and len(m["input"]["sha256"]) == 64
    assert m["code"]["hash_policy"] == "portable-text-v1" and len(m["code"]["scenario_studio_sha256"]) == 64
    assert "git_commit" in m["code"] and "source_tree" in m["code"]
    assert set(m["dependencies"]) == {"python", "pandas", "numpy"}
    assert m["versions"]["equations"][EQ.RETREAT_EQUATION] == "scenario-studio-retreat-runner/1"
    assert any("not proof of full reproducibility" in x for x in m["limitations"])
    html = (out / "report.html").read_text(encoding="utf-8")
    for marker in (RP.RUNTIME_BEGIN, RP.RUNTIME_END, RP.SOURCE_BEGIN, RP.SOURCE_END):
        assert html.count(marker) == 1
    assert "has not passed operational screening" in html


def test_old_workspace_and_projection_identities_are_unchanged(tmp_path):
    ws = gb_ws()
    assert WS.input_identity(ws)["input_id"] == "c7a2eb91c9a00fad"
    assert RT.run(ws).result(GB).calculation_id == "32bec2ab80d3b696"         # S2-S6 fixture calculation ID
    out = tmp_path / "ids"
    assert run_cli(tmp_path, "run", "--input", GRAND_BAY, "--output", out) == CLI.EXIT_OK
    m = manifest(out)
    assert m["identities"]["workspace"]["input_id"] == "c7a2eb91c9a00fad"
    assert m["identities"]["scenarios"][GB]["calculation_id"] == "32bec2ab80d3b696"
    from src.shoreline_remediation.projections import runner as PR
    assert not any("scenario_studio" in str(p) for p in PR.CODE_FILES)         # v1/v2 code identity unaffected


# =====================================================================================================================
# Integration fixes from the S7 review

def test_event_side_alignment_rules():
    pre_post = [("2027-01-01", "pre", 10.0), ("2027-01-01", "post", 5.0)]
    cont = [("2027-01-01", "", 10.0)]
    rows, _a, _b = CP.align(pre_post, cont)
    assert rows == [("2027-01-01", "pre", 10.0, 10.0), ("2027-01-01", "post", 5.0, 10.0)]
    rows, _a, _b = CP.align(pre_post, [("2027-01-01", "pre", 9.0), ("2027-01-01", "post", 1.0)])
    assert rows == [("2027-01-01", "pre", 10.0, 9.0), ("2027-01-01", "post", 5.0, 1.0)]       # pre never pairs with post
    with pytest.raises(CP.AlignmentError, match="event state"):
        CP.align([("2027-01-01", "pre", 1.0)], cont)
    with pytest.raises(CP.AlignmentError, match="two"):
        CP.align(cont + cont, cont)
    rows, ex_a, ex_b = CP.align(cont, [("2028-01-01", "", 1.0)])
    assert rows == [] and ex_a == ["2027-01-01"] and ex_b == ["2028-01-01"]


def test_empty_date_intersection_has_a_clear_outcome():
    d = ED.import_text(GRAND_BAY.read_bytes())
    v = ED.add_scenario(d, "Later", copy_from=GB)
    ED.set_scenario_field(d, v, "start_date", "2040-06-01")
    ED.set_scenario_field(d, v, "end_date", "2045-06-01")
    ED.set_intervention_field(d, v, "start_date", "2041-06-01")
    ED.set_intervention_field(d, v, "end_date", "2042-06-01")
    ws = ED.check(d)[0]
    a = AN.from_dict({**AN.empty(ws.workspace_id), "comparisons": [cmp("c", GB, "reference", v, "reference")]})
    res = CP.compare(ws, RT.run(ws), a.comparisons[0])
    assert res.status == "no_shared_dates" and not res.rows


def test_available_case_summary_is_explicit_in_the_replay(tmp_path):
    d = ED.import_text(GRAND_BAY.read_bytes())
    ED.select_point(d, GB, S, False)
    text = export(d, aggregations=[agg("held", [(N, 1), (W, 1), (S, 1)]),
                                   agg("avail", [(N, 1), (W, 1), (S, 1)], policy="available_case")])
    out = tmp_path / "agg"
    assert run_cli(tmp_path, "run", "--input", write(tmp_path, "a.json", text), "--output", out) == CLI.EXIT_INCOMPLETE
    res = json.loads((out / "analysis_results.json").read_text(encoding="utf-8"))
    by = {x["config"]["aggregation_id"]: x for x in res["summaries"]}
    assert by["held"]["status"] == "withheld" and by["held"]["rows"] == []
    assert by["avail"]["status"] == "summarised_available_case"
    assert "omitted gb-pt-south" in by["avail"]["notes"][0]
    assert by["avail"]["rows"][-1]["value"] == pytest.approx((8.5 + 22.0) / 2)      # intervention change from start
    fails = manifest(out)["outcome"]["failures"]
    assert len(fails) == 1 and fails[0].startswith("summary held: withheld")      # the available case counts as produced


def test_unevaluated_ranges_stay_in_the_display_order():
    d = ED.import_text(GRAND_BAY.read_bytes())
    ED.set_input(d, GB, "reference", S, "retreat_rate", value=None)
    ws = ED.check(d)[0]
    sres = SE.run(ws, AN.from_dict({**AN.empty(ws.workspace_id),
                                    "sensitivity": {"method": AN.METHOD, "ranges": [rng("r1", N, "retreat_rate", 0.5, 2.0)]}}))
    order = SE.display_order(SE.summary(sres, ws), "intervention")
    assert [(x["range_id"], x["position"], x["status"]) for x in order] == [("r1", None, "not evaluated")]


def test_scenario_studio_outputs_carry_no_recommendation_categories(tmp_path):
    out = tmp_path / "rec"
    assert run_cli(tmp_path, "run", "--input", gb_write(tmp_path), "--output", out) == CLI.EXIT_OK
    for f in ("results_manifest.json", "sensitivity.json", "analysis_results.json"):
        data = json.loads((out / f).read_text(encoding="utf-8"))
        assert not _has_key(data, {"recommendation", "recommendation_class", "decision_class", "category"}), f


def gb_write(tmp_path) -> Path:
    return write(tmp_path, "gb_full.json", gb_full_export())


def _has_key(obj, keys) -> bool:
    if isinstance(obj, dict):
        return bool(keys & set(obj)) or any(_has_key(v, keys) for v in obj.values())
    if isinstance(obj, list):
        return any(_has_key(v, keys) for v in obj)
    return False
