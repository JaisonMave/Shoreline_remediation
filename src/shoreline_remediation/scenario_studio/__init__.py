"""Scenario Studio: hypothetical multi-point shoreline scenarios (Stages S1-S7; see docs/SCENARIO_STUDIO_WORKSPACE.md).

Modules: workspace (contract, shoreline-scenario-workspace/1), equations (contracts), retreat (runner and dispatch), cover and
concentration (S5 equations), editor (draft editing), evidence (optional adapters), analysis (S6 analysis document), sensitivity
(one-input-at-a-time), compare (comparisons and weighted summaries), report (HTML), replay (S7 artifacts, run folder and
verification), bundle (V6 Session 7: the three outcomes side by side, their ledger and outcomes.* exports) and __main__ (the
command line: python -m src.shoreline_remediation.scenario_studio).

Boundaries: this package never calls the Evidence Assessment pathway (decision_pipeline.run_decision) or the projection
screening, never needs an observational site, and produces no recommendation categories. It must not import Streamlit or
dashboard modules (tests/test_scenario_workspace.py enforces this). It lives outside projections/ so that the projection
runner's code_sha256, which hashes every module in that package, is unchanged for version-1/version-2 runs.
"""
from src.shoreline_remediation.scenario_studio.workspace import (
    EXPORT_VERSION, HYPOTHETICAL_LABEL, REFERENCE_LABEL, SCHEMA_VERSION, ImportResult, Workspace, WorkspaceError, dumps,
    export_record, from_dict, input_identity, parse_text, point_input_sha256, readiness, to_dict)

__all__ = ["EXPORT_VERSION", "HYPOTHETICAL_LABEL", "REFERENCE_LABEL", "SCHEMA_VERSION", "ImportResult", "Workspace",
           "WorkspaceError", "dumps", "export_record", "from_dict", "input_identity", "parse_text", "point_input_sha256",
           "readiness", "to_dict"]
