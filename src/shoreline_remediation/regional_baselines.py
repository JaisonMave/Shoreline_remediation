"""V6.2 Session 5 (owner decision D4): simple local references beside a marsh-edge retreat forecast, and the rules that
decide whether the primary map view may show a model number at all. Pure functions, no Streamlit, no invented numbers.

References (units m/yr, retreat > 0, error = predicted - observed; results/v6_2_regional/benchmarks/manifest.json):
- "No change (0 m/yr)": predictor B0.
- "Regional mean of observed rates": predictor B2 (leave-one-fold-out mean of the other evaluation groups). Its VALUE shown
  here is the mean of the observed rates of the whole evaluation set. Derivation: B0 predicts 0, so its mean signed error is
  minus the mean observed rate; mean observed rate = -mean_signed_error(B0) in results/v6_2_regional/benchmarks/summary.csv.
  (Cross-checked in tests against results/txy_edge_v3/cell_results.csv, Texas 2018: -0.937 m/yr, i.e. a net gain.)
- Held-out record: MAE of each reference and of edge_loss_v1 on the same units, taken from the same summary.csv.

All comparisons are post-hoc re-analyses of outcomes that had already been opened under their own protocols; they are not
new tests and promote nothing. Regions without a dataset (Guadalete, Massachusetts, Brittany, Korea) are "not available".

Primary-view rule (`primary_decision`): a model number is shown as the primary output only for a Louisiana marsh-edge cell
inside edge_loss_v1's validated scope. Every other point abstains, and its numbers stay in the research comparison.
"""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUMMARY_PATH = ROOT / "results" / "v6_2_regional" / "benchmarks" / "summary.csv"
SOURCE_FILE = "results/v6_2_regional/benchmarks/summary.csv"
POST_HOC = ("Post-hoc comparison on outcomes that were already opened under their own protocol; not a new test, and "
            "nothing is promoted by it.")
NOT_AVAILABLE = "Not available: no regional dataset of observed rates is stored for this location."

# region key -> dataset rows in summary.csv, plus plain wording. Datasets are the benchmark's own names.
REGIONS = {
    "louisiana": {"dataset": "LA_P2_heldout_basins", "label": "Louisiana (P2 held-out basins Barataria and Breton)",
                  "period": "NAIP 2010-2015 land-loss rate per 100 m edge cell", "source": "P2 (results/p2_basin_holdout/)"},
    "texas": {"dataset": "TX_TXY3_2018", "label": "Upper Texas coast (TXY-3.0)",
              "period": "NAIP 2012 to 2018 land-fraction rate per 100 m edge cell", "source": "TXY-3.0 (results/txy_edge_v3/)"},
    "grand_bay": {"dataset": "GB1_MPX_units", "label": "Grand Bay, Mississippi (GB-1.0 / MPX-1.0 units)",
                  "period": "USGS RTK-GPS vegetation-water boundary, survey 2013-15 to 2020 (>= 4 yr)",
                  "source": "GB-1.0 (results/grand_bay_gps/) with MPX-1.0 forecasts"},
}
LOCATION_REGION = {"texas": "texas", "GB-1.0": "grand_bay", "louisiana:barataria": "louisiana",
                   "louisiana:breton": "louisiana", "louisiana:terrebonne": "louisiana"}
# Predictor ids in summary.csv.
NO_CHANGE, REGIONAL_MEAN, MODEL, HT = "B0", "B2", "edge_loss_v1", "HT-1.0r2_prior"


@lru_cache(maxsize=1)
def _summary() -> dict:
    """{(dataset, predictor): row of summary.csv with numeric columns as floats}. Empty when the file is missing."""
    if not SUMMARY_PATH.exists():
        return {}
    out = {}
    with SUMMARY_PATH.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            for k in ("n_units", "n_groups", "MAE", "MAE_lo95", "MAE_hi95", "mean_signed_error"):
                try:
                    r[k] = float(r[k])
                except (TypeError, ValueError):
                    r[k] = None
            out[(r["dataset"], r["predictor"])] = r
    return out


def region_for_location(location_id: str | None) -> str | None:
    """'louisiana' | 'texas' | 'grand_bay', or None where no regional dataset exists."""
    return LOCATION_REGION.get(str(location_id)) if location_id else None


def observed_mean_rate(dataset: str) -> float | None:
    """Mean observed rate (m/yr, retreat > 0) of the evaluation set = -mean signed error of the no-change predictor."""
    r = _summary().get((dataset, NO_CHANGE))
    return None if r is None or r["mean_signed_error"] is None else -r["mean_signed_error"]


def references(location_id: str | None) -> dict:
    """D4 references for a location. Returns {available, region, ...}; unknown regions are `available: False` with text.

    Available: label, period, source, n_units, n_groups, rows = [{key, name, value (m/yr or None), mae, mae_lo95, mae_hi95,
    note}] for no change, regional mean and edge_loss_v1 (the model row has value None: it is a per-point number), plus
    `model_beats_no_change`, `statement`, `source_file`."""
    region = region_for_location(location_id)
    s = _summary()
    if region is None or not s:
        return {"available": False, "region": None, "text": NOT_AVAILABLE, "rows": [], "statement": POST_HOC,
                "source_file": SOURCE_FILE}
    cfg = REGIONS[region]
    ds = cfg["dataset"]
    b0, b2, m = s.get((ds, NO_CHANGE)), s.get((ds, REGIONAL_MEAN)), s.get((ds, MODEL))
    if b0 is None or m is None:
        return {"available": False, "region": region, "text": NOT_AVAILABLE, "rows": [], "statement": POST_HOC,
                "source_file": SOURCE_FILE}

    def row(key, name, rec, value, note):
        return {"key": key, "name": name, "value": value, "mae": rec["MAE"],
                "mae_lo95": rec["MAE_lo95"], "mae_hi95": rec["MAE_hi95"], "note": note}
    rows = [row("no_change", "No change (0 m/yr)", b0, 0.0, "Predicts zero retreat everywhere.")]
    if b2 is not None:
        rows.append(row("regional_mean", "Regional mean of observed rates", b2, observed_mean_rate(ds),
                        "Mean of the observed rates of this region (value); its error is the leave-one-fold-out version."))
    rows.append(row("edge_loss_v1", "edge_loss_v1 (model)", m, None, "Per-point forecast; error on the same units."))
    return {"available": True, "region": region, "label": cfg["label"], "period": cfg["period"], "source": cfg["source"],
            "dataset": ds, "n_units": int(b0["n_units"]), "n_groups": int(b0["n_groups"]), "rows": rows,
            "model_beats_no_change": m["MAE"] < b0["MAE"], "statement": POST_HOC, "source_file": SOURCE_FILE}


