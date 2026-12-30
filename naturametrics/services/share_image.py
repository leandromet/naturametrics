"""The share image and the map image of a result: the Naturametrics side of ``report_kit.share``.

One PNG that a person can send in a message and that explains itself: the place, one sentence with
the main change, the map of the circle, two or three then-and-now numbers, years, source and the
address that opens the result again. The kit draws it; this module decides what it says.

* Nothing is computed again: every number comes from the land-cover history already on screen.
* The sentence follows plain rules (:func:`finding`): the group of classes whose share changed most
  between the first and the last year, and its peak when the two ends would mislead. It names no
  cause, and it is written from a table, never by a model.
* The map uses Earth Engine images only, as in the report: Sentinel-2 or Landsat behind, the page's
  own land-cover map inside the circle. Google and Esri tiles cannot be redistributed.

Each page is a :class:`Page`: how its classes group, which image it draws and how it names a place.
Brazil's is here in :data:`BRAZIL`; the others are in ``{canada,usa,world}/services/share_image.py``.
"""

from __future__ import annotations

import logging
import math
import re
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Callable, Mapping, Optional

import pandas as pd

from .. import report_kit as rk
from ..components.place_link import PARAMS, _text as link_value
from ..config import mapbiomas as mb
from ..config.citation import APP_URL as SITE
from ..report_kit import maps as kmaps
from ..report_kit import share
from ..report_kit.text import fmt_date, fmt_num, fmt_pct

logger = logging.getLogger(__name__)

BRAND = "UmaTerra · Naturametrics"
ACCENT = "#1f6b3a"

#: What a person can download: the two shapes of the kit, and the map alone.
KINDS = ("phone", "link", "map")

#: Colours of the simple groups. Any two differ for readers with normal sight and with the three
#: kinds of colour blindness (tests/test_share_image.py measures it). They are not the official
#: colours: those stay in the full map, which lists every class.
GROUP_COLORS = {
    "forest": "#083518", "savanna": "#579640", "open": "#e6d699", "wetland": "#0dc8ee",
    "farm": "#ebae02", "planted": "#804f2b", "built": "#c3208d", "water": "#003be6",
    "bare": "#aba89c", "mining": "#58186a", "burnt": "#0e0e0e", "ice": "#f7fbff",
}
OTHER_COLOR = "#e6e6e6"

#: Name of a group in a row, and the words that open the sentence.
GROUP_TEXT: dict[str, dict[str, tuple[str, str]]] = {
    "pt": {
        "forest": ("Floresta", "A floresta cobria"),
        "savanna": ("Savana", "A savana cobria"),
        "open": ("Campo e arbustos", "Campos e arbustos cobriam"),
        "wetland": ("Áreas úmidas", "As áreas úmidas cobriam"),
        "farm": ("Agropecuária", "A agropecuária cobria"),
        "planted": ("Floresta plantada", "A floresta plantada cobria"),
        "built": ("Área construída", "A área construída cobria"),
        "water": ("Água", "A água cobria"),
        "bare": ("Solo exposto e rocha", "Solo exposto e rocha cobriam"),
        "mining": ("Mineração", "A mineração cobria"),
        "burnt": ("Área queimada", "A área queimada cobria"),
        "ice": ("Gelo e neve", "Gelo e neve cobriam"),
    },
    "en": {
        "forest": ("Forest", "Forest covered"),
        "savanna": ("Savanna", "Savanna covered"),
        "open": ("Grass and shrubs", "Grass and shrubs covered"),
        "wetland": ("Wetland", "Wetland covered"),
        "farm": ("Farmland", "Farmland covered"),
        "planted": ("Planted forest", "Planted forest covered"),
        "built": ("Built-up land", "Built-up land covered"),
        "water": ("Water", "Water covered"),
        "bare": ("Bare ground and rock", "Bare ground and rock covered"),
        "mining": ("Mining", "Mining covered"),
        "burnt": ("Burnt land", "Burnt land covered"),
        "ice": ("Ice and snow", "Ice and snow covered"),
    },
}

