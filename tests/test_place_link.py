"""The link format shared by the platforms (components/place_link.py)."""
import pytest

from naturametrics.components import place_link as pl


def test_place_is_read_only_when_it_is_on_earth():
    assert pl.parse_place("-3.1", "-60") == (-3.1, -60.0)
    for bad in [(None, "1"), ("a", "1"), ("91", "0"), ("0", "181"), ("nan", "0"), ("inf", "0")]:
        assert pl.parse_place(*bad) is None


def test_result_replaces_the_previous_one():
    s = pl.set_url_script({"lat": -3.1, "lon": -60.0, "r": 5.0, "lang": "pt"})
    assert '"lat": "-3.1"' in s and '"lon": "-60"' in s and '"r": "5"' in s
    assert '"ifn"' in s.split(",d=")[1]                # an old identifier goes away
    assert '"lang"' not in s.split(",d=")[1]


def test_language_stays_when_not_mentioned():
    assert '"lang"' not in pl.set_url_script({"lat": 1, "lon": 2})


def test_unknown_names_and_markup_are_refused():
    with pytest.raises(ValueError):
        pl.set_url_script({"cpf": "1"})
    assert "</script" not in pl.set_url_script({"layer": "</script>"})
