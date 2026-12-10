"""V8.2 WP16: regenerate the example assessment records in results/v8_2_reports/ (run from a clean, committed tree so
that `versions.git_commit` names the exact source). Each record only reformats a run_decision() report."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import assessment_report as AR  # noqa: E402
from src.shoreline_remediation import decision_pipeline as dp  # noqa: E402
from src.shoreline_remediation import site_evidence as se  # noqa: E402
from src.shoreline_remediation.data_model import Scenario  # noqa: E402

OUT = ROOT / "results/v8_2_reports"


def main() -> None:
    cell = se.load_sites().query("cell == '8018_32612'").iloc[0].to_dict()
    cases = {"bay_jimmy_supported": (cell, {}),
             "rocky_no_forecast": (Scenario(shoreline_type="bedrock", oil_category="heavy", oil_coverage=80.0,
                                            penetration_depth_cm=2.0), {}),
             "abstain_unsupported_habitat": (Scenario(shoreline_type="kelp", oil_category="medium", oil_coverage=60.0), {})}
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (inputs, kw) in cases.items():
        b = AR.build_bundle({"inputs": inputs, **kw}, dp.run_decision(inputs, **kw))
        (OUT / f"{name}.json").write_text(AR.to_json(b) + "\n", encoding="utf-8")
        (OUT / f"{name}.html").write_text(AR.to_html(b, title=name.replace("_", " ")), encoding="utf-8")
        print(name, b["versions"].get("source_tree"))


if __name__ == "__main__":
    main()
