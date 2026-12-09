"""V7.0-4: endpoints stay separate; Pareto/MCDA only on explicit request with explicit weights; refusals instead of guesses."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.shoreline_remediation import multi_endpoint as me  # noqa: E402

DIR = {"retreat_m": "min", "veg_cover": "max"}


def opt(i, retreat, veg, cat="hypothetical"):
    return {"option_id": i, "values": {"retreat_m": retreat, "veg_cover": veg},
            "categories": {"retreat_m": cat, "veg_cover": cat}}


def test_pareto_set_is_unordered_and_correct():
    out = me.nondominated([opt("a", 1.0, 0.5), opt("b", 2.0, 0.4), opt("c", 0.5, 0.3)], DIR)
    assert out["option_ids"] == ["a", "c"] and out["dominated"] == {"b": ["a"]}
    assert "Unordered" in out["note"]


def test_weights_have_no_default_and_are_echoed():
    opts = [opt("a", 1.0, 0.5), opt("b", 2.0, 0.4)]
    with pytest.raises(me.ComparisonRefused, match="no defaults"):
        me.weighted_score(opts, {}, DIR)
    out = me.weighted_score(opts, {"retreat_m": 1, "veg_cover": 1}, DIR)
    assert out["scores"]["a"] == pytest.approx(1.0) and out["scores"]["b"] == pytest.approx(0.0)
    assert "display convention" in out["note"] and "retreat_m" in out["note"]


@pytest.mark.parametrize("options, msg", [
    ([opt("a", 1.0, 0.5, "validated"), opt("b", 2.0, 0.4, "hypothetical")], "mixes estimate categories"),
    ([opt("a", 1.0, 0.5), opt("b", None, 0.4)], "no finite value"),
    ([opt("a", 1.0, 0.5)], "fewer than two"),
    ([opt("a", 1.0, 0.5), opt("a", 2.0, 0.4)], "unique option_id"),
])
def test_refuses_instead_of_guessing(options, msg):
    with pytest.raises(me.ComparisonRefused, match=msg):
        me.nondominated(options, DIR)


def test_direction_required_for_every_endpoint():
    with pytest.raises(me.ComparisonRefused, match="direction"):
        me.nondominated([opt("a", 1, 1), opt("b", 2, 2)], {"retreat_m": "lower"})


def test_not_wired_into_the_authoritative_engine_or_dashboard():
    src = Path(__file__).resolve().parents[1] / "src" / "shoreline_remediation"
    users = [p.name for p in src.glob("*.py") if p.name != "multi_endpoint.py" and "multi_endpoint" in p.read_text(encoding="utf-8-sig")]
    assert users == []