TEXT: dict[str, dict[str, str]] = {
    "pt": {
        "circle": "deste círculo", "square": "deste quadrado",
        "circle_size": "círculo com {r} km de raio", "square_size": "quadrado com {s} km de lado",
        "changed": "{opens} {a} {area} em {y0} e {b} em {y1}.",
        "changed_high": "{opens} {a} {area} em {y0} e {b} em {y1}, com o ponto mais alto em {yp}: {p}.",
        "changed_low": "{opens} {a} {area} em {y0} e {b} em {y1}, com o ponto mais baixo em {yp}: {p}.",
        "same": "{opens} {a} {area} em {y0} e também em {y1}.",
        "same_high": "{opens} {a} {area} em {y0} e em {y1}, com o ponto mais alto em {yp}: {p}.",
        "same_low": "{opens} {a} {area} em {y0} e em {y1}, com o ponto mais baixo em {yp}: {p}.",
        "one_year": "{opens} {a} {area} em {y1}.",
        "less_than_1": "menos de 1%", "less_than_1_short": "< 1%",
        "other": "Outras classes",
        "source": "Fonte: {source}, {y0} e {y1}.",
        "source_one": "Fonte: {source}, {y1}.",
        "no_data": " Sem dados em {pct} da área.",
        "backdrop_s2": "Fundo: contém dados Copernicus Sentinel modificados ({y}).",
        "backdrop_landsat": "Fundo: Landsat, USGS/NASA ({y}).",
        "map_label": "Mapa de {y}",
        "map_title": "Cobertura da terra em {y}",
        "map_source": "Fonte: {source}, {y}. As porcentagens são da área dentro da linha branca.",
        "map_more": "Mais {n} classes, cada uma com menos de {pct}, não estão na lista.",
        "map_date": "Imagem feita em {date}. Abra o resultado: {link}",
        "file": "imagem", "file_map": "mapa",
        "S": "S", "N": "N", "E": "L", "W": "O",
    },
    "en": {
        "circle": "of this circle", "square": "of this square",
        "circle_size": "circle with a {r} km radius", "square_size": "square with {s} km sides",
        "changed": "{opens} {a} {area} in {y0} and {b} in {y1}.",
        "changed_high": "{opens} {a} {area} in {y0} and {b} in {y1}, with its highest point in {yp}: {p}.",
        "changed_low": "{opens} {a} {area} in {y0} and {b} in {y1}, with its lowest point in {yp}: {p}.",
        "same": "{opens} {a} {area} in {y0} and also in {y1}.",
        "same_high": "{opens} {a} {area} in {y0} and in {y1}, with its highest point in {yp}: {p}.",
        "same_low": "{opens} {a} {area} in {y0} and in {y1}, with its lowest point in {yp}: {p}.",
        "one_year": "{opens} {a} {area} in {y1}.",
        "less_than_1": "less than 1%", "less_than_1_short": "< 1%",
        "other": "Other classes",
        "source": "Source: {source}, {y0} and {y1}.",
        "source_one": "Source: {source}, {y1}.",
        "no_data": " No data for {pct} of the area.",
        "backdrop_s2": "Background: contains modified Copernicus Sentinel data ({y}).",
        "backdrop_landsat": "Background: Landsat, USGS/NASA ({y}).",
        "map_label": "Map of {y}",
        "map_title": "Land cover in {y}",
        "map_source": "Source: {source}, {y}. Percentages are of the area inside the white line.",
        "map_more": "{n} more classes, each under {pct}, are not listed.",
        "map_date": "Image made on {date}. Open the result: {link}",
        "file": "image", "file_map": "map",
        "S": "S", "N": "N", "E": "E", "W": "W",
    },
}

