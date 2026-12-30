"""Land-cover history analysis: run it, hold the result, expose it to charts."""

from __future__ import annotations

import asyncio
import functools
import logging
from typing import Any

import plotly.graph_objects as go
import reflex as rx

from ..components.charts import (
    biomass_history_figure, change_bar_figure, forest_age_histogram_figure,
    forest_age_line_figure, ibge_comparison_figure, land_cover_history_figure,
)
from ..config.settings import (
    BUFFER_MODE_DEFAULT, BUFFER_RADII_KM, GEOMETRY_REGION_RADIUS_KM,
)
from ..services.buffers import buffer_geojson
from ..services.change_mask import change_stats
from ..services.connectivity import CONNECTIVITY_COLUMNS, fragment_connectivity
from ..services.landscape_metrics import METRIC_COLUMNS, landscape_metrics
from ..services.biomass import biomass_history
from ..services.ibge_vegetation import bucket_matrix, mapbiomas_comparison
from ..services.vegetation_age import age_summary, buffer_forest_age_histogram, point_forest_age_series
from ..services.geo import CoordinateError, point
from ..services.mapbiomas_history import land_cover_history, point_pixel_series
from ..services.result_view import simple_figure, summary_rows as simple_rows

logger = logging.getLogger(__name__)


def _records_to_csv(records: list[dict[str, Any]], columns: list[str]) -> bytes:
    """One data table, straight from the same records already on screen — the
    per-table "download this one" affordance next to landscape_metrics_rows
    and connectivity_rows, for a paper's own reprocessing rather than a
    screenshot (see components/results.py's export icons)."""
    import csv
    import io

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(records)
    return buf.getvalue().encode("utf-8")


