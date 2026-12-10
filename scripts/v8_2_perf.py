"""V8.2 WP17: in-process latency of the engine and export paths (median of repeats; cold = first call in a fresh process).

Run: python scripts/v8_2_perf.py [out.json]. Timings depend on the machine; compare only runs on the same machine.
"""
from __future__ import annotations

import json
import resource
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _t(fn, n=5):
    out = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        out.append(time.perf_counter() - t)
    return round(statistics.median(out), 4)


def cold_import() -> float:
    t = time.perf_counter()
    subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, '.'); import src.shoreline_remediation.dashboard"],
                   cwd=ROOT, check=True, capture_output=True)
    return round(time.perf_counter() - t, 3)


def main(out: str | None) -> dict:
    res = {"cold_import_dashboard_s": cold_import()}
    t = time.perf_counter()
    from src.shoreline_remediation import assessment_report as AR
    from src.shoreline_remediation import decision_pipeline as dp
    from src.shoreline_remediation import multisite as MS
    from src.shoreline_remediation import research_layers as RL
    from src.shoreline_remediation import site_evidence as se
    from src.shoreline_remediation.data_model import Scenario
    res["import_engine_modules_s"] = round(time.perf_counter() - t, 3)
    t = time.perf_counter()
    sites = se.load_sites()
    res["load_sites_first_s"] = round(time.perf_counter() - t, 3)
    cell = sites.query("cell == '8018_32612'").iloc[0].to_dict()
    t = time.perf_counter()
    rep = dp.run_decision(cell)
    res["run_decision_marsh_first_s"] = round(time.perf_counter() - t, 3)
    res["run_decision_marsh_warm_s"] = _t(lambda: dp.run_decision(cell))
    res["run_decision_mangrove_warm_s"] = _t(lambda: dp.run_decision(
        Scenario(shoreline_type="mangrove", oil_category="medium", oil_coverage=60.0), habitat="mangrove"))
    res["assessment_bundle_zip_s"] = _t(lambda: AR.to_zip(AR.build_bundle({"inputs": cell}, rep)))
    res["research_map_layer_s"] = _t(lambda: RL.dominant_status("edge_loss_v1"))
    res["locate_point_s"] = _t(lambda: RL.locate(29.3, -89.9, "edge_loss_v1"))
    csv = "site_id,lat,lon\n" + "".join(f"s{i},{29.2 + i * 0.004:.4f},{-90.2 + i * 0.004:.4f}\n" for i in range(50))
    parsed = MS.parse_sites_csv(csv)
    res["multisite_compare_50_s"] = _t(lambda: MS.compare_sites(parsed.sites), n=3)
    res["peak_rss_kb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if out:
        Path(out).write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    return res


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1] if len(sys.argv) > 1 else None), indent=2))
