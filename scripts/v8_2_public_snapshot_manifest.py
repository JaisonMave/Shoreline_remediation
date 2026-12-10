#!/usr/bin/env python3
"""V8.2 WP18: classify every git-tracked file for a clean public snapshot (documentation only; creates no snapshot).

Decisions: include / exclude / replace_with_citation.  PDFs follow results/v8_2_distribution/pdf_manifest.csv.
Also runs a regex secrets scan (path, line, pattern name only; values are never stored) and a dependency licence
listing (importlib.metadata, offline).  Writes only inside results/v8_2_distribution/.

Usage: python scripts/v8_2_public_snapshot_manifest.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "results" / "v8_2_distribution"
PDF_MANIFEST = OUT_DIR / "pdf_manifest.csv"
MANIFEST_NAME = "public_snapshot_manifest.csv"
SUMMARY_NAME = "public_snapshot_summary.json"

# Paths flagged in docs/V8_2_PUBLIC_DISTRIBUTION_AUDIT.md section 6 (data and third-party contact drafts).
EXCLUDE_PREFIXES = {
    "data/raw/": "raw data directory (not redistributed)",
    "data/mohammadiun_appendixC_dataset.csv": "derived from copyrighted thesis (audit section 6)",
    "data/external/map_points_v6_2_reference/": "OSM ODbL-derived labels; owner decision pending (audit section 6)",
    "data/external/evthd_goa/": "licence not interpreted (audit section 6)",
    "data/external/huettel2018/": "licence not found (audit section 6)",
    "docs/EXTERNAL_RETREAT_DATA_REQUESTS.md": "contains third-party contact drafts (audit section 6)",
    "docs/CWV_QUALIFICATION_MATRIX.md": "contains third-party contact details (audit section 6)",
    "docs/REGIONAL_EXPANSION_HANDOFF.md": "contains third-party contact details (audit section 6)",
    "docs/V8_1_COLLABORATION_DRAFTS.md": "draft correspondence with named third parties (audit section 6)",
    "results/f6_f7/pages/mendeley_wakashio.html": "saved third-party web page (audit section 6)",
    "docs/reference/restricted/": "restricted references (git-ignored; keep out)",
    "data/labels/": "human-review label stores (never public by default)",
}
EXCLUDE_PARTS = {"__pycache__", ".pytest_cache", ".cache"}
EXCLUDE_SUFFIXES = (".pyc", ".pyo", ".pem", ".key", ".p12", ".pfx", ".jks", ".kdbx")
CRED_NAME = re.compile(r"(^|/)(\.env(\..*)?|id_rsa.*|id_ed25519.*|.*credentials.*\.json|.*secrets?\.(json|toml|ya?ml)|\.netrc)$", re.I)

SELF_OUTPUTS = {f"results/v8_2_distribution/{MANIFEST_NAME}", f"results/v8_2_distribution/{SUMMARY_NAME}"}

SECRET_PATTERNS = {
    "aws_access_key_id": re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"),
    "github_token": re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b|\bgithub_pat_[A-Za-z0-9_]{40,}\b"),
    "private_key_block": re.compile(r"-----BEGIN (RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY"),
    "slack_token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"),
    "google_api_key": re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    "anthropic_or_openai_key": re.compile(r"\bsk-(ant-)?[A-Za-z0-9_\-]{32,}\b"),
    "password_assignment": re.compile(r"(?i)\b(password|passwd|pwd)\s*[=:]\s*['\"][^'\"\s]{4,}['\"]"),
    "secret_assignment": re.compile(r"(?i)\b(api[_-]?key|secret|token)\s*[=:]\s*['\"][A-Za-z0-9_\-/+=]{16,}['\"]"),
}
SCAN_MAX_BYTES = 5_000_000


def _safe_out(path: Path) -> Path:
    """Refuse to write anywhere except inside results/v8_2_distribution."""
    p = Path(path).resolve()
    if OUT_DIR.resolve() != p.parent and OUT_DIR.resolve() not in p.parents:
        raise ValueError(f"refusing to write outside {OUT_DIR}: {p}")
    return p


def tracked_files(root: Path = ROOT) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout
    return sorted(p for p in out.decode("utf-8").split("\0") if p)


def load_pdf_decisions(path: Path = PDF_MANIFEST) -> dict[str, str]:
    m = {"keep_in_public_snapshot": "include", "replace_with_citation_and_download_link": "replace_with_citation",
         "exclude": "exclude"}
    with open(path, newline="", encoding="utf-8") as f:
        return {r["path"]: m[r["recommendation"]] for r in csv.DictReader(f)}


def classify(path: str, pdf_decisions: dict[str, str]) -> tuple[str, str]:
    if path.lower().endswith(".pdf"):
        if path in pdf_decisions:
            return pdf_decisions[path], "per results/v8_2_distribution/pdf_manifest.csv"
        return "exclude", "PDF not in the audited manifest; audit before inclusion"
    for pre, why in EXCLUDE_PREFIXES.items():
        if path == pre or (pre.endswith("/") and path.startswith(pre)):
            return "exclude", why
    parts = set(path.split("/"))
    if parts & EXCLUDE_PARTS or path.endswith(EXCLUDE_SUFFIXES):
        return "exclude", "cache or key/certificate-type file"
    if CRED_NAME.search(path):
        return "exclude", "credentials-looking file name"
    return "include", "code, tests, docs or small derived result"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def build_rows(root: Path = ROOT) -> list[dict]:
    dec = load_pdf_decisions()
    rows = []
    for p in tracked_files(root):
        fp = root / p
        if not fp.is_file():  # tracked but deleted in working tree, or submodule
            rows.append({"path": p, "size": 0, "sha256": "", "decision": "exclude", "reason": "not present in working tree"})
            continue
        d, why = classify(p, dec)
        if p in SELF_OUTPUTS:  # self-referential: hash and size would change the file itself
            rows.append({"path": p, "size": 0, "sha256": "", "decision": d,
                         "reason": "generated by this script (size/hash omitted: self-referential)"})
            continue
        rows.append({"path": p, "size": fp.stat().st_size, "sha256": sha256(fp), "decision": d, "reason": why})
    return rows


def secrets_scan(paths: list[str], root: Path = ROOT) -> list[dict]:
    """Return findings as path, line, pattern only. Values are never read into the output."""
    found = []
    for p in paths:
        fp = root / p
        if not fp.is_file() or fp.stat().st_size > SCAN_MAX_BYTES or p.lower().endswith(".pdf"):
            continue
        try:
            data = fp.read_bytes()
        except OSError:
            continue
        if b"\0" in data[:4096]:
            continue
        for i, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
            for name, rx in SECRET_PATTERNS.items():
                if rx.search(line):
                    found.append({"path": p, "line": i, "pattern": name})
    return found


def dependency_audit(root: Path = ROOT) -> list[dict]:
    seen = {}
    for rf in sorted(root.glob("requirements*.txt")):
        for line in rf.read_text(encoding="utf-8").splitlines():
            line = line.split("#")[0].strip()
            if not line or line.startswith("-"):
                continue
            name = re.split(r"[<>=!~\[; ]", line, maxsplit=1)[0]
            seen.setdefault(name.lower(), {"package": name, "spec": line, "files": []})["files"].append(rf.name)
    out = []
    for key in sorted(seen):
        e = seen[key]
        try:
            md = metadata.metadata(e["package"])
            lic = md.get("License-Expression") or (md.get("License") or "").strip().splitlines()[0:1]
            if isinstance(lic, list):
                lic = lic[0] if lic else ""
            if not lic or len(lic) > 80:
                cl = [c for c in md.get_all("Classifier") or [] if c.startswith("License ::")]
                lic = "; ".join(c.split("::")[-1].strip() for c in cl) or "not determinable offline"
            ver = md.get("Version")
        except metadata.PackageNotFoundError:
            lic, ver = "not installed (not determinable offline)", ""
        out.append({"package": e["package"], "spec": e["spec"], "files": sorted(set(e["files"])),
                    "installed_version": ver, "licence": lic})
    return out


def main() -> int:
    rows = build_rows()
    mpath = _safe_out(OUT_DIR / MANIFEST_NAME)
    with open(mpath, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["path", "size", "sha256", "decision", "reason"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    counts = Counter(r["decision"] for r in rows)
    bytes_by = Counter()
    for r in rows:
        bytes_by[r["decision"]] += r["size"]
    scan = secrets_scan([r["path"] for r in rows])
    summary = {
        "tracked_files": len(rows),
        "counts_by_decision": dict(sorted(counts.items())),
        "bytes_by_decision": dict(sorted(bytes_by.items())),
        "bytes_included": bytes_by["include"],
        "secrets_scan": {"patterns": sorted(SECRET_PATTERNS), "scanned_max_bytes": SCAN_MAX_BYTES,
                         "finding_count": len(scan),
                         "counts_by_pattern": dict(sorted(Counter(s["pattern"] for s in scan).items())),
                         "findings_path_line_pattern_only": scan,
                         "note": "Pattern hits need human review; values are never recorded."},
        "dependencies": dependency_audit(),
        "note": "Documents a export procedure only; no snapshot or repository was created.",
    }
    with open(_safe_out(OUT_DIR / SUMMARY_NAME), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps({k: summary[k] for k in ("tracked_files", "counts_by_decision", "bytes_included")}))
    print("secrets findings:", len(scan), summary["secrets_scan"]["counts_by_pattern"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
