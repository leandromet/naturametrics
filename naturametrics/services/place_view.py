"""Words, table, chart, spreadsheet tabs of a result of ``services/place_data.py``. No Earth Engine here."""

from __future__ import annotations

from typing import Any, Iterable

from ..config.place_data import LST_DRIFT_YEAR
from ..report_kit.text import fmt_num
from ..translations.place_data import PLACE_EN, PLACE_PT

INK, WARM, COOL = "#222222", "#c2571a", "#2b4c9b"       # day and night; checked in tests/test_place_data.py
WATER_ALL, WATER_PART = "#0b4f8a", "#8cc6ec"
CAUSE = "#8a5a2b"

#: Column keys of each theme, with decimals. "water" takes the columns its source has.
COLUMNS: dict[str, list[tuple[str, str, int]]] = {
    "city": [("built_ha", "city_built", 0), ("built_pct", "city_pct", 1), ("people", "city_people", 0)],
    "heat": [("day", "heat_day", 1), ("day_ring", "heat_day_ring", 1), ("day_diff", "heat_day_diff", 1),
             ("night", "heat_night", 1), ("night_ring", "heat_night_ring", 1), ("night_diff", "heat_night_diff", 1)],
    "water": [("water_ha", "water_total", 1), ("all_ha", "water_all", 1), ("part_ha", "water_part", 1)],
    "lights": [("light", "lights_col", 1)],
    "drivers": [("loss_ha", "drivers_ha", 1), ("loss_pct", "drivers_pct", 1)],
}


def words(lang: str) -> dict[str, str]:
    return PLACE_PT if lang == "pt" else PLACE_EN


def _L(lang: str) -> str:
    return "pt" if lang == "pt" else "en"


def columns(res: dict) -> list[tuple[str, str, int]]:
    rows = res.get("rows") or []
    return [c for c in COLUMNS[res["theme"]] if any(c[0] in r for r in rows)]


def _n(v: Any, d: int, lang: str) -> str:
    if v is None:
        return "—"
    v = round(float(v), d) + 0.0
    return fmt_num(v, d, _L(lang))


def _ha(v: float, lang: str) -> str:
    return _n(v, 1 if abs(v) < 100 else 0, lang) + " ha"


def _people(v: float, lang: str) -> str:
    """Two or three figures: the estimate does not support more."""
    if v < 100:
        return _n(v, 0, lang)
    step = 10 ** (len(str(int(v))) - 3)
    return _n(round(v / step) * step, 0, lang)


def sentence(res: dict, lang: str) -> str:
    """The finding by plain rules; no cause claimed."""
    W, rows, theme = words(lang), res.get("rows") or [], res["theme"]
    if not rows:
        extra = W["water_skipped"].format(n=len(res["skipped"])) if res.get("skipped") else ""
        return W[f"{theme}_empty"] + extra
    a, b = rows[0], rows[-1]
    if theme == "city":
        text = W["city_say"].format(a=_ha(a["built_ha"], lang), b=_ha(b["built_ha"], lang), y0=a["year"], y1=b["year"])
        if "people" in b:
            text += W["city_say_people"].format(pa=_people(a["people"], lang), pb=_people(b["people"], lang))
        return text
    if theme == "heat":
        def part(d):
            r = round(d, 1)
            key = "heat_same" if r == 0 else "heat_warmer" if r > 0 else "heat_cooler"
            return W[key].format(d=_n(abs(r), 1, lang))
        day, night = b["day_diff"], b["night_diff"]
        if day is None and night is None:
            return ""
        key = "heat_say" if day is not None and night is not None else "heat_say_day" if day is not None else "heat_say_night"
        return W[key].format(y1=b["year"], day=part(day) if day is not None else "",
                             night=part(night) if night is not None else "")
    if theme == "water":
        text = W["water_say"].format(a=_ha(a["water_ha"], lang), b=_ha(b["water_ha"], lang), y0=a["year"], y1=b["year"])
        hi, lo = max(rows, key=lambda r: r["water_ha"]), min(rows, key=lambda r: r["water_ha"])
        if hi["water_ha"] - lo["water_ha"] >= 0.05 * hi["water_ha"] and {hi["year"], lo["year"]} != {a["year"], b["year"]}:
            text += W["water_say_peak"].format(yh=hi["year"], h=_ha(hi["water_ha"], lang), yl=lo["year"],
                                               l=_ha(lo["water_ha"], lang))
        if res.get("skipped"):
            text += W["water_skipped"].format(n=len(res["skipped"]))
        return text
    if theme == "lights":
        return W["lights_say"].format(a=_n(a["light"], 1, lang), b=_n(b["light"], 1, lang), y0=a["year"], y1=b["year"])
    total = _ha(res["total_ha"], lang)
    if a["cause"] == "unknown":
        return W["drivers_say_unknown"].format(t=total)
    return W["drivers_say"].format(t=total, p=_n(a["loss_pct"], 0, lang) + "%", c=W["cause_" + a["cause"]])


