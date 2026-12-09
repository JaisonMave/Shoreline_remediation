"""V6.2 Session 4, Task E: habitat x technique treatment evidence matrix (decision support, descriptive only).

Combines, read-only:
- the Evidence Assessment screening catalogue (`scenario_studio/technique_screening.json`): feasibility and harm flags;
- the Task D feasibility matrix (`results/v6_2_treatment/feasibility_matrix_v2.csv`): counted observed evidence;
- the treatment-response table (`results/v6_2_treatment/treatment_response_v2.csv`): spills, sites, assignment.

The current matrix is built from table v2 (9 Dec 2026: Zengel 2021 rows + owner blanket attestation of AI-extracted literature rows).
The Session 4 matrix built from v1 is kept as evidence_matrix_v1.csv (`--table v1` rebuilds it into a scratch path only).

Nothing is ranked, scored or wired into run_decision(). The habitat mapping below is an explicit lookup of the table's
habitat labels to the catalogue's ESI codes; labels whose ESI class is not stated map to a separate "not in catalogue"
row rather than being guessed.

Writes results/v6_2_treatment/evidence_matrix.csv and evidence_matrix_manifest.json.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SCREEN = ROOT / "src/shoreline_remediation/scenario_studio/technique_screening.json"
TABLE_VERSION = "v2"
FEAS = ROOT / "results/v6_2_treatment/feasibility_matrix_v2.csv"
TABLE = ROOT / "results/v6_2_treatment/treatment_response_v2.csv"
OUT = ROOT / "results/v6_2_treatment/evidence_matrix.csv"
MANIFEST = ROOT / "results/v6_2_treatment/evidence_matrix_manifest.json"

PROTOCOL_ENDPOINTS = ("cumulative_shoreline_retreat", "vegetation_cover_total", "stem_density", "sediment_pah")

# Table habitat label -> catalogue ESI code. Only where the label states the class; otherwise a "not_in_catalogue:" key.
HABITAT_MAP = {
    "salt marsh (Spartina alterniflora edge), 10A": "10A",
    "salt marsh (Spartina alterniflora)": "10A",
    "salt marsh": "10A",
    "salt marsh tidal mesocosm (Spartina alterniflora, mudflat sediment, and ceramic seawall tiles)":
        "not_in_catalogue:salt marsh mesocosm (experimental, not field)",
    "brackish marsh (Spartina patens) and freshwater marsh (Sagittaria lancifolia)":
        "not_in_catalogue:brackish and freshwater marsh",
    "sheltered rocky intertidal (middle zone)": "8A",
    "sheltered mixed sand/gravel/cobble beach (lower intertidal)": "5",
    "moderately exposed boulder/cobble beach (middle zone)": "6A",
    "sheltered fine-grained intertidal sand beach with lugworm (Arenicola marina) burrows": "3A",
    "sheltered fine-grained intertidal sand beach": "3A",
    "fine sand beach with buried oil": "3A",
    "sand beach": "not_in_catalogue:sand beach, grain size not stated",
    "rocky/boulder intertidal (middle zone)": "not_in_catalogue:rocky/boulder intertidal, exposure not stated",
    "artificial hard substrate (glazed ceramic tile representing concrete bulkhead/seawall)":
        "not_in_catalogue:artificial hard substrate (laboratory tile)",
}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def screening_rows(cat: dict) -> dict:
    out = {}
    for esi, h in cat["habitats"].items():
        n = len(h["combinations"])
        tiers = ", ".join(f"{k} {v}/{n}" for k, v in h.get("scope_tiers", {}).items())
        for code, t in h["techniques"].items():
            st = t["status"]
            n_e, n_f, n_q = st.count("E"), st.count("F"), st.count("?")
            if n_q == n:
                feas = "not screened (no screening row)"
            elif n_e == n:
                feas = f"excluded in all {n} screened combinations"
            elif n_e:
                feas = f"excluded in {n_e} of {n} screened combinations"
            else:
                feas = f"not excluded in {n - n_q} of {n} screened combinations (not a recommendation)"
            harm = (f"harm flag in {n_f} of {n} combinations" if n_f else "no harm flag from screening")
            if t["advisory_notes"]:
                harm += f"; {len(t['advisory_notes'])} advisory harm note(s), AI-proposed, not expert-reviewed"
            out[(esi, code)] = dict(habitat_label=h["label"], combinations_n=n, excluded_n=n_e, harm_flagged_n=n_f,
                                    feasibility_screening=feas, potential_harm=harm, screening_scope_tiers=tiers,
                                    screening_reasons="; ".join(sorted({f"{r['kind']} {r['rule_id']} ({r['source']}, {r['combinations']}/{n}): {r['detail']}"
                                                              for r in t["reasons"]})))
    return out


def evidence_rows(feas: pd.DataFrame, table: pd.DataFrame) -> dict:
    feas = feas.assign(habitat_esi=feas.habitat.map(HABITAT_MAP))
    unmapped = sorted(set(feas.habitat[feas.habitat_esi.isna()]))
    if unmapped:
        raise ValueError(f"habitat labels without an explicit mapping: {unmapped}")
    table = table.assign(habitat_esi=table.habitat.map(HABITAT_MAP))
    out = {}
    for (esi, tech), g in feas.groupby(["habitat_esi", "technique"]):
        counted = g[g.independent_studies > 0]
        ai_only = g[(g.independent_studies == 0) & (g.independent_studies_if_ai_verified > 0)]
        prot = counted[counted.endpoint_in_protocol]
        methods = []
        for _, r in prot.iterrows():
            for m in ("m1", "m2", "m3", "m4", "m5"):
                if str(r[m]).startswith("pass"):
                    methods.append(f"{m.upper()}{' (descriptive only)' if 'descriptive' in str(r[m]) else ''}: "
                                   f"{r.endpoint} vs {r.comparator_type}")
        unc, missing = [], []
        for ep in PROTOCOL_ENDPOINTS:
            e = prot[prot.endpoint == ep]
            if e.empty:
                missing.append(f"{ep}: no counted treated-vs-comparator observations")
                continue
            e_ctrl = e[e.comparator_type == "untreated_control"]
            best = e_ctrl if not e_ctrl.empty else e
            r = best.sort_values("units_per_arm_min_at_shared", ascending=False).iloc[0]
            if int(r.units_per_arm_min_at_shared) == 0:
                unc.append(f"{ep}: {int(r.independent_studies)} study, {int(r.sites)} site; no survey shared with the comparator "
                           "(not comparable; for retreat, change since the common origin is not observed)")
                missing.append(f"{ep}: treated and comparator surveys on shared dates from a common origin")
                continue
            unc.append(f"{ep}: {int(r.independent_studies)} study, {int(r.sites)} site, min {int(r.units_per_arm_min_at_shared)} "
                       f"units per arm at shared surveys, dispersion in both arms: {bool(r.dispersion_present_both_arms)}; "
                       "no transferable interval"
                       + ("; PAH analytical basis not reported, so not comparable across studies"
                          if ep == "sediment_pah" and not isinstance(r.analytical_basis, str) else ""))
            if ep == "cumulative_shoreline_retreat":   # protocol M2/M3 (log response ratio) do not apply to retreat
                missing.append(f"{ep}: log-ratio methods (M2, M3) do not apply (retreat can be 0 or negative); "
                               f"an effect estimate needs at least 2 independent studies (M1); M4: {r.shortfall_m4}")
            else:
                missing.append(f"{ep}: {r.shortfall_m3}" if isinstance(r.shortfall_m3, str) and r.shortfall_m3 else
                               f"{ep}: see feasibility_matrix.csv")
        tr = table[(table.habitat_esi == esi) & (table.technique_code == tech)]
        spills = "; ".join(sorted(set(tr.spill.dropna().astype(str))))
        sel = "; ".join(sorted(set(counted.selection.dropna().astype(str)))) if not counted.empty else ""
        n_ai = int(counted.rows_by_evidence_kind.astype(str).str.contains("ai_extracted").sum()) if not counted.empty else 0
        if not counted.empty:
            status = (f"{int(counted.independent_studies.max())} independent study per cell at most (counted rows), "
                      f"{counted.endpoint.nunique()} endpoints; no effect estimate"
                      + (f"; {n_ai} cell(s) rest on AI-extracted literature rows counted under the owner's blanket attestation "
                         "of 2026-12-09 (not a row-level source check, not an expert review)" if n_ai else ""))
        elif not ai_only.empty:
            status = (f"AI-extracted literature only: {int(ai_only.independent_studies_if_ai_verified.max())} "
                      "study per cell if verified; not counted")
        else:
            status = "no observations in the treatment-response table"
        out[(esi, tech)] = dict(observed_effect_evidence=status,
                                counted_independent_studies_max=int(counted.independent_studies.max()) if not counted.empty else 0,
                                studies_if_ai_verified_max=int(g.independent_studies_if_ai_verified.max()),
                                methods_passed="; ".join(dict.fromkeys(methods)) or "none",
                                outcome_specific_uncertainty=" | ".join(unc) or "not assessable (no counted observations)",
                                applicability_limitations=(f"spills: {spills or 'n/a'}; assignment: {sel or 'n/a'}; "
                                                           f"at most {int(counted.independent_studies.max()) if not counted.empty else 0} independent study per cell; not validated"),
                                missing_information=" | ".join(missing))
    return out


def main() -> None:
    cat = json.loads(SCREEN.read_text(encoding="utf-8"))
    feas = pd.read_csv(FEAS)
    table = pd.read_csv(TABLE, dtype=str)
    scr, ev = screening_rows(cat), evidence_rows(feas, table)
    keys = sorted(set(scr) | set(ev), key=lambda k: (k[0].startswith("not_in_catalogue"), k[0], k[1]))
    rows = []
    for esi, tech in keys:
        s, e = scr.get((esi, tech), {}), ev.get((esi, tech), {})
        rows.append(dict(
            habitat_esi=esi, habitat_label=s.get("habitat_label", esi.split(":", 1)[-1]), technique_code=tech,
            technique_label=cat["techniques"].get(tech, tech),
            feasibility_screening=s.get("feasibility_screening", "not screened (habitat or technique not in catalogue)"),
            screening_scope_tiers=s.get("screening_scope_tiers", ""), excluded_n=s.get("excluded_n", ""),
            harm_flagged_n=s.get("harm_flagged_n", ""), combinations_n=s.get("combinations_n", ""),
            potential_harm=s.get("potential_harm", "not screened"), screening_reasons=s.get("screening_reasons", ""),
            observed_effect_evidence=e.get("observed_effect_evidence", "no observations in the treatment-response table"),
            counted_independent_studies_max=e.get("counted_independent_studies_max", 0),
            studies_if_ai_verified_max=e.get("studies_if_ai_verified_max", 0),
            methods_passed=e.get("methods_passed", "none"),
            outcome_specific_uncertainty=e.get("outcome_specific_uncertainty", "not assessable (no observations)"),
            applicability_limitations=e.get("applicability_limitations",
                                            "no treatment-response observations; screening is rule-based, not efficacy"),
            missing_information=e.get("missing_information",
                                      "treated and documented untreated observations of any platform endpoint"),
            ranking="not ranked (evidence insufficient; display order is alphabetical)",
        ))
    df = pd.DataFrame(rows)
    df.to_csv(OUT, index=False, lineterminator="\n")
    MANIFEST.write_text(json.dumps({
        "generated_by": "scripts/build_treatment_evidence_matrix_v6_2.py",
        "table_version": TABLE_VERSION, "supersedes": "evidence_matrix_v1.csv (built from treatment_response_v1.csv)",
        "inputs_sha256": {str(p.relative_to(ROOT)): sha(p) for p in (SCREEN, FEAS, TABLE)},
        "rows": len(df), "habitat_map": HABITAT_MAP,
        "rows_with_counted_evidence": int((df.counted_independent_studies_max > 0).sum()),
        "max_counted_independent_studies": int(df.counted_independent_studies_max.max()),
        "statement": "Descriptive decision-support matrix. No ranking, no effect estimate, not used by run_decision().",
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
