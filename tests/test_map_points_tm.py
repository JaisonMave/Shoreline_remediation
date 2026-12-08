"""V6.1 external map points rebuilt from the Global tidal marshes 2020 map (data/external/map_points_v6_1_tm*).

The map now uses this inventory; the first (WorldCover-only) build stays in data/external/map_points_v6_1*/ as the
record. These tests check files, checksums, the declared majority-of-land marsh rule, the habitat / NAIP / visual checks
of the rebuilt inventory and that the loaders read it. They download nothing.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import build_map_point_image_check as B  # noqa: E402

EXT = ROOT / "data" / "external"
TM = EXT / "map_points_v6_1_tm"
HAB = EXT / "map_points_v6_1_tm_habitat"
NAIP = EXT / "map_points_v6_1_tm_naip"
IMG = EXT / "map_points_v6_1_tm_imagecheck"


def _sums(folder: Path):
    for line in (folder / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, rel = line.split(None, 1)
            yield digest, rel.strip()


@pytest.mark.parametrize("folder", [TM, HAB, NAIP, IMG], ids=lambda p: p.name)
def test_files_present_and_checksums_match(folder):
    assert (folder / "SOURCE.md").exists()
    entries = list(_sums(folder))
    assert entries
    for digest, rel in entries:
        path = (folder / rel) if (folder / rel).exists() else (ROOT / rel)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, rel


def test_inventory_follows_the_declared_majority_of_land_rule():
    p = pd.read_csv(TM / "points_inputs.csv")
    assert len(p) == 259 and p.point_id.is_unique and int(p.marsh_edge.sum()) == 146
    assert p.tm_share_land.notna().all() and p.tm_share_land.between(0, 1).all()
    assert ((p.tm_share_land >= 0.5) == p.marsh_edge.astype(bool)).all()
    assert (p[p.marsh_edge.astype(bool)].habitat == "tidal marsh").all()
    assert not (p[~p.marsh_edge.astype(bool)].habitat == "tidal marsh").any()
    per = p.groupby("location_id").marsh_edge.agg(["size", "sum"])
    assert per.to_dict("index") == {
        "GB-1.0": {"size": 80, "sum": 60}, "GV-1.0": {"size": 59, "sum": 39},
        "INTL-AMOCO-ILEGRANDE": {"size": 33, "sum": 13}, "INTL-B120-RAMISLAND": {"size": 29, "sum": 16},
        "INTL-FLORIDA-WILDHARBOR": {"size": 31, "sum": 11}, "INTL-HEBEI-TAEAN": {"size": 27, "sum": 7}}
    # the first build is untouched and keeps its WorldCover rule
    old = pd.read_csv(EXT / "map_points_v6_1" / "points_inputs.csv")
    assert len(old) == 288 and "tm_share_land" not in old.columns
    src = (TM / "SOURCE.md").read_text(encoding="utf-8")
    assert "8420753" in src and "CC BY 4.0" in src
    assert "Superseded on the map" in (EXT / "map_points_v6_1" / "SOURCE.md").read_text(encoding="utf-8")


def test_builder_declares_the_rule_and_the_tidal_marsh_option():
    import importlib.util
    spec = importlib.util.spec_from_file_location("bmp", ROOT / "scripts" / "build_map_points.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.TM_MAJORITY == 0.5 and m.OUT_TM == TM
    assert "tm_share_land" in m.COLUMNS_TM and "tm_share_land" not in m.COLUMNS


def test_habitat_check_of_the_rebuilt_inventory():
    pts = pd.read_csv(TM / "points_inputs.csv").set_index("point_id")
    d = pd.read_csv(HAB / "habitat_crosscheck.csv", keep_default_na=False).set_index("point_id")
    assert len(d) == len(pts) and set(d.index) == set(pts.index)
    assert (d.inventory_marsh.astype(str) == pts.marsh_edge.reindex(d.index).astype(str)).all()
    # WorldCover herbaceous wetland is kept for comparison only
    assert (d.worldcover_marsh.astype(str) == (pts.wc_class.reindex(d.index) == 90).astype(str)).all()
    us = d[d.agreement != "no_independent_source"]
    assert set(us.location_id) == {"GB-1.0", "INTL-B120-RAMISLAND", "INTL-FLORIDA-WILDHARBOR"}
    assert ((us.agreement == "agree") == (us.inventory_marsh.astype(str) == us.ccap_marsh.astype(str))).all()
    s = pd.read_csv(HAB / "location_summary.csv", keep_default_na=False).set_index("location_id")
    assert int(s.n_points.sum()) == 259 and int(s.n_inventory_marsh.sum()) == 146
    assert {k: int(s.at[k, "n_inventory_marsh_confirmed_by_ccap"]) for k in us.location_id.unique()} == {
        "GB-1.0": 59, "INTL-B120-RAMISLAND": 8, "INTL-FLORIDA-WILDHARBOR": 5}


def test_naip_trend_covers_the_rebuilt_us_points():
    t = pd.read_csv(NAIP / "naip_trend.csv")
    pts = pd.read_csv(TM / "points_inputs.csv")
    us = pts[pts.location_id.isin(B.US)]
    assert set(t.point_id) == set(us.point_id) and len(t) == 140
    assert t.pre_rate_naip.notna().sum() == 139


@pytest.fixture
def tm_image_check():
    saved = {k: getattr(B, k) for k in ("POINTS", "OUT", "RAW", "SHEETS", "FLAG_COL")}
    B.use_inventory("tidal_marsh")
    yield B
    for k, v in saved.items():
        setattr(B, k, v)


def test_visual_check_sample_labels_and_score(tm_image_check):
    committed = pd.read_csv(IMG / "sample.csv")
    again = B.draw_sample()
    pd.testing.assert_frame_equal(committed[["chip_id", "point_id", "location_id"]],
                                  again[["chip_id", "point_id", "location_id"]])
    assert len(committed) == 60 and committed.chip_id.is_unique and committed.point_id.is_unique
    lab_in = pd.read_csv(IMG / "labels_input.csv")
    assert set(lab_in.columns) == {"chip_id", "label", "confidence", "reason"}       # blind: no flag, no point id
    assert set(lab_in.chip_id) == set(committed.chip_id)
    assert set(lab_in.label) <= set(B.LABELS) and set(lab_in.confidence) <= set(B.CONFIDENCE)
    labels = pd.read_csv(IMG / "labels.csv")
    assert "inventory_marsh_edge" in labels.columns
    res = json.loads((IMG / "agreement.json").read_text())
    assert res == json.loads(json.dumps(B.score(labels)))
    assert res["overall"]["n"] == 54 and res["overall"]["agree"] == 25 and res["n_unclear"] == 6
    src = (IMG / "SOURCE.md").read_text(encoding="utf-8")
    for phrase in ("AI visual interpretation", "not** expert review", "fresh Claude subagent", "Copernicus"):
        assert phrase in src


def test_fixture_restores_the_first_build_paths():
    assert B.POINTS == EXT / "map_points_v6_1" / "points_inputs.csv" and B.FLAG_COL == "worldcover_marsh_edge"


def test_loaders_read_the_rebuilt_inventory_and_credit_the_map():
    from src.shoreline_remediation import atlas_habitat as AH, atlas_naip as AN, atlas_points as AP
    assert AP.EXT_PATH == TM / "points_inputs.csv" and AN.PATH == NAIP / "naip_trend.csv"
    assert AH.DIR == HAB and AH.LABELS_PATH == IMG / "labels.csv"
    assert "zenodo.8420753" in AP.TIDAL_MARSH_CREDIT and AP.TIDAL_MARSH_CREDIT in AP.ATTRIBUTION
    pts = AP.load_points()
    ext = pts[pts.point_id.isin(pd.read_csv(TM / "points_inputs.csv").point_id)]
    assert len(ext) == 259


def test_habitat_warnings_of_the_rebuilt_inventory_follow_the_rule():
    from src.shoreline_remediation import atlas_habitat as AH
    t = AH.warnings_table().set_index("location_id")
    assert len(t) == 6
    assert t.at["GB-1.0", "level"] == "checked"
    for loc, w in t.iterrows():
        vc, vn = AH.visual_confirmation(loc)
        cc, cn = AH.ccap_confirmation(loc)
        lo = min(x for x in (vc / vn if vn else None, cc / cn if cn else None) if x is not None)
        assert w.level == ("strong" if lo < AH.STRONG_BELOW else "caution" if lo < AH.CAUTION_BELOW else "checked")
        assert w.tidal_marsh_confirmed == ""
