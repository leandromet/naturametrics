"""Up to two stories near the place, under the result. Nothing is drawn when there is none."""

import reflex as rx


def near_stories(S) -> rx.Component:
    def link(s):
        return rx.el.li(
            rx.link(s["title"], href=s["url"], is_external=True, size="2", style={"overflowWrap": "anywhere"}),
            rx.text(" (" + s["far"] + ")", as_="span", size="1", color_scheme="gray"),
            style={"marginBottom": "0.25rem"})
    return rx.box(
        rx.cond(S.near_stories.length() > 0, rx.box(
            rx.heading(S.tr["stories_title"], size="3", as_="h2"),
            rx.el.ul(rx.foreach(S.near_stories, link),
                     style={"listStyle": "disc", "paddingLeft": "1.1rem", "margin": "0.35rem 0 0"}),
            padding=["0.6rem 0.7rem", "0.6rem 0.75rem", "0.75rem 1rem", "0.75rem 1rem"],
            border_top="1px solid var(--gray-5)", class_name="nm-stories"), rx.fragment()),
        on_mount=S.load_stories, width="100%")
