"""Research benchmark evidence (GB-1.0 Grand Bay, GV-1.0 Guadalete): loaders and view models. No Streamlit import.

The study-location explorer (ui_intl_cases) shows these two benchmark locations next to the spill cases. They are research
evidence only:
- Nothing here runs a benchmark, reads source observations or computes a forecast. Values come from the committed, scored
  outputs in results/grand_bay_gps/ and results/guadalete_gv/ (evaluation_record.json, protocol_freeze.txt and, for GV,
  combined_date_sensitivity.csv), checked against their freeze record and their own aggregation before display.
- A benchmark location has no case record, no site record, no screening request and no forecast eligibility. It is not in
  data/external/intl_cases/ (the IV-1 evaluation record pins those files' SHA-256) and never reaches run_decision().
- A missing or malformed artifact raises BenchmarkUnavailable with a specific reason; the panel shows that reason, never
  a placeholder number. Missing uncertainty is reported as not published, never as zero.
- Rankings are reported with the sensitivity that limits them. Transects and pairs are not independent replicates, and the
  5 m "within precision" label is a reporting convention, not a calibrated interval or a detectability test.
"""
from __future__ import annotations

import csv
import io
import json
import math
import statistics
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GRAND_BAY = "BENCH-GRANDBAY-GB1"
GUADALETE = "BENCH-GUADALETE-GV1"
RULE_NAMES = {"A": "A. Persistence (no further retreat)", "B": "B. Bay Jimmy rate, unchanged (frozen)",
              "C": "C. Local rate (surveys up to the cutoff)"}
NOT_PUBLISHED = "not published"
NO_FORECAST = ("Research evidence only. This location has no site record, no screening run and no forecast; selecting it "
               "does not change any recommendation or model status.")
KIND = "Approximate study-area location, not a sampling station"
TOL = 1e-6


class BenchmarkUnavailable(RuntimeError):
    """A benchmark artifact is missing, unreadable or inconsistent with its freeze record or its own aggregation."""


@dataclass(frozen=True)
class BenchmarkSpec:
    """Fixed description of one benchmark location. Every number shown is read from `record`, not stored here."""
    bench_id: str
    name: str
    protocol_version: str
    country: str
    waterbody: str
    lat: float
    lon: float
    regional_zoom: float
    location_source: str
    habitat: str
    oiling: str
    endpoint: str
    observation_method: str
    date_scope: str
    aggregation: str
    claim: str
    supported: tuple
    unsupported: tuple
    uncertainty_notes: tuple
    references: tuple                  # (label, repository path or URL)
    source: str
    reuse: str
    record: str                        # repository-relative paths of the read artifacts
    freeze: str
    extra_files: tuple = field(default_factory=tuple)


