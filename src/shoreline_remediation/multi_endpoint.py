"""Multi-endpoint comparison helpers (V7.0-4). Endpoints stay separate; nothing here ranks options by default.

Two tools, both opt-in and both refusing rather than guessing:

- `nondominated(options, directions)`: the Pareto set. Every endpoint needs an explicit direction ("max" or "min"); the result
  is an unordered set (sorted by option id for display only), never a ranking.
- `weighted_score(options, weights, directions)`: an MCDA sum. Weights must be supplied by the user for every endpoint; there
  are no default weights. The result is labelled as conditional on those weights.

Both refuse when options carry estimates of different status categories for the same endpoint (for example a validated value
beside a hypothetical one), because such values do not answer the same question. They also refuse missing values instead of
filling them. As of V6.5 no two treatment options have comparable validated effect estimates (feasibility M3 = M4 = 0), so
the dashboard does not call these helpers; they exist so that a future comparison is governed by these rules.
"""
from __future__ import annotations

import math

DIRECTIONS = ("max", "min")
WEIGHTED_NOTE = ("Weighted score conditional on the user-supplied weights {weights}; a display convention, not a scientific "
                 "ranking. Different weights give a different order.")
PARETO_NOTE = ("Non-dominated set: no listed option is better on every endpoint than another listed option. Unordered; "
               "listing order is alphabetical by option id.")


class ComparisonRefused(ValueError):
    """Inputs do not support the requested comparison. The message says why."""


def _check(options: list, directions: dict) -> list:
    if not directions:
        raise ComparisonRefused("no endpoints given: state each endpoint and whether higher ('max') or lower ('min') is better")
    bad = {k: v for k, v in directions.items() if v not in DIRECTIONS}
    if bad:
        raise ComparisonRefused(f"direction must be 'max' or 'min' for every endpoint; got {bad}")
    if len(options) < 2:
        raise ComparisonRefused("fewer than two options: nothing to compare")
    ids = [o.get("option_id") for o in options]
    if None in ids or len(set(ids)) != len(ids):
        raise ComparisonRefused("every option needs a unique option_id")
    for ep in directions:
        cats = {o.get("categories", {}).get(ep) for o in options}
        if len(cats) > 1:
            raise ComparisonRefused(f"endpoint '{ep}' mixes estimate categories {sorted(map(str, cats))}; values of different "
                                    "status do not answer the same question")
        for o in options:
            v = o.get("values", {}).get(ep)
            if v is None or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ComparisonRefused(f"option '{o['option_id']}' has no finite value for endpoint '{ep}'; values are not filled")
    return ids


def _oriented(option: dict, directions: dict) -> dict:
    return {ep: (option["values"][ep] if d == "max" else -option["values"][ep]) for ep, d in directions.items()}


def nondominated(options: list, directions: dict) -> dict:
    """{'option_ids': [...], 'dominated': {id: [dominating ids]}, 'note': PARETO_NOTE}."""
    _check(options, directions)
    o = {x["option_id"]: _oriented(x, directions) for x in options}
    dominated = {}
    for a, va in o.items():
        by = [b for b, vb in o.items() if b != a and all(vb[e] >= va[e] for e in directions) and any(vb[e] > va[e] for e in directions)]
        if by:
            dominated[a] = sorted(by)
    return {"option_ids": sorted(i for i in o if i not in dominated), "dominated": dominated, "note": PARETO_NOTE}


def weighted_score(options: list, weights: dict, directions: dict) -> dict:
    """Min-max normalised weighted sum per option. Weights are required for every endpoint, non-negative, summing to > 0."""
    _check(options, directions)
    if not weights or set(weights) != set(directions):
        raise ComparisonRefused("weights must be given by the user for exactly the listed endpoints; there are no defaults")
    if any(not isinstance(w, (int, float)) or w < 0 for w in weights.values()) or sum(weights.values()) <= 0:
        raise ComparisonRefused("weights must be non-negative numbers with a positive sum")
    total = float(sum(weights.values()))
    o = {x["option_id"]: _oriented(x, directions) for x in options}
    scores = {i: 0.0 for i in o}
    for e in directions:
        lo, hi = min(v[e] for v in o.values()), max(v[e] for v in o.values())
        for i, v in o.items():
            scores[i] += (weights[e] / total) * (0.0 if hi == lo else (v[e] - lo) / (hi - lo))
    return {"scores": scores, "weights": dict(weights), "note": WEIGHTED_NOTE.format(weights=dict(weights))}
