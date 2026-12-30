"""The "more about this place" block of the four pages: one button per theme, nothing on a click."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import plotly.graph_objects as go
import reflex as rx

from ..config.place_data import MIN_RADIUS_KM, THEMES
from ..services import place_view as pv
from ._proxy import plain

logger = logging.getLogger(__name__)


class PlaceDataMixin(rx.State, mixin=True):
    #: theme → the answer of ``services.place_data.fetch`` with the area it is for ("key").
    _place_data: dict[str, dict[str, Any]] = {}
    place_running: list[str] = []
    _place_failed: dict[str, str] = {}

    def _place_key(self) -> str:
        """The area on screen. An answer for another one is never shown."""
        return f"{self.study_lat:.6f},{self.study_lon:.6f},{self.selected_radius:g},{self._view_square()}"

    def _place_result(self, theme: str) -> dict[str, Any]:
        found = self._place_data.get(theme) or {}
        return found if found.get("key") == self._place_key() else {}

    def _place_results(self) -> list[dict[str, Any]]:
        """Answers for the area on screen, as plain values, for the spreadsheet and the report."""
        return [plain(r) for r in (self._place_result(t) for t in THEMES) if r]

    @rx.event(background=True)
    async def run_place_theme(self, theme: str):
        async with self:
            if theme not in THEMES or theme in self.place_running or not self.has_point:
                return
            lat, lon, radius = float(self.study_lat), float(self.study_lon), float(self.selected_radius)
            square, page, key = self._view_square(), self._page_key(), self._place_key()
            self._place_failed = {k: v for k, v in self._place_failed.items() if k != theme}
            if radius < MIN_RADIUS_KM[theme]:
                return                                      # the block already says which radius to choose
            self.place_running = [*self.place_running, theme]

        from ..services.place_data import fetch
        failed, result = "", {}
        try:
            result = await asyncio.get_running_loop().run_in_executor(
                None, fetch, theme, lat, lon, radius, square, page)
        except Exception:  # noqa: BLE001
            logger.exception("Place data %s failed", theme)
            failed = key
        async with self:
            self.place_running = [t for t in self.place_running if t != theme]
            if failed:
                self._place_failed = {**self._place_failed, theme: failed}
            else:
                self._place_data = {**self._place_data, theme: {**result, "key": key}}

    @rx.var(cache=True)
    def place_text(self) -> dict[str, dict[str, str]]:
        """Per theme: state ("ask", "small", "failed", "empty", "done"), sentence, source, limits."""
        out = {}
        for theme in THEMES:
            r = self._place_result(theme)
            least = MIN_RADIUS_KM[theme]
            if r:
                out[theme] = {"state": "done" if r["rows"] else "empty", "say": pv.sentence(r, self.language),
                              "source": pv.source_line(r, self.language), "limits": pv.limits(r, self.language),
                              "caption": pv.caption(r, self.language)}
            else:
                small = self.selected_radius < least
                failed = self._place_failed.get(theme) == self._place_key()
                say = (self.tr["place_too_small"].format(r=f"{least:g}") if small
                       else self.tr["place_failed"] if failed else "")
                out[theme] = {"state": "small" if small else "failed" if failed else "ask", "say": say,
                              "source": "", "limits": "", "caption": ""}
        return out

    @rx.var(cache=True)
    def place_heads(self) -> dict[str, list[str]]:
        return {t: pv.heads(r, self.language) if (r := self._place_result(t)) else [] for t in THEMES}

    @rx.var(cache=True)
    def place_tables(self) -> dict[str, list[list[str]]]:
        return {t: pv.table(r, self.language) if (r := self._place_result(t)) else [] for t in THEMES}

    def _place_figure(self, theme: str) -> go.Figure:
        r = self._place_result(theme)
        return pv.figure(r, self.language) if r else go.Figure()

    @rx.var(cache=True)
    def place_fig_city(self) -> go.Figure:
        return self._place_figure("city")

    @rx.var(cache=True)
    def place_fig_heat(self) -> go.Figure:
        return self._place_figure("heat")

    @rx.var(cache=True)
    def place_fig_water(self) -> go.Figure:
        return self._place_figure("water")

    @rx.var(cache=True)
    def place_fig_lights(self) -> go.Figure:
        return self._place_figure("lights")

    @rx.var(cache=True)
    def place_fig_drivers(self) -> go.Figure:
        return self._place_figure("drivers")