#: A change smaller than this, in points of percentage, is told as "also".
SMALL_CHANGE = 1.0
#: How far a year between the ends must pass both of them to be named.
PEAK_MARGIN = 5.0
#: Years whose mapped area is under this share of the fullest year are left out: the map did not
#: cover the whole circle yet (the Canadian crop inventory in its first years).
FULL_YEAR = 0.95


#: Seconds to wait for one picture from Earth Engine. Without the background the map still stands.
THUMB_TIMEOUT_S = 45.0


class ShareImageError(RuntimeError):
    """No image can be made; the caller words the reason."""


def text_lang(lang: str) -> str:
    return "pt" if lang == "pt" else "en"


# --------------------------------------------------------------------------- #
# Pages and requests
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Page:
    """What differs between the four pages."""

    key: str
    path: str                                               # "/canada/"
    country: Mapping[str, str]                              # {"pt": "Canadá", "en": "Canada"}; {} when ``place`` names it
    groups: Mapping[str, frozenset]                         # group → class codes
    no_data: frozenset                                      # codes that are not a land cover
    source: Mapping[str, str]                               # credit line per language
    vis: Mapping[str, Any]                                  # official palette
    label: Callable[[int, str], str]
    color: Callable[[int], str]
    image: Callable[..., Any]                               # (year, lat, lon, bbox) → ee.Image of class codes
    place: Callable[[float, float, str], str]               # (lat, lon, lang) → name, "" when unknown


@dataclass
class ShareRequest:
    """One click, as plain values taken from state."""

    lat: float
    lon: float
    radius_km: float
    lang: str
    link: str
    history: Any                                            # records: radius_km, year, class_id, area_ha
    square: bool = False
    name: str = ""                                          # used when the lookup finds none (an inventory plot)
    map_year: Optional[int] = None                          # the year on the page's map
    no_data_pct: float = 0.0


def result_url(path: str, params: Mapping[str, Any]) -> str:
    """The address ``place_link.set_url_script`` writes for these parameters, built on the server."""
    given = [(k, link_value(k, v)) for k, v in params.items() if k in PARAMS and v not in (None, "")]
    return SITE + path + ("?" + "&".join(f"{k}={v}" for k, v in given) if given else "")


# --------------------------------------------------------------------------- #
# Numbers and the sentence
# --------------------------------------------------------------------------- #

def _group_of(page: Page) -> dict[int, str]:
    return {code: g for g, codes in page.groups.items() for code in codes}


def _frame(page: Page, req: ShareRequest) -> pd.DataFrame:
    df = req.history if isinstance(req.history, pd.DataFrame) else pd.DataFrame(list(req.history or []))
    if df.empty or "radius_km" not in df.columns:
        return pd.DataFrame()
    df = df[(df["radius_km"].astype(float) - float(req.radius_km)).abs() < 1e-9]
    df = df[~df["class_id"].astype(int).isin(page.no_data)]
    if df.empty:
        return df
    total = df.groupby("year")["area_ha"].sum()
    full = total[(total > 0) & (total >= FULL_YEAR * total.max())].index
    return df[df["year"].isin(full)]


def shares(page: Page, req: ShareRequest) -> pd.DataFrame:
    """Percentage of the mapped area per year (rows) and group (columns)."""
    df = _frame(page, req)
    if df.empty:
        return pd.DataFrame()
    names = df["class_id"].astype(int).map(_group_of(page)).fillna("other")
    table = df.assign(group=names).pivot_table(
        index="year", columns="group", values="area_ha", aggfunc="sum", fill_value=0.0)
    table = 100.0 * table.div(table.sum(axis=1), axis=0)
    table.index = table.index.astype(int)
    return table.sort_index()


@dataclass
class Finding:
    group: str
    y0: int
    y1: int
    a: float
    b: float
    peak: Optional[tuple[int, float, str]] = None           # (year, value, "high" | "low")


