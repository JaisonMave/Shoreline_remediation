"""V6.1 map points: independent habitat / edge check (scripts/check_map_point_habitat.py, atlas_habitat)."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.shoreline_remediation import atlas_habitat as AH  # noqa: E402

DIR = ROOT / "data" / "external" / "map_points_v6_1_habitat"
POINTS = ROOT / "data" / "external" / "map_points_v6_1" / "points_inputs.csv"
US = {"GB-1.0", "INTL-B120-RAMISLAND", "INTL-FLORIDA-WILDHARBOR"}


def test_files_present_and_checksums_match():
    for name in ("habitat_crosscheck.csv", "location_summary.csv", "SOURCE.md", "SHA256SUMS.txt"):
        assert (DIR / name).exists(), name
    lines = (DIR / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    for line in lines:
        digest, name = line.split()
        assert hashlib.sha256((DIR / name).read_bytes()).hexdigest() == digest, name


def test_one_row_per_external_point_and_values_valid():
    pts = pd.read_csv(POINTS)
    d = pd.read_csv(DIR / "habitat_crosscheck.csv", keep_default_na=False)
    assert len(d) == len(pts) == 288 and d.point_id.is_unique
    assert set(d.point_id) == set(pts.point_id)
    assert set(d.agreement) <= {"agree", "disagree", "no_independent_source"}
    # C-CAP only covers the US locations; elsewhere there is no independent habitat source
    assert set(d[d.agreement != "no_independent_source"].location_id) == US
    assert (d[~d.location_id.isin(US)].agreement == "no_independent_source").all()
    assert set(d.gsw_edge.astype(str)) <= {"True", "False", ""}
    occ = pd.to_numeric(d.gsw_occurrence, errors="coerce").dropna()
    assert occ.between(0, 100).all()
    # WorldCover column mirrors the point file exactly
    m = pts.set_index("point_id").marsh_edge
    assert (d.set_index("point_id").worldcover_marsh.astype(str) == m.reindex(d.point_id).astype(str).values).all()
    # agreement is consistent with the two habitat columns
    us = d[d.location_id.isin(US)]
    same = us.worldcover_marsh.astype(str) == us.ccap_marsh.astype(str)
    assert ((us.agreement == "agree") == same).all()
    # the global tidal-marsh map covers every location; its majority-of-land rule and its agreement are consistent
    assert set(d.tm_agreement) <= {"agree", "disagree"} and set(d.tm_marsh.astype(str)) <= {"True", "False"}
    share = pd.to_numeric(d.tm_marsh_share, errors="coerce")
    ok = share.notna()
    assert share[ok].between(0, 1).all()
    assert ((share[ok] >= 0.5) == (d.tm_marsh[ok].astype(str) == "True")).all()
    assert (d[~ok].tm_marsh.astype(str) == "False").all()
    assert ((d.tm_agreement == "agree") == (d.worldcover_marsh.astype(str) == d.tm_marsh.astype(str))).all()


def test_tidal_marsh_source_is_pinned_to_the_zenodo_record_and_its_md5s():
    import importlib.util
    spec = importlib.util.spec_from_file_location("chk", ROOT / "scripts" / "check_map_point_habitat.py")
    chk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(chk)
    assert chk.TM_RECORD == "8420753" and chk.TM_VERSION == "2.6" and chk.TM_MAJORITY == 0.5
    assert chk.TM_FILES["tidal_marsh_v2_6.zip"] == "1bab179f7506b3525d2e9a2c28e27001"
    src = (DIR / "SOURCE.md").read_text()
    assert "8420753" in src and "CC BY 4.0" in src and "Worthington" in src


TM_DIR = ROOT / "data" / "external" / "map_points_v6_1_tm_habitat"      # checks of the inventory the map uses


def test_loader_and_summary():
    assert AH.DIR == TM_DIR and AH.FLAG == "inventory_marsh"
    us_pt = pd.read_csv(TM_DIR / "habitat_crosscheck.csv").query("location_id == 'GB-1.0'").point_id.iloc[0]
    r = AH.habitat_check(us_pt)
    assert r and r["agreement"] in ("agree", "disagree") and r["summary"]
    assert isinstance(r["inventory_marsh"], bool) and isinstance(r["worldcover_marsh"], bool)
    gv_pt = pd.read_csv(TM_DIR / "habitat_crosscheck.csv").query("location_id == 'GV-1.0'").point_id.iloc[0]
    gv = AH.habitat_check(gv_pt)
    assert gv["agreement"] == "no_independent_source" and "C-CAP does not cover" in gv["summary"]
    assert AH.habitat_check("louisiana:barataria:no-such-cell") is None
    s = AH.location_agreement()
    assert len(s) == 6 and s.n_points.astype(int).sum() == 259
    gb = s.set_index("location_id").loc["GB-1.0"]
    assert int(gb.n_inventory_marsh_confirmed_by_ccap) <= int(gb.n_inventory_marsh)


# ------------------------------------------------------------------ habitat warnings (display convention)

def test_location_warnings_follow_the_declared_thresholds():
    from src.shoreline_remediation import atlas_habitat as H
    t = H.warnings_table().set_index("location_id")
    assert len(t) == 6
    for loc, w in t.iterrows():
        pairs = [H.visual_confirmation(loc), H.ccap_confirmation(loc), H.tm_confirmation(loc)]
        shares = [a / b for a, b in pairs if b]
        lo = min(shares)
        assert w.level == ("strong" if lo < H.STRONG_BELOW else "caution" if lo < H.CAUTION_BELOW else "checked")
        # the tidal-marsh map defines the map's marsh points, so it never counts as an independent check here
        assert H.tm_confirmation(loc) == (None, None)


def test_warnings_never_touch_points_or_forecasts_and_skip_louisiana_and_texas():
    from src.shoreline_remediation import atlas_habitat as H, atlas_points as AP
    assert H.location_warning("barataria") is None and H.location_warning("texas") is None
    pts = AP.load_points()
    before = pts.copy()
    for pid in pts[pts.location_id == "GV-1.0"].point_id.head(20):
        H.point_notes(pid)
    pd.testing.assert_frame_equal(before, AP.load_points())
    assert "not expert review" in H.WARNING_NOTE and "extrapolation" in H.WARNING_NOTE


def test_point_notes_report_the_visual_label_of_sampled_points():
    from src.shoreline_remediation import atlas_habitat as H
    lab = H._labels()
    r = lab.iloc[0]
    notes = H.point_notes(r.point_id)
    assert notes and H.VISUAL_LABELS[r.label] in notes[0]
