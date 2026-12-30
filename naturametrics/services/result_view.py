"""How a land-cover result opens on screen: one sentence, simple or full classes, then and now.

Nothing is computed again. The groups, their colours, the sentence and its rules are those of the
share image (``services/share_image.py``), so the page and the image always say the same thing.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from .share_image import (
    GROUP_COLORS, GROUP_TEXT, OTHER_COLOR, Page, ShareImageError, ShareRequest, TEXT, _group_of, _pct, finding,
    sentence, shares, text_lang,
)

#: From the ground up in a stacked column. "other" and "no_data" close it.
GROUP_ORDER = ("forest", "savanna", "planted", "open", "wetland", "farm", "built", "mining", "burnt",
               "bare", "ice", "water", "other", "no_data")
NO_DATA_NAME = {"pt": "Sem dados", "en": "No data"}
NO_DATA_COLOR = "#ffffff"


def page_of(page: "Page | str") -> Page:
    """A page by its key. State passes the key: Reflex reads the code of a computed var to know what it
    depends on, and cannot follow an import inside it."""
    if not isinstance(page, str):
        return page
    if page == "ca":
        from ..canada.services.share_image import CANADA as found
    elif page == "us":
        from ..usa.services.share_image import USA as found
    elif page == "world":
        from ..world.services.share_image import WORLD as found
    else:
        from .share_image import BRAZIL as found
    return found


def group_name(group: str, lang: str) -> str:
    L = text_lang(lang)
    if group == "no_data":
        return NO_DATA_NAME[L]
    return TEXT[L]["other"] if group == "other" else GROUP_TEXT[L][group][0]


def group_color(group: str) -> str:
    return {"other": OTHER_COLOR, "no_data": NO_DATA_COLOR}.get(group) or GROUP_COLORS[group]


def _records(history: Any, radius_km: float) -> pd.DataFrame:
    df = history if isinstance(history, pd.DataFrame) else pd.DataFrame(list(history or []))
    if df.empty or "radius_km" not in df.columns:
        return pd.DataFrame()
    return df[(df["radius_km"].astype(float) - float(radius_km)).abs() < 1e-9]


def simple_history(page: Page | str, history: Any, radius_km: float) -> pd.DataFrame:
    """``year, group, area_ha``: every class falls in exactly one group, so each year keeps its total."""
    page, df = page_of(page), _records(history, radius_km)
    if df.empty:
        return pd.DataFrame(columns=["year", "group", "area_ha"])
    codes = df["class_id"].astype(int)
    groups = codes.map(_group_of(page)).fillna("other").where(~codes.isin(page.no_data), "no_data")
    return df.assign(group=groups).groupby(["year", "group"], as_index=False)["area_ha"].sum()


def _table(page: Page | str, history: Any, radius_km: float) -> pd.DataFrame:
    return shares(page_of(page), ShareRequest(0.0, 0.0, radius_km, "en", "", history))


def opening(page: Page | str, history: Any, radius_km: float, lang: str, square: bool = False,
            area: str = "") -> str:
    """The sentence of the share image, or "" when there is no land cover to tell."""
    table = _table(page, history, radius_km)
    if table.empty:
        return ""
    try:
        return sentence(finding(table), lang, square, area)
    except ShareImageError:
        return ""


def _number(value: float, lang: str) -> str:
    text = f"{value:,.0f}"
    return text.replace(",", ".") if lang == "pt" else text


def summary_rows(page: Page | str, history: Any, radius_km: float, lang: str) -> list[dict[str, str]]:
    """The groups of the last year, largest first, in the shape of the pages' own ``summary_rows``."""
    L = text_lang(lang)
    df = simple_history(page, history, radius_km)
    if df.empty:
        return []
    last = df[(df["year"] == df["year"].max()) & (df["area_ha"] > 0)].sort_values("area_ha", ascending=False)
    total = float(last["area_ha"].sum())
    return [{"name": group_name(r.group, L), "color": group_color(r.group),
             "area": f"{_number(r.area_ha, L)} ha", "pct": f"{100 * r.area_ha / total:.1f}%"}
            for r in last.itertuples()]


def _shown(table: pd.DataFrame) -> list[str]:
    first, last = table.iloc[0], table.iloc[-1]
    seen = [g for g in table.columns if max(first[g], last[g]) >= 0.05]
    return sorted(seen, key=lambda g: (g == "other", -max(first[g], last[g])))