def finding(table: pd.DataFrame) -> Finding:
    """The group whose share changed most between the first and the last year; when none moved by
    :data:`SMALL_CHANGE`, the largest group. A year in between is named when it passes both ends by
    :data:`PEAK_MARGIN`, because the ends alone would mislead."""
    y0, y1 = int(table.index[0]), int(table.index[-1])
    named = [c for c in table.columns if c != "other"]
    if not named:
        raise ShareImageError("no named class")
    first, last = table.loc[y0], table.loc[y1]
    group = max(named, key=lambda g: (abs(last[g] - first[g]), last[g]))
    if abs(last[group] - first[group]) < SMALL_CHANGE:
        group = max(named, key=lambda g: last[g])
    a, b = float(first[group]), float(last[group])
    peak = None
    middle = table[group].iloc[1:-1]
    if len(middle):
        above = float(middle.max()) - max(a, b)
        below = min(a, b) - float(middle.min())
        if max(above, below) >= PEAK_MARGIN:
            high = above >= below
            peak = ((int(middle.idxmax()), float(middle.max()), "high") if high
                    else (int(middle.idxmin()), float(middle.min()), "low"))
    return Finding(group, y0, y1, a, b, peak)


def _pct(value: float, lang: str, short: bool = False) -> str:
    if 0 < value < 1:
        return TEXT[lang]["less_than_1_short" if short else "less_than_1"]
    return fmt_pct(value, 0, "en")                          # "61%": no space, so it never breaks a line


def sentence(f: Finding, lang: str, square: bool = False, area: str = "") -> str:
    """``area``: the words for a place that is neither a circle nor a square ("of the chosen area")."""
    L = text_lang(lang)
    words = TEXT[L]
    a, b = _pct(f.a, L), _pct(f.b, L)
    if f.y0 == f.y1:
        key = "one_year"
    else:
        key = "same" if a == b else "changed"
        if f.peak:
            key += "_" + f.peak[2]
    return words[key].format(
        opens=GROUP_TEXT[L][f.group][1], a=a, b=b, area=area or words["square" if square else "circle"],
        y0=f.y0, y1=f.y1, yp=f.peak[0] if f.peak else "", p=_pct(f.peak[1], L) if f.peak else "")


def shown_groups(table: pd.DataFrame, f: Finding, limit: int = 3) -> list[str]:
    """The group of the sentence, then the largest others in either year, from 1% up."""
    size = table.loc[[f.y0, f.y1]].max()
    rest = [g for g in size.sort_values(ascending=False).index
            if g not in ("other", f.group) and size[g] >= 1.0]
    return [f.group, *rest][:limit]


# --------------------------------------------------------------------------- #
# Place
# --------------------------------------------------------------------------- #

def coordinates(lat: float, lon: float, lang: str) -> str:
    L = text_lang(lang)

    def part(v: float, pos: str, neg: str) -> str:
        number = fmt_num(abs(v), 4, L).rstrip("0").rstrip(",.")
        return f"{number}° {TEXT[L][pos if v >= 0 else neg]}"
    return f"{part(lat, 'N', 'S')}, {part(lon, 'E', 'W')}"


def _place(page: Page, req: ShareRequest) -> tuple[str, str]:
    """(title, context line). A lookup that fails leaves the coordinates, never an error."""
    L = text_lang(req.lang)
    name, country = "", page.country.get(L, "")
    try:
        name = page.place(req.lat, req.lon, L)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Share image: no place name for %s, %s: %s", req.lat, req.lon, exc)
    name = name or req.name
    where = coordinates(req.lat, req.lon, L)
    size = (TEXT[L]["square_size"].format(s=f"{2 * req.radius_km:g}") if req.square
            else TEXT[L]["circle_size"].format(r=fmt_num(req.radius_km, 1, L).removesuffix(",0").removesuffix(".0")))
    parts = [country, where if name else "", size]
    return name or where, " · ".join(p for p in parts if p)


