"""Application state.

``AppState`` is assembled from mixins, one per coherent slice, following the
pattern Yvynation arrived at (doc/02-architecture.md §4). Mixins are declared
``rx.State, mixin=True`` and carry no state of their own at class level.

**Rule:** never store ``ee.Geometry`` or ``ee.Image`` objects in state vars —
they are not serialisable. State holds GeoJSON dicts and plain values; Earth
Engine objects are rebuilt inside service functions.
"""

from __future__ import annotations

import reflex as rx

from ._address import AddressMixin
from ._analysis import AnalysisMixin
from ._conglomerado import ConglomeradoMixin
from ._export import ExportMixin
from ._gbif import GbifMixin
from ._geometry import GeometryMixin
from ._layers import LayersMixin
from ._point import PointMixin
from ._search import SearchMixin
from ._place_data import PlaceDataMixin
from ._play import PlayYearsMixin
from ._stories import StoriesMixin
from ._result_view import ResultViewMixin
from ._share import ShareImageMixin
from ._ui import UIMixin
from ._user_points import UserPointsMixin


class AppState(AddressMixin, AnalysisMixin, ConglomeradoMixin, ExportMixin, GbifMixin,
               GeometryMixin, LayersMixin, PointMixin, SearchMixin,
               PlaceDataMixin, PlayYearsMixin, ResultViewMixin, ShareImageMixin, StoriesMixin,
               UIMixin, UserPointsMixin, rx.State):
    """Root application state."""

    def _share_page(self):
        from ..services.share_image import BRAZIL
        return BRAZIL

    def _view_records(self):
        return self._chart_records()

    def _view_radius(self):
        return self._chart_radius

    def _view_square(self):
        return self.buffer_shape == "square"

    def _view_area(self):
        return self.tr["area_chosen"] if self.multi_mode or self.geometry_active else ""

    def _share_map_year(self):
        return self.mapbiomas_year if self.show_mapbiomas else None


__all__ = ["AppState"]
