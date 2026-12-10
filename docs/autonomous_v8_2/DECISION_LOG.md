# V8.2 decision log

| Id | Date | Decision | Reason |
| --- | --- | --- | --- |
| AD82-001 | 2026-12-10 | V8.2 runs on `model_v8.1` with its own state directory `docs/autonomous_v8_2/`; the guard now also protects the V8.1 record (against `dcbcbc7`) when AUTONOMOUS_DIR is the V8.2 directory | Owner prompt: no new branch, preserve V8/V8.1 records |
| AD82-002 | 2026-12-10 | WP12: the drafted experiment E1 (distance to channel) and the optional E2 (ERA5 exposure for PAH) are not run in V8.2. They stay pre-registrable drafts in `docs/V8_2_ENVIRONMENTAL_FEATURES.md` | The audit's own expectation is a null result (rev3 wind/elevation null, basin-constant drivers unlearnable under LOBO). E1 needs NHDPlus HR geodatabases of several hundred MB. The cost is not justified now; this is recorded as future work, not as a result |
| AD82-003 | 2026-12-10 | WP14: the downloaded EPA 2004 guidelines PDF is read but not committed; its SOURCE.md records the URL and checksum | Licence not stated; the repository already holds too many third-party PDFs |
| AD82-004 | 2026-12-10 | WP18: the distribution audit does not reproduce commit-author email addresses | Privacy: personal details stay out of documents |
