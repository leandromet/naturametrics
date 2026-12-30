"""The opening of a result, the same on the four pages (``state/_result_view.py``)."""

from __future__ import annotations

import reflex as rx

_CONFIG = {"displayModeBar": False, "displaylogo": False, "responsive": True}
#: The resize button of the desktop drawer sits at the top right.
OPENING_PADDING = ["0.7rem 0.7rem 0", "0.7rem 0.75rem 0", "0.75rem 1rem 0", "0.75rem 10rem 0 1rem"]
_CELL = {"padding": "0.25rem 0.5rem", "borderBottom": "1px solid var(--gray-5)"}
_NUM = {**_CELL, "textAlign": "right", "fontVariantNumeric": "tabular-nums"}


def opening(S) -> rx.Component:
    """The main finding in one sentence, above everything else."""
    return rx.cond(
        (S.opening_sentence != "") & ~S.analysis_running & (S.analysis_error == ""),
        rx.el.p(S.opening_sentence, style={
            "fontSize": "1.15rem", "lineHeight": "1.4", "fontWeight": "500", "margin": "0",
            "maxWidth": "62ch", "overflowWrap": "break-word"},
            aria_live="polite", id="nm-opening"),
        rx.fragment(),
    )


def class_switch(S) -> rx.Component:
    return rx.flex(
        rx.text(S.tr["classes_label"], size="1", color_scheme="gray"),
        rx.segmented_control.root(
            rx.segmented_control.item(S.tr["classes_simple"], value="simple"),
            rx.segmented_control.item(S.tr["classes_full"], value="full"),
            value=S.class_view, on_change=S.set_class_view, size="1",
        ),
        rx.cond(S.class_view == "simple", rx.text(S.tr["classes_map_note"], size="1", color_scheme="gray"),
                rx.fragment()),
        spacing="2", align="center", wrap="wrap",
    )


def numbers(S, caption, head: list, body: rx.Component) -> rx.Component:
    """"See the numbers": a real table, closed until asked for."""
    return rx.el.details(
        rx.el.summary(S.tr["see_numbers"], style={"cursor": "pointer", "fontSize": "0.85rem",
                                                  "color": "var(--jade-11)", "padding": "0.35rem 0"}),
        rx.box(
            rx.el.table(
                rx.el.caption(caption, style={"textAlign": "left", "fontSize": "0.8rem",
                                              "color": "var(--gray-11)", "paddingBottom": "0.25rem"}),
                rx.el.thead(rx.el.tr(*[rx.el.th(h, scope="col", style=_NUM if i else {**_CELL, "textAlign": "left"})
                                       for i, h in enumerate(head)])),
                rx.el.tbody(body),
                style={"borderCollapse": "collapse", "fontSize": "0.85rem", "width": "100%", "maxWidth": "34rem"},
            ),
            overflow_x="auto", width="100%",
        ),
        style={"width": "100%"},
    )


def _row(row: rx.Var) -> rx.Component:
    return rx.el.tr(
        rx.el.th(
            rx.box(width="10px", height="10px", border_radius="2px", background=row["color"], display="inline-block",
                   margin_right="0.4rem", border="1px solid var(--gray-8)", aria_hidden="true"),
            row["name"], scope="row", style={**_CELL, "textAlign": "left", "fontWeight": "400"}),
        rx.el.td(row["then"], style=_NUM), rx.el.td(row["now"], style=_NUM), rx.el.td(row["diff"], style=_NUM))


def then_now(S) -> rx.Component:
    return rx.cond(
        (S.then_now_rows.length() > 0) & ~S.analysis_running & (S.analysis_error == ""),
        rx.vstack(
            rx.text(S.tr["then_now_title"], size="2", weight="bold"),
            rx.text(S.tr["then_now_hint"], size="1", color_scheme="gray"),
            rx.box(rx.plotly(data=S.then_now_figure, config=_CONFIG, width="100%"), width="100%", min_width="0",
                   aria_hidden="true"),
            numbers(S, S.tr["then_now_caption"],
                    [S.tr["then_now_group"], S.then_now_years[0], S.then_now_years[1], S.tr["then_now_diff"]],
                    rx.foreach(S.then_now_rows, _row)),
            spacing="1", width="100%", align_items="stretch", min_width="0", id="nm-then-now",
        ),
        rx.fragment(),
    )