SPECS = {
    GRAND_BAY: BenchmarkSpec(
        bench_id=GRAND_BAY, name="Grand Bay, Mississippi", protocol_version="GB-1.0", country="United States",
        waterbody="Grand Bay National Estuarine Research Reserve (Gulf of Mexico)",
        lat=30.359, lon=-88.4188, regional_zoom=11.0,
        location_source=("Mean of the 155 used transect anchors in results/grand_bay_gps/transects.csv (EPSG:26916), "
                         "converted to WGS84; inside the release bounding box in data/external/grand_bay_gps/SOURCE.md"),
        habitat="Salt marsh shoreline, mostly scarped (Juncus roemerianus / Spartina alterniflora)",
        oiling="Not established by the source; no spill-specific exposure record",
        endpoint="Additional landward displacement of the mapped marsh edge over a 1-4-year lead (m)",
        observation_method=("GBNERR RTK-GPS points 5-10 m apart along the vegetation-water boundary (typically the scarp "
                            "top), joined into lines; displacement measured along fixed transects cast from each site's "
                            "origin survey"),
        date_scope="Surveys 2013-09-19 to 2020-11-13; leads 1.0-4.0 years",
        aggregation=("Per pair: observed change = mean over the pair's transects. Per site: MAE and mean signed bias over "
                     "that site's pairs. Across sites: site-balanced (mean of site values, equal site weight). Pairs are "
                     "never pooled across sites."),
        claim="Descriptive regional mapped-edge agreement at one reserve; operational tolerance pending",
        supported=(
            "The mapped edge moved landward at most sites and intervals, so persistence was biased low.",
            "The frozen Bay Jimmy rate (2.19 m/yr) is of the same order as local retreat and had the smallest site-balanced "
            "error on the identical set, with a small positive bias.",
            "On the seven scarp-only sites the local cutoff rate had the smallest site-balanced error.",
        ),
        unsupported=(
            "Validation or promotion of any model, including the Bay Jimmy rule and edge_loss_v1 (different units, "
            "predictors and a Louisiana scope).",
            "Any oiling or spill-recovery effect: exposure at these reaches is not established.",
            "Any treatment or cleanup effect: there is no treated/untreated design.",
            "Operational accuracy: no tolerance is agreed, and survey uncertainty is comparable to the differences.",
            "Independent geographic replication: the 11 sites lie within about 8 km in one reserve.",
        ),
        uncertainty_notes=(
            "Per-survey positional uncertainty is not published for these RTK lines. The 5 m value used as context is a "
            "borrowed aerial-imagery figure; RTK instrument error is about 1 cm, but edge interpretation and interpolation "
            "between points are unquantified.",
            "'Within 2 x 5 m' is a reporting convention, not a detectability test or a calibrated interval.",
        ),
        references=(
            ("Protocol (frozen before outcomes were read)", "docs/GRAND_BAY_GPS_PROTOCOL.md"),
            ("Frozen protocol copy", "results/grand_bay_gps/protocol_GB-1.0_frozen.md"),
            ("Freeze record", "results/grand_bay_gps/protocol_freeze.txt"),
            ("Results and interpretation", "docs/GRAND_BAY_GPS_RESULTS.md"),
            ("Evaluation record", "results/grand_bay_gps/evaluation_record.json"),
            ("Source data release", "https://doi.org/10.5066/P9W8TNQM"),
        ),
        source="USGS data release doi:10.5066/P9W8TNQM (GBNERR field data; USGS St. Petersburg Coastal and Marine Science Center)",
        reuse=("Public USGS release; USGS asks to be acknowledged as originator in derivative products. Exports here contain "
               "only derived summaries (scores and counts), never source lines or points."),
        record="results/grand_bay_gps/evaluation_record.json", freeze="results/grand_bay_gps/protocol_freeze.txt",
    ),
    GUADALETE: BenchmarkSpec(
        bench_id=GUADALETE, name="Guadalete estuary, Spain", protocol_version="GV-1.0", country="Spain",
        waterbody="Guadalete estuary, Cadiz Bay (Atlantic)",
        lat=36.5987, lon=-6.1844, regional_zoom=11.0,
        location_source=("Mean of the used transect anchors in results/guadalete_gv/transects.csv (EPSG:25829), converted "
                         "to WGS84"),
        habitat="Low and medium salt marsh (publisher's habitat polygons)",
        oiling="None: unoiled estuary, no spill",
        endpoint="Displacement of the outer, river-facing edge of combined low and medium marsh over 2-3-year map intervals (m)",
        observation_method=("Edge derived from the publisher's mapped habitat polygons (one edition per year); displacement "
                            "measured along fixed transects from cutoff-year marsh anchors"),
        date_scope="Map years 2008, 2010, 2013, 2016, 2019 and 2022 (year only; flight dates not recorded)",
        aggregation=("Per pair: observed change = mean over retained transects, then each rule's error. Pooled (secondary): "
                     "mean over the five pairs with equal pair weight. Pairs share map years and transects overlap."),
        claim="Descriptive geographic transfer test at one unoiled estuary; tolerance unset",
        supported=(
            "For this mapped feature, the mean displacement was near zero at every pair.",
            "The frozen Bay Jimmy rate overpredicted it at every pair, and persistence was closer at every pair and under "
            "every admissible date assignment: the Bay Jimmy rate does not transfer as a forecast of this mapped edge.",
            "A cutoff-only local rate stayed within about 0.1 m of persistence.",
        ),
        unsupported=(
            "That the physical marsh edge was stable: many edge segments are carried over unchanged between map editions, "
            "and survey error is unknown for 2008-2019.",
            "Any claim about oiled marsh, spill recovery or treatment effectiveness (no spill, no treatment design).",
            "Any change to edge_loss_v1 or another registered model.",
            "Operational accuracy (tolerance unset).",
            "Independent geographic replication: one estuary; transects and shared map years are not independent.",
        ),
        uncertainty_notes=(
            "Map dates are year-only. Every pair was rescored under all 64 combinations of 1 January or 31 December for the "
            "six map years.",
            "Positional uncertainty is published only for 1956, 1978 and 2022, so it is unknown for the first four pairs and "
            "only a lower bound exists for 2019-2022.",
            "At every pair the median transect displacement is 0 m, consistent with edges reused between map editions; "
            "this limits physical interpretation.",
        ),
        references=(
            ("Protocol (frozen before geometry was read)", "docs/GUADALETE_GV_1_0_PROTOCOL.md"),
            ("Frozen protocol copy", "results/guadalete_gv/protocol_GV-1.0_frozen.md"),
            ("Freeze record", "results/guadalete_gv/protocol_freeze.txt"),
            ("Results and interpretation", "docs/GUADALETE_GV_1_0_RESULTS.md"),
            ("Qualification", "docs/GUADALETE_QUALIFICATION.md"),
            ("Evaluation record", "results/guadalete_gv/evaluation_record.json"),
            ("Source data (Zenodo)", "https://doi.org/10.5281/zenodo.24279815"),
        ),
        source="Guadalete habitat polygons, Zenodo 10.5281/zenodo.24279815",
        reuse=("CC BY 4.0 (attribution required: cite Zenodo 10.5281/zenodo.24279815). Exports here contain only derived "
               "summaries, never polygons or transect positions."),
        record="results/guadalete_gv/evaluation_record.json", freeze="results/guadalete_gv/protocol_freeze.txt",
        extra_files=("results/guadalete_gv/combined_date_sensitivity.csv",),
    ),
}


