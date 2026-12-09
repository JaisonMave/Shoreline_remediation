# V8.1 W81-9: research deployment audit and free-hosting instructions

Scope: a **research deployment**. The audience is collaborators and reviewers, not operational decision makers.
Nothing has been deployed, published or purchased. Each step that makes something public is an owner action, marked
**[owner]**.

## 1. Audit results (measured on 2026-12-09)

| Item | Result | Evidence |
| --- | --- | --- |
| Entry points | `src/shoreline_remediation/dashboard.py` (dashboard), `apps/hq11_annotation_app.py`, `apps/treatment_review_app.py` | README; W81-2/3/8 |
| Runtime dependencies | `requirements.txt` only: numpy, pandas, scikit-learn, scipy, matplotlib, streamlit ≥ 1.67, xgboost, openpyxl. pydeck and altair come with streamlit. Optional imports (geopandas, statsmodels) are inside analysis functions that the dashboard does not call | import scan of `src/` and `apps/` |
| Fresh clone | A fresh clone of `41c4bbb` started, and four pages (home, site, evidence, landing) rendered with 0 exceptions. Git-ignored `data/raw/` is not needed by the dashboard | Playwright run on a `git clone --shared` copy |
| Startup | Server healthy in < 1 s; each page about 3 s to idle (including a 2.5 s settle wait) | same run |
| Memory | One session after visiting four pages: peak RSS about 413 MB (VmHWM 423,212 kB). Each extra concurrent session adds its own state | `/proc/<pid>/status` |
| Python | Run with 3.13.18 here; README documents 3.11 | — |
| Checked-out size | Tracked files about 404 MB (1,659 files); `.git` about 253 MB | `git ls-files`, `du` |
| Third-party PDFs | **48 tracked PDFs (about 184 MB)**, mostly published papers and agency reports in `docs/reference/` and `data/external/*/`. Several are copyrighted journal articles | `git ls-files '*.pdf'` |
| Licence | **No LICENSE file** in the repository | — |
| Secrets | No API keys, tokens or passwords found in tracked files (pattern scan). No `.env` or credential files tracked | `git grep` |
| Human-review data | HQ-1.1 labels and treatment decisions are written to `data/labels/…` (git-ignored) or to `HQ11_LABEL_DIR` / `TREATMENT_REVIEW_DIR`. They are never committed automatically | `.gitignore`; W81-2/3 |
| Coordinator view | The HQ-1.1 compare/adjudicate page needs `HQ11_COORDINATOR_KEY`, compared with `hmac.compare_digest`. Without the key, the page is locked | `apps/hq11_annotation_app.py` |
| Scope labelling | Every forecast carries its applicability status. Out-of-scope forecasts are labelled extrapolation. Treatment ranking and coupled predictions are not connected | V8.1 audit; W81-8 |

## 2. Blocking issues before any **public** deployment

1. **Third-party PDFs [owner].** A public app or public repository built from this branch would redistribute about 48
   PDFs, some under publisher copyright. Options: (a) deploy from a private repository (see §3); (b) create a deployment
   copy without `*.pdf`. The dashboard does not read PDFs at run time; this was not separately tested, so re-run the
   browser check on that copy. (c) Keep only PDFs whose licence permits redistribution, for example CC BY papers and US
   government reports.
2. **Licence [owner].** Choose a code licence and a data/documentation licence before sharing publicly. Third-party
   data keep their own terms:
   - Landsat, NAIP and NOAA (DIVER, CO-OPS, ESI) are US-government public domain;
   - ESA WorldCover is CC BY 4.0;
   - Sentinel-2 data are under the Copernicus free and open licence;
   - the Global Tidal Marshes 2020 and Zengel supplements: check the terms on their source pages (not verified here).
3. **Annotation storage is ephemeral on free hosts.** Free hosts wipe local disk on restart or sleep, so labels saved
   by a hosted annotation app can be lost. Either run the annotation apps locally (recommended for HQ-1.1), or require
   each reviewer to press *Download my labels (CSV, full history)* at the end of every session. The app can restore a
   history from that CSV. Labels are never AI-generated; this stays true when hosted.

