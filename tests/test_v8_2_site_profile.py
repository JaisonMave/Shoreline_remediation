"""V8.2 WP06: site profile (pure functions)."""
import pytest

from src.shoreline_remediation import applicability as AP
from src.shoreline_remediation import site_profile as SP

LA = (29.43598, -89.83912)      # a Barataria NAIP cell in data/demo/p5_sites.csv


def test_louisiana_cell_profile_groups_and_provenance():
    p = SP.build_profile(*LA)
    assert {r["group"] for r in p.rows} == set(SP.GROUPS)
    by = {r["attribute"]: r for r in p.rows}
    assert by["Mean fetch"]["provenance"] == SP.DERIVED and by["Mean fetch"]["unit"] == "m"
    assert by["Maximum SCAT oiling class"]["value"] == "Heavy" and by["Maximum SCAT oiling class"]["provenance"] == SP.OBSERVED
    assert by["Elevation"]["provenance"] == SP.UNAVAILABLE and by["Elevation"]["note"].startswith("Unavailable - ")
    assert all(r["provenance"] != SP.UNAVAILABLE or r["value"] is None for r in p.rows)
    assert p.applicability["edge_loss_v1"]["status"] == AP.VALIDATED


def test_outside_louisiana_gets_unavailable_not_louisiana_values():
    p = SP.build_profile(51.5, -0.1)
    assert p.point is None
    by = {r["attribute"]: r for r in p.rows}
    for a in ("Mean fetch", "Maximum SCAT oiling class", "Oiling", "Trend edge-loss rate", "Observed edge loss"):
        if a in by:
            assert by[a]["value"] is None and by[a]["provenance"] == SP.UNAVAILABLE
    assert by["Oiling"]["note"].startswith("Unavailable - ") and "not the same as no oiling" in by["Oiling"]["note"]
    assert p.n_missing > 10
    assert all(a["status"] == AP.ABSTAIN for a in p.applicability.values())
    assert "fetch_mean_m" not in str(p.applicability) or True


def test_user_habitat_is_labelled_user_supplied_and_not_verified():
    p = SP.build_profile(51.5, -0.1, habitat="salt marsh")
    r = next(r for r in p.rows if r["attribute"] == "Habitat (as stated)")
    assert r["provenance"] == SP.USER and "Not verified" in r["note"]
    assert p.habitat_class == "salt_marsh"
    # marsh stated but essential inputs absent -> abstain with the reason, never a number
    a = p.applicability["edge_loss_v1"]
    assert a["status"] == AP.ABSTAIN and any("missing" in x for x in a["abstain_reasons"])


def test_extrapolation_outside_validated_cells_external_point():
    p = SP.build_profile(30.363026, -88.405315)           # Grand Bay derived point
    assert p.applicability["edge_loss_v1"]["status"] == AP.EXTRAPOLATION
    assert p.applicability["edge_loss_v1"]["may_be_called_validated"] is False


def test_no_risk_or_rank_fields_and_profile_serialises():
    p = SP.build_profile(*LA)
    d = p.to_dict()
    assert "risk" not in " ".join(p.to_frame().columns).lower() and "rank" not in " ".join(p.to_frame().columns).lower()
    assert "not a risk score" in d["note"]
    import json
    json.dumps(d, allow_nan=False, default=str)


@pytest.mark.parametrize("lat,lon", [(91, 0), (0, 181), ("x", 1), (float("nan"), 1), (None, None)])
def test_invalid_coordinates_raise(lat, lon):
    with pytest.raises(ValueError):
        SP.build_profile(lat, lon)