def location_ids() -> list:
    return list(SPECS)


def spec(bench_id: str) -> BenchmarkSpec | None:
    return SPECS.get(bench_id)


# ------------------------------------------------------------------ reading and checking

def _read_json(path: Path) -> dict:
    try:
        out = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise BenchmarkUnavailable(f"{path.name} is missing") from e
    except (OSError, UnicodeDecodeError, ValueError) as e:
        raise BenchmarkUnavailable(f"{path.name} could not be read ({e.__class__.__name__})") from e
    if not isinstance(out, dict):
        raise BenchmarkUnavailable(f"{path.name} is not a JSON object")
    return out


def recorded_freeze_sha256(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise BenchmarkUnavailable(f"{path.name} is missing or unreadable") from e
    for line in text.splitlines():
        if line.startswith("SHA-256:"):
            return line.split(":", 1)[1].strip()
    raise BenchmarkUnavailable(f"{path.name} has no SHA-256 line")


def _num(x, what: str) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise BenchmarkUnavailable(f"{what} is missing or not a finite number")
    return float(x)


def _get(d: dict, path: str):
    cur = d
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            raise BenchmarkUnavailable(f"field {path} is missing")
        cur = cur[part]
    return cur


def _common_checks(s: BenchmarkSpec, rec: dict, root: Path) -> None:
    proto = str(_get(rec, "protocol"))
    if not proto.startswith(s.protocol_version):
        raise BenchmarkUnavailable(f"record protocol {proto!r} is not {s.protocol_version}")
    if _get(rec, "protocol_sha256") != recorded_freeze_sha256(root / s.freeze):
        raise BenchmarkUnavailable("record protocol SHA-256 does not match the freeze record")
    if "descriptive" not in str(_get(rec, "claim_class")):
        raise BenchmarkUnavailable("record claim class is not descriptive; this panel shows descriptive results only")
    _num(_get(rec, "bay_jimmy_rate_m_per_yr"), "Bay Jimmy rate")


# ------------------------------------------------------------------ view models

def _rate(rec: dict) -> float:
    return _num(rec["bay_jimmy_rate_m_per_yr"], "Bay Jimmy rate")


def _gb_view(s: BenchmarkSpec, rec: dict) -> dict:
    counts = _get(rec, "counts")
    sites = _get(rec, "site_summary")
    balanced = _get(rec, "site_balanced.identical_ABC.all_sites")
    if not isinstance(sites, dict) or not sites:
        raise BenchmarkUnavailable("site summary is empty")
    n_sites = int(_num(balanced.get("n_sites"), "site-balanced site count"))
    if n_sites != len(sites) or n_sites != int(_num(counts.get("sites_scored"), "sites scored")) \
            or sorted(balanced.get("sites", [])) != sorted(sites):
        raise BenchmarkUnavailable("site counts disagree between the site summary and the site-balanced summary")
    n_id, n_two = (int(_num(counts.get(k), k)) for k in ("pairs_identical", "pairs_two_survey"))
    if sum(int(_num(v["identical_ABC"]["n_pairs"], "site pairs")) for v in sites.values()) != n_id \
            or n_id + n_two != int(_num(rec.get("n_pairs_written"), "pairs written")):
        raise BenchmarkUnavailable("pair counts disagree with the per-site counts")
    rules = []
    for r in ("A", "B", "C"):
        mae, bias = (_num(_get(balanced, f"{r}.{k}"), f"site-balanced {r} {k}") for k in ("mae", "bias"))
        site_mean = statistics.mean(_num(v["identical_ABC"]["scores"][r]["mae"], f"site {r} MAE") for v in sites.values())
        if abs(site_mean - mae) > TOL:
            raise BenchmarkUnavailable(f"site-balanced {r} MAE is not the mean of the site values")
        rules.append({"rule": r, "name": RULE_NAMES[r], "definition": rec["rules"][r], "mae_m": mae, "bias_m": bias})
    low = min(x["mae_m"] for x in rules)
    best = [x for x in rules if abs(x["mae_m"] - low) <= TOL]
    reversible = sum(abs(_num(v["identical_ABC"]["uniform_reversal_shift_m"]["B"], "reversal shift")) < 5.0
                     for v in sites.values())
    b_beats_a = sum(v["identical_ABC"]["scores"]["B"]["mae"] < v["identical_ABC"]["scores"]["A"]["mae"] for v in sites.values())
    by = {x["rule"]: x for x in rules}
    headline = (f"Across {n_sites} sites, the frozen Bay Jimmy rate had a site-balanced MAE of {by['B']['mae_m']:.2f} m, against "
                f"{by['A']['mae_m']:.2f} m for persistence and {by['C']['mae_m']:.2f} m for a local rate. This is descriptive "
                f"agreement in magnitude at one reserve, not a validation. The ranking is not robust: at {reversible} of "
                f"{n_sites} sites one survey offset smaller than 5 m would reverse the Bay Jimmy rate against persistence.")
    lowest = (f"Lowest site-balanced MAE: {best[0]['name']} (display order only)." if len(best) == 1 else
              "Lowest site-balanced MAE tied: " + " and ".join(x["name"] for x in best) + ".")
    ranking = (f"{lowest} The rate beat persistence at {b_beats_a} of "
               f"{n_sites} sites. At {reversible} of {n_sites} sites that ranking would reverse under a survey offset smaller "
               "than the 5 m context value, so it is treated as indeterminate there.")
    sens = []
    for label, path, set_name in (("Identical set, all sites", "site_balanced.identical_ABC.all_sites", "identical_ABC"),
                                  ("Identical set, scarp sites only", "site_balanced.identical_ABC.scarp_sites_only", "identical_ABC"),
                                  ("Two-survey set, all sites", "site_balanced.two_survey_AB.all_sites", "two_survey_AB"),
                                  ("Two-survey set, scarp sites only", "site_balanced.two_survey_AB.scarp_sites_only", "two_survey_AB")):
        g = _get(rec, path)
        row = {"Summary": label, "Sites": int(_num(g["n_sites"], label))}
        for r in ("A", "B", "C"):
            row[f"{r} MAE (m)"] = round(_num(g[r]["mae"], label), 2) if r in g else None
            row[f"{r} bias (m)"] = round(_num(g[r]["bias"], label), 2) if r in g else None
        sens.append(row)
    for b, g in _get(rec, "lead_bins_identical").items():
        sb = g["site_balanced"]
        row = {"Summary": f"Identical set, lead {b} ({int(g['n_pairs'])} pairs)", "Sites": int(sb["n_sites"])}
        for r in ("A", "B", "C"):
            row[f"{r} MAE (m)"], row[f"{r} bias (m)"] = round(sb[r]["mae"], 2), round(sb[r]["bias"], 2)
        sens.append(row)
    site_rows = []
    for name, v in sites.items():
        sc = v["identical_ABC"]["scores"]
        site_rows.append({"Site": name, "Identical pairs": int(v["identical_ABC"]["n_pairs"]),
                          "Transects": int(v["n_transects_used"]), "Survey dates": int(v["n_dates"]),
                          "Mixed/no-scarp feature": "yes" if v["feature_mixed_scarp"] else "no",
                          "A MAE (m)": round(sc["A"]["mae"], 2), "B MAE (m)": round(sc["B"]["mae"], 2),
                          "C MAE (m)": round(sc["C"]["mae"], 2),
                          "Offset reversing B vs A (m)": round(v["identical_ABC"]["uniform_reversal_shift_m"]["B"], 2)})
    count_rows = [
        {"Level": "Sites (each weighted equally; spatially correlated in one reserve)", "Count": n_sites},
        {"Level": "Transects used (of cast)", "Count": f"{int(counts['transects_used'])} of {int(counts['transects_cast'])}"},
        {"Level": "Site surveys used", "Count": int(counts["surveys_used"])},
        {"Level": "Comparison pairs: identical A/B/C set", "Count": n_id},
        {"Level": "Comparison pairs: two-survey A/B set", "Count": n_two},
        {"Level": "Line records (used / site unresolved / other collector)",
         "Count": f"{counts['line_status']['USED']} / {counts['line_status']['SITE_UNRESOLVED']} / "
                  f"{counts['line_status']['SOURCE_DIFFERENT']}"},
    ]
    return {"headline": headline, "ranking": ranking, "rules": rules, "primary_label": "Site-balanced, identical A/B/C set",
            "primary_units": f"m; mean of {n_sites} site values (equal site weight)", "counts": count_rows,
            "detail_tables": {"Sensitivity of the site-balanced summary": sens, "Per site (identical set)": site_rows},
            "uncertainty": list(s.uncertainty_notes) + [
                f"At {reversible} of {n_sites} sites, a single common offset of all observed changes smaller than 5 m "
                "would reverse the ranking of the Bay Jimmy rate against persistence."],
            "independence": "Metrics weight each site equally; repeated transects and intervals are not counted as independent site replications. The 11 sites lie within one reserve and are spatially correlated."}


def _gv_view(s: BenchmarkSpec, rec: dict, dates: list) -> dict:
    pairs = _get(rec, "pairs")
    pooled = _get(rec, "pooled_AB_equal_pair_weight")
    if not isinstance(pairs, list) or not pairs or int(_num(rec.get("n_scored_pairs"), "scored pairs")) != len(pairs) \
            or int(_num(pooled.get("n_pairs"), "pooled pair count")) != len(pairs):
        raise BenchmarkUnavailable("pair counts disagree between the pair list and the pooled summary")
    rules = []
    for r in ("A", "B"):
        mae, bias = (_num(pooled[r][k], f"pooled {r} {k}") for k in ("mae_m", "bias_m"))
        if abs(statistics.mean(_num(p["AB"]["abs_errors_m"][r], "pair error") for p in pairs) - mae) > TOL:
            raise BenchmarkUnavailable(f"pooled {r} MAE is not the equal-weight mean of the pair values")
        rules.append({"rule": r, "name": RULE_NAMES[r], "definition": rec["rules"][r], "mae_m": mae, "bias_m": bias})
    pair_rows, unc_rows, b_closer, ties = [], [], 0, 0
    for p in pairs:
        ab, abc = p["AB"], p.get("ABC") or {}
        label = f"{p['cutoff']} to {p['target']}"
        diff = ab["abs_errors_m"]["B"] - ab["abs_errors_m"]["A"]
        closer = "A" if diff > TOL else ("B" if diff < -TOL else "tie")
        b_closer += closer == "B"
        ties += closer == "tie"
        u = ab.get("uncertainty") or {}
        if isinstance(u.get("combined_m"), (int, float)):
            unc = f"±{u['combined_m']:.2f} m"
        elif isinstance(u.get("lower_bound_m"), (int, float)):
            unc = f"at least {u['lower_bound_m']:.2f} m (only one map year published)"
        else:
            unc = NOT_PUBLISHED
        pair_rows.append({"Pair": label, "Lead (yr, min-max)": f"{p['lead_min']:.1f}-{p['lead_max']:.1f}",
                          "Transects (A/B)": int(ab["n_units"]), "Observed mean (m)": round(ab["observed_m"], 2),
                          "A error (m)": round(ab["errors_m"]["A"], 2), "B forecast (m)": round(ab["predictions_m"]["B"], 2),
                          "B error (m)": round(ab["errors_m"]["B"], 2),
                          "C error (m)": round(abc["errors_m"]["C"], 2) if abc.get("errors_m", {}).get("C") is not None else None,
                          "Closer": closer,
                          "Change uncertainty": unc})
        unc_rows.append(unc)
    b_range = (min(d["pooled_B_mae_m"] for d in dates), max(d["pooled_B_mae_m"] for d in dates)) if dates else None
    b_closer_range = (min(d["pairs_B_closer"] for d in dates), max(d["pairs_B_closer"] for d in dates)) if dates else None
    by = {x["rule"]: x for x in rules}
    a_closer = len(pairs) - b_closer - ties
    order = (f"Persistence was closer at {a_closer} of {len(pairs)} pairs"
             + (f", the Bay Jimmy rate at {b_closer}" if b_closer else "") + (f", with {ties} tied" if ties else "") + ".")
    headline = (f"Over {len(pairs)} map intervals the mapped edge barely moved, and the frozen Bay Jimmy rate transferred poorly: "
                f"pooled MAE {by['B']['mae_m']:.2f} m against {by['A']['mae_m']:.2f} m for persistence. {order} Year-only dates, "
                "unpublished positional uncertainty for most years and edges reused between map editions limit what this says "
                "about the physical marsh edge.")
    date_line = (f"Across {len(dates)} date assignments, the Bay Jimmy rate's pooled MAE ranged {b_range[0]:.2f}-{b_range[1]:.2f} m "
                 + (f"and it was closer than persistence at no pair in any assignment." if b_closer_range == (0, 0) else
                    f"and it was closer than persistence at {b_closer_range[0]}-{b_closer_range[1]} of {len(pairs)} pairs "
                    "depending on the assignment.") if dates else
                 "Date-sensitivity table unavailable; the year-only date limitation still applies.")
    missing = sum(u == NOT_PUBLISHED for u in unc_rows)
    return {"headline": headline,
            "ranking": f"{order} {date_line}",
            "rules": rules, "primary_label": "Pooled over map intervals (secondary, descriptive)",
            "primary_units": f"m; mean of {len(pairs)} pair values (equal pair weight)",
            "counts": [{"Level": "Estuary (one; no independent geographic replicate)", "Count": 1},
                       {"Level": "Map intervals scored", "Count": len(pairs)},
                       {"Level": "Transects per interval (A/B set)",
                        "Count": f"{min(p['AB']['n_units'] for p in pairs):,}-{max(p['AB']['n_units'] for p in pairs):,}"},
                       {"Level": "Intervals with unpublished positional uncertainty", "Count": missing}],
            "detail_tables": {"Per map interval": pair_rows},
            "uncertainty": list(s.uncertainty_notes) + [date_line],
            "independence": "Transects overlap and intervals share map years; counts of transects are not replicates."}


def _read_dates(root: Path, rel: str) -> list:
    try:
        with open(root / rel, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        return [{"pooled_B_mae_m": float(r["pooled_B_mae_m"]), "pairs_B_closer": int(r["pairs_B_closer"])} for r in rows]
    except (OSError, KeyError, ValueError):
        return []


def load_view(bench_id: str, root: Path | None = None) -> dict:
    """View model for one benchmark panel. Raises BenchmarkUnavailable with the reason when an artifact is missing,
    unreadable, does not match its freeze record or fails its own aggregation check."""
    root = ROOT if root is None else Path(root)
    s = SPECS.get(bench_id)
    if s is None:
        raise BenchmarkUnavailable(f"unknown benchmark location {bench_id!r}")
    rec = _read_json(root / s.record)
    _common_checks(s, rec, root)
    try:
        body = _gb_view(s, rec) if bench_id == GRAND_BAY else _gv_view(s, rec, _read_dates(root, s.extra_files[0]))
    except BenchmarkUnavailable:
        raise
    except (KeyError, TypeError, ValueError, IndexError) as e:
        raise BenchmarkUnavailable(f"{Path(s.record).name} has an unexpected structure ({e.__class__.__name__}: {e})") from e
    return {"bench_id": bench_id, "name": s.name, "protocol": rec["protocol"], "protocol_sha256": rec["protocol_sha256"],
            "claim_class": rec["claim_class"], "operational_tolerance": rec["operational_tolerance"],
            "bay_jimmy_rate_m_per_yr": _rate(rec), "status": "descriptive research evidence; no forecast eligibility",
            **body}


def view_or_unavailable(bench_id: str, root: Path | None = None) -> tuple:
    """(view, None) or (None, reason)."""
    try:
        return load_view(bench_id, root), None
    except BenchmarkUnavailable as e:
        return None, str(e)


def summary_rows(root: Path | None = None) -> list:
    rows = []
    for bid, s in SPECS.items():
        v, why = view_or_unavailable(bid, root)
        rows.append({"Location": s.name, "Protocol": s.protocol_version,
                     "Evidence": "Descriptive benchmark" if v else "Unavailable"})
    return rows


# ------------------------------------------------------------------ export (derived summaries only)

def export_payload(view: dict) -> dict:
    s = SPECS[view["bench_id"]]
    return {
        "location": {"bench_id": s.bench_id, "name": s.name, "country": s.country, "waterbody": s.waterbody,
                     "lat": s.lat, "lon": s.lon, "point_kind": KIND, "location_source": s.location_source,
                     "habitat": s.habitat, "oiling": s.oiling},
        "status": view["status"], "claim_class": view["claim_class"], "operational_tolerance": view["operational_tolerance"],
        "endpoint": s.endpoint, "observation_method": s.observation_method, "date_scope": s.date_scope,
        "aggregation": s.aggregation, "headline": view["headline"], "ranking": view["ranking"],
        "comparison": {"label": view["primary_label"], "units": view["primary_units"], "rules": view["rules"]},
        "counts": view["counts"], "detail_tables": view["detail_tables"], "uncertainty": view["uncertainty"],
        "independence": view["independence"], "supported": list(s.supported), "not_supported": list(s.unsupported),
        "provenance": {"protocol": view["protocol"], "protocol_sha256": view["protocol_sha256"],
                       "bay_jimmy_rate_m_per_yr": view["bay_jimmy_rate_m_per_yr"],
                       "artifacts": [s.record, s.freeze, *s.extra_files],
                       "references": [{"label": a, "target": b} for a, b in s.references],
                       "source": s.source, "reuse": s.reuse},
        "model_status_changed": False,
    }


def export_csv(view: dict) -> str:
    """The primary comparison as CSV: one row per rule, with units, aggregation and provenance on every row."""
    s = SPECS[view["bench_id"]]
    buf = io.StringIO()
    fields = ["bench_id", "protocol", "comparison", "rule", "rule_definition", "mae_m", "bias_m", "units", "claim_class",
              "status", "source", "reuse"]
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    for r in view["rules"]:
        w.writerow({"bench_id": s.bench_id, "protocol": view["protocol"], "comparison": view["primary_label"],
                    "rule": r["name"], "rule_definition": r["definition"], "mae_m": round(r["mae_m"], 4),
                    "bias_m": round(r["bias_m"], 4), "units": view["primary_units"], "claim_class": view["claim_class"],
                    "status": view["status"], "source": s.source, "reuse": s.reuse})
    return buf.getvalue()
