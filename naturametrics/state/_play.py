"""Play the years of the land-cover layer: one button beside the year control of each page.

The next two years are put on the map with opacity 0, so their tiles are already there when their turn
comes. It stops at the last year. With "reduce motion" on in the device nothing plays by itself: each press
moves one year. Pages say what is theirs through the five ``_play_*`` hooks in their layer mixins.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import reflex as rx

logger = logging.getLogger(__name__)

STEP_S = 1.6
#: Longer, for the year it starts from: its tiles were not loaded in advance.
FIRST_S = 3.0
AHEAD = 2

_REDUCED_JS = "window.matchMedia('(prefers-reduced-motion: reduce)').matches"


def with_next(shown: list[dict], ahead: list[list[dict]]) -> list[dict]:
    """``shown`` plus the layers of the coming years that it does not have, invisible."""
    out, ids = list(shown), {s["id"] for s in shown}
    for layers in ahead:
        for spec in layers:
            if spec["id"] not in ids:
                ids.add(spec["id"])
                out.append({**spec, "opacity": 0})
    return out


class PlayYearsMixin(rx.State, mixin=True):
    play_on: bool = False
    #: Whether the device asked for less motion (known after the first press).
    play_step_only: bool = False
    #: The year control is drawn again when this changes, so that it takes the new year.
    play_turn: int = 0

    @rx.event
    def press_play(self):
        if self.play_on:
            self.play_on = False
            self.play_turn += 1
            return None
        return rx.call_script(_REDUCED_JS, callback=type(self).play_years)

    async def _play_ready(self, years: list[int]) -> None:
        """Ask Earth Engine for the tile addresses of these years together, off the event loop."""
        async with self:
            missing = [m for y in years for m in self._play_missing(y)]
        if not missing:
            return
        loop = asyncio.get_running_loop()
        specs = await asyncio.gather(*(loop.run_in_executor(None, build) for _, build in missing),
                                     return_exceptions=True)
        async with self:
            for (key, _), spec in zip(missing, specs):
                if isinstance(spec, BaseException):
                    logger.warning("Layer %s could not be made ready: %s", key, spec)
                elif spec and spec.get("url"):
                    self._play_store(key, spec["url"])

    def _play_layers(self, year: int) -> list[dict[str, Any]]:
        """The layers of the map as they would be in ``year``."""
        now = self._play_year()
        self._play_set(year)
        layers = self._build_layers()
        self._play_set(now)
        return layers

    def _play_show(self, year: int, ahead: list[int]) -> None:
        coming = [self._play_layers(y) for y in ahead]
        self._play_set(year)
        self._refresh_layers()
        self.map_layers = with_next(self.map_layers, coming)

    @rx.event(background=True)
    async def play_years(self, reduced: bool):
        async with self:
            if self.play_on or not self._play_shown():
                return
            years, now = self._play_frames(), self._play_year()
            if len(years) < 2:
                return
            later = [y for y in years if y > now]
            self.play_step_only = bool(reduced)
            if not reduced:
                self.play_on = True
                self.play_turn += 1
            turn = self.play_turn
        if reduced:
            year = later[0] if later else years[0]
            await self._play_ready([year])
            async with self:
                self._play_show(year, [])
                self.play_turn += 1
            return

        queue = [now, *later] if later else years
        for i, year in enumerate(queue):
            ahead = queue[i + 1:i + 1 + AHEAD]
            await self._play_ready([year, *ahead])
            async with self:
                if not self.play_on or self.play_turn != turn or not self._play_shown():
                    break
                self._play_show(year, ahead)
            if ahead:
                await asyncio.gather(asyncio.sleep(FIRST_S if i == 0 else STEP_S),
                                     self._play_ready(queue[i + 1 + AHEAD:i + 2 + AHEAD]))
        async with self:
            if self.play_turn == turn:
                self.play_on = False
                self.play_turn += 1
            if not self.play_on:
                self._refresh_layers()                      # drops the years loaded in advance
