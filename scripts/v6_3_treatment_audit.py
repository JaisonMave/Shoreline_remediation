"""V6.3 WP5/WP6: audit of the harmonised treatment-response table (treatment-response/1, v2).

Reads the frozen V6.2 table read-only and writes to results/v6_3/treatment_audit/:
  count_check.json            verified row count and checksum of the input
  independence_by_source.csv  rows, sites, spills, units, arms per source and independence group
  independence_by_cell.csv    technique x habitat class x endpoint family: independent studies, sites, spills, units,
                              treated/untreated arms, shared comparator groups
  row_provenance.csv          one row per record: provenance class, verification, duplicate/overlap flags
  study_duplicates.csv        candidate duplicate studies (same lead author + year in independence-group labels)
  human_review_package.csv    rows that need human verification before any analytic use

Provenance classes (V6.3 definitions, docs/V6_3_TREATMENT_EVIDENCE_AUDIT.md):
  original_measurement   evidence_kind primary_measurement parsed from a source data file
  derived_from_original  evidence_kind derived_value computed from parsed source data
  ai_extracted           values extracted by an AI agent; owner blanket statement only, no row-level check
  study_summary          literature summary values transcribed in the repository, unverified
No value is changed; this is an inventory.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "results/v6_2_treatment/treatment_response_v2.csv"
OUT = ROOT / "results/v6_3/treatment_audit"

PROVENANCE = {"primary_measurement": "original_measurement", "derived_value": "derived_from_original",
              "ai_extracted": "ai_extracted", "literature_summary": "study_summary"}


def habitat_class(h: str) -> str:
    h = str(h).lower()
    if "marsh" in h:
        return "salt_marsh"
    if "rock" in h or "boulder" in h or "cobble" in h or "gravel" in h:
        return "rocky_or_gravel"
    if "sand" in h or "beach" in h:
        return "sand_beach"
    if "artificial" in h or "seawall" in h:
        return "artificial"
    return "other"


def endpoint_family(e: str) -> str:
    e = str(e).lower()
    if any(k in e for k in ("erosion", "retreat", "edge_position", "shear")):
        return "physical"
    if any(k in e for k in ("pah", "tph", "oil", "alkane", "hydrocarbon")):
        return "chemical"
    if any(k in e for k in ("cover", "height", "biomass", "stem", "density", "species", "abundance", "richness")):
        return "biological"
    return "other"


def study_key(group: str) -> str:
    """Normalised lead-author + year key used only to flag candidate duplicate studies for human review."""
    g = str(group)
    m = re.search(r"([A-Z][a-z]+)\s*[A-Z]{0,3}[ _].*?\((\d{4})", g)
    return f"{m.group(1)}_{m.group(2)}" if m else g


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    raw = SRC.read_bytes()
    d = pd.read_csv(SRC, low_memory=False)
    d["habitat_class"] = d.habitat.map(habitat_class)
    d["endpoint_family"] = d.endpoint.map(endpoint_family)
    d["provenance_class"] = d.evidence_kind.map(PROVENANCE).fillna("unclassified")

    count = {"file": str(SRC.relative_to(ROOT)), "sha256": hashlib.sha256(raw).hexdigest(), "rows": int(len(d)),
             "reported_rows_v6_2": 1824, "matches_report": int(len(d)) == 1824,
             "sources": int(d.source_id.nunique()), "independence_groups": int(d.independence_group.nunique()),
             "sites": int(d.site.nunique()), "spills_or_experiments": int(d.spill.nunique()),
             "units": int(d.unit_id.nunique()), "comparator_groups": int(d.comparator_group_id.nunique()),
             "rows_by_provenance": d.provenance_class.value_counts().to_dict(),
             "rows_by_verification": d.verification_status.value_counts().to_dict(),
             "rows_by_arm": d.arm.value_counts().to_dict()}

    by_src = (d.groupby(["independence_group", "source_id"])
              .agg(rows=("row_id", "size"), sites=("site", "nunique"), spills=("spill", "nunique"),
                   units=("unit_id", "nunique"), arms=("arm", lambda s: ";".join(sorted(s.dropna().unique()))),
                   habitat_class=("habitat_class", lambda s: ";".join(sorted(s.unique()))),
                   provenance=("provenance_class", lambda s: ";".join(sorted(s.unique()))))
              .reset_index())

    treated = d[d.arm == "treated"]
    cells = []
    for (tech, hc, fam), g in treated.groupby(["technique_code", "habitat_class", "endpoint_family"]):
        comp_ids = set(g.comparator_group_id.dropna())
        ctrl = d[d.comparator_group_id.isin(comp_ids) & d.arm.isin(["untreated_control", "unoiled_reference"])]
        shared = (d[d.arm == "untreated_control"].groupby("comparator_group_id").technique_code.nunique())
        cells.append({"technique_code": tech, "habitat_class": hc, "endpoint_family": fam,
                      "treated_rows": len(g), "control_rows": len(ctrl),
                      "independent_studies": g.independence_group.nunique(), "sites": g.site.nunique(),
                      "spills": g.spill.nunique(), "treated_units": g.unit_id.nunique(),
                      "has_untreated_control": bool((ctrl.arm == "untreated_control").any()),
                      "comparator_groups": len(comp_ids),
                      "comparator_groups_shared_by_techniques": int(sum(1 for c in comp_ids if c in shared.index
                                                                        and shared[c] > 1))})
    cells = pd.DataFrame(cells).sort_values(["habitat_class", "technique_code", "endpoint_family"])
    count["max_independent_studies_any_cell"] = int(cells.independent_studies.max()) if len(cells) else 0
    count["max_sites_any_cell"] = int(cells.sites.max()) if len(cells) else 0

    dup_phys = d.physical_key.notna() & d.physical_key.duplicated(keep=False)
    prov = d[["row_id", "source_id", "independence_group", "site", "spill", "habitat_class", "technique_code", "arm",
              "endpoint", "endpoint_family", "evidence_kind", "provenance_class", "verification_status"]].copy()
    prov["has_overlap_ids"] = d.overlap_row_ids.notna()
    prov["physical_key_duplicate"] = dup_phys
    prov["needs_human_review"] = ((d.verification_status != "source_file_parsed") | d.overlap_row_ids.notna() | dup_phys)

    groups = pd.DataFrame({"independence_group": sorted(d.independence_group.unique())})
    groups["study_key"] = groups.independence_group.map(study_key)
    dups = groups[groups.study_key.duplicated(keep=False)].sort_values("study_key")

    review = prov[prov.needs_human_review].merge(
        d[["row_id", "source_file", "source_row", "value_original", "unit_original", "value_harmonised",
           "unit_harmonised", "notes"]], on="row_id", how="left")
    review["review_reason"] = review.apply(lambda r: "; ".join(x for x, c in (
        ("not parsed from a source file (" + r.verification_status + ")", r.verification_status != "source_file_parsed"),
        ("overlaps other rows", r.has_overlap_ids), ("duplicate physical key", r.physical_key_duplicate)) if c), axis=1)
    count["rows_needing_human_review"] = int(len(review))
    count["candidate_duplicate_study_groups"] = int(dups.study_key.nunique())

    (OUT / "count_check.json").write_text(json.dumps(count, indent=2) + "\n", encoding="utf-8")
    by_src.to_csv(OUT / "independence_by_source.csv", index=False, lineterminator="\n")
    cells.to_csv(OUT / "independence_by_cell.csv", index=False, lineterminator="\n")
    prov.to_csv(OUT / "row_provenance.csv", index=False, lineterminator="\n")
    dups.to_csv(OUT / "study_duplicates.csv", index=False, lineterminator="\n")
    review.to_csv(OUT / "human_review_package.csv", index=False, lineterminator="\n")
    print(json.dumps(count, indent=2))


if __name__ == "__main__":
    main()