# --------------------------------------------------------------------------- #
# Card and maps
# --------------------------------------------------------------------------- #

def _area(req: ShareRequest) -> dict:
    from .buffers import buffer_geojson
    from .geo import point
    geo = buffer_geojson(point(lat=req.lat, lon=req.lon), (float(req.radius_km),),
                         shape="square" if req.square else "circle")
    return next(f["geometry"] for f in geo["features"] if f["properties"]["role"] == "buffer")


def build_card(page: Page, req: ShareRequest) -> tuple[share.ShareCard, list[str], int]:
    """The card without its map, the groups it shows and the year of its map."""
    L = text_lang(req.lang)
    table = shares(page, req)
    if table.empty:
        raise ShareImageError("no land cover here")
    f = finding(table)
    groups = shown_groups(table, f)
    title, context = _place(page, req)
    rows = [share.ThenNow(GROUP_TEXT[L][g][0], float(table.loc[f.y0, g]), float(table.loc[f.y1, g]),
                          _pct(float(table.loc[f.y0, g]), L, True), _pct(float(table.loc[f.y1, g]), L, True),
                          GROUP_COLORS[g]) for g in groups]
    rest = [max(0.0, 100.0 - float(table.loc[y, groups].sum())) for y in (f.y0, f.y1)]
    other = share.ThenNow(TEXT[L]["other"], rest[0], rest[1], _pct(rest[0], L, True), _pct(rest[1], L, True),
                          OTHER_COLOR) if max(rest) >= 0.05 else None
    source = TEXT[L]["source" if f.y0 != f.y1 else "source_one"].format(
        source=page.source[L], y0=f.y0, y1=f.y1)
    if req.no_data_pct >= 0.5:
        source += TEXT[L]["no_data"].format(pct=_pct(req.no_data_pct, L))
    card = share.ShareCard(
        title=title, sentence=sentence(f, L, req.square), source=source, link=req.link, brand=BRAND,
        context=context, then_label=str(f.y0), now_label=str(f.y1), numbers=rows, other=other,
        map_label=TEXT[L]["map_label"].format(y=f.y1), accent=ACCENT, lang=L)
    return card, groups, f.y1


def _backdrop_year(year: int) -> int:
    return max(int(year), 2019)                             # first full year of Sentinel-2 surface data


def _credit(view, year: int, lang: str) -> str:
    km = view.longest_side_km
    if km > kmaps.IMAGERY_MAX_KM:
        return ""
    key = "backdrop_s2" if km <= kmaps.S2_MAX_KM else "backdrop_landsat"
    # Sentinel-2 holes are closed with the years on either side (report_kit.maps, ``fill``)
    return TEXT[lang][key].format(y=f"{year - 1}–{year + 1}" if key == "backdrop_s2" else year)


def _thumbnail(image, view, fmt: str, cache_key: str) -> bytes:
    """``fetch_thumbnail``, asked once more when Earth Engine is briefly unavailable."""
    try:
        return kmaps.fetch_thumbnail(image, view, fmt, cache_key=cache_key, timeout=THUMB_TIMEOUT_S)
    except urllib.error.HTTPError as exc:
        if exc.code not in (429, 500, 502, 503):
            raise
        time.sleep(1.5)
        return kmaps.fetch_thumbnail(image, view, fmt, cache_key=cache_key, timeout=THUMB_TIMEOUT_S)