def _years(res: dict) -> str:
    if res["theme"] == "drivers":
        return "2001–2025"
    ys = [r["year"] for r in res["rows"]]
    return f"{ys[0]}–{ys[-1]}" if ys else "—"


def source_line(res: dict, lang: str) -> str:
    W = words(lang)
    return W["place_source"].format(source=W[f"{res.get('source', res['theme'])}_source"], years=_years(res),
                                    cell=W[f"{res['theme']}_cell"])


def limits(res: dict, lang: str) -> str:
    W = words(lang)
    text = W.get(f"{res.get('source', res['theme'])}_limits") or W[f"{res['theme']}_limits"]
    return f"{W['city_people_hidden']} {text}" if res.get("people_hidden") else text


def heads(res: dict, lang: str) -> list[str]:
    W = words(lang)
    return [W["drivers_cause" if res["theme"] == "drivers" else "place_h_year"], *(W[c[1]] for c in columns(res))]


def _first(res: dict, row: dict, lang: str):
    return words(lang)["cause_" + row["cause"]] if res["theme"] == "drivers" else row["year"]


def table(res: dict, lang: str) -> list[list[str]]:
    return [[str(_first(res, r, lang)), *(_n(r.get(k), d, lang) for k, _, d in columns(res))] for r in res["rows"]]


def caption(res: dict, lang: str) -> str:
    W = words(lang)
    return W["drivers_caption"] if res["theme"] == "drivers" else W["place_caption"].format(title=W[f"{res['theme']}_title"])


