"""The address bar as the share link, on the four pages (state/_address.py)."""
import json
import re
from types import SimpleNamespace

import pytest

from naturametrics.canada.state import CanadaState
from naturametrics.config.settings import BUFFER_RADII_KM
from naturametrics.services import ifn
from naturametrics.state import AppState
from naturametrics.state._address import parse_radius
from naturametrics.usa.state import USState
from naturametrics.world.state import WorldState

PLACES = {AppState: (-15.6, -56.1), CanadaState: (49.9, -119.5), USState: (39.76, -121.6),
          WorldState: (-3.1, -60.0)}
PAGES = pytest.mark.parametrize("cls", list(PLACES), ids=lambda c: c.__name__)


def _open(cls, monkeypatch, state=None, **params):
    """The page's on_load with these parameters in the address; the state and what it returned."""
    state = state if state is not None else cls(_reflex_internal_init=True)
    monkeypatch.setattr(cls, "router", SimpleNamespace(page=SimpleNamespace(params=params)))
    return state, _call(state, "adopt_url_params")


def _call(state, name, *args):
    return getattr(type(state), name).fn(state, *args)


def _written(events):
    """The parameters the last address event writes, or None when no event writes the address."""
    events = events if isinstance(events, (list, tuple)) else [events]
    found = [m for m in (re.search(r"g=(\{.*?\}),d=", str(e.args[0][1]).replace('\\"', '"'))
                         for e in events if getattr(e, "args", None)) if m]
    return json.loads(found[-1][1]) if found else None


@PAGES
def test_a_link_opens_the_place_and_keeps_the_card_closed(cls, monkeypatch):
    lat, lon = PLACES[cls]
    s, events = _open(cls, monkeypatch, lat=str(lat), lon=str(lon), r="5", lang="pt")
    assert s.has_point and (s.study_lat, s.study_lon) == (lat, lon)
    assert s.selected_radius == 5.0 and s.language == "pt"
    assert not s.show_quickstart
    assert _written(events) == {"lat": f"{lat:g}", "lon": f"{lon:g}", "r": "5", "lang": "pt"}
    _call(s, "reset_quickstart")                     # the help button still opens it
    assert s.show_quickstart


@PAGES
@pytest.mark.parametrize("params", [
    {}, {"lat": "95", "lon": "0"}, {"lat": "x", "lon": "1"}, {"lat": "nan", "lon": "1"}, {"lat": "10"},
    {"lat": "1", "lon": "999", "r": "5"},
])
def test_bad_values_leave_the_page_as_it_was(cls, monkeypatch, params):
    fresh = cls(_reflex_internal_init=True)
    s, events = _open(cls, monkeypatch, **params)
    assert not s.has_point and s.point_error == "" and s.show_quickstart
    assert s.selected_radius == fresh.selected_radius
    assert _written(events) == {}


@PAGES
def test_the_radius_goes_to_the_address(cls, monkeypatch):
    lat, lon = PLACES[cls]
    s, _ = _open(cls, monkeypatch, lat=str(lat), lon=str(lon), lang="en")
    assert _written(_call(s, "set_selected_radius", "2 km"))["r"] == "2"


@PAGES
def test_clearing_or_refusing_a_point_clears_the_address(cls, monkeypatch):
    lat, lon = PLACES[cls]
    s, _ = _open(cls, monkeypatch, lat=str(lat), lon=str(lon), lang="en")
    assert _written(_call(s, "clear_study_point")) == {"lang": "en"}


@PAGES
def test_the_language_is_written_only_once_it_is_settled(cls, monkeypatch):
    """Without ``?lang=`` the detection reads the address: a default written there would win."""
    lat, lon = PLACES[cls]
    s, events = _open(cls, monkeypatch, lat=str(lat), lon=str(lon))
    assert "lang" not in _written(events)
    assert _written(_call(s, "apply_detected_language", "pt"))["lang"] == "pt"
    assert _written(_call(s, "set_language", "en"))["lang"] == "en"


@PAGES
def test_a_point_kept_from_before_is_written_back(cls, monkeypatch):
    lat, lon = PLACES[cls]
    s, _ = _open(cls, monkeypatch, lat=str(lat), lon=str(lon), lang="en")
    s, events = _open(cls, monkeypatch, state=s)
    assert _written(events)["lat"] == f"{lat:g}"


def test_only_radii_on_offer_are_read():
    assert parse_radius("5") == 5.0 and parse_radius(str(BUFFER_RADII_KM[0])) == BUFFER_RADII_KM[0]
    assert all(parse_radius(v) is None for v in (None, "", "x", "7.3", "nan", "-5"))


def test_an_inventory_plot_is_in_the_link_and_opens_from_it(monkeypatch):
    row = ifn._load_points()[0]
    s, events = _open(AppState, monkeypatch, ifn=row["conglomerado"], r="1")
    assert s.point_conglomerado == row["conglomerado"] and s.selected_radius == 1.0
    out = _written(events)
    assert out["ifn"] == row["conglomerado"] and "lat" in out and not s.show_quickstart
    # another click is no longer that plot
    assert "ifn" not in _written(_call(s, "set_study_point", -15.6, -56.1))


def test_a_selection_of_plots_writes_no_place(monkeypatch):
    s, _ = _open(AppState, monkeypatch, lat="-15.6", lon="-56.1", lang="pt")
    assert _written(_call(s, "toggle_multi_mode", True)) == {"lang": "pt"}
    assert _written(_call(s, "set_selected_radius", "5 km")) == {"lang": "pt"}
    assert _written(_call(s, "toggle_multi_mode", False))["lat"] == "-15.6"


def test_a_link_leaves_the_selection_mode(monkeypatch):
    s = AppState(_reflex_internal_init=True)
    _call(s, "toggle_multi_mode", True)
    s, events = _open(AppState, monkeypatch, state=s, lat="-15.6", lon="-56.1")
    assert s.has_point and not s.multi_mode and _written(events)["lat"] == "-15.6"


def test_a_drawn_region_takes_the_point_out_of_the_address(monkeypatch):
    s, _ = _open(AppState, monkeypatch, lat="-15.6", lon="-56.1", lang="pt")
    s.wkt_text = "POLYGON((-56.1 -15.6, -56.0 -15.6, -56.0 -15.5, -56.1 -15.5, -56.1 -15.6))"
    events = _call(s, "submit_wkt")
    assert s.has_geometry and _written(events) == {"lang": "pt"}


@pytest.mark.parametrize("page", ["pages.index:index", "usa.pages.index:usa_index",
                                  "canada.pages.index:canada_index", "world.pages.index:world_index"])
def test_every_page_carries_the_place_and_offers_the_link(page):
    import importlib
    mod, fn = page.split(":")
    text = str(getattr(importlib.import_module(f"naturametrics.{mod}"), fn)().render())
    assert text.count("window.__umaPlace=true") == 1
    assert "data-uma-copy" in text