def _fetch(page: Page, req: ShareRequest, area: dict, view, year: int,
           groups: Optional[list[str]]) -> tuple[Optional[bytes], bytes]:
    """(imagery or None, land cover). ``groups``: the simple colours; ``None``: the official ones."""
    bbox = view.bbox_lonlat
    backdrop_year = _backdrop_year(year)

    def imagery():
        picked = kmaps.imagery_backdrop(view, backdrop_year, fill=True)
        if picked is None:
            return None
        return _thumbnail(picked[0], view, "jpg", f"backdrop-filled:{backdrop_year}")

    def cover():
        image = page.image(year, req.lat, req.lon, bbox)
        for code in sorted(page.no_data):
            image = image.updateMask(image.neq(code))
        if groups is None:
            shown = image.visualize(**page.vis)
        else:
            codes = [(c, i) for i, g in enumerate(groups) for c in sorted(page.groups[g])]
            palette = [GROUP_COLORS[g].lstrip("#") for g in groups] + [OTHER_COLOR.lstrip("#")]
            shown = image.remap([c for c, _ in codes], [i for _, i in codes], len(groups)).visualize(
                min=0, max=len(groups), palette=palette)
        return _thumbnail(shown, view, "png", "share:{}:{}:{}".format(
            page.key, year, "full" if groups is None else ",".join(groups)))

    with ThreadPoolExecutor(max_workers=2) as pool:
        back, front = pool.submit(imagery), pool.submit(cover)
        layer = front.result()
        try:
            backdrop = back.result()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Share image: no background image: %s", exc)
            backdrop = None
    return backdrop, layer


def _composition(req: ShareRequest, area: dict, view, backdrop, layer, legend, credit) -> rk.MapComposition:
    return rk.MapComposition(
        view=view, backdrop=backdrop, overlays=[layer], clip_to=area, legend=legend,
        vectors=[rk.VectorLayer(area, stroke="#ffffff", width_pt=1.4),
                 rk.VectorLayer({"type": "Point", "coordinates": [req.lon, req.lat]},
                                stroke="#ffffff", fill="#111111", point_radius_pt=2.4)],
        attribution=credit if backdrop else "")


def _ready_ee() -> None:
    from .ee_client import get_ee
    get_ee()


def share_png(page: Page, req: ShareRequest, shape: str) -> bytes:
    """The share image. A map that cannot be fetched is said in its place; the rest stands."""
    L = text_lang(req.lang)
    card, groups, year = build_card(page, req)
    try:
        _ready_ee()
        area = _area(req)
        # the credit takes room, and which image is behind depends on the size: ask with either
        credit = TEXT[L]["backdrop_s2"].format(y="2000–2000")
        view = share.view_for([area], *share.map_box(card, shape, credit), label=card.map_label, lang=L)
        credit = _credit(view, _backdrop_year(year), L)
        backdrop, layer = _fetch(page, req, area, view, year, groups)
        card.map = _composition(req, area, view, backdrop, layer, [], credit)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Share image: no map for %s, %s: %s", req.lat, req.lon, exc)
        card.map = None
    return rk.render_share(card, shape)


#: Classes listed under the full map; smaller ones are counted in a note.
MAX_CLASSES = 18


def map_png(page: Page, req: ShareRequest, when: Optional[datetime] = None) -> bytes:
    """The map alone, in the official colours, with every class it shows."""
    L = text_lang(req.lang)
    words = TEXT[L]
    df = _frame(page, req)
    if df.empty:
        raise ShareImageError("no land cover here")
    years = sorted(int(y) for y in df["year"].unique())
    year = req.map_year if req.map_year in years else years[-1]
    areas = df[df["year"] == year].groupby("class_id")["area_ha"].sum().sort_values(ascending=False)
    pct = 100.0 * areas[areas > 0] / areas.sum()
    listed = pct.iloc[:MAX_CLASSES]

    def label(code: int, value: float) -> str:
        text = "< 0.1" if value < 0.1 else fmt_num(value, 1, "en")
        return f"{page.label(int(code), L)} ({text.replace('.', ',') if L == 'pt' else text}%)"

    title, context = _place(page, req)
    _ready_ee()
    area = _area(req)
    view = share.view_for([area], *share.MAP_IMAGE_BOX)
    backdrop, layer = _fetch(page, req, area, view, year, None)
    size = context.split(" · ")[-1]
    legend = [rk.LegendItem(page.color(int(c)), label(c, v)) for c, v in listed.items()]
    legend.append(rk.LegendItem("#ffffff", size[:1].upper() + size[1:], kind="line"))
    comp = _composition(req, area, view, backdrop, layer, legend, _credit(view, _backdrop_year(year), L))
    source = words["map_source"].format(source=page.source[L], y=year)
    if len(pct) > MAX_CLASSES:
        shown = fmt_num(max(0.1, math.ceil(10 * float(pct.iloc[MAX_CLASSES])) / 10), 1, L) + "%"
        source += " " + words["map_more"].format(n=len(pct) - MAX_CLASSES, pct=shown)
    when = when or datetime.now(timezone.utc)
    return rk.render_map_image(
        comp, words["map_title"].format(y=year), f"{title} · {context}" if context else title,
        [source, words["map_date"].format(date=fmt_date(when, L), link=req.link)],
        BRAND, L, accent=ACCENT)