def figure(res: dict, lang: str):
    """One chart per theme; an empty figure when there is nothing to draw (the sentence says it)."""
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    W, rows, theme = words(lang), res.get("rows") or [], res["theme"]
    fig = go.Figure()
    height = 230
    if not rows:
        return fig
    if theme == "drivers":
        shown = rows[::-1]
        fig.add_bar(y=[W["cause_" + r["cause"]] for r in shown], x=[r["loss_ha"] for r in shown], orientation="h",
                    marker_color=CAUSE, hovertemplate="%{y}<br>%{x:,.1f} ha<extra></extra>")
        height = 60 + 32 * len(rows)
        fig.update_xaxes(title=W["drivers_ha"])
        fig.update_yaxes(automargin=True)
    else:
        x = [r["year"] for r in rows]

        def line(key, name, color, dash="solid", symbol="circle", target=None, **kw):
            (target or fig).add_scatter(x=x, y=[r.get(key) for r in rows], mode="lines+markers", name=name,
                                        line=dict(color=color, width=2, dash=dash),
                                        marker=dict(size=6, symbol=symbol, color=color),
                                        hovertemplate=f"{name}<br>%{{x}}: %{{y:,.1f}}<extra></extra>", **kw)
        if theme == "city":
            two = "people" in rows[-1]
            if two:
                fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.16,
                                    subplot_titles=[W["city_built"], W["city_people"]])
                line("built_ha", W["city_built"], INK, target=fig, row=1, col=1)
                line("people", W["city_people"], INK, target=fig, row=2, col=1)
                fig.update_annotations(font_size=12, x=0, xanchor="left")
                height = 320
            else:
                line("built_ha", W["city_built"], INK)
                fig.update_yaxes(title=W["city_built"])
            fig.update_yaxes(rangemode="tozero")
            fig.update_layout(showlegend=False)
        elif theme == "heat":
            line("day_diff", W["heat_chart_day"], WARM)
            line("night_diff", W["heat_chart_night"], COOL, dash="dash", symbol="square")
            fig.add_hline(y=0, line=dict(color="#666666", width=1))
            if x[0] < LST_DRIFT_YEAR <= x[-1]:
                fig.add_vline(x=LST_DRIFT_YEAR - 0.5, line=dict(color="#666666", width=1, dash="dot"),
                              annotation=dict(text=W["heat_drift"], font=dict(size=10), xanchor="right", yanchor="bottom", y=0))
            fig.update_yaxes(title=W["heat_axis"])
        elif theme == "water":
            parts = ([("all_ha", "water_all", WATER_ALL), ("part_ha", "water_part", WATER_PART)]
                     if "all_ha" in rows[-1] else [("water_ha", "water_total", WATER_ALL)])
            for key, name, color in parts:
                fig.add_bar(x=x, y=[r[key] for r in rows], name=W[name], marker_color=color,
                            hovertemplate=f"{W[name]}<br>%{{x}}: %{{y:,.1f}}<extra></extra>")
            fig.update_layout(barmode="stack", bargap=0.1, showlegend=len(parts) > 1)
            fig.update_yaxes(title=W["water_total"])
        else:
            line("light", W["lights_col"], INK)
            fig.update_yaxes(title="nW/cm²/sr", rangemode="tozero")
    fig.update_xaxes(fixedrange=True, showgrid=False, tickfont=dict(size=11))
    fig.update_yaxes(fixedrange=True, gridcolor="rgba(0,0,0,0.08)", tickfont=dict(size=11), title_font=dict(size=11))
    fig.update_layout(template="plotly_white", height=height, margin=dict(l=8, r=10, t=28, b=30), dragmode=False,
                      legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=11)),
                      separators=",." if _L(lang) == "pt" else ".,",
                      plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    return fig


def sheets(results: Iterable[dict], lang: str = "pt") -> list:
    """A tab with source, licence and limits of the themes that were asked for, then one tab each."""
    from . import ods

    results, W = [r for r in results or []], words(lang)
    if not results:
        return []
    about = [[W[f"{r['theme']}_title"], sentence(r, lang), source_line(r, lang), limits(r, lang), r["dataset"],
              r["scale_m"], r["radius_km"], W["yes_word" if r["square"] else "no_word"]] for r in results]
    out = [ods.Sheet("mais_fontes" if lang == "pt" else "more_sources",
                     [W["place_sheet_note"], W["place_title"], W["place_sheet_source"], W["place_sheet_limits"],
                      W["place_sheet_asset"], W["place_sheet_scale"], W["place_sheet_radius"], W["place_sheet_square"]],
                     about)]
    names = {"pt": {"city": "cidade", "heat": "calor", "water": "agua", "lights": "luzes", "drivers": "causas_perda"},
             "en": {"city": "city", "heat": "heat", "water": "water", "lights": "lights", "drivers": "loss_causes"}}
    for r in results:
        if r["rows"]:
            cols = columns(r)
            out.append(ods.Sheet(names[_L(lang)][r["theme"]], heads(r, lang),
                                 [[_first(r, row, lang), *(None if row.get(k) is None else round(row[k], 4)
                                                           for k, _, _ in cols)] for row in r["rows"]]))
    return out
