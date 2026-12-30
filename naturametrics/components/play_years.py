"""The year control of the land-cover layer with its play button (``state/_play.py``)."""

import reflex as rx


def year_control(S, year, first: int, last: int, on_change) -> rx.Component:
    """While it plays, the slider follows and cannot be moved; stopped, it is moved by hand."""
    label = rx.cond(S.play_on, S.tr["play_stop"], S.tr["play_years"])
    common = dict(min=first, max=last, step=1, width="100%", key=S.play_turn.to_string(), aria_label=S.tr["year_label"])
    return rx.vstack(
        rx.hstack(
            rx.icon_button(rx.cond(S.play_on, rx.icon("pause", size=16), rx.icon("play", size=16)),
                           on_click=S.press_play, variant="soft", color_scheme="green", size="2",
                           aria_label=label, title=label, class_name="nm-play", flex_shrink="0"),
            rx.box(rx.cond(S.play_on,
                           rx.slider(value=[year], disabled=True, **common),
                           rx.slider(default_value=[year], on_change=on_change, **common)), flex="1", min_width="0"),
            width="100%", align="center", spacing="3"),
        rx.cond(S.play_step_only, rx.text(S.tr["play_step_note"], size="1", color_scheme="gray"), rx.fragment()),
        spacing="1", width="100%")