def build(page: Page, req: ShareRequest, kind: str) -> tuple[bytes, str]:
    """(PNG bytes, file name) for one of :data:`KINDS`. Blocking: run it off the event loop."""
    if kind not in KINDS:
        raise ValueError(f"unknown image {kind!r}")
    data = map_png(page, req) if kind == "map" else share_png(page, req, kind)
    return data, filename(page, req, kind)


def filename(page: Page, req: ShareRequest, kind: str, when: Optional[datetime] = None) -> str:
    L = text_lang(req.lang)
    when = when or datetime.now(timezone.utc)
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", f"{req.lat:.4f}_{req.lon:.4f}".replace("-", "s"))
    word = TEXT[L]["file_map"] if kind == "map" else TEXT[L]["file"]
    size = "" if kind == "map" else "_{}x{}".format(*share.SHAPES[kind])
    return f"naturametrics_{slug}_{word}{size}_{when.strftime('%Y%m%d-%H%M')}.png"


# --------------------------------------------------------------------------- #
# Brazil
# --------------------------------------------------------------------------- #

@lru_cache(maxsize=2048)
def _municipality(lat: float, lon: float) -> str:
    import ee

    from ..config.datasets import IBGE_MUNICIPIOS
    _ready_ee()
    got = (ee.FeatureCollection(IBGE_MUNICIPIOS["asset"]).filterBounds(ee.Geometry.Point([lon, lat]))
           .first().toDictionary(["NM_MUN", "NM_UF"]).getInfo())
    return f"{got['NM_MUN']}, {got['NM_UF']}"


def _brazil_place(lat: float, lon: float, lang: str) -> str:
    return _municipality(round(lat, 5), round(lon, 5))


def _brazil_image(year: int, lat: float, lon: float, bbox):
    from .layers import mapbiomas_image
    return mapbiomas_image(year)


BRAZIL = Page(
    key="br", path="/", country={"pt": "Brasil", "en": "Brazil"},
    groups={
        "forest": mb.FOREST_FORMATIONS | {1, 2},
        "savanna": mb.SAVANNA_FORMATIONS,
        "open": frozenset({8, 10, 12, 13, 50, 77}),
        "wetland": frozenset({11, 32, 84}),
        "farm": frozenset({14, 15, 18, 19, 20, 21, 35, 36, 39, 40, 41, 46, 47, 48, 62}),
        "planted": mb.PLANTED_FOREST,
        "built": frozenset({24, 75, 91}),
        "mining": frozenset({30}),
        "bare": frozenset({22, 23, 25, 29}),
        "water": mb.WATER,
    },
    no_data=mb.NO_DATA,
    source={"pt": "MapBiomas Coleção 11 (CC BY-SA 4.0)", "en": "MapBiomas Collection 11 (CC BY-SA 4.0)"},
    vis=mb.MAPBIOMAS_VIS, label=mb.label, color=mb.color, image=_brazil_image, place=_brazil_place)
