"""What makes the four headers fit every screen from 360 px.

A phone's bar has no room for the app's name, the countries' names and the flags. There the name is
hidden (the address and the icon say it), a country is its two-letter code, and the buttons are
narrower, never under the 24 px a finger needs. Up to 1280 px the actions (download, help, cite, AI)
are icons, and the subtitle waits for 1536 px: with every word on, the last buttons left the screen.
"""

from __future__ import annotations

import reflex as rx

#: Below 992 px / from 992 px.
PHONE = ["inline", "inline", "inline", "none"]
WIDE = ["none", "none", "none", "inline"]
#: Words beside the icons of the actions, and the subtitle.
ACTION_TEXT = ["none", "none", "none", "none", "block"]
SUBTITLE = ["none", "none", "none", "none", "none", "block"]
NAME_DISPLAY = ["none", "none", "block", "block"]

#: The subtitle is the one thing that may be cut short.
SHRINK = {"min_width": "0", "white_space": "nowrap", "overflow": "hidden", "text_overflow": "ellipsis"}

STYLE = {"& > .rt-Flex:last-child": {"flexShrink": "0"},          # the actions keep their width
         "@media (max-width: 767px)": {
    "gap": "4px",
    "& .rt-Button": {"paddingLeft": "5px", "paddingRight": "5px", "minWidth": "24px"},
    "& .rt-HStack, & .rt-Flex": {"gap": "4px"},
    "& .rt-SegmentedControlItemLabel": {"paddingLeft": "6px", "paddingRight": "6px"},
}}


def country_code(code: str) -> rx.Component:
    """``CA`` for "Canada" on a phone; the button's ``aria-label`` keeps the whole name."""
    return rx.text(code, display=PHONE, aria_hidden="true")


def language(flag: str, code: str) -> rx.Component:
    return rx.el.span(rx.box(flag + " ", as_="span", display=WIDE), code)
