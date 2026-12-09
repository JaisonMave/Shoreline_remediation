# HQ-1.1 habitat annotation: reviewer guide and deployment (V8.1 W81-2)

For the people who label the HQ-1.1 evaluation chips, and for the coordinator who runs the app. The definitions you
label against are in the frozen annotation guide, `docs/V6_3_HQ_1_1_ANNOTATION_GUIDE.md`. Read it first; this guide
only explains the app.

## What you are doing and why

The platform screens 100 m map cells for a vegetated marsh–open tidal water edge. Its earlier check (HQ-1.0) failed
partly because its "truth" was a lenient map and one AI labeller. HQ-1.1 needs **two independent people** to label
the same 92 evaluation chips, so screening rules can be scored against human judgement under gates fixed in advance
(`docs/V6_3_HQ_1_1_PROTOCOL.md` §5). Your labels are the reference. No model output is shown to you, and nothing you
enter is changed by the platform.

## Rules

1. Label on your own. Do not discuss chips with the other reviewer until both of you have finished.
2. Label from the chip. The yellow square is the 100 m cell; the chip is 300 m (aerial photo) or 900 m (satellite).
   Judge only inside the square. Context outside it may inform tidal connectivity only.
3. Use `UNCLEAR` when the image cannot support a label. Do not guess.
4. Do not use AI tools, maps, NWI, C-CAP, OpenStreetMap or web imagery to decide a label.
5. You may change a label; the app keeps your earlier answer in your history file.

## Using the app (phone, tablet or computer)

1. Open the link the coordinator gives you.
2. Enter a **reviewer id** (letters, digits, `-` or `_`; no e-mail address), your name or role, and whether you have
   coastal-wetland field experience. Tick the declaration that the labels are your own judgement.
3. For each chip choose the **primary label**. Then fill in every secondary field: contact length, continuity,
   connectivity, engineered, managed, tidal stage and confidence. Add a note if useful, then press **Save label**.
   The next chip appears. The order is shuffled differently for each reviewer.
4. To resume later, enter the same reviewer id. Your progress is kept on the server where the app runs.
5. **Before you stop each time,** open *Save or restore your labels* and download your CSV. On a free hosting service
   the server's files can be lost at a restart. If that happens, upload your CSV under *Restore my earlier export*.
6. When you have finished, send the downloaded CSV to the coordinator.

Typical time: 1–2 minutes per chip, so about 2–3 hours for 92 chips. You can split this into several sessions.

## Coordinator: compare, kappa, adjudication

- Open *Compare and adjudicate*. Either enter the coordinator key, which reads the labels stored on the server, or
  upload the reviewers' CSV files.
- Choose reviewer A and B. The app shows the number of chips labelled by both, observed agreement, **Cohen's kappa on
  the primary label before adjudication**, and the confusion table. Gate G6 needs kappa ≥ 0.60, or the evaluation is
  reported as inconclusive.
- A **third person** adjudicates each disagreement: they see the chip and both labels, then choose a label and give a
  reason. The app refuses an adjudicator id equal to either reviewer's id. Adjudications are stored separately, and raw
  labels are never changed.
- Download the reference labels (the agreed label, else the adjudicated one, else `PENDING`) and the full raw labels.
  Commit both to the repository under `data/labels_hq11_human/`, with the reviewers' roles and dates in a `SOURCE.md`.
  Then run the frozen evaluation (protocol §6). An agent may run the scoring, but it may not edit labels.

## Running the app

Local:
```bash
pip install -r requirements.txt
streamlit run apps/hq11_annotation_app.py
```
Environment variables:

| Variable | Meaning | Default |
| --- | --- | --- |
| `HQ11_LABEL_DIR` | Folder for labels (`raw/<reviewer>.csv`, `adjudication/<id>.csv`, `reviewers.csv`) | `data/labels/hq11` (gitignored) |
| `HQ11_COORDINATOR_KEY` | If set, the coordinator page can read stored labels after this key is entered | unset: upload only |

Free hosting (needs the owner's approval and accounts; nothing has been deployed):
- **Streamlit Community Cloud.** Point it at this repository, branch `model_v8.1`, main file
  `apps/hq11_annotation_app.py`. Put `HQ11_COORDINATOR_KEY` in the app's *Secrets* as an environment variable. Its
  filesystem is not persistent, so reviewers must download their CSV each session (step 5 above). The repository must
  be reachable by the service; a private repository needs the owner's GitHub authorisation.
- **Hugging Face Spaces (Streamlit SDK).** Same entry file. Persistent storage is a paid option, so use the CSV
  download in the same way.
- **One local machine** (for example the coordinator's laptop on a shared network): labels persist in `HQ11_LABEL_DIR`.

The app checks the frozen sample hashes at start-up and refuses to run if any chip or the sample file has changed.

## What the app guarantees, and what it does not

| Guaranteed by the software (tested in `tests/test_v8_1_hq11_annotation.py`) | Depends on people |
| --- | --- |
| No location, coordinates, model output or other reviewer's label is shown on the labelling page | Reviewers not sharing answers |
| A per-reviewer shuffled order | Reviewers being people, not AI tools |
| Every save is appended, so history is kept | Reviewers downloading their CSV on hosted apps |
| All required fields are validated before saving | Choice of qualified reviewers and a third adjudicator |
| Kappa is computed before adjudication; the adjudicator differs from both reviewers | Honest reviewer ids |
| Frozen sample hashes are checked before labelling | |

The coordinator key is a simple shared secret, not user authentication. Do not put personal data in reviewer ids or notes.
