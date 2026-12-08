"""Blind visual image check of the V6.1 external map points (data/external/map_points_v6_1_imagecheck/).

The labels are an AI visual interpretation by a Claude subagent, not expert or field review. These tests check the
files, checksums, sample reproducibility, label vocabulary and the agreement arithmetic; they do not re-download imagery.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_map_point_image_check as B  # noqa: E402

OUT = ROOT / "data" / "external" / "map_points_v6_1_imagecheck"


def test_files_and_checksums_match():
    lines = (OUT / "SHA256SUMS.txt").read_text().split("\n")
    entries = [ln.split("  ", 1) for ln in lines if ln.strip()]
    names = {rel for _, rel in entries}
    for f in ("sample.csv", "chips.csv", "labels_input.csv", "labels.csv", "agreement.json", "SOURCE.md"):
        assert f"data/external/map_points_v6_1_imagecheck/{f}" in names
    assert sum(rel.startswith("results/map_points_v6_1_imagecheck/sheets/") for rel in names) == 5
    for digest, rel in entries:
        assert hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() == digest, rel
    total = sum((ROOT / rel).stat().st_size for _, rel in entries if rel.endswith(".jpg"))
    assert total < 2_000_000


def test_sample_is_reproducible_and_stratified():
    committed = pd.read_csv(OUT / "sample.csv")
    again = B.draw_sample()
    pd.testing.assert_frame_equal(committed[["chip_id", "point_id", "location_id"]],
                                  again[["chip_id", "point_id", "location_id"]])
    assert len(committed) == 59 and committed.chip_id.is_unique and committed.point_id.is_unique
    pts = pd.read_csv(B.POINTS).set_index("point_id")
    flags = committed.assign(edge=committed.point_id.map(pts.marsh_edge).astype(bool))
    per = flags.groupby(["location_id", "edge"]).size().unstack()
    assert (per[True] <= B.N_MARSH).all() and (per[False] <= B.N_OTHER).all()
    assert per.at["INTL-FLORIDA-WILDHARBOR", True] == 6          # only 6 marsh-edge points exist there


def test_every_chip_has_imagery_and_a_label_from_the_vocabulary():
    chips = pd.read_csv(OUT / "chips.csv")
    assert chips.ok.all() and len(chips) == 59
    us = pd.read_csv(OUT / "sample.csv").set_index("chip_id").location_id.isin(B.US)
    src = chips.set_index("chip_id").image_source
    assert src[us[us].index].str.startswith("NAIP").all()
    assert src[us[~us].index].str.startswith("Sentinel-2").all()
    lab = pd.read_csv(OUT / "labels_input.csv")
    assert set(lab.chip_id) == set(chips.chip_id)
    assert set(lab.label) <= set(B.LABELS) and set(lab.confidence) <= set(B.CONFIDENCE)
    assert lab.reason.str.len().gt(5).all()
    # the labels input carries no WorldCover flag or point id (blind labelling)
    assert set(lab.columns) == {"chip_id", "label", "confidence", "reason"}


def test_wilson_interval():
    lo, hi = B.wilson(31, 55)
    assert lo == pytest.approx(0.4327, abs=1e-3) and hi == pytest.approx(0.6863, abs=1e-3)
    assert B.wilson(0, 0)[0] != B.wilson(0, 0)[0]                  # NaN when n = 0
    lo, hi = B.wilson(10, 10)
    assert hi == pytest.approx(1.0) and lo < 1.0


def test_agreement_arithmetic_matches_the_labels():
    labels = pd.read_csv(OUT / "labels.csv")
    res = json.loads((OUT / "agreement.json").read_text())
    assert res == json.loads(json.dumps(B.score(labels)))
    t = res["table_2x2"]
    clear = labels[labels.label != "unclear"]
    assert sum(t.values()) == res["overall"]["n"] == len(clear)
    assert res["overall"]["agree"] == t["wc_edge_vis_edge"] + t["wc_not_vis_not"]
    assert (clear.agree == "yes").sum() == res["overall"]["agree"]
    assert labels[labels.label == "unclear"].agree.isna().all()
    assert res["n_unclear"] == (labels.label == "unclear").sum()
    assert sum(v["n"] for v in res["per_location"].values()) == res["overall"]["n"]


def test_scoring_on_a_hand_computed_fixture():
    fx = pd.DataFrame({
        "location_id": ["A", "A", "A", "B", "B"],
        "label": ["marsh_edge", "open_water", "unclear", "marsh_edge", "marsh_interior"],
        "worldcover_marsh_edge": [True, True, True, False, False],
    })
    r = B.score(fx)
    assert r["overall"] == {"n": 4, "agree": 2, "agreement": 0.5, "wilson95": list(B.wilson(2, 4))}
    assert r["table_2x2"] == {"wc_edge_vis_edge": 1, "wc_edge_vis_not": 1, "wc_not_vis_edge": 1, "wc_not_vis_not": 1}
    assert r["per_location"]["A"]["n_unclear"] == 1
    assert r["secondary_marsh_present"]["agree"] == 1             # marsh_interior counts as marsh present


def test_source_note_states_ai_interpretation_and_licences():
    text = (OUT / "SOURCE.md").read_text()
    for phrase in ("AI visual interpretation", "not** expert review", "Tide stage", "public domain", "Copernicus"):
        assert phrase in text
