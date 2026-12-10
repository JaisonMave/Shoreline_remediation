# V8.3 errata to earlier release records

The V8.1 release report and the V8.1/V8.2 autonomous records are guarded historical records and are not edited.
Corrections are recorded here.

| ID | Record | Statement | Correction | Evidence |
|---|---|---|---|---|
| E1 (B11) | `CHANGELOG.md` (V8.1), `README.md`, `docs/V8_1_RELEASE_REPORT.md` | "Grand Bay PAH is now an extrapolation" / "Grand Bay corrected" | Only the class-specific PAH half-lives became extrapolations at Grand Bay. `applicability.assess("pah_decline_v1", habitat_class="salt_marsh", lat=30.38, lon=-88.41, inputs={"oiling_class": "unknown"})` still returns `validated_in_scope` (pooled decline). CHANGELOG and README corrected in V8.3; the V8.1 release report is left as recorded. | `tests/test_v8_1_pah_class_scope.py`; `docs/V8_1_RELEASE_AUDIT.md` §3 |
| E2 (B12) | `docs/autonomous_v8_2/RESUME.md` | Permitted a one-process full-suite run | The suite must run per file (`scripts/run_suite_per_file.sh`), CLAUDE.md §14. Corrected in place (the V8.2 RESUME is an operating instruction, not a result). | CLAUDE.md §14 |
