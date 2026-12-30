"""The opening of a result on the four pages: sentence, simple or full classes, then and now.

Everything is derived from the history already on screen (``services/result_view.py``).
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import reflex as rx

from ..services import result_view as rv


class ResultViewMixin(rx.State, mixin=True):
    #: "full": every class in its official colour. "simple": the groups of the share image.
    class_view: str = "full"

    def set_class_view(self, value: str | list[str]):
        raw = value[0] if isinstance(value, (list, tuple)) and value else value
        self.class_view = "simple" if raw == "simple" else "full"

    def _page_key(self) -> str:
        """The ``key`` of the page's ``services.share_image.Page``. Every root state defines it."""
        return "br"

    def _view_records(self) -> list[dict[str, Any]]:
        """The rows the history chart reads. Brazil's page has selections too, and overrides it."""
        return self._history

    def _view_radius(self) -> float:
        return self.selected_radius

    def _view_square(self) -> bool:
        return False

    def _view_area(self) -> str:
        """Words for an area that is neither a circle nor a square; "" otherwise."""
        return ""

    @rx.var(cache=True)
    def opening_sentence(self) -> str:
        return rv.opening(self._page_key(), self._view_records(), self._view_radius(), self.language,
                          self._view_square(), self._view_area())

    @rx.var(cache=True)
    def then_now_figure(self) -> go.Figure:
        return rv.then_now_figure(self._page_key(), self._view_records(), self._view_radius(), self.language)

    @rx.var(cache=True)
    def then_now_rows(self) -> list[dict[str, str]]:
        return rv.then_now_rows(self._page_key(), self._view_records(), self._view_radius(), self.language)

    @rx.var(cache=True)
    def then_now_years(self) -> list[str]:
        return list(rv.years(self._page_key(), self._view_records(), self._view_radius()))
