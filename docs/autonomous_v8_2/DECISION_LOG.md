# V8.2 decision log

| Id | Date | Decision | Reason |
| --- | --- | --- | --- |
| AD82-001 | 2026-12-10 | V8.2 runs on `model_v8.1` with its own state directory `docs/autonomous_v8_2/`; the guard now also protects the V8.1 record (against `dcbcbc7`) when AUTONOMOUS_DIR is the V8.2 directory | Owner prompt: no new branch, preserve V8/V8.1 records |
