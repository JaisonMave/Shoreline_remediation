"""Freeze HT-1.0 (protocol section 6): record the protocol, model code and input digests and the owner's decisions.

The freeze is what authorises the Tier 2 blind test, so this script refuses unless:
- the development results in results/hier_transfer_v1/ were produced by the current code and inputs;
- the freeze readiness gate passes (Tier 1 point skill above 0 against no change and against the local trend), or the owner
  gives an explicit, recorded override reason;
- the owner decisions of protocol section 9 are given (pass rule approved, test years confirmed from metadata, scorer named);
- no freeze record exists yet (a freeze is made once; a revision is a new protocol).

It reads no test-period file. Usage:
  python scripts/freeze_hier_transfer.py --approve-pass-rule --test-years 2020,2022 \
      --naip-metadata "<how coverage was confirmed>" --scorer "<name>" [--override-readiness "<reason>"] [--out PATH]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import hier_transfer as H  # noqa: E402
from src.shoreline_remediation.integrity import PORTABLE_TEXT_V1, file_sha256  # noqa: E402


def problems(dev: dict, args) -> list[str]:
    out = []
    for rel, d in {**dev["code_sha256_portable_text_v1"], **dev["input_sha256_portable_text_v1"]}.items():
        if file_sha256(ROOT / rel, PORTABLE_TEXT_V1) != d:
            out.append(f"{rel} changed since the development run: rerun python validation/hier_transfer_dev.py")
    if dev.get("spec_revision") != H.SPEC_REVISION:
        out.append("the development results are from another specification revision")
    ready = dev["freeze_readiness"]
    if not ready["ready"] and not (args.override_readiness or "").strip():
        out.append("freeze readiness gate not met (" + "; ".join(ready["reasons"]) + "); the owner may override only with "
                   "--override-readiness and a reason, which is recorded")
    if not args.approve_pass_rule:
        out.append("the owner has not approved the section 5 pass rule (--approve-pass-rule)")
    years = [y.strip() for y in (args.test_years or "").split(",") if y.strip()]
    if not years or any(not y.isdigit() or int(y) <= 2018 for y in years):
        out.append("test years must be given and all later than 2018 (--test-years 2020,2022)")
    if not (args.naip_metadata or "").strip():
        out.append("say how NAIP coverage of the test years was confirmed from metadata only (--naip-metadata)")
    if not (args.scorer or "").strip():
        out.append("name the person who runs the Tier 2 scoring script (--scorer)")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--approve-pass-rule", action="store_true")
    ap.add_argument("--test-years")
    ap.add_argument("--naip-metadata")
    ap.add_argument("--scorer")
    ap.add_argument("--override-readiness")
    ap.add_argument("--dev-results", default=str(H.RESULTS_DIR / "model_development.json"))
    ap.add_argument("--out", default=str(H.FREEZE_PATH))
    args = ap.parse_args(argv)
    out = Path(args.out)
    if out.exists():
        print(f"REFUSED: {out} exists; HT-1.0 is frozen once. A change needs a new protocol version.")
        return 2
    dev = json.loads(Path(args.dev_results).read_text(encoding="utf-8"))
    bad = problems(dev, args)
    if bad:
        print("REFUSED: HT-1.0 not frozen.\n- " + "\n- ".join(bad))
        return 2
    rec = {"protocol": "HT-1.0", "model_id": H.MODEL_ID, "spec_revision": H.SPEC_REVISION,
           "frozen_on": dt.date.today().isoformat(),
           "sha256_portable_text_v1": H.freeze_digests(),
           "freeze_readiness": dev["freeze_readiness"],
           "readiness_override": (args.override_readiness or "").strip() or None,
           "owner_decisions": {"pass_rule_approved": True,
                               "test_years": [int(y) for y in args.test_years.split(",") if y.strip()],
                               "naip_metadata_check": args.naip_metadata.strip(), "scorer": args.scorer.strip()},
           "tier1_results_seen": "results/hier_transfer_v1/texas_calibration_diagnostic.csv (revisions 1 and 2)",
           "texas_calibration": dev["sites"]["texas_upper_coast"]}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    print(f"HT-1.0 frozen: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
