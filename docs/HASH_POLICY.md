# File-integrity hashing policy

Status: implemented and tested 27 November 2026 (V5.5 upgrade Stage 1). Code: `src/shoreline_remediation/integrity.py`;
designation: `scripts/build_catalogue.py` (`hash_policy`); tests: `tests/test_hash_policy.py`.

This is a software-integrity policy. It says when a recorded SHA-256 proves a file is unchanged. It is not a
scientific validation step and does not change any observation, benchmark score, model or registry status.

## Why it exists

This Windows checkout has `core.autocrlf=true` (system config). Git stores most text with LF and writes CRLF into the
working copy. Integrity checks that hashed working-copy bytes therefore failed on Windows while passing on LF checkouts:

- `test_data_catalogue.py::test_every_data_file_is_catalogued_and_unchanged`: 102 paths;
- `test_p5_demo.py::test_model_card_has_provenance`: 12 training files of `models/p5_edge_loss_v1.json`.

Diagnosis (verified on 27 November 2026, HEAD `0314362`, not assumed): for all 102 + 12 paths, the HEAD Git blob's
SHA-256 equals the recorded digest, and the working copy equals the blob byte-for-byte after CRLF→LF. No path had a
genuine content change or a stale record. The 102-path set was the same as the recorded baseline.

## Three categories

### A. Raw downloads, archives, binary assets and acquisition checksums: `raw-bytes`

- Digest = SHA-256 of the exact bytes. Never normalised.
- Applies to every catalogued file of a verbatim-acquisition dataset (role `external`, except `external (derived table)`),
  to every binary file, to every `SOURCE.md` acquisition checksum, and to any dataset not explicitly designated portable
  (the default).
- These files must also be stored byte-exact across checkouts. Text acquisitions with LF endings are marked `-text` in
  `.gitattributes` so `core.autocrlf` cannot rewrite them. `tests/test_hash_policy.py` fails if such a file lacks the
  attribute.
  - Stage 1 added 27 exact paths: 18 that were CRLF-converted here, from Chandeleur `.qpj`, CRMS, CWV archive
    listings, EVOS and EVTHD metadata XML; and 9 Massachusetts shoreline extracts that were LF only because they
    had never been re-checked out.
  - Each of the 8 with a `SOURCE.md` checksum was confirmed: the Git blob matches that acquisition checksum.
  - The 18 converted working copies were backed up, then restored from the index with exact blob bytes. Their content
    was unchanged.
  - The Grand Bay entries already followed this convention.
- Acquired files whose Git blob itself contains CRLF (for example some EVTHD CSVs) are already reproduced exactly by
  every checkout and need no attribute.

### B. Repository-owned text designated portable: `portable-text-v1`

Definition (version 1; any change needs a new name):

1. The file must contain no NUL byte and must decode as strict UTF-8. Otherwise `IntegrityPolicyError` is raised; the
   file is not silently hashed another way.
2. Each CRLF pair is replaced by LF. Nothing else changes: lone CR, BOM, trailing whitespace, final newline, tabs and
   Unicode normal form are all hashed as stored, so every other edit changes the digest.
3. Digest = SHA-256 of the result.

For a file stored with LF in Git, this equals the raw-bytes digest of the blob. That is how every existing record now
verified under this policy was produced, so **no recorded digest was changed or migrated**.

Designation (explicit, in `scripts/build_catalogue.py`):

- `PORTABLE_TEXT_DATASETS`: 21 repository-owned dataset IDs (derived, reference, metadata, instrument, synthetic,
  plus `EXT-INTL-CASES`, `EXT-SCAT-MOBILE` and `EXT-ADIOS`, which are tabulated by project scripts).
  A test rejects any verbatim-acquisition dataset in this set.
- `PORTABLE_TEXT_SUFFIXES`: `.csv .json .geojson .md .txt`. Other suffixes (xlsx, gpkg, tif and so on) stay raw-bytes.
- `PORTABLE_TEXT_EXCEPTIONS`: 6 files in designated datasets whose Git blob was committed with CRLF. Their records are
  CRLF-byte digests, which every checkout reproduces, so they stay raw-bytes instead of having records rewritten.
  A test checks that each still has CRLF and still matches.

Consumers:

- the catalogue builder and `tests/test_data_catalogue.py` (via `build()`);
- `scripts/build_p5_demo.py` and `tests/test_p5_demo.py` for `training_files_sha256` in `models/p5_edge_loss_v1.json`.
  That model card is unchanged; its digests are LF-blob digests.
- `projections/runner.py::_text_sha256` and the code fingerprints in `validation/grand_bay_gps_benchmark.py` already
  used the same CRLF→LF rule for source code. They were left unchanged: editing them would alter recorded code
  fingerprints without changing behaviour.

### C. Frozen protocols: each freeze keeps its own declared convention

Freeze records are not retrofitted to `portable-text-v1` and were not rewritten:

| Freeze | Convention | Verified by |
| --- | --- | --- |
| CWV-1.0 `docs/CWV_FIELD_TRANSECT_PROTOCOL.md` | raw CRLF bytes; file is `-text` | `.sha256` file; `test_hash_policy.py` |
| GB-1.0 | CRLF→LF of the protocol doc | `test_grand_bay_gps.py`, `test_hash_policy.py` |
| GV-1.0 | same function as GB-1.0 | `test_guadalete_gv.py`, `test_hash_policy.py` |
| IV-2.0 frozen copy | raw bytes of `protocol_IV-2.0_frozen.md` | `test_external_retreat.py` |
| IV-2.1 Addendum B | UTF-8 of the decoded section text | `test_external_retreat.py` |

## Verification performed (Stage 1)

- A fresh `git checkout-index` of every tracked file under `data/` and `models/` went to a scratch directory, the real
  index untouched, once with `core.autocrlf=true` and once with `false`.
  - All 203 catalogue rows and all 12 model-card digests verified under this policy in both.
  - Raw-bytes-only hashing would have failed 90 rows in the CRLF checkout.
- `docs/DATA_CATALOGUE.md` regenerated with `write_docs()` in a scratch root is identical to the live file.

## Rules for future changes

- Do not update a recorded digest to make a test pass. A mismatch under the correct policy is a real change.
  Rebuild the catalogue, or the model card, only when the data change is intended, and document it.
- A new repository-owned dataset is raw-bytes until it is added to `PORTABLE_TEXT_DATASETS`.
- A new verbatim text acquisition with LF endings needs an exact `-text` path in `.gitattributes`.
- Do not renormalise the repository or run broad whitespace or Unicode rewrites.