def reference_sentence(refs: dict) -> str:
    """One plain sentence: which of no change / regional mean / the model had the lower held-out error on these units."""
    if not refs.get("available"):
        return refs.get("text", NOT_AVAILABLE)
    by = {r["key"]: r for r in refs["rows"]}
    nc, el = by["no_change"]["mae"], by["edge_loss_v1"]["mae"]
    verdict = ("the model's error was lower than no change" if el < nc else
               "no change had a lower error than the model" if nc < el else "the model and no change tied")
    return (f"{refs['label']}, {refs['n_units']} units: mean absolute error no change {nc:.2f} m/yr, edge_loss_v1 "
            f"{el:.2f} m/yr; {verdict}.")


# ------------------------------------------------------------------ primary-view abstention rules
VALIDATED = "validated"
ABSTAIN = "abstain"


def primary_decision(point: dict, location_kind: str | None, habitat_key: str, forecast: dict | None) -> dict:
    """Decide what the primary view shows for one map point.

    Returns {mode: 'validated'|'abstain', reason, number: edge_loss dict or None}. `forecast` is
    point_forecasts.forecast_point(point, ...) (or None). The number is returned only when ALL hold: the location is a
    Louisiana basin cell, its habitat is qualified, the forecast exists, and edge_loss_v1 graded it validated within scope.
    Texas, Grand Bay, international and Massachusetts points, uncertain / non-applicable / missing habitat, and missing or
    invalid inputs all abstain, with a plain reason."""
    f = forecast or {}
    if location_kind != "louisiana_basin" and habitat_key == "not_applicable":
        return {"mode": ABSTAIN, "number": None,
                "reason": "No validated forecast for this location: the habitat check says this is not a salt-marsh edge, "
                          "and marsh models do not represent other shorelines."}
    if location_kind != "louisiana_basin":
        where = {"texas": "the upper Texas coast: edge_loss_v1 did worse than no change there in the TXY-3.0 test",
                 "external": "this location: outside the Louisiana Deepwater Horizon scope edge_loss_v1 was validated for"
                 }.get(location_kind or "", "this location: outside the validated scope")
        return {"mode": ABSTAIN, "number": None, "reason": f"No validated forecast for {where}."}
    if habitat_key == "not_applicable":
        return {"mode": ABSTAIN, "number": None,
                "reason": "No validated forecast for this location: the habitat check says this is not a salt-marsh edge."}
    if habitat_key in ("uncertain", "missing"):
        return {"mode": ABSTAIN, "number": None,
                "reason": "No validated forecast for this location: the habitat is not confirmed as a salt-marsh edge."}
    if f.get("blocked"):
        return {"mode": ABSTAIN, "number": None, "reason": f"No validated forecast for this location: {f['blocked']}"}
    el = f.get("edge_loss") or {}
    from . import point_forecasts as PF
    if el.get("rate") is None or el.get("grade") != PF.EL_VALIDATED:
        why = "; ".join(el.get("reasons") or []) or "it lies outside the model's validated scope"
        return {"mode": ABSTAIN, "number": None, "reason": f"No validated forecast for this location: {why}."}
    return {"mode": VALIDATED, "number": el, "reason": "Inside the validated Louisiana Deepwater Horizon scope of edge_loss_v1."}


def research_reasons(location_id: str | None, location_kind: str | None, habitat_key: str) -> dict:
    """One-line reasons shown beside the research estimates (edge_loss_v1 extrapolation, HT-1.0 rev. 2)."""
    if habitat_key == "not_applicable":
        both = "Marsh models do not represent this habitat; no estimate is shown here."
        return {"edge_loss": both, "ht": both, "represented": False}
    refs = references(location_id)
    by = {r["key"]: r for r in refs.get("rows", [])}
    if refs.get("region") == "texas" and by:
        el = (f"Extrapolation: in Texas no change beat it (MAE {by['no_change']['mae']:.2f} vs {by['edge_loss_v1']['mae']:.2f} m/yr).")
    elif refs.get("region") == "grand_bay" and by:
        el = (f"Extrapolation: beat no change on only {refs['n_units']} units (MAE {by['edge_loss_v1']['mae']:.2f} vs "
              f"{by['no_change']['mae']:.2f} m/yr); too few to generalise.")
    elif location_kind == "louisiana_basin":
        el = "Louisiana in-scope cell: this is the validated model (shown in the main view when inside its scope)."
    else:
        el = "Extrapolation: no held-out data exist for this location; the estimate is unchecked here."
    ht = "Development model that failed its readiness gate; an estimate, not a forecast."
    return {"edge_loss": el, "ht": ht, "represented": True}
