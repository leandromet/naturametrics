"""The "more about this place" block, the same on the four pages (``state/_place_data.py``)."""

from __future__ import annotations

import reflex as rx

from ..config.place_data import THEMES
from .stories import near_stories
from .result_view import _CELL, _CONFIG, _NUM

_ICONS = {"city": "building-2", "heat": "thermometer-sun", "water": "waves", "lights": "lightbulb", "drivers": "axe"}


def _table(S, theme: str) -> rx.Component:
    def cell(value, i):
        return rx.cond(i == 0, rx.el.th(value, scope="row", style={**_CELL, "textAlign": "left", "fontWeight": "400"}),
                       rx.el.td(value, style=_NUM))
    return rx.el.details(
        rx.el.summary(S.tr["see_numbers"], style={"cursor": "pointer", "fontSize": "0.85rem",
                                                  "color": "var(--jade-11)", "padding": "0.35rem 0"}),
        rx.box(
            rx.el.table(
                rx.el.caption(S.place_text[theme]["caption"], style={
                    "textAlign": "left", "fontSize": "0.8rem", "color": "var(--gray-11)", "paddingBottom": "0.25rem"}),
                rx.el.thead(rx.el.tr(rx.foreach(S.place_heads[theme], lambda h, i: rx.el.th(
                    h, scope="col", style={**_CELL, "textAlign": rx.cond(i == 0, "left", "right"),
                                           "verticalAlign": "bottom"})))),
                rx.el.tbody(rx.foreach(S.place_tables[theme], lambda r: rx.el.tr(rx.foreach(r, cell)))),
                style={"borderCollapse": "collapse", "fontSize": "0.82rem", "width": "100%"}),
            overflow_x="auto", max_height="18rem", overflow_y="auto", width="100%", tab_index=0,
            role="region", aria_label=S.tr[f"{theme}_title"]),
        style={"width": "100%"})


def _theme(S, theme: str) -> rx.Component:
    text = S.place_text[theme]
    busy = S.place_running.contains(theme)
    return rx.vstack(
        rx.hstack(rx.icon(_ICONS[theme], size=15, color="var(--jade-11)", flex_shrink="0"),
                  rx.text(S.tr[f"{theme}_title"], size="2", weight="bold"), spacing="2", align="center"),
        rx.text(S.tr[f"{theme}_desc"], size="1", color_scheme="gray"),
        rx.box(
            rx.cond(text["say"] != "", rx.text(text["say"], size="2", style={"lineHeight": "1.4"}), rx.fragment()),
            role="status", aria_live="polite", width="100%"),
        rx.cond((text["state"] == "ask") | (text["state"] == "failed"),
                rx.button(rx.cond(busy, S.tr["place_running"], S.tr["place_run"]),
                          on_click=S.run_place_theme(theme), loading=busy, disabled=busy, size="2", variant="soft",
                          color_scheme="jade", aria_label=S.tr["place_run"] + ": " + S.tr[f"{theme}_title"],
                          id=f"nm-place-{theme}"),
                rx.fragment()),
        rx.cond(text["state"] == "done", rx.fragment(
            rx.box(rx.plotly(data=getattr(S, f"place_fig_{theme}"), config=_CONFIG, width="100%"),
                   width="100%", min_width="0", aria_hidden="true"),
            _table(S, theme)), rx.fragment()),
        rx.cond(text["limits"] != "", rx.fragment(
            rx.text(text["limits"], size="1", color_scheme="gray", style={"lineHeight": "1.4"}),
            rx.text(text["source"], size="1", color_scheme="gray", style={"overflowWrap": "anywhere"})), rx.fragment()),
        spacing="2", align_items="start", min_width="0", width="100%",
        padding="0.75rem", border="1px solid var(--gray-5)", border_radius="8px")


def place_section(S, show) -> rx.Component:
    """``show``: whether one point with a result is on screen."""
    return rx.cond(show, rx.fragment(rx.vstack(
        rx.heading(S.tr["place_title"], size="3", as_="h2"),
        rx.text(S.tr["place_hint"], size="1", color_scheme="gray"),
        rx.box(*[_theme(S, t) for t in THEMES], display="grid", width="100%", gap="0.75rem", align_items="start",
               grid_template_columns=["minmax(0, 1fr)", "minmax(0, 1fr)", "repeat(2, minmax(0, 1fr))",
                                      "repeat(2, minmax(0, 1fr))"]),
        spacing="2", width="100%", align_items="stretch", id="nm-place",
        padding=["0.6rem 0.7rem", "0.6rem 0.75rem", "0.75rem 1rem", "0.75rem 1rem"],
        border_top="1px solid var(--gray-5)"), near_stories(S)), rx.fragment())
