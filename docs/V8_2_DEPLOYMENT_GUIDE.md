# V8.2 deployment guide (options only)

Status: WP18 preparation. **No deployment has been performed.** Every hosting option below needs owner approval. No licence has been chosen. This guide documents procedures; it does not execute them.

## 1. Run locally

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt            # dashboard only (numpy, pandas, scikit-learn, scipy, matplotlib, streamlit, xgboost, openpyxl)
streamlit run src/shoreline_remediation/dashboard.py
```

`requirements-analysis.txt` adds geopandas, rasterio, statsmodels and others needed only for the re-run analyses in `scripts/` and `validation/`; the dashboard does not need them. The theme is in `.streamlit/config.toml`. Python 3.13 was used in the V8.2 sessions.

Reviewer apps (separate processes, run only by the owner or a coordinator):

```bash
streamlit run apps/hq11_annotation_app.py
streamlit run apps/treatment_review_app.py
```

## 2. Environment variables

| Variable | Used by | Secret? | Default |
|---|---|---|---|
| `HQ11_LABEL_DIR` | `apps/hq11_annotation_app.py` | no | `data/labels/hq11` (git-ignored) |
| `TREATMENT_REVIEW_DIR` | `apps/treatment_review_app.py` | no | `data/labels/treatment_review` |
| `HQ11_COORDINATOR_KEY` | HQ-1.1 coordinator page | **yes, if set** | empty |

The dashboard needs no environment variable. `HQ11_COORDINATOR_KEY`, if used, must be set in the host's secret store and never committed. No other credentials are read by the application code (the audit and the snapshot secrets scan found none in tracked files).

## 3. Hosting options (owner approval required)

These are descriptions, not committed configuration files. No `Dockerfile` exists in the repository.

**Option A: Streamlit Community Cloud style.** Point the host at the public snapshot repository (section 5), main file `src/shoreline_remediation/dashboard.py`, dependencies from `requirements.txt`. Trade-offs: simple; free tiers have small memory and an ephemeral filesystem (see section 4); the app and its repository must be public or the host granted access.

**Option B: minimal container.** A `python:3.13-slim` image, `pip install -r requirements.txt`, copy the snapshot, expose port 8501, command `streamlit run src/shoreline_remediation/dashboard.py --server.address 0.0.0.0 --server.port 8501 --server.headless true`. Mount a volume for `data/labels/` only if reviewer apps are hosted. Trade-offs: portable and reproducible; the owner must pick and secure a host.

**Option C: local or institutional server only.** Run section 1 behind the institution's access control. Lowest exposure; recommended for reviewer apps while labels are being collected.

Resource notes: the dashboard is CPU-light and loads the tracked results and NAIP-cell tables into memory. Included data in the proposed snapshot is about 0.35 GB (`results/v8_2_distribution/public_snapshot_summary.json`), so the repository clone, not the app, dominates disk use. Measured memory and latency are in the V8.2 performance work (WP17), not re-measured here. A small free-tier host may be too small; this has not been tested.

## 4. Durable reviewer export and recovery (independent of hosting)

Hosted filesystems can reset on restart. Responses are kept as append-only CSV under `HQ11_LABEL_DIR` / `TREATMENT_REVIEW_DIR`. What the code actually provides:

- **HQ-1.1 annotation app** (`src/shoreline_remediation/human_review/hq11.py`): `to_csv_bytes(history)` is wired to a "Download my labels (CSV, full history)" button; `import_history(label_dir, reviewer_id, uploaded_csv)` restores the reviewer's own export via the "Restore my earlier export" uploader. It accepts only rows with that reviewer id, requires the HQ-1.1 label columns, and does not duplicate rows already stored (key: chip id plus saved time). The coordinator page works from uploaded CSV exports, so agreement and adjudication do not depend on the host's disk.
- **Treatment review app** (`src/shoreline_remediation/human_review/treatment_review.py`): the app offers downloads of the reviewer's decision history and of the package with decisions beside original values. **There is no restore/import function** in the code. After a host reset, progress can be recovered only from a downloaded CSV by the coordinator; the reviewer cannot re-upload it. This is a gap; adding `import_history` for treatment review is a recommended future change (not made here).

Procedure for any hosted use: reviewers download their CSV at the end of every session and send it to the coordinator by role; the coordinator stores exports outside the host. Labels come only from people using the apps; agents must never create labels.

## 5. Public snapshot procedure (no history rewrite, not executed)

Goal: publish the code and small derived results without the restricted Git history (third-party PDFs, employer-domain commit metadata, drafts). The existing repository and its history are left untouched. The snapshot is a new repository with fresh history.

1. Regenerate the manifest on a clean checkout: `python scripts/v8_2_public_snapshot_manifest.py` writes `results/v8_2_distribution/public_snapshot_manifest.csv` (path, size, sha256, decision, reason) and `public_snapshot_summary.json`. Decisions: `include`, `exclude`, `replace_with_citation` (PDFs per `pdf_manifest.csv`; replaced by citation and download link in docs).
2. Owner reviews the decisions, the secrets scan summary, the dependency licences and the exclusion list in `docs/V8_2_PUBLIC_DISTRIBUTION_AUDIT.md`.
3. Export only included paths (commands for the owner to run; not run here):

```bash
python - <<'PY' > /tmp/include.txt
import csv
for r in csv.DictReader(open("results/v8_2_distribution/public_snapshot_manifest.csv")):
    if r["decision"] == "include":
        print(r["path"])
PY
mkdir ../shoreline_public && git archive HEAD $(cat /tmp/include.txt | tr '\n' ' ') | tar -x -C ../shoreline_public
```

   (If the path list is too long for one command line, export with `git archive HEAD | tar -x -C <dir>` and then delete the excluded paths listed in the manifest.)
4. In the new directory: `git init`, add the owner-chosen LICENSE (section 6) and a `THIRD_PARTY.md` listing each replaced PDF as citation plus download link, review the diff, then make one initial commit with an owner-controlled author identity.
5. Re-run the secrets scan, `scripts/autonomous_guard.py` equivalents and the test suite in the snapshot. Scripts that read excluded PDFs (for example `validation/paper_dataset.py`) must degrade gracefully or document the download step.
6. Publish only after owner approval. Do not push the original repository or its history to a public remote.

## 6. Licence options (owner decision pending)

No licence has been chosen and none may be inferred from this table. Third-party files keep their own licences. Employer or co-author rights, if any, must be settled by the owner before a choice.

| Scope | Option | Trade-offs |
|---|---|---|
| Code | MIT | Shortest, very permissive, no patent grant; allows closed-source reuse |
| Code | Apache-2.0 | Permissive with explicit patent grant and notice requirements; compatible with dependencies already Apache-2.0 (streamlit, xgboost) |
| Code | BSD-3-Clause | Permissive, no endorsement clause; matches most scientific Python dependencies |
| Code | GPL-3.0 | Strong copyleft; derivatives must stay open; restricts some institutional and commercial reuse |
| Derived data | CC BY 4.0 | Requires credit; fits scientific reuse; cannot relicense third-party inputs; OSM-derived labels (ODbL share-alike) need separate handling |
| Derived data | CC0 | No attribution burden; cannot apply to material the owner does not own; unreviewed AI-extracted tables would be waived without human review |
| Text and figures | CC BY 4.0 | Common for documentation and papers |

Licence choice does not change validation status, disclaimers or protected-asset rules.

## 7. Not done

No deployment, no repository creation, no history rewrite, no licence file, no external correspondence. Hosting resource needs are untested.
