"""Agreement and adjudication list for two human reviewer response CSVs (V8.2 WP15).

Pure logic. It never generates, imputes or suggests a label: it only reads files that people filled in, checks them
against the frozen item set, and reports agreement and the list of disagreements for a third person to adjudicate.
When the inputs are absent or empty every status says that human labels are pending.
"""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

PENDING = "human labels pending"
ITEM_COL = "chip_id"
LABEL_COL = "primary_label"
REVIEWER_COL = "reviewer_id"


class AgreementError(ValueError):
    """Inputs cannot be compared; the message says what to fix."""


def _read(src) -> pd.DataFrame | None:
    if src is None:
        return None
    if isinstance(src, pd.DataFrame):
        return src.astype(object).where(src.notna(), "").astype(str)    # NaN/None -> blank, never the label 'nan'
    if isinstance(src, (bytes, bytearray)):
        return pd.read_csv(io.BytesIO(src), dtype=str, keep_default_na=False)
    p = Path(src)
    if not p.exists():
        return None
    return pd.read_csv(p, dtype=str, keep_default_na=False)


def load_responses(src, required=(REVIEWER_COL, ITEM_COL, LABEL_COL)) -> pd.DataFrame | None:
    """Return the *answered* rows of one reviewer file (latest row per item wins), or None if absent/blank."""
    df = _read(src)
    if df is None:
        return None
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise AgreementError("Missing columns: " + ", ".join(missing))
    df = df.copy()
    for c in required:
        df[c] = df[c].str.strip()
    df = df[df[LABEL_COL] != ""]
    if df.empty:
        return None
    ids = set(df[REVIEWER_COL])
    if "" in ids:
        raise AgreementError("Some answered rows have an empty reviewer_id.")
    if len(ids) != 1:
        raise AgreementError("One response file must hold exactly one reviewer_id, found: " + ", ".join(sorted(ids)))
    return df.drop_duplicates(ITEM_COL, keep="last").reset_index(drop=True)


def cohens_kappa(a: list, b: list) -> tuple:
    """(raw agreement, chance agreement, kappa); kappa is None when chance agreement is 1 or there are no items."""
    if len(a) != len(b):
        raise AgreementError("label lists differ in length")
    n = len(a)
    if n == 0:
        return None, None, None
    po = sum(x == y for x, y in zip(a, b)) / n
    cats = set(a) | set(b)
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return po, pe, (None if pe == 1 else (po - pe) / (1 - pe))


def compare_reviewers(resp_a, resp_b, frozen_items, required_items_complete: bool = True) -> dict:
    """Validate and compare two reviewer files against the frozen item set.

    Returns {'status', 'n_items', 'raw_agreement_pct', 'kappa', 'disagreements' (DataFrame), 'reviewer_a', 'reviewer_b'}.
    Raises AgreementError on mismatched item sets, identical reviewer ids, or incomplete responses.
    """
    frozen = sorted({str(x) for x in frozen_items})
    a, b = load_responses(resp_a), load_responses(resp_b)
    if a is None or b is None:
        return {"status": PENDING, "n_items": 0, "raw_agreement_pct": None, "kappa": None,
                "disagreements": pd.DataFrame(columns=[ITEM_COL, "label_a", "label_b"]),
                "reviewer_a": None, "reviewer_b": None}
    ra, rb = a[REVIEWER_COL].iloc[0], b[REVIEWER_COL].iloc[0]
    if ra == rb:
        raise AgreementError(f"Both files carry the same reviewer_id '{ra}'; two independent reviewers are required.")
    missing = {}
    for name, df in ((ra, a), (rb, b)):
        got = set(df[ITEM_COL])
        extra = sorted(got - set(frozen))
        if extra:
            raise AgreementError(f"Reviewer {name} has items outside the frozen sample: {extra[:5]}")
        missing[name] = sorted(set(frozen) - got)         # blank/missing labels were dropped by load_responses
        if required_items_complete and missing[name]:
            raise AgreementError(f"Reviewer {name} left {len(missing[name])} frozen items unanswered "
                                 f"(missing: {missing[name][:5]}); agreement is incomplete and was not computed.")
    common = sorted(set(a[ITEM_COL]) & set(b[ITEM_COL]))
    missing_items = sorted(set(missing[ra]) | set(missing[rb]))
    la = a.set_index(ITEM_COL).loc[common, LABEL_COL].tolist()
    lb = b.set_index(ITEM_COL).loc[common, LABEL_COL].tolist()
    po, _, k = cohens_kappa(la, lb)
    dis = pd.DataFrame([{ITEM_COL: c, "label_a": x, "label_b": y} for c, x, y in zip(common, la, lb) if x != y],
                       columns=[ITEM_COL, "label_a", "label_b"])
    status = ("human labels received; agreement computed before adjudication" if not missing_items else
              f"agreement incomplete: {len(missing_items)} frozen item(s) lack a label from at least one reviewer; "
              "agreement computed on the items both reviewers labelled only")
    return {"status": status, "n_items": len(common), "raw_agreement_pct": None if po is None else 100 * po, "kappa": k, "disagreements": dis,
            "reviewer_a": ra, "reviewer_b": rb, "missing_items": missing_items, "n_missing": len(missing_items),
            "missing_by_reviewer": missing}
