"""Hashing policy (docs/HASH_POLICY.md): raw-bytes vs portable-text-v1, catalogue designation, frozen protocols."""
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import build_catalogue as bc  # noqa: E402
from src.shoreline_remediation.integrity import (  # noqa: E402
    PORTABLE_TEXT_V1, RAW_BYTES, IntegrityPolicyError, canonical_bytes, file_sha256, sha256_bytes,
)

CATALOGUE = pd.read_csv(ROOT / "data" / "meta" / "catalogue.csv", dtype=str).set_index("file")
ROLES = {d["id"]: d["role"] for d in bc.DATASETS}
LF = "site,value\nA,1\nB,2\n".encode("utf-8")
CRLF = LF.replace(b"\n", b"\r\n")


def _verbatim(dataset_id: str) -> bool:
    role = ROLES[dataset_id]
    return role.startswith("external") and role != "external (derived table)"


# --- the policy itself ---------------------------------------------------------------------------------------------

def test_portable_text_is_identical_for_lf_and_crlf_and_equals_the_lf_raw_digest():
    assert sha256_bytes(LF, PORTABLE_TEXT_V1) == sha256_bytes(CRLF, PORTABLE_TEXT_V1) == hashlib.sha256(LF).hexdigest()


@pytest.mark.parametrize("edited", [
    LF.replace(b"A,1", b"A,7"),            # a value
    LF + b"C,3\n",                         # a row
    LF.rstrip(b"\n"),                      # the final newline
    LF.replace(b"A,1", b"A,1 "),           # trailing whitespace
    LF.replace(b"\n", b"\r"),              # lone CR is not canonicalised
    b"\xef\xbb\xbf" + LF,                  # a BOM
    "site,value\nA,café\n".encode("utf-8"),
])
def test_portable_text_still_detects_meaningful_changes(edited):
    assert sha256_bytes(edited, PORTABLE_TEXT_V1) != sha256_bytes(LF, PORTABLE_TEXT_V1)


def test_portable_text_does_not_normalise_unicode_form():
    nfc, nfd = "café".encode("utf-8"), "café".encode("utf-8")
    assert sha256_bytes(nfc, PORTABLE_TEXT_V1) != sha256_bytes(nfd, PORTABLE_TEXT_V1)


def test_raw_bytes_detects_line_ending_and_single_byte_changes():
    assert sha256_bytes(LF, RAW_BYTES) != sha256_bytes(CRLF, RAW_BYTES)
    blob = bytes(range(256)) * 4
    flipped = blob[:100] + bytes([blob[100] ^ 1]) + blob[101:]
    assert sha256_bytes(blob) != sha256_bytes(flipped)
    assert canonical_bytes(blob, RAW_BYTES) is blob


@pytest.mark.parametrize("bad, msg", [(b"a,b\n\xff\xfe\n", "not valid UTF-8"), (b"a\0b\n", "NUL"),
                                      ("café\n".encode("cp1252"), "not valid UTF-8")])
def test_portable_text_rejects_non_text_explicitly(bad, msg):
    with pytest.raises(IntegrityPolicyError, match=msg):
        sha256_bytes(bad, PORTABLE_TEXT_V1, name="x.csv")


def test_unknown_policy_is_an_error():
    with pytest.raises(IntegrityPolicyError, match="unknown hashing policy"):
        sha256_bytes(LF, "lf-normalised")


def test_file_digest_matches_bytes_digest(tmp_path):
    p = tmp_path / "f.csv"
    p.write_bytes(CRLF)
    assert file_sha256(p) == hashlib.sha256(CRLF).hexdigest()
    assert file_sha256(p, PORTABLE_TEXT_V1) == hashlib.sha256(LF).hexdigest()


# --- catalogue designation -----------------------------------------------------------------------------------------

def test_designated_datasets_exist_and_are_repository_owned():
    assert bc.PORTABLE_TEXT_DATASETS <= set(ROLES)
    assert not [d for d in bc.PORTABLE_TEXT_DATASETS if _verbatim(d)], "verbatim acquisitions must stay raw-bytes"


def test_default_policy_is_raw_bytes():
    assert bc.hash_policy("data/new/thing.csv", None) == RAW_BYTES
    assert bc.hash_policy("data/new/thing.csv", "UNCATALOGUED") == RAW_BYTES
    assert bc.hash_policy("data/demo/p5_sites.xlsx", "DER-P5") == RAW_BYTES
    assert bc.hash_policy("data/demo/p5_sites.csv", "DER-P5") == PORTABLE_TEXT_V1


