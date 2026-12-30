"""The "download image" block, the same on the four pages. It sits beside the report or the
spreadsheet in the download dialog, and shows only when there is a result."""

from __future__ import annotations

import reflex as rx


def share_image_section(S) -> rx.Component:
    """``S`` is the page's root state (it has ``state/_share.py::ShareImageMixin``)."""
    off = (S.share_reason != "") | S.share_busy
    return rx.cond(
        S.has_result,
        rx.vstack(
            rx.divider(),
            rx.text(S.tr["share_title"], size="2", weight="bold"),
            rx.text(S.tr["share_desc"], size="1", color_scheme="gray", style={"lineHeight": "1.4"}),
            rx.select.root(
                rx.select.trigger(aria_label=S.tr["share_shape_label"], width="100%"),
                rx.select.content(
                    rx.select.item(S.tr["share_shape_phone"], value="phone"),
                    rx.select.item(S.tr["share_shape_link"], value="link"),
                ),
                value=S.share_shape, on_change=S.set_share_shape, size="2",
            ),
            rx.flex(
                rx.button(
                    rx.icon("image-down", size=14), S.tr["share_button"],
                    on_click=S.download_share_image(False), disabled=off,
                    size="2", color_scheme="jade", flex="1 1 10.5rem", white_space="nowrap",
                ),
                rx.button(
                    rx.icon("map", size=14), S.tr["share_map_button"],
                    on_click=S.download_share_image(True), disabled=off,
                    size="2", variant="soft", color_scheme="jade", flex="1 1 10.5rem", white_space="nowrap",
                ),
                spacing="2", wrap="wrap", width="100%",
            ),
            rx.box(
                rx.cond(
                    S.share_busy,
                    rx.hstack(rx.spinner(size="1"), rx.text(S.tr["share_busy"], size="1"),
                              spacing="2", align="center"),
                    rx.cond(S.share_reason != "",
                            rx.text(S.share_reason, size="1", color_scheme="gray"),
                            rx.fragment()),
                ),
                role="status", aria_live="polite", width="100%",
            ),
            rx.cond(
                S.share_error != "",
                rx.callout(S.share_error, icon="triangle-alert", color_scheme="red", size="1", width="100%"),
                rx.fragment(),
            ),
            rx.cond(
                S.share_result != "",
                rx.callout(S.share_result, icon="circle-check", color_scheme="jade", size="1", width="100%",
                           style={"overflowWrap": "anywhere"}),
                rx.fragment(),
            ),
            spacing="2", align_items="start", width="100%",
        ),
        rx.fragment(),
    )
