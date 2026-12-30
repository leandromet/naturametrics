"""The address bar as the share link, for the four pages (format: ``components/place_link.py``).

Each handler that changes the study point, the radius or the language returns
:meth:`AddressMixin._address_event`, which rewrites the address with ``history.replaceState``. The
router does not see that, so the page's ``on_load`` never runs because of it.

What is written: ``lat``, ``lon``, ``r`` (the radius selected in the results), ``lang``, and ``ifn``
for an inventory plot. No point, a selection of several plots, or a drawn region: no place is
written, because the link could not open that result again.
"""

from __future__ import annotations

from typing import Any, Optional

import reflex as rx

from ..components.place_link import parse_place, set_url_script
from ..config.settings import BUFFER_RADII_KM


def parse_radius(value: Any) -> Optional[float]:
    """The radius in a link, or ``None`` when it is not one the page offers."""
    try:
        r = float(value)
    except (TypeError, ValueError):
        return None
    return next((float(x) for x in BUFFER_RADII_KM if float(x) == r), None)


def frame_event(map_id: str, lat: float, lon: float, zoom: int):
    """Centre a map that may not exist yet: on a fresh load the click path's own fly-to runs before
    the Leaflet instance is there, so this waits for it and frames it once."""
    return rx.call_script(
        "(function () { var n = 0; var t = setInterval(function () {"
        f"  var el = document.getElementById('{map_id}'); var map = el && el._nmMap;"
        f"  if (map) {{ clearInterval(t); map.setView([{lat}, {lon}], {zoom}); }}"
        "  else if (++n > 100) clearInterval(t);"
        "}, 100); })()"
    )


def as_list(events: Any) -> list:
    """What a handler returned (nothing, one event or several), as a list."""
    if events is None:
        return []
    return list(events) if isinstance(events, (list, tuple)) else [events]


class AddressMixin(rx.State, mixin=True):
    """Writes the address, and remembers whether the page was opened with a place in it."""

    #: The page was reached with a usable place in the link: the quick-start card stays closed.
    opened_by_link: bool = False
    #: False from page load until the language is settled (``detect_language``). Writing ``lang``
    #: before that would put this page's default in the address, where the detection reads it first.
    _lang_settled: bool = False

    def _address_params(self) -> dict[str, Any]:
        """What the link says about the result on screen."""
        params: dict[str, Any] = {}
        if self.has_point and not getattr(self, "multi_mode", False):
            params.update(lat=self.study_lat, lon=self.study_lon, r=self.selected_radius)
            if getattr(self, "point_source", "") == "conglomerado IFN":
                params["ifn"] = self.point_conglomerado
        if self._lang_settled:
            params["lang"] = self.language
        return params

    def _address_event(self):
        return rx.call_script(set_url_script(self._address_params()))

    def _place_in_link(self) -> Optional[tuple[float, float]]:
        params = self.router.page.params or {}
        return parse_place(params.get("lat"), params.get("lon"))

    def _begin_load(self) -> None:
        """First step of every ``on_load``: the language and the radius in the link."""
        self.opened_by_link = False
        params = self.router.page.params or {}
        self.adopt_lang_param()
        self._lang_settled = params.get("lang") == self.language
        radius = parse_radius(params.get("r"))
        if radius is not None and self._place_or_name_in_link():
            self.selected_radius = radius

    def _place_or_name_in_link(self) -> bool:
        params = self.router.page.params or {}
        return self._place_in_link() is not None or bool(params.get("ifn"))

    def _open_link(self, map_id: str, zoom: int):
        """``on_load`` of a page without inventory plots: ``?lat=&lon=`` as a map click."""
        self._begin_load()
        place = self._place_in_link()
        if place is None:
            # a point kept from before this load is still on screen: the address says so
            return self._address_event()
        events = self.set_study_point(*place)
        self.opened_by_link = self.has_point
        if not self.has_point:
            return events
        return [*as_list(events), frame_event(map_id, *place, zoom)]