def test_every_verbatim_catalogued_file_is_raw_bytes():
    for f, r in CATALOGUE.iterrows():
        if _verbatim(r.dataset_id):
            assert bc.hash_policy(f, r.dataset_id) == RAW_BYTES, f


def test_exceptions_are_catalogued_designated_and_still_committed_with_crlf():
    for f in bc.PORTABLE_TEXT_EXCEPTIONS:
        assert f in CATALOGUE.index and CATALOGUE.at[f, "dataset_id"] in bc.PORTABLE_TEXT_DATASETS, f
        b = (ROOT / f).read_bytes()
        assert b"\r\n" in b and hashlib.sha256(b).hexdigest() == CATALOGUE.at[f, "sha256"], f


def test_portable_records_verify_from_both_lf_and_crlf_copies_and_fail_when_edited(tmp_path):
    rel = "data/meta/planned_variables.csv"
    assert bc.hash_policy(rel, CATALOGUE.at[rel, "dataset_id"]) == PORTABLE_TEXT_V1
    lf = (ROOT / rel).read_bytes().replace(b"\r\n", b"\n")
    rec = CATALOGUE.at[rel, "sha256"]
    for name, data in [("lf.csv", lf), ("crlf.csv", lf.replace(b"\n", b"\r\n"))]:
        (tmp_path / name).write_bytes(data)
        assert bc.sha256(tmp_path / name, PORTABLE_TEXT_V1) == rec
    (tmp_path / "edit.csv").write_bytes(lf.replace(b",", b";", 1))
    assert bc.sha256(tmp_path / "edit.csv", PORTABLE_TEXT_V1) != rec


def test_verbatim_records_fail_on_line_ending_conversion(tmp_path):
    rel = "data/external/evthd_goa/metadata_EML.xml"
    assert bc.hash_policy(rel, CATALOGUE.at[rel, "dataset_id"]) == RAW_BYTES
    raw = (ROOT / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == CATALOGUE.at[rel, "sha256"]
    (tmp_path / "x.xml").write_bytes(raw.replace(b"\n", b"\r\n"))
    assert bc.sha256(tmp_path / "x.xml", RAW_BYTES) != CATALOGUE.at[rel, "sha256"]


@pytest.mark.skipif(shutil.which("git") is None or not (ROOT / ".git").exists(), reason="needs a Git checkout")
def test_verbatim_lf_text_is_protected_from_checkout_conversion():
    """A verbatim text file with bare LF must be `-text`, or core.autocrlf checkouts would change its bytes."""
    need = [f for f, r in CATALOGUE.iterrows() if _verbatim(r.dataset_id)
            and b"\0" not in (b := (ROOT / f).read_bytes())[:8000] and re.search(rb"(?<!\r)\n", b)]
    out = subprocess.run(["git", "-C", str(ROOT), "check-attr", "text", "--", *need],
                         capture_output=True, text=True, check=True).stdout
    attrs = dict(line.rsplit(": text: ", 1) for line in out.splitlines())
    assert need and not [f for f in need if attrs.get(f) != "unset"]


# --- frozen protocols keep their declared conventions --------------------------------------------------------------

def test_cwv_freeze_is_still_verified_on_raw_crlf_bytes():
    doc = (ROOT / "docs" / "CWV_FIELD_TRANSECT_PROTOCOL.md").read_bytes()
    rec = (ROOT / "docs" / "CWV_FIELD_TRANSECT_PROTOCOL.sha256").read_text(encoding="utf-8").split()[0]
    assert file_sha256(ROOT / "docs" / "CWV_FIELD_TRANSECT_PROTOCOL.md") == rec
    assert b"\r\n" in doc and sha256_bytes(doc, PORTABLE_TEXT_V1) != rec  # not retrofitted to the new policy


def test_gb_and_gv_freezes_keep_their_own_convention():
    from validation import grand_bay_gps_benchmark as GB
    from validation import guadalete_gv_benchmark as GV
    assert GB.protocol_sha256() == GB.recorded_freeze_sha256()
    assert GV.protocol_sha256(GV.PROTOCOL_DOC) == GV.recorded_freeze_sha256(GV.FREEZE)
