"""File-integrity digests under named, versioned hashing policies.

See docs/HASH_POLICY.md. Two policies exist:

* ``raw-bytes``: SHA-256 of the exact bytes on disk. Required for raw downloads, archives, binary assets and any
  digest that records an exact acquisition. Never normalised.
* ``portable-text-v1``: SHA-256 of the file after one narrowly defined canonicalisation, for repository-owned text
  that is explicitly designated portable. The file must be NUL-free, strict UTF-8; every CRLF pair is replaced by LF.
  Nothing else changes: lone CR, BOM, trailing whitespace, final newline and Unicode form are all hashed as-is, so any
  other edit still changes the digest. On a file stored with LF endings in Git this digest equals the raw-bytes digest
  of the Git blob, which is how every existing record designated under this policy was produced.

Frozen protocols keep their own declared conventions (byte-exact freeze records) and do not use this module.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

RAW_BYTES = "raw-bytes"
PORTABLE_TEXT_V1 = "portable-text-v1"
POLICIES = (RAW_BYTES, PORTABLE_TEXT_V1)


class IntegrityPolicyError(ValueError):
    """The content cannot be hashed under the requested policy (or the policy is unknown)."""


def canonical_bytes(data: bytes, policy: str, *, name: str = "<bytes>") -> bytes:
    if policy == RAW_BYTES:
        return data
    if policy == PORTABLE_TEXT_V1:
        if b"\0" in data:
            raise IntegrityPolicyError(f"{name}: contains NUL bytes; not text, cannot use {PORTABLE_TEXT_V1}")
        try:
            data.decode("utf-8", errors="strict")
        except UnicodeDecodeError as e:
            raise IntegrityPolicyError(f"{name}: not valid UTF-8 ({e}); cannot use {PORTABLE_TEXT_V1}") from e
        return data.replace(b"\r\n", b"\n")
    raise IntegrityPolicyError(f"{name}: unknown hashing policy {policy!r}; expected one of {POLICIES}")


def sha256_bytes(data: bytes, policy: str = RAW_BYTES, *, name: str = "<bytes>") -> str:
    return hashlib.sha256(canonical_bytes(data, policy, name=name)).hexdigest()


def file_sha256(path: Path | str, policy: str = RAW_BYTES) -> str:
    path = Path(path)
    if policy == RAW_BYTES:  # stream: raw files can be large archives
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    return sha256_bytes(path.read_bytes(), policy, name=str(path))
