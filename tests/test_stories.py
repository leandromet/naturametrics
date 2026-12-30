"""Links to portal stories near a place. No network."""

import pytest

from naturametrics.services import stories as st

RAW = [["Perto", "/historias/a/", -3.0, -60.0, 4, ""], ["Mais perto", "/historias/b/", -3.1, -60.0, 1, ""],
       ["Terceira", "/historias/c/", -3.3, -60.0, 0, ""], ["Um rio", "/historias/rio/", -3.1, -60.0, -1, ""],
       ["Fora", "https://example.org/", -3.1, -60.0, 4, ""], ["Fora 2", "//example.org/", -3.1, -60.0, 4, ""],
       ["Um incêndio", "/historias/d/", 50.0, -119.0, 4, ""], ["Some First Nation story", "/historias/e/", 50.0, -119.0, 4, ""],
       ["quebrada"], None]


@pytest.fixture(autouse=True)
def lists(monkeypatch):
    monkeypatch.setattr(st, "_lists", {"pt": (9e12, st._clean(RAW))})


def test_two_nearest_within_reach():
    assert [s["title"] for s in st.near(-3.1, -60.0, "pt")] == ["Mais perto", "Perto"]
    assert st.near(-3.1, -60.0, "pt")[0]["url"] == "https://umaterra.com.br/historias/b/"
    assert st.near(-20.0, -45.0, "pt") == [] and st.near(-3.1, -60.0, "en") == []


def test_in_canada_no_link_names_an_indigenous_area():
    assert [s["title"] for s in st.near(50.0, -119.0, "pt")] == ["Um incêndio"]


def test_a_failure_means_no_links(monkeypatch):
    def fail(*a, **k):
        raise OSError("no network")
    monkeypatch.setattr(st.requests, "get", fail)
    monkeypatch.setattr(st, "_lists", {})
    st.load("en")
    assert st.near(-3.1, -60.0, "en") == []
