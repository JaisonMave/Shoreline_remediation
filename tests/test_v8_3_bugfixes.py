"""V8.3 bug-fix regression tests (site_profile habitat class, locate containment, report request, multi-site, review
agreement, report ZIP). Scientific logic only; one AppTest for the multi-site stale-download fix."""
import io
import sys
import zipfile
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import assessment_report as AR  # noqa: E402
from src.shoreline_remediation import multisite as M  # noqa: E402
from src.shoreline_remediation import research_layers as RL  # noqa: E402
from src.shoreline_remediation import review_agreement as RA  # noqa: E402
from src.shoreline_remediation import site_profile as SP  # noqa: E402


# ---- B1 habitat class
@pytest.mark.parametrize("text", ["freshwater marsh", "not marsh", "brackish marsh", "Freshwater_Marsh", "non-salt marsh", "marsh"])
def test_b1_other_marsh_text_is_not_salt_marsh(text):
    assert SP._habitat_class(text, None) != "salt_marsh"


@pytest.mark.parametrize("text", ["salt marsh", "Salt_Marsh", "10A", "Saltmarsh", "spartina"])
def test_b1_explicit_salt_marsh(text):
    assert SP._habitat_class(text, None) == "salt_marsh"


def test_b1_other_classes_and_unknown():
    assert SP._habitat_class("Mangrove forest", None) == "mangrove"
    assert SP._habitat_class("sand beach", None) == "sand_beach"
    assert SP._habitat_class("rocky shore", None) == "rocky_shore"
    assert SP._habitat_class("freshwater marsh", None) == "freshwater_marsh"
    assert SP._habitat_class(None, {"marsh_edge": True}) == "salt_marsh"


def test_b1_freshwater_marsh_not_validated_in_scope():
    p = SP.build_profile(29.44436, -89.88831, "freshwater marsh")
    assert p.habitat_class == "freshwater_marsh"
    assert all(a["status"] == "abstain" for a in p.applicability.values())


# ---- B2 containment by the 2 km square
def _block_point(bid, de, dn):
    pyproj = pytest.importorskip("pyproj")
    x, y = map(int, bid.split("_"))
    t = pyproj.Transformer.from_crs(32615, 4326, always_xy=True)
    lon, lat = t.transform(x * 2000 + 1000 + de, y * 2000 + 1000 + dn)
    return lat, lon


def test_b2_locate_uses_the_square():
    d = RL.dominant_status("edge_loss_v1")
    ids = set(d.cell_2km.astype(str))
    bid = next(c for c in sorted(ids) if f"{int(c.split('_')[0]) + 1}_{c.split('_')[1]}" not in ids)
    assert RL.locate(*_block_point(bid, 0, 0), "edge_loss_v1")["mapped"] is True
    assert RL.locate(*_block_point(bid, 900, 0), "edge_loss_v1")["mapped"] is True
    r = RL.locate(*_block_point(bid, 1200, 0), "edge_loss_v1")        # inside the 1.42 km circle, outside the square
    assert r["mapped"] is False and r["status"] is None


def test_b2_block_id_matches_every_block_centroid():
    d = RL.dominant_status("edge_loss_v1")
    assert all(RL.block_id_of(r.lat, r.lon) == str(r.cell_2km) for r in d.itertuples())


# ---- B3 report request
def test_b3_bundle_built_from_spec_has_engine_inputs():
    from src.shoreline_remediation import site_evidence as se
    from src.shoreline_remediation.decision_pipeline import run_decision
    row = se.load_sites().query("cell == '8018_32612'").iloc[0].to_dict()
    items = tuple((k, None if v != v else v) for k, v in row.items() if k in
                  (*se.FEATURES, "max_oiling", "status", "esi_main", "lat", "lon", "cell", "basin", "segment", "cell_2km"))
    spec = ("site", items, "light", None, 200)
    req = AR.request_from_spec(spec)
    rep = run_decision({k: v for k, v in items if v is not None}, habitat="salt_marsh", oil="light", season=None, n_draws=200)
    b = AR.build_bundle(req, rep)
    c = b["map_and_environment"]["coordinates_from_request"]
    assert c["lat"] == pytest.approx(29.44436, abs=1e-4) and c["lon"] == pytest.approx(-89.88831, abs=1e-4)
    rp = b["assumptions"]["request_parameters"]
    assert rp["habitat"] == "salt_marsh" and rp["n_draws"] == 200 and rp["oil"] == "light"
    assert "spec" not in rp and "where" not in rp


def test_b3_request_from_scenario_spec():
    r = AR.request_from_spec(("scenario", (("shoreline_type", "sand"),), "Heavy", "medium", "summer", "sand_beach", 100))
    assert r == {"inputs": {"shoreline_type": "sand"}, "habitat": "sand_beach", "oiling_class": "Heavy", "oil": "medium",
                 "season": "summer", "n_draws": 100}