class AnalysisMixin(rx.State, mixin=True):
    """The MapBiomas history for the current study point."""

    analysis_running: bool = False
    analysis_error: str = ""
    has_result: bool = False

    selected_radius: float = 10.0
    normalise_chart: bool = False

    #: Serialised long-format result. Backend-only: it is up to ~1 300 rows and
    #: only the figure needs to cross the wire.
    _history: list[dict[str, Any]] = []
    _provenance: dict[str, Any] = {}

    #: The study point's own 30 m pixel, one row per year. Measured alongside the
    #: buffers rather than on demand at export time: it is a 0.5 s call issued in
    #: parallel with a 1 s one, so it is free in wall-clock, and it means the
    #: export never has to make the user wait for something the app could
    #: already have known.
    _pixel: list[dict[str, Any]] = []
    _pixel_provenance: dict[str, Any] = {}

    #: Token for the in-flight run. A click that lands while an older analysis is
    #: still running must not have its result overwritten by that older run
    #: (doc/06 §5b, "cancel superseded work").
    _run_token: int = 0

    buffer_overlays: dict[str, Any] = {}

    # --- forest age (services.vegetation_age, doc/10) --------------------------- #
    #: Fetched alongside the land-cover history above but kept in its own error
    #: channel: a hiccup in the age estimator must not take down the land-use
    #: chart that already succeeded, and vice versa.
    age_running: bool = False
    age_error: str = ""
    #: "Ponto" (the line chart) or a radius label (the histogram). Point mode has
    #: no meaning for a multi-selection sum, so multi mode is steered away from it
    #: — see age_tab_options.
    selected_age_radius: str = "Ponto"

    _age_point: list[dict[str, Any]] = []
    _age_point_provenance: dict[str, Any] = {}
    _age_buffers: list[dict[str, Any]] = []
    _age_buffers_provenance: dict[str, Any] = {}

    #: services.change_mask.change_stats: loss/gain/stable hectares per buffer,
    #: 2008→2024 (the Forest Code baseline). Keyed by ``f"{radius_km:g}"`` — plain
    #: JSON-safe strings, not the float itself. Single-point only for now, same
    #: as the point-age line above: no multi-selection sum yet.
    _change_stats: dict[str, dict[str, float]] = {}
    _change_provenance: dict[str, Any] = {}
    landscape_metrics_running: bool = False
    landscape_metrics_error: str = ""
    _landscape_metrics: list[dict[str, Any]] = []
    _landscape_metrics_provenance: dict[str, Any] = {}

    #: services.connectivity.fragment_connectivity — the costly true
    #: nearest-neighbour-distance proxy, run only when the user clicks its own
    #: button (never folded into the automatic fetch above; see that module's
    #: docstring for why). Single-point only: a multi-selection fan-out of a
    #: per-buffer vectorise-then-local-search is a different cost order again.
    connectivity_running: bool = False
    connectivity_error: str = ""
    _connectivity: list[dict[str, Any]] = []
    _connectivity_provenance: dict[str, Any] = {}
    #: Same reasoning as _run_token: a click on a new point must not let this
    #: button's slower fetch overwrite that newer point's state.
    _connectivity_token: int = 0

    #: services.biomass (ESA CCI Biomass_cci v6.0) — a third, independent
    #: product read alongside age/landscape-metrics, same isolation reasoning.
    biomass_running: bool = False
    biomass_error: str = ""
    _biomass: list[dict[str, Any]] = []
    _biomass_provenance: dict[str, Any] = {}

    #: services.ibge_vegetation (IBGE Vegetação 2022 x MapBiomas 2022) — a
    #: fourth, independent product read alongside age/landscape-metrics/
    #: biomass, same isolation reasoning: one dataset's hiccup must not blank
    #: results the others already produced.
    veg_compare_running: bool = False
    veg_compare_error: str = ""
    _veg_compare: list[dict[str, Any]] = []
    _veg_compare_provenance: dict[str, Any] = {}

    selected_age_view: str = "age"

    @rx.event(background=True)
    async def run_analysis(self, lat: float, lon: float):
        """Compute the land-cover history for a freshly chosen point."""
        async with self:
            self._run_token += 1
            token = self._run_token
            self.analysis_running = True
            self.analysis_error = ""
            self.has_result = False
            self.landscape_metrics_running = True
            self.landscape_metrics_error = ""
            self._landscape_metrics = []
            self._landscape_metrics_provenance = {}
            # Not re-run automatically (see fragment_connectivity's docstring
            # for why), but a stale result from the *previous* point must not
            # linger under the new one's panel — and bumping the token here
            # discards a still in-flight connectivity fetch for that old point.
            self._connectivity_token += 1
            self.connectivity_running = False
            self.connectivity_error = ""
            self._connectivity = []
            self._connectivity_provenance = {}
            self.biomass_running = True
            self.biomass_error = ""
            self._biomass = []
            self._biomass_provenance = {}
            self.veg_compare_running = True
            self.veg_compare_error = ""
            self._veg_compare = []
            self._veg_compare_provenance = {}

        loop = asyncio.get_running_loop()
        try:
            p = point(lat=lat, lon=lon)
            history_task = loop.run_in_executor(
                None, land_cover_history, p, BUFFER_RADII_KM,
                BUFFER_MODE_DEFAULT, self.buffer_shape)
            pixel_task = loop.run_in_executor(None, point_pixel_series, p)
            (df, prov), (pixel_df, pixel_prov) = await asyncio.gather(
                history_task, pixel_task)
        except CoordinateError as exc:
            async with self:
                if token == self._run_token:
                    self.analysis_running = False
                    self.analysis_error = str(exc)
            return
        except Exception as exc:  # noqa: BLE001
            logger.exception("Analysis failed")
            async with self:
                if token == self._run_token:
                    self.analysis_running = False
                    self.analysis_error = self.tr["err_earth_engine_query"].format(
                        exc=exc)
            return

        async with self:
            if token != self._run_token:
                logger.info("Discarding superseded analysis for %s", p)
                return
            self._history = df.to_dict("records")
            self._provenance = prov.to_dict()
            self._pixel = pixel_df.to_dict("records")
            self._pixel_provenance = pixel_prov.to_dict()
            self.analysis_running = False
            self.has_result = not df.empty
            if df.empty:
                self.analysis_error = self.tr["err_no_landcover"]
            self.age_running = True
            self.age_error = ""

        # Both fetch off the same buffers but are otherwise independent products
        # (services.vegetation_age vs services.landscape_metrics) with different
        # failure modes — issued together so neither waits on the other's
        # wall-clock, but resolved through separate try/excepts below so a
        # hiccup in one cannot blank a result the other already produced. This
        # matters more than it might for the age/change pair: landscape_metrics
        # has no retry ladder and makes five sequential Earth Engine round-trips
        # (services/landscape_metrics.py), so it fails more often.
        age_point_task = loop.run_in_executor(None, point_forest_age_series, p)
        age_buffer_task = loop.run_in_executor(
            None, buffer_forest_age_histogram, p, BUFFER_RADII_KM,
            BUFFER_MODE_DEFAULT, self.buffer_shape)
        # services.change_mask.change_stats — 2008→(last MapBiomas year) loss/gain per buffer,
        # shown as the small bar next to the age summary. Cheap (~1-2 s) and
        # unrelated in failure mode to the age counter above, but it lives in
        # the same panel and the same "vegetation over time" question, so it
        # shares this try/except rather than getting a third error channel.
        change_task = loop.run_in_executor(
            None, functools.partial(
                change_stats, p, BUFFER_RADII_KM,
                mode=BUFFER_MODE_DEFAULT, shape=self.buffer_shape))
        metrics_task = loop.run_in_executor(
            None, landscape_metrics, p, BUFFER_RADII_KM,
            BUFFER_MODE_DEFAULT, self.buffer_shape)
        # Same isolation again: ESA CCI Biomass is a third, unrelated product
        # (services.biomass) that must not blank the age/change or landscape-
        # metrics results just because one of its ten Earth Engine assets
        # hiccups.
        biomass_task = loop.run_in_executor(
            None, biomass_history, p, BUFFER_RADII_KM,
            BUFFER_MODE_DEFAULT, self.buffer_shape)
        # Fourth and last independent product: the IBGE x MapBiomas QC
        # comparison shares no dataset with any of the three above (it reads
        # both MapBiomas 2022 AND the IBGE vegetation asset in one combined
        # image), so it gets the same isolation.
        veg_compare_task = loop.run_in_executor(
            None, mapbiomas_comparison, p, BUFFER_RADII_KM,
            BUFFER_MODE_DEFAULT, self.buffer_shape)

        try:
            (age_df, age_prov), (age_buf_df, age_buf_prov), (change, change_prov) = \
                await asyncio.gather(age_point_task, age_buffer_task, change_task)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Forest-age analysis failed")
            async with self:
                if token == self._run_token:
                    self.age_running = False
                    self.age_error = self.tr["err_vegetation_age_failed"].format(
                        exc=exc)
        else:
            async with self:
                if token == self._run_token:
                    self._age_point = age_df.to_dict("records")
                    self._age_point_provenance = age_prov.to_dict()
                    self._age_buffers = age_buf_df.to_dict("records")
                    self._age_buffers_provenance = age_buf_prov.to_dict()
                    self._change_stats = {f"{r:g}": v for r, v in change.items()}
                    self._change_provenance = change_prov.to_dict()
                    self.age_running = False
                    if age_buf_df.empty and age_df.empty:
                        self.age_error = self.tr["err_no_vegetation_age"]

        try:
            metrics_df, _metrics_hist_df, metrics_prov = await metrics_task
        except Exception as exc:  # noqa: BLE001
            logger.exception("Landscape metrics failed")
            async with self:
                if token == self._run_token:
                    self.landscape_metrics_running = False
                    self.landscape_metrics_error = \
                        self.tr["err_landscape_metrics_failed"].format(exc=exc)
                    self._landscape_metrics = []
                    self._landscape_metrics_provenance = {}
        else:
            async with self:
                if token == self._run_token:
                    self._landscape_metrics = metrics_df.to_dict("records")
                    self._landscape_metrics_provenance = metrics_prov.to_dict()
                    self.landscape_metrics_running = False

        try:
            biomass_df, biomass_prov = await biomass_task
        except Exception as exc:  # noqa: BLE001
            logger.exception("Biomass failed")
            async with self:
                if token == self._run_token:
                    self.biomass_running = False
                    self.biomass_error = self.tr["err_biomass_failed"].format(exc=exc)
                    self._biomass = []
                    self._biomass_provenance = {}
        else:
            async with self:
                if token == self._run_token:
                    self._biomass = biomass_df.to_dict("records")
                    self._biomass_provenance = biomass_prov.to_dict()
                    self.biomass_running = False

        try:
            veg_compare_df, veg_compare_prov = await veg_compare_task
        except Exception as exc:  # noqa: BLE001
            logger.exception("IBGE vegetation comparison failed")
            async with self:
                if token == self._run_token:
                    self.veg_compare_running = False
                    self.veg_compare_error = self.tr["err_ibge_veg_failed"].format(exc=exc)
                    self._veg_compare = []
                    self._veg_compare_provenance = {}
        else:
            async with self:
                if token == self._run_token:
                    self._veg_compare = veg_compare_df.to_dict("records")
                    self._veg_compare_provenance = veg_compare_prov.to_dict()
                    self.veg_compare_running = False

        # The on-map legend's IBGE Vegetação class swatches (state._layers)
        # are scoped to the study point, same as everything above — if the
        # layer is already on, a newly chosen point must refresh them too,
        # or the legend keeps showing the previous point's classes under a
        # map that has already moved on. No-ops instantly if the layer is
        # off. Called directly (``await self...``), not chained via
        # ``type(self).x(...)``/``self.__class__.x(...)`` — that cross-mixin
        # EventSpec pattern crashed the whole backend worker here
        # ("StateProxy has no attribute run_ibge_veg_history", a real
        # AttributeError inside an already-background handler, not just a
        # graceful state error) — calling the plain instance method instead
        # sidesteps the StateProxy lookup entirely.
        async with self:
            current = token == self._run_token
            show_veg = self.show_ibge_veg
        if current and show_veg:
            await self._run_ibge_veg_history(lat, lon)

    @rx.event(background=True)
    async def run_connectivity(self):
        """Compute the costly fragment-to-fragment connectivity metric for the
        current study point — only on an explicit click of its own button
        (services.connectivity.fragment_connectivity), never as part of
        run_analysis above."""
        async with self:
            self._connectivity_token += 1
            token = self._connectivity_token
            self.connectivity_running = True
            self.connectivity_error = ""
            lat, lon, shape = self.study_lat, self.study_lon, self.buffer_shape

        loop = asyncio.get_running_loop()
        try:
            p = point(lat=lat, lon=lon)
            df, prov = await loop.run_in_executor(
                None, fragment_connectivity, p, BUFFER_RADII_KM,
                BUFFER_MODE_DEFAULT, shape)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Fragment connectivity failed")
            async with self:
                if token == self._connectivity_token:
                    self.connectivity_running = False
                    self.connectivity_error = \
                        self.tr["err_connectivity_failed"].format(exc=exc)
                    self._connectivity = []
                    self._connectivity_provenance = {}
            return

        async with self:
            if token != self._connectivity_token:
                logger.info("Discarding superseded connectivity result for %s", p)
                return
            self._connectivity = df.to_dict("records")
            self._connectivity_provenance = prov.to_dict()
            self.connectivity_running = False

    def set_selected_radius(self, value: str | list[str]):
        """Set the buffer whose history is charted.

        The annotation must cover the FULL union the trigger can emit
        (``str | list[str]``) — Reflex checks that the handler accepts every
        shape the component might send, and refuses to build the page otherwise.
        The segmented control sends the item label, e.g. "5 km".
        """
        raw = value[0] if isinstance(value, (list, tuple)) and value else value
        try:
            num = float(str(raw).split(" km")[0].strip())
            self.selected_radius = num / 2.0 if self.buffer_shape == "square" else num
        except (TypeError, ValueError):
            return
        return self._address_event()

    def toggle_normalise(self, checked: bool):
        self.normalise_chart = checked

    def set_selected_age_radius(self, value: str | list[str]):
        """"Ponto" or a radius label — see selected_age_radius."""
        raw = value[0] if isinstance(value, (list, tuple)) and value else value
        self.selected_age_radius = str(raw)

    def set_selected_age_view(self, value: str | list[str]):
        raw = value[0] if isinstance(value, (list, tuple)) and value else value
        self.selected_age_view = str(raw)

    # ---------------------------------------------------------------------- #
    # Derived
    # ---------------------------------------------------------------------- #

    def _chart_records(self) -> list[dict[str, Any]]:
        """The rows the chart and the summary read.

        One switch, used by every derived value, so the chart, the legend and the
        provenance line can never end up describing different selections.
        """
        if self.multi_mode and self.multi_view_mode == "full_area" and self._multi_bbox_history:
            return self._multi_bbox_history
        if self.multi_mode and self._multi_history:
            return self._multi_history
        return self._history

    @rx.var(cache=True)
    def _chart_radius(self) -> float:
        """The radius the chart actually reads — the outer/largest radius in
        full-area mode (there is only the one box, see services.buffers.
        full_area_bbox), the region join-key in geometry mode (there is only
        the one drawn/uploaded shape, see services.region_geometry), otherwise
        whatever the radius selector is set to."""
        if self.geometry_active:
            return GEOMETRY_REGION_RADIUS_KM
        if self.multi_mode and self.multi_view_mode == "full_area":
            return max(BUFFER_RADII_KM)
        return self.selected_radius

    @rx.var(cache=True)
    def region_mode_active(self) -> bool:
        """True whenever there is exactly one region and no radius to pick —
        multi-select's "área total" box, or a drawn/uploaded region. Both
        replace the radius selector with a single badge in results.py."""
        return self.full_area_active or self.geometry_active

    @rx.var(cache=True)
    def region_mode_label(self) -> str:
        return (self.geometry_extent_label if self.geometry_active
                else self.full_area_radius_label)

    @rx.var(cache=True)
    def history_figure(self) -> go.Figure:
        import pandas as pd

        if self.class_view == "simple":
            return simple_figure(self._page_key(), self._view_records(), self._view_radius(),
                                 self.language, self.normalise_chart)

        df = pd.DataFrame(self._chart_records())
        return land_cover_history_figure(
            df, self._chart_radius, lang=self.language,
            normalise=self.normalise_chart
        )

    @rx.var(cache=True)
    def radius_options(self) -> list[str]:
        return [self._radius_label(r) for r in BUFFER_RADII_KM]

    @rx.var(cache=True)
    def selected_radius_label(self) -> str:
        return self._radius_label(self.selected_radius)

    def _radius_label(self, r: float) -> str:
        """A buffer's on-screen label — the number is the *shown* extent, not
        necessarily the internal ``radius_km`` key: a square's side is double
        its radius (services.buffers), so the label doubles it too. What the
        number means ("square side" vs. "circle radius") is spelled out once,
        as separate caption text next to the row — see buffer_extent_caption —
        rather than repeated inside every button."""
        value = 2 * r if self.buffer_shape == "square" else r
        return f"{value:g} km"

    @rx.var(cache=True)
    def full_area_radius_label(self) -> str:
        """The one radius full-area mode reads — shown in place of the radius
        selector, which has nothing to switch between once there is only the
        single outer box (services.buffers.full_area_bbox)."""
        return self._radius_label(max(BUFFER_RADII_KM))

    @rx.var(cache=True)
    def buffer_extent_caption(self) -> str:
        """Caption shown once, next to the last (largest) radius button."""
        key = "buffer_caption_square" if self.buffer_shape == "square" else "buffer_caption_circle"
        return self.tr[key]

    @rx.var(cache=True)
    def summary_rows(self) -> list[dict[str, str]]:
        """Top classes in the latest year, for the panel beside the chart."""
        import pandas as pd

        if self.class_view == "simple":
            return simple_rows(self._page_key(), self._view_records(), self._view_radius(), self.language)

        df = pd.DataFrame(self._chart_records())
        if df.empty or "radius_km" not in df.columns:
            return []
        sub = df[df["radius_km"] == self._chart_radius]
        if sub.empty:
            return []
        latest = sub[sub["year"] == sub["year"].max()]
        total = latest["area_ha"].sum()
        rows = latest.nlargest(6, "area_ha")
        name_col = "class_pt" if self.language == "pt" else "class_en"
        return [
            {
                "name": str(r[name_col]),
                "color": str(r["color"]),
                "area": (f"{r['area_ha']:,.0f} ha" if self.language != "pt"
                         else f"{r['area_ha']:,.0f} ha".replace(",", ".")),
                "pct": f"{(r['area_ha'] / total * 100):.1f}%",
            }
            for _, r in rows.iterrows()
        ]

    def _class_rows_for_year(self, year: int) -> list[dict[str, str]]:
        """Same shape as summary_rows, but for a SPECIFIC year rather than
        whichever is latest — what the on-map legend needs (state._layers'
        map_legend.py), since the map's MapBiomas overlay can show any year
        the layer's own selector picks, not just the most recent one.
        summary_rows stays "latest year" on purpose for its own use (the
        chart-side snapshot card, which answers "what does this point look
        like today" independent of whatever the map layer happens to be
        showing) — the two questions are different, so this is a sibling,
        not a replacement.
        """
        import pandas as pd

        df = pd.DataFrame(self._chart_records())
        if df.empty or "radius_km" not in df.columns:
            return []
        sub = df[(df["radius_km"] == self._chart_radius) & (df["year"] == year)]
        if sub.empty:
            return []
        total = sub["area_ha"].sum()
        rows = sub.nlargest(6, "area_ha")
        name_col = "class_pt" if self.language == "pt" else "class_en"
        return [
            {
                "name": str(r[name_col]),
                "color": str(r["color"]),
                "pct": f"{(r['area_ha'] / total * 100):.1f}%",
            }
            for _, r in rows.iterrows()
        ]

    @rx.var(cache=True, deps=["_history", "_multi_history", "_multi_bbox_history",
                              "multi_mode", "multi_view_mode", "selected_radius",
                              "geometry_active", "mapbiomas_year", "language"],
            auto_deps=False)
    def mapbiomas_legend_classes(self) -> list[dict[str, str]]:
        """The on-map legend's MapBiomas class swatches — the year the layer
        itself is showing (LayersMixin.mapbiomas_year), not summary_rows'
        always-latest snapshot. mapbiomas_year lives on a sibling mixin,
        invisible to a static checker looking only at this class — explicit
        deps for the same reason as every other cross-mixin read in this
        app (see e.g. camposcope's ImovelMixin.disclosure)."""
        return self._class_rows_for_year(getattr(self, "mapbiomas_year", 0))

    @rx.var(cache=True, deps=["_history", "_multi_history", "_multi_bbox_history",
                              "multi_mode", "multi_view_mode", "selected_radius",
                              "geometry_active", "compare_year", "language"],
            auto_deps=False)
    def compare_year_classes(self) -> list[dict[str, str]]:
        """The "years" comparison's other side — compare_year (LayersMixin),
        same reasoning as mapbiomas_legend_classes."""
        return self._class_rows_for_year(getattr(self, "compare_year", 0))

    @rx.var(cache=True, deps=["_history", "_multi_history", "_multi_bbox_history",
                              "multi_mode", "multi_view_mode", "selected_radius",
                              "geometry_active", "language"],
            auto_deps=False)
    def mapbiomas_2022_classes(self) -> list[dict[str, str]]:
        """The "ibge" comparison's MapBiomas side — always 2022
        (config.ibge_vegetation.IBGE_COMPARE_YEAR), the one year an IBGE
        2022 snapshot can honestly be checked against, regardless of
        whichever year the plain MapBiomas layer happens to be on."""
        return self._class_rows_for_year(2022)

    @rx.var(cache=True)
    def provenance_line(self) -> str:
        full_area = (self.multi_mode and self.multi_view_mode == "full_area"
                     and self._multi_bbox_history)
        multi = self.multi_mode and self._multi_history
        if full_area:
            p = self._multi_bbox_provenance
        elif multi:
            p = self._multi_provenance
        else:
            p = self._provenance
        if not p:
            return ""
        degraded = self.tr["provenance_degraded"] if p.get("degraded") else ""
        # The overlap warning belongs here rather than in a tooltip: it is the
        # one thing that makes a sum over sampling units easy to misread. The
        # full-area caveat is the mirror image — no overlap, but it covers
        # land outside any individual buffer too.
        note = ""
        if full_area:
            n = len(self.multi_points)
            note = self.tr["provenance_full_area_one" if n == 1
                            else "provenance_full_area_many"].format(n=n)
        elif multi:
            n = len(self.multi_points)
            note = self.tr["provenance_summed_one" if n == 1
                            else "provenance_summed_many"].format(n=n)
        return (
            f"MapBiomas {p.get('extra', {}).get('collection', '')} · "
            f"{len(p.get('bands', []))} {self.tr['years_unit']} · {p.get('scale_m')} m · "
            f"{p.get('reducer')}{degraded}{note}"
        )

    # --- forest age ----------------------------------------------------- #

    def _age_buffer_records(self) -> list[dict[str, Any]]:
        """Same switch as _chart_records, for the age histogram."""
        if (self.multi_mode and self.multi_view_mode == "full_area"
                and self._multi_bbox_age_history):
            return self._multi_bbox_age_history
        if self.multi_mode and self._multi_age_history:
            return self._multi_age_history
        return self._age_buffers

    @rx.var(cache=True)
    def age_has_result(self) -> bool:
        return bool(self._age_point) or bool(self._age_buffers) or bool(self._multi_age_history)

    def _landscape_metrics_records(self) -> list[dict[str, Any]]:
        """Same switch as _chart_records/_age_buffer_records, for the
        landscape-metrics table."""
        if (self.multi_mode and self.multi_view_mode == "full_area"
                and self._multi_bbox_landscape_metrics):
            return self._multi_bbox_landscape_metrics
        if self.multi_mode and self._multi_landscape_metrics:
            return self._multi_landscape_metrics
        return self._landscape_metrics

    @rx.var(cache=True)
    def landscape_metrics_has_result(self) -> bool:
        return bool(self._landscape_metrics_records())

    @rx.var(cache=True)
    def landscape_metrics_busy(self) -> bool:
        if self.multi_mode and self.multi_view_mode == "full_area":
            return self.multi_bbox_landscape_busy
        if self.multi_mode:
            return self.multi_busy
        return self.landscape_metrics_running

    def download_landscape_metrics_csv(self):
        """The raw numeric records behind landscape_metrics_rows, not the
        display-formatted strings (percent signs, thousands separators) —
        a paper reprocessing this wants floats, not "10,5%"."""
        records = self._landscape_metrics_records()
        if not records:
            return None
        return rx.download(
            data=_records_to_csv(records, METRIC_COLUMNS),
            filename="naturametrics_metricas_paisagem.csv", mime_type="text/csv")

    @rx.var(cache=True)
    def landscape_metrics_rows(self) -> list[dict[str, str]]:
        rows = []
        for record in self._landscape_metrics_records():
            rows.append({
                "buffer": self._radius_label(float(record["radius_km"])),
                "area": f'{record["area_ha"]:,.1f}',
                "patches": f'{record["patches"]:,.0f}',
                "patch_density": f'{record["patch_density"]:.2f}',
                "largest": f'{record["largest_patch_pct"]:.1f}%',
                "edge": f'{record["edge_density"]:.1f}',
                # Effective mesh size — a fragmentation/connectivity proxy
                # (services.landscape_metrics.METRIC_COLUMNS docstring), always
                # available (unlike the true nearest-neighbour distance,
                # which is costly enough to sit behind its own button — see
                # connectivity_rows below).
                "meff": f'{record["meff_ha"]:,.1f}',
                "shannon": f'{record["shannon"]:.2f}',
                "simpson": f'{record["simpson"]:.2f}',
                "evenness": f'{record["simpson_evenness"]:.2f}',
            })
        return rows

    @rx.var(cache=True)
    def landscape_metrics_provenance_line(self) -> str:
        """Its own line — services.landscape_metrics has a different dataset
        year/reducer than the land-cover history (provenance_line above), so
        showing that one here would describe the wrong computation."""
        full_area = (self.multi_mode and self.multi_view_mode == "full_area"
                     and self._multi_bbox_landscape_metrics)
        multi = self.multi_mode and self._multi_landscape_metrics
        if full_area:
            p = self._multi_bbox_landscape_provenance
        elif multi:
            p = self._multi_landscape_provenance
        else:
            p = self._landscape_metrics_provenance
        if not p:
            return ""
        degraded = self.tr["provenance_degraded"] if p.get("degraded") else ""
        note = ""
        if full_area:
            n = len(self.multi_points)
            note = self.tr["provenance_full_area_one" if n == 1
                            else "provenance_full_area_many"].format(n=n)
        elif multi:
            n = len(self.multi_points)
            note = self.tr["provenance_summed_one" if n == 1
                            else "provenance_summed_many"].format(n=n)
        return (
            f"MapBiomas {p.get('extra', {}).get('year', '')} · {p.get('scale_m')} m · "
            f"{p.get('reducer')}{degraded}{note}"
        )

    # --- fragment connectivity (services.connectivity, on-demand) ------- #

    @rx.var(cache=True)
    def connectivity_available(self) -> bool:
        """Gates the button itself, not just its result — fragment_connectivity
        reads a radius-based buffer around one point (services.buffers), which
        neither a multi-selection sum nor a drawn/uploaded region has."""
        return not self.multi_mode and not self.geometry_active

    @rx.var(cache=True)
    def connectivity_has_result(self) -> bool:
        return bool(self._connectivity)

    @rx.var(cache=True)
    def connectivity_rows(self) -> list[dict[str, str]]:
        rows = []
        for record in self._connectivity:
            enn_mean = record.get("enn_mean_m")
            enn_median = record.get("enn_median_m")
            rows.append({
                "buffer": self._radius_label(float(record["radius_km"])),
                "n_fragments": f'{record["n_fragments"]:,.0f}',
                "enn_mean": f'{enn_mean:,.0f}' if enn_mean is not None else "—",
                "enn_median": f'{enn_median:,.0f}' if enn_median is not None else "—",
            })
        return rows

    @rx.var(cache=True)
    def connectivity_provenance_line(self) -> str:
        """Its own line — services.connectivity has a different reducer
        (vectorise + local nearest-neighbour, not a raster reduceRegions) from
        every other provenance line on this page."""
        p = self._connectivity_provenance
        if not p:
            return ""
        degraded = self.tr["provenance_degraded"] if p.get("degraded") else ""
        return (
            f"MapBiomas {p.get('extra', {}).get('year', '')} · {p.get('scale_m')} m · "
            f"{p.get('reducer')}{degraded}"
        )

    def download_connectivity_csv(self):
        if not self._connectivity:
            return None
        return rx.download(
            data=_records_to_csv(self._connectivity, CONNECTIVITY_COLUMNS),
            filename="naturametrics_conectividade.csv", mime_type="text/csv")

    # --- biomass (services.biomass, ESA CCI Biomass_cci v6.0) ----------- #

    def _biomass_records(self) -> list[dict[str, Any]]:
        """Same switch as _chart_records/_age_buffer_records/
        _landscape_metrics_records, for the biomass table."""
        if (self.multi_mode and self.multi_view_mode == "full_area"
                and self._multi_bbox_biomass):
            return self._multi_bbox_biomass
        if self.multi_mode and self._multi_biomass:
            return self._multi_biomass
        return self._biomass

    @rx.var(cache=True)
    def biomass_has_result(self) -> bool:
        return bool(self._biomass_records())

    @rx.var(cache=True)
    def biomass_busy(self) -> bool:
        if self.multi_mode and self.multi_view_mode == "full_area":
            return self.multi_bbox_biomass_busy
        if self.multi_mode:
            return self.multi_busy
        return self.biomass_running

    @rx.var(cache=True)
    def biomass_figure(self) -> go.Figure:
        import pandas as pd

        df = pd.DataFrame(self._biomass_records())
        # No point-level biomass series exists (services.biomass is buffer-
        # only), so "Ponto" on the age tab's radius selector falls back the
        # same way age_histogram_figure already does off it.
        return biomass_history_figure(df, self.age_effective_radius,
                                       lang=self.language)

    @rx.var(cache=True)
    def biomass_provenance_line(self) -> str:
        """Its own line — services.biomass reads a different dataset (ESA CCI,
        not MapBiomas) on a different schedule (ten snapshot years, not an
        annual series), so provenance_line above would describe the wrong
        computation entirely."""
        full_area = (self.multi_mode and self.multi_view_mode == "full_area"
                     and self._multi_bbox_biomass)
        multi = self.multi_mode and self._multi_biomass
        if full_area:
            p = self._multi_bbox_biomass_provenance
        elif multi:
            p = self._multi_biomass_provenance
        else:
            p = self._biomass_provenance
        if not p:
            return ""
        degraded = self.tr["provenance_degraded"] if p.get("degraded") else ""
        note = ""
        if full_area:
            n = len(self.multi_points)
            note = self.tr["provenance_full_area_one" if n == 1
                            else "provenance_full_area_many"].format(n=n)
        elif multi:
            n = len(self.multi_points)
            note = self.tr["provenance_summed_one" if n == 1
                            else "provenance_summed_many"].format(n=n)
        years = p.get("extra", {}).get("years") or []
        year_span = f"{years[0]}–{years[-1]}" if years else ""
        return (
            f"ESA CCI Biomass v6.0 · {year_span} · {p.get('scale_m')} m · "
            f"{p.get('reducer')}{degraded}{note}"
        )

    # --- IBGE vegetation x MapBiomas comparison (services.ibge_vegetation) - #

    def _veg_compare_records(self) -> list[dict[str, Any]]:
        """Same switch as _biomass_records, for the QC comparison."""
        if (self.multi_mode and self.multi_view_mode == "full_area"
                and self._multi_bbox_veg_compare):
            return self._multi_bbox_veg_compare
        if self.multi_mode and self._multi_veg_compare:
            return self._multi_veg_compare
        return self._veg_compare

    @rx.var(cache=True)
    def veg_compare_has_result(self) -> bool:
        return bool(self._veg_compare_records())

    @rx.var(cache=True)
    def veg_compare_busy(self) -> bool:
        if self.multi_mode and self.multi_view_mode == "full_area":
            return self.multi_bbox_veg_compare_busy
        if self.multi_mode:
            return self.multi_busy
        return self.veg_compare_running

    @rx.var(cache=True)
    def veg_compare_matrix(self) -> dict[str, Any]:
        import pandas as pd

        df = pd.DataFrame(self._veg_compare_records())
        return bucket_matrix(df, self.age_effective_radius)

    @rx.var(cache=True)
    def veg_compare_figure(self) -> go.Figure:
        return ibge_comparison_figure(self.veg_compare_matrix, lang=self.language)

    @rx.var(cache=True)
    def veg_compare_forest_label(self) -> str:
        m = self.veg_compare_matrix
        return (f"{self.tr['ibge_veg_forest_label']}: IBGE {m.get('forest_ibge', 0):.1f}% "
                f"× MapBiomas {m.get('forest_mb', 0):.1f}%")

    @rx.var(cache=True)
    def veg_compare_natural_label(self) -> str:
        m = self.veg_compare_matrix
        return (f"{self.tr['ibge_veg_natural_label']}: IBGE {m.get('natural_ibge', 0):.1f}% "
                f"× MapBiomas {m.get('natural_mb', 0):.1f}%")

    @rx.var(cache=True)
    def veg_compare_provenance_line(self) -> str:
        """Its own line — services.ibge_vegetation reads two datasets at once
        (IBGE Vegetação AND MapBiomas 2022), so neither provenance_line above
        nor biomass_provenance_line would describe this computation."""
        full_area = (self.multi_mode and self.multi_view_mode == "full_area"
                     and self._multi_bbox_veg_compare)
        multi = self.multi_mode and self._multi_veg_compare
        if full_area:
            p = self._multi_bbox_veg_compare_provenance
        elif multi:
            p = self._multi_veg_compare_provenance
        else:
            p = self._veg_compare_provenance
        if not p:
            return ""
        degraded = self.tr["provenance_degraded"] if p.get("degraded") else ""
        note = ""
        if full_area:
            n = len(self.multi_points)
            note = self.tr["provenance_full_area_one" if n == 1
                            else "provenance_full_area_many"].format(n=n)
        elif multi:
            n = len(self.multi_points)
            note = self.tr["provenance_summed_one" if n == 1
                            else "provenance_summed_many"].format(n=n)
        mb_year = p.get("extra", {}).get("mapbiomas_year", "")
        return (
            f"IBGE Vegetação 2022 × MapBiomas {mb_year} · {p.get('scale_m')} m · "
            f"{p.get('reducer')}{degraded}{note}"
        )

    @rx.var(cache=True)
    def age_tab_options(self) -> list[str]:
        """"Ponto" only makes sense for one pixel — dropped for a multi-sum."""
        radii = [self._radius_label(r) for r in BUFFER_RADII_KM]
        return radii if (self.multi_mode and self._multi_age_history) else ["Ponto"] + radii

    @rx.var(cache=True)
    def age_effective_radius(self) -> float:
        """The radius the histogram actually reads — falls back off "Ponto" in
        multi mode rather than showing nothing just because the tab never got
        switched. In full-area mode there is only the one outer box (see
        services.buffers.full_area_bbox), and in geometry mode there is only
        the one drawn/uploaded region (see services.region_geometry), so the
        radius tab is not read at all in either case."""
        if self.geometry_active:
            return GEOMETRY_REGION_RADIUS_KM
        if self.multi_mode and self.multi_view_mode == "full_area":
            return max(BUFFER_RADII_KM)
        if self.selected_age_radius != "Ponto":
            try:
                num = float(self.selected_age_radius.split(" km")[0].strip())
                return num / 2.0 if self.buffer_shape == "square" else num
            except ValueError:
                pass
        return BUFFER_RADII_KM[0]

    @rx.var(cache=True)
    def age_showing_point(self) -> bool:
        """No 30 m single-pixel point series exists for a multi-selection sum
        or a region — same exclusion as age_effective_radius."""
        return self.selected_age_radius == "Ponto" and not (
            self.geometry_active or (self.multi_mode and self._multi_age_history)
        )

    @rx.var(cache=True)
    def age_point_figure(self) -> go.Figure:
        import pandas as pd

        return forest_age_line_figure(pd.DataFrame(self._age_point),
                                       lang=self.language)

    @rx.var(cache=True)
    def age_histogram_figure(self) -> go.Figure:
        import pandas as pd

        df = pd.DataFrame(self._age_buffer_records())
        return forest_age_histogram_figure(df, self.age_effective_radius,
                                            lang=self.language)

    @rx.var(cache=True)
    def age_has_summary(self) -> bool:
        """Plain bool for rx.cond — a dict var is truthy in JS even when empty,
        so the summary panel needs its own gate rather than testing the dict."""
        return bool(self.age_summary_row)

    @rx.var(cache=True)
    def age_summary_row(self) -> dict[str, str]:
        """Headline numbers beside the histogram — doc/10 §5.1: median of dated
        vegetation and censored share, never a bare mean."""
        import pandas as pd

        df = pd.DataFrame(self._age_buffer_records())
        s = age_summary(df, self.age_effective_radius, lang=self.language)
        if not s:
            return {}
        median = s.get("median_dated_age")
        pt = self.language == "pt"

        def ha(value: float) -> str:
            text = f"{value:,.0f} ha"
            return text.replace(",", ".") if pt else text

        return {
            "total": ha(s["total_natural_area_ha"]),
            "censored_pct": f"{s['censored_pct']:.1f}%",
            "censored_area": ha(s["censored_area_ha"]),
            "median": (f"{median:.0f} {self.tr['years_unit']}"
                       if median is not None else "—"),
            "censored_label": s["censored_label"],
        }

    @rx.var(cache=True)
    def change_has_data(self) -> bool:
        """Gates the small loss/gain bar in the leftover space of the age
        summary column (results.py). Single-point only, like _change_stats
        itself: no multi-selection sum yet, and "Ponto" has no buffer to read.
        Also empty for a region — services.change_mask has no region
        equivalent, same reasoning as the multi-mode exclusion."""
        return (not self.age_showing_point and not self.multi_mode
                and not self.geometry_active and bool(self._change_stats))

    @rx.var(cache=True)
    def change_figure(self) -> go.Figure:
        key = f"{self.age_effective_radius:g}"
        row = self._change_stats.get(key, {})
        return change_bar_figure(row.get("loss_ha", 0.0), row.get("gain_ha", 0.0),
                                  lang=self.language)

    @rx.var(cache=True)
    def age_provenance_line(self) -> str:
        multi = self.multi_mode and self._multi_age_history
        p = self._multi_age_provenance if multi else self._age_buffers_provenance
        if self.age_showing_point:
            p = self._age_point_provenance
        if not p:
            return ""
        degraded = self.tr["provenance_degraded"] if p.get("degraded") else ""
        return (
            f"MapBiomas Desmatamento e Vegetação Secundária v3 · "
            f"{p.get('extra', {}).get('reference_year', '')} · {p.get('scale_m')} m · "
            f"{p.get('reducer')}{degraded}"
        )
