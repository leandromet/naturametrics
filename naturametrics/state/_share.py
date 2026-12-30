"""The "download image" block of the four pages (``components/share_image.py``).

A click takes the result on screen as plain values and a background task builds the PNG
(``services/share_image.py``). As with the report: one at a time per session, the pictures from
Earth Engine are kept in the kit's cache, and nothing on screen is computed again.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import reflex as rx

from ._proxy import plain

logger = logging.getLogger(__name__)


class ShareImageMixin(rx.State, mixin=True):
    """Which image, whether it is being made, and how it went."""

    share_shape: str = "phone"
    share_busy: bool = False
    share_error: str = ""
    share_result: str = ""

    def _share_page(self):
        """The page's ``services.share_image.Page``. Every root state defines it."""
        raise NotImplementedError

    def _share_map_year(self) -> int | None:
        """The land-cover year on the page's map, or ``None`` when that layer is off."""
        return None

    def _share_blocked(self) -> str:
        """The translation key of the reason there is no image now, or ""."""
        if getattr(self, "multi_mode", False) or getattr(self, "geometry_active", False):
            return "share_point_only"
        # A new point keeps the old frames until its own arrive: never the new address on old numbers.
        if self.analysis_running or self.analysis_error or not (self.has_point and self.has_result):
            return "share_waiting"
        if not self._history:
            return "share_no_cover"
        return ""

    @rx.var(cache=False)
    def share_reason(self) -> str:
        """Why the buttons are off, or "" when they are on."""
        key = self._share_blocked()
        return self.tr[key] if key else ""

    def set_share_shape(self, value: str):
        self.share_shape = "link" if value == "link" else "phone"

    def _share_request(self):
        from ..services.share_image import ShareRequest, result_url

        lang = self.language
        radius = float(self.selected_radius)
        params = {**self._address_params(), "lang": lang}
        by_year = ((plain(self._provenance) or {}).get("extra") or {}).get(
            "no_data_pct_by_radius_and_year", {}).get(f"{radius:g}", {})
        municipality = getattr(self, "point_municipio", "")
        return ShareRequest(
            lat=float(self.study_lat), lon=float(self.study_lon), radius_km=radius, lang=lang,
            link=result_url(self._share_page().path, params), history=plain(self._history),
            square=getattr(self, "buffer_shape", "circle") == "square",
            name=", ".join(x for x in (municipality, getattr(self, "point_uf", "")) if x and municipality),
            map_year=self._share_map_year(), no_data_pct=float(max(by_year.values(), default=0.0)))

    @rx.event(background=True)
    async def download_share_image(self, only_map: bool = False):
        """Build the image off the event loop and hand it to the browser."""
        async with self:
            if self.share_busy or self._share_blocked():
                return
            self.share_busy = True
            self.share_error = ""
            self.share_result = ""
            page: Any = self._share_page()
            request = self._share_request()
            kind = "map" if only_map else self.share_shape
            failed = self.tr["share_failed"]

        from ..services.share_image import build
        try:
            data, name = await asyncio.get_running_loop().run_in_executor(None, build, page, request, kind)
        except Exception:  # noqa: BLE001
            logger.exception("Share image failed")
            async with self:
                self.share_busy = False
                self.share_error = failed
            return
        async with self:
            self.share_busy = False
            self.share_result = f"{name} ({len(data) // 1024} KiB)"
        return rx.download(data=data, filename=name, mime_type="image/png")
