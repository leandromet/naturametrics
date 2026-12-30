"""Play the years: the coming years are loaded unseen, it stops at the end, one step when motion is reduced."""

import asyncio

import pytest

from naturametrics.state import _play
from naturametrics.state._play import PlayYearsMixin, with_next


def test_coming_years_are_added_once_and_unseen():
    now = [{"id": "base", "opacity": 1}, {"id": "y2000", "opacity": .7}]
    out = with_next(now, [[{"id": "base", "opacity": 1}, {"id": "y2001", "opacity": .7}], [{"id": "y2001", "opacity": .7}]])
    assert [(s["id"], s["opacity"]) for s in out] == [("base", 1), ("y2000", .7), ("y2001", 0)]


class Fake:
    """The page's side of the mixin, without Reflex."""
    def __init__(self, year):
        self.year, self.play_on, self.play_turn, self.play_step_only = year, False, 0, False
        self.urls, self.map_layers, self.seen = {}, [], []

    async def __aenter__(self): return self
    async def __aexit__(self, *a): return False
    def _play_shown(self): return True
    def _play_frames(self): return [2000, 2001, 2002, 2003]
    def _play_year(self): return self.year
    def _play_set(self, y): self.year = y
    def _play_missing(self, y): return [] if y in self.urls else [(y, lambda: {"url": f"u{y}"})]
    def _play_store(self, k, u): self.urls[k] = u
    def _build_layers(self): return [{"id": self.year, "url": self.urls[self.year], "opacity": .7}]
    def _refresh_layers(self): self.map_layers = self._build_layers(); self.seen.append(self.year)
    _play_ready, _play_layers, _play_show = (PlayYearsMixin.__dict__[n] for n in ("_play_ready", "_play_layers", "_play_show"))


def _run(fake, reduced, monkeypatch):
    monkeypatch.setattr(_play, "STEP_S", 0)
    monkeypatch.setattr(_play, "FIRST_S", 0)
    fn = PlayYearsMixin.__dict__["play_years"]
    asyncio.run(getattr(fn, "fn", fn)(fake, reduced))


@pytest.mark.parametrize("start,first", [(2003, 2000), (2001, 2001)])
def test_plays_to_the_end_and_stops(start, first, monkeypatch):
    f = Fake(start)
    _run(f, False, monkeypatch)
    assert f.seen[0] == first and f.year == 2003 and not f.play_on
    assert len(f.map_layers) == 1


def test_one_step_when_motion_is_reduced(monkeypatch):
    f = Fake(2001)
    _run(f, True, monkeypatch)
    assert f.year == 2002 and f.seen == [2002] and not f.play_on and f.play_step_only