def then_now_rows(page: Page | str, history: Any, radius_km: float, lang: str) -> list[dict[str, str]]:
    """The table under the chart: a group per row, share in the first and in the last full year, and
    the difference in points of percentage."""
    L = text_lang(lang)
    table = _table(page, history, radius_km)
    if table.empty:
        return []
    out = []
    for g in _shown(table):
        a, b = float(table[g].iloc[0]), float(table[g].iloc[-1])
        num = lambda v, sign="": (f"{v:{sign}.1f}".replace(".", ",") if L == "pt" else f"{v:{sign}.1f}")  # noqa: E731
        diff = round(round(b, 1) - round(a, 1), 1) + 0.0
        out.append({"name": group_name(g, L), "color": group_color(g), "then": num(a) + "%", "now": num(b) + "%",
                    "diff": num(diff, "+") if diff else num(0.0)})
    return out


def years(page: Page | str, history: Any, radius_km: float) -> tuple[str, str]:
    table = _table(page, history, radius_km)
    return ("", "") if table.empty else (str(table.index[0]), str(table.index[-1]))


def simple_figure(page: Page | str, history: Any, radius_km: float, lang: str, normalise: bool = False):
    """The history chart in the simple groups."""
    import plotly.graph_objects as go

    from ..components.charts import _style

    L = text_lang(lang)
    df = simple_history(page, history, radius_km)
    fig = go.Figure()
    if df.empty:
        fig.add_annotation(text=NO_DATA_NAME[L], showarrow=False, font=dict(size=13, color="#666"))
        return _style(fig, radius_km, L, normalise)
    wide = df.pivot_table(index="year", columns="group", values="area_ha", aggfunc="sum", fill_value=0.0).sort_index()
    if normalise:
        wide = 100.0 * wide.div(wide.sum(axis=1), axis=0)
    unit = "%" if normalise else "ha"
    for g in GROUP_ORDER:
        if g not in wide.columns or not wide[g].any():
            continue
        name = group_name(g, L)
        fig.add_bar(x=[int(y) for y in wide.index], y=[float(v) for v in wide[g]], name=name,
                    marker=dict(color=group_color(g), line=dict(width=0.5, color="rgba(0,0,0,0.35)"),
                                pattern=dict(shape="/", fgcolor="#777777") if g == "no_data" else None),
                    hovertemplate=f"<b>{name}</b><br>%{{x}}<br>%{{y:,.1f}} {unit}<extra></extra>")
    return _style(fig, radius_km, L, normalise)


def then_now_figure(page: Page | str, history: Any, radius_km: float, lang: str):
    """One line per group with two dots: hollow for the first year, full for the last."""
    import plotly.graph_objects as go

    L = text_lang(lang)
    table = _table(page, history, radius_km)
    fig = go.Figure()
    if table.empty:
        return fig
    groups = _shown(table)[::-1]                            # plotly draws the first row at the bottom
    y0, y1 = str(table.index[0]), str(table.index[-1])
    a = [float(table[g].iloc[0]) for g in groups]
    b = [float(table[g].iloc[-1]) for g in groups]
    names = [group_name(g, L) for g in groups]
    for name, u, v in zip(names, a, b):
        fig.add_scatter(x=[u, v], y=[name, name], mode="lines", line=dict(color="#555555", width=3),
                        showlegend=False, hoverinfo="skip")
    hover = "<b>%{y}</b><br>{y}: %{x:.1f}%<extra></extra>"
    fig.add_scatter(x=a, y=names, mode="markers", name=y0, hovertemplate=hover.replace("{y}:", f"{y0}:"),
                    marker=dict(size=15, color="#ffffff", line=dict(color="#222222", width=2)))
    if y1 != y0:
        fig.add_scatter(x=b, y=names, mode="markers", name=y1, hovertemplate=hover.replace("{y}:", f"{y1}:"),
                        marker=dict(size=11, color="#222222", line=dict(color="#222222", width=1)))
    top = max(a + b)
    fig.update_layout(
        template="plotly_white", height=74 + 30 * len(groups), margin=dict(l=8, r=12, t=30, b=28),
        legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=12)),
        xaxis=dict(range=[-0.03 * top, 1.06 * top], ticksuffix="%", fixedrange=True, zeroline=False,
                   gridcolor="rgba(0,0,0,0.08)", tickfont=dict(size=11)),
        yaxis=dict(automargin=True, fixedrange=True, showgrid=False, tickfont=dict(size=12)),
        dragmode=False, plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        separators=",." if L == "pt" else ".,")
    return fig