## 3. Free-hosting options (verify current terms before use)

Free-tier terms change often. The figures below come from the providers' pages and forums as of December 2026. Some
are unconfirmed.

| Option | Fit | Notes |
| --- | --- | --- |
| **Local run** (each user's computer) | Best for HQ-1.1 reviewers and the treatment reviewer | No hosting, no data leaves the machine; see §4 |
| **Streamlit Community Cloud** | Dashboard for collaborators | Free. Deploys from a GitHub repository. Reported limits: about 2.7 GB memory, so the measured ~0.4 GB per session leaves room for a few concurrent users; 50 GB storage. Apps sleep after 12 h without traffic. Free accounts are reported to allow one private app (unconfirmed). Disk is not persistent |
| **Hugging Face Spaces (CPU Basic)** | Alternative | Docs list 2 vCPU, 16 GB RAM, 50 GB ephemeral disk, free. Recent forum reports say free CPU Basic or SDK access is restricted for some accounts (unconfirmed). Persistent storage is paid, so do not buy it without approval |

No paid tier, persistent-storage add-on or custom domain is needed or recommended.

## 4. Instructions

### Local (any user)

```
git clone <repository URL> && cd Shoreline_remediation && git checkout model_v8.1
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run src/shoreline_remediation/dashboard.py
# HQ-1.1 reviewer:   streamlit run apps/hq11_annotation_app.py
# Treatment review:  streamlit run apps/treatment_review_app.py
```

### Streamlit Community Cloud [owner]

1. Resolve §2 items 1 and 2. The simplest route is a **private** repository, or a deployment copy without PDFs.
2. Sign in at share.streamlit.io with the GitHub account that can read the repository. Choose *Create app* and select
   the repository, the branch (`model_v8.1` or a deployment branch) and the main file
   `src/shoreline_remediation/dashboard.py`. In *Advanced settings*, choose Python 3.11 or later.
3. Leave the app private and invite named viewers by email. Do not make it public without approval.
4. For an annotation app (only if local use is impossible), deploy `apps/hq11_annotation_app.py` as a separate private
   app. Set `HQ11_COORDINATOR_KEY` in the app's *Secrets* only, never in the repository. Tell reviewers to download their
   CSV at the end of every session.
5. After deploying, open each page once and confirm there are no exceptions. `scripts/v8_1_browser_check.js` can be
   pointed at the deployed URL.

### Hugging Face Spaces [owner]

Create a private Space with the Streamlit SDK (or Docker if Streamlit is unavailable). Push a deployment copy without
PDFs. Set `app_file: src/shoreline_remediation/dashboard.py` in the Space README metadata. Do not enable paid
hardware or storage.

## 5. Disclaimer to show with any deployment

> Research prototype. Not for operational oil-spill response or remediation decisions. Only `edge_loss_v1` (marsh-edge
> retreat) and `pah_decline_v1` (soil PAH decline) are validated, and only within the Deepwater Horizon scope shown on
> each result. Other numbers are experimental extrapolations or hypothetical scenarios conditional on your stated
> assumptions. The platform does not predict treatment effects. No result has had independent human scientific review.

The dashboard already shows scope and status labels on every result. Put this disclaimer in the app description or
sharing message; an extra banner in the app was not added (it would be a UI change outside this audit).

Sources for §3: Streamlit docs, [Manage your app](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app)
and [resource limits](https://docs.streamlit.io/knowledge-base/deploy/resource-limits); forum
[FAQ on resource limits](https://discuss.streamlit.io/t/faq-this-app-has-gone-over-its-resource-limits/62973);
Hugging Face [Spaces overview](https://huggingface.co/docs/hub/en/spaces-overview),
[Spaces storage](https://huggingface.co/docs/hub/spaces-storage) and forum
[CPU-basic quota](https://discuss.huggingface.co/t/question-about-the-cpu-basic-quota-limit/176628).