# ---- B10 zip compression
def test_b10_zip_deflated():
    b = {"k": 1}
    import unittest.mock as mock
    with mock.patch.object(AR, "to_html", return_value="<p>" + "x" * 5000 + "</p>"), \
            mock.patch.object(AR, "to_json", return_value="{}"), mock.patch.object(AR, "to_csv_tables", return_value={"a.csv": "a\n1\n"}):
        data = AR.to_zip(b)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.infolist() and all(i.compress_type == zipfile.ZIP_DEFLATED for i in z.infolist())
        assert z.getinfo("report.html").compress_size < 5000


# ---- B5/B6/B9 multisite engine
def _scat_site(habitat=None):
    from src.shoreline_remediation import site_evidence as se
    row = se.load_sites().query("cell == '8018_32612'").iloc[0]
    s = {"site_id": "s1", "lat": float(row["lat"]), "lon": float(row["lon"])}
    if habitat:
        s["habitat"] = habitat
    return s


def test_b5_b6_engine_uses_ui_draws_and_skips_other_habitat():
    from src.shoreline_remediation.ui_constants import UI_DRAWS
    e = M.batch_assessment([_scat_site("salt marsh")])["sites"][0]["engine"]
    assert e["engine_run"] and f"n_draws={UI_DRAWS}" in e["engine_note"]
    e2 = M.batch_assessment([_scat_site("freshwater marsh")])["sites"][0]["engine"]
    assert e2["engine_run"] is False and "stated habitat" in e2["engine_note"]


def test_b9_cap_counts_attempts(monkeypatch):
    calls = []

    def fake(profile):
        calls.append(1)
        return {"engine_run": False, "engine_attempted": True, "engine_note": "engine error: boom"}
    monkeypatch.setattr(M, "_engine_summary", fake)
    site = _scat_site()
    sites = [{**site, "site_id": f"s{i}"} for i in range(M.MAX_DECISION_RUNS + 5)]
    M.batch_assessment(sites)
    assert len(calls) == M.MAX_DECISION_RUNS


# ---- B7 review agreement
def _resp(rid, items, labels):
    return pd.DataFrame({"reviewer_id": rid, "chip_id": items, "primary_label": labels})


def test_b7_nan_label_is_missing_not_disagreement():
    items = ["T-1", "T-2", "T-3"]
    a, b = _resp("rA", items, ["X", "Y", "X"]), _resp("rB", items, ["X", "Y", float("nan")])
    assert RA._read(b)["primary_label"].tolist()[2] == ""
    with pytest.raises(RA.AgreementError, match="unanswered"):
        RA.compare_reviewers(a, b, items)
    r = RA.compare_reviewers(a, b, items, required_items_complete=False)
    assert r["n_items"] == 2 and r["kappa"] == pytest.approx(1.0) and r["disagreements"].empty
    assert r["missing_items"] == ["T-3"] and r["n_missing"] == 1 and "incomplete" in r["status"]


def test_b7_complete_status_unchanged():
    items = ["T-1", "T-2", "T-3"]
    r = RA.compare_reviewers(_resp("rA", items, ["X", "Y", "X"]), _resp("rB", items, ["X", "Y", "Y"]), items)
    assert r["n_missing"] == 0 and "incomplete" not in r["status"]


# ---- B4/B8 multisite UI
def _app():
    from src.shoreline_remediation import ui_multisite
    ui_multisite.render_multisite()


def test_b4_clear_and_site_change_drop_batch_result():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_app, default_timeout=120)
    at.session_state["ms_sites"] = [{"site_id": "a", "lat": 29.0, "lon": -90.0}]
    at.run()
    next(b for b in at.button if b.key == "ms_batch").click().run()
    assert at.session_state["ms_batch_result"]
    next(b for b in at.button if b.key == "ms_clear").click().run()
    assert "ms_batch_result" not in at.session_state


def test_b4_stale_result_discarded_when_sites_differ():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_app, default_timeout=120)
    at.session_state["ms_sites"] = [{"site_id": "a", "lat": 29.0, "lon": -90.0}]
    at.run()
    next(b for b in at.button if b.key == "ms_batch").click().run()
    at.session_state["ms_sites"] = [{"site_id": "b", "lat": 29.1, "lon": -90.0}]
    at.run()
    assert "ms_batch_result" not in at.session_state


def test_b8_add_one_site_with_comma_in_habitat():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_app, default_timeout=120)
    at.run()
    at.text_input(key="ms_one_id").set_value("c1")
    at.text_input(key="ms_one_lat").set_value("29.0")
    at.text_input(key="ms_one_lon").set_value("-90.0")
    at.text_input(key="ms_one_hab").set_value('salt marsh, "tidal"')
    next(b for b in at.button if b.key == "ms_one_add").click().run()
    assert not at.error
    s = at.session_state["ms_sites"]
    assert len(s) == 1 and s[0]["habitat"] == 'salt marsh, "tidal"' and s[0]["lat"] == 29.0


def test_b3_empty_spec_gives_empty_request():
    assert AR.request_from_spec(()) == {} and AR.request_from_spec(None) == {}
