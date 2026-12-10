"""V8.2 WP05: multi-site workspace."""
import json

import pytest
from streamlit.testing.v1 import AppTest

from src.shoreline_remediation import multisite as M

CSV = "site_id,lat,lon,habitat,label\nA,29.43598,-89.83912,,Cell A\nB,51.5,-0.1,rocky,London\n"


def test_parse_ok_and_aliases():
    r = M.parse_sites_csv("id,latitude,longitude\nx,10,20\n")
    assert r.ok and r.sites == [{"site_id": "x", "lat": 10.0, "lon": 20.0, "habitat": None, "label": None}]


def test_row_level_errors_keep_valid_rows():
    r = M.parse_sites_csv("site_id,lat,lon\na,1,2\nb,99,2\na,3,4\n,5,6\nc,x,1\nd,5,6\n")
    assert [s["site_id"] for s in r.sites] == ["a", "d"]
    rows = {e["row"]: e["message"] for e in r.errors}
    assert set(rows) == {2, 3, 4, 5} and "outside" in rows[2] and "duplicate" in rows[3]


@pytest.mark.parametrize("text,frag", [("", "empty"), ("a,b\n1,2\n", "missing required"), ("site_id,lat,lon\n", "no data rows")])
def test_file_level_errors(text, frag):
    r = M.parse_sites_csv(text)
    assert r.sites == [] and frag in r.errors[0]["message"] and r.errors[0]["row"] == 0


def test_cap_rejects_whole_file():
    text = "site_id,lat,lon\n" + "".join(f"s{i},10,{i % 100}\n" for i in range(M.MAX_SITES + 1))
    r = M.parse_sites_csv(text)
    assert r.sites == [] and "limit" in r.errors[0]["message"]
    ok = M.parse_sites_csv("site_id,lat,lon\n" + "".join(f"s{i},10,{i % 100}\n" for i in range(M.MAX_SITES)))
    assert len(ok.sites) == M.MAX_SITES
    with pytest.raises(ValueError):
        M.compare_sites([{"site_id": "x", "lat": 1, "lon": 1}] * (M.MAX_SITES + 1))


def test_oversize_bytes():
    assert "larger" in M.parse_sites_csv(b"x" * (M.MAX_CSV_BYTES + 1)).errors[0]["message"]


def test_group_round_trip_and_refusals():
    sites = M.parse_sites_csv(CSV).sites
    text = M.group_to_json("my group", sites)
    assert json.loads(text)["schema_version"] == M.SCHEMA_VERSION
    name, back = M.group_from_json(text)
    assert name == "my group" and back == sites
    with pytest.raises(ValueError):
        M.group_from_json("not json")
    bad = json.loads(text); bad["schema_version"] = 99
    with pytest.raises(ValueError, match="schema_version"):
        M.group_from_json(json.dumps(bad))
    with pytest.raises(ValueError):
        M.group_to_json("  ", sites)


def test_comparison_missingness_no_risk_no_rank_input_order():
    sites = M.parse_sites_csv(CSV).sites
    df = M.compare_sites(sites)
    assert list(df.site_id) == ["A", "B"]
    cols = " ".join(df.columns).lower()
    assert "risk" not in cols and "rank" not in cols and "score" not in cols
    a, b = df.iloc[0], df.iloc[1]
    assert a.attributes_missing < b.attributes_missing
    assert b.fetch_mean_m is None or b.fetch_mean_m != b.fetch_mean_m       # missing stays missing (None/NaN), not 0
    assert b.matched_map_point is None or b.matched_map_point != b.matched_map_point
    assert a.edge_loss_v1_applicability == "validated_in_scope" and b.edge_loss_v1_applicability == "abstain"
    assert "Elevation" in b.missing_attributes


def test_batch_export_profile_only_and_engine_bound():
    sites = M.parse_sites_csv(CSV).sites
    b = M.batch_assessment(sites, run_engine=False)
    assert b["n_engine_runs"] == 0 and all(not e["engine"]["engine_run"] for e in b["sites"])
    js = json.loads(M.batch_to_json(b))
    assert js["sites"][1]["profile"]["n_missing"] > 10
    csv_text = M.batch_to_csv(b)
    assert "engine_run" in csv_text and "risk" not in csv_text.lower().split("\n")[0]
    b2 = M.batch_assessment(sites, run_engine=True)
    assert b2["n_engine_runs"] == 1
    assert b2["sites"][0]["engine"]["engine_run"] and b2["sites"][0]["engine"]["scope_tier"]
    assert not b2["sites"][1]["engine"]["engine_run"] and "not run" in b2["sites"][1]["engine"]["engine_note"]


def _render():
    from src.shoreline_remediation import ui_multisite
    ui_multisite.render_multisite()


def test_render_empty_then_import_and_clear():
    at = AppTest.from_function(_render, default_timeout=60).run()
    assert not at.exception
    assert any("No sites yet" in i.value for i in at.info)
    at.text_area(key="ms_text").set_value(CSV)
    at.button(key="ms_import").click().run()
    assert not at.exception
    assert len(at.session_state["ms_sites"]) == 2
    assert len(at.dataframe) >= 1 and len([e for e in at.expander if "unavailable" in e.label]) == 2
    at.button(key="ms_clear").click().run()
    assert at.session_state["ms_sites"] == []


def test_render_reports_row_errors_and_saves_group():
    at = AppTest.from_function(_render, default_timeout=60).run()
    at.text_area(key="ms_text").set_value("site_id,lat,lon\na,1,2\nb,200,2\n")
    at.button(key="ms_import").click().run()
    assert not at.exception
    assert any("Row 2" in e.value for e in at.error)
    assert len(at.session_state["ms_sites"]) == 1
    at.text_input(key="ms_group_name").set_value("g1")
    at.button(key="ms_group_save").click().run()
    assert "g1" in at.session_state["ms_groups"]
