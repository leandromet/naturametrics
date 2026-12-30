"""Share images: one PNG that stands alone in a message, and one map as a picture.

Two entry points, both pure Pillow (no browser, no network):

* :func:`render_share` draws a :class:`ShareCard` in one of :data:`SHAPES`: ``"phone"``
  (1080 x 1350) or ``"link"`` (1200 x 630, the size of a link preview);
* :func:`render_map_image` draws one ``MapComposition`` 1600 px wide, with its legend, scale bar,
  north mark, sources and date.

The map is the same ``MapComposition`` the report uses, so the same rule holds: Earth Engine images
only, never Google or Esri tiles (doc/14, R5). The height left for the map depends on the text, so
an app asks :func:`map_box` for the size first, fetches the raster at that size and then renders::

    w, h = share.map_box(card, "phone")
    view = share.view_for([circle], w, h)
    card.map = MapComposition(view=view, backdrop=..., overlays=[...], ...)
    png = share.render_share(card, "phone")

Text is measured before it is drawn and the map takes what is left, so a long name makes the text
smaller, then the map lower, and never covers anything. No text is under :data:`MIN_TEXT_PX`.
A card whose map is ``None`` says that the map could not be loaded.
"""

from __future__ import annotations

import dataclasses
import io
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, List, Optional, Sequence, Tuple

from . import maps, style
from .model import LegendItem, MapComposition
from .text import t

SHAPES = {"phone": (1080, 1350), "link": (1200, 630)}
MAP_IMAGE_W = 1600
#: Smallest text in a share image. A phone shows the picture about 390 points wide.
MIN_TEXT_PX = 24

_FONTS = Path(__file__).resolve().parent / "fonts"
_SS = 3                       # drawing scale of circles and lines, for smooth edges
_LEAD = 1.28                  # line height over font size
_NO_MAP_BG = "#eceff2"


# --------------------------------------------------------------------------- #
# What an app fills in
# --------------------------------------------------------------------------- #

@dataclass
class ThenNow:
    """One row: a name, its value in the first year and in the last. ``then`` and ``now`` place the
    two dots between 0 and ``ShareCard.scale_max``; the texts are what is printed."""

    label: str
    then: float
    now: float
    then_text: str
    now_text: str
    color: str = "#333333"


@dataclass
class Series:
    """One line over the years, used when the card has no ``numbers``."""

    label: str
    points: List[Tuple[float, float]]          # (year, value)
    first_text: str = ""
    last_text: str = ""
    color: str = "#1f5fb4"


@dataclass
class ShareCard:
    """Everything one share image says. Every string comes from the app, already in ``lang``."""

    title: str                                  # the place, in words or as coordinates
    sentence: str                               # the main finding, one sentence
    source: str                                 # data source and years
    link: str                                   # the address that opens this result
    brand: str                                  # "UmaTerra · App"
    context: str = ""                           # country, coordinates, radius
    then_label: str = ""                        # "1985"
    now_label: str = ""                         # "2025"
    numbers: List[ThenNow] = field(default_factory=list)      # three at most
    other: Optional[ThenNow] = None             # the rest of the total, in a paler last row
    series: Optional[Series] = None
    scale_max: float = 100.0
    map: Optional[MapComposition] = None        # its legend, if any, is drawn on the map
    map_label: str = ""                         # what the map shows: "Mapa de 2025"
    accent: str = "#1f6b3a"
    lang: str = "pt"


# --------------------------------------------------------------------------- #
# Text
# --------------------------------------------------------------------------- #

@lru_cache(maxsize=64)
def _font(size: int, bold: bool = False):
    from PIL import ImageFont
    name = "NotoSans-Bold.ttf" if bold else "NotoSans-Regular.ttf"
    return ImageFont.truetype(str(_FONTS / name), int(size))


@lru_cache(maxsize=1)
def _glyphs() -> frozenset:
    from reportlab.pdfbase.ttfonts import TTFontFile
    return frozenset(TTFontFile(str(_FONTS / "NotoSans-Regular.ttf")).charToGlyph)


#: Characters the text font lacks that an app is likely to send.
_SWAP = {"\u2212": "-", "\u2192": "-", "\u2265": ">=", "\u2264": "<=", "\u2248": "~"}


def clean(text: str) -> str:
    """``text`` with only characters the font can draw, so no empty box is ever printed."""
    glyphs = _glyphs()
    out = "".join(c if ord(c) in glyphs else _SWAP.get(c, "") for c in str(text or ""))
    return " ".join(out.split(" ")).strip()


def _width(text: str, font) -> float:
    return font.getlength(text)


def _split_long(word: str, font, width: float) -> List[str]:
    """A word wider than the line, in pieces. An address breaks after ``? & /`` when it can."""
    pieces, current = [], ""
    for ch in word:
        if current and _width(current + ch, font) > width:
            cut = max(current.rfind(c) for c in "?&/")
            if cut > len(current) // 3:
                pieces.append(current[:cut + 1])
                current = current[cut + 1:]
            else:
                pieces.append(current)
                current = ""
        current += ch
    return pieces + [current]


def wrap(text: str, font, width: float, max_lines: Optional[int] = None) -> List[str]:
    """Lines no wider than ``width``. Past ``max_lines`` the last one ends in an ellipsis."""
    lines: List[str] = []
    current = ""
    for word in clean(text).split():
        for i, piece in enumerate(_split_long(word, font, width)):
            trial = f"{current} {piece}" if current and i == 0 else piece
            if i == 0 and _width(trial, font) <= width:
                current = trial
            else:
                if current:
                    lines.append(current)
                current = piece
    if current:
        lines.append(current)
    if max_lines and len(lines) > max_lines:
        last = lines[max_lines - 1]
        while last and _width(last + "…", font) > width:
            last = last[:-1]
        lines = lines[:max_lines - 1] + [last.rstrip(" ,;·") + "…"]
    return lines


@dataclass
class _Text:
    """Lines already broken for a width, with the size and colour they are drawn in."""

    lines: List[str]
    size: int
    bold: bool = False
    color: str = style.INK

    @property
    def lead(self) -> int:
        return int(round(self.size * _LEAD))

    @property
    def height(self) -> int:
        return self.lead * len(self.lines)

    def draw(self, d, x: int, y: int) -> int:
        font = _font(self.size, self.bold)
        for line in self.lines:
            d.text((x, y + self.lead / 2), line, font=font, fill=self.color, anchor="lm")
            y += self.lead
        return y


def _text(text: str, width: float, size: float, bold: bool = False, color: str = style.INK,
          max_lines: Optional[int] = None) -> _Text:
    size = max(MIN_TEXT_PX, int(round(size)))
    return _Text(wrap(text, _font(size, bold), width, max_lines), size, bold, color)


# --------------------------------------------------------------------------- #
# QR code (reportlab carries an encoder; without it the picture has none)
# --------------------------------------------------------------------------- #

def qr_matrix(link: str) -> Optional[List[List[bool]]]:
    """The QR code of ``link`` as rows of dark cells, or ``None`` when it cannot be made."""
    try:
        from reportlab.graphics.barcode.qr import QrCodeWidget
        widget = QrCodeWidget(link, barLevel="M")
        widget.qr.make()
        return [[bool(cell) for cell in row] for row in widget.qr.modules]
    except Exception:  # noqa: BLE001 - the link is printed as text anyway
        return None


def _qr_image(link: str, cell: int):
    from PIL import Image
    matrix = qr_matrix(link) if link else None
    if not matrix:
        return None
    n, quiet = len(matrix), 4
    img = Image.new("RGB", (n + 2 * quiet, n + 2 * quiet), "white")
    for y, row in enumerate(matrix):
        for x, dark in enumerate(row):
            if dark:
                img.putpixel((x + quiet, y + quiet), (0, 0, 0))
    side = (n + 2 * quiet) * cell
    return img.resize((side, side), Image.NEAREST)


# --------------------------------------------------------------------------- #
# Maps
# --------------------------------------------------------------------------- #

#: How far a map may be zoomed out so that its outline clears the plates in the corners.
_MAX_MARGIN = 0.61


def view_for(geojsons: Sequence[Any], w: int, h: int, margin: float = 0.07, label: Optional[str] = None,
             lang: str = "pt", font_px: int = MIN_TEXT_PX) -> maps.MapView:
    """A ``MapView`` framing ``geojsons`` whose raster is exactly ``w`` x ``h`` pixels.

    With ``label`` (the text of the plate at the top left, "" for none) the view opens a little more
    until no outline passes under the label, the scale bar or the north mark."""
    def at(m: float) -> maps.MapView:
        view = maps.MapView.from_geojson(geojsons, "full", aspect=h / w, margin=m)
        return dataclasses.replace(view, px_w=int(w), px_h=int(h))

    view = at(margin)
    while label is not None and margin < _MAX_MARGIN and _under_plates(view, geojsons, w, h, label, lang, font_px):
        margin += 0.03
        view = at(margin)
    return view


def _under_plates(view, geojsons, w: int, h: int, label: str, lang: str, font_px: int) -> bool:
    gap = 0.25 * font_px
    plates = [p for p in _plates(view, w, h, font_px, label, lang) if p]
    for geo in geojsons:
        for _, parts in maps.iter_rings(geo):
            for part in parts:
                for x, y in _points(view, part, w, h, 1):
                    if any(a - gap < x < c + gap and b - gap < y < d + gap for a, b, c, d in plates):
                        return True
    return False


def _scale(view, w: int, lang: str) -> Tuple[float, str]:
    frac, label = maps.scale_bar(view, 0.24)
    return frac * w, label if lang == "en" else label.replace(".", ",")


def _plates(view, w: int, h: int, font_px: int, label: str, lang: str):
    """Boxes of the label (or ``None``), the scale bar and the north mark."""
    font, pad = _font(font_px), int(font_px * 0.5)
    label = clean(label)
    top = (pad, pad, pad + _width(label, font) + 2 * pad, pad + font_px * _LEAD + pad) if label else None
    bar, text = _scale(view, w, lang)
    box_h = font_px * _LEAD + 0.55 * font_px + pad
    scale = (pad, h - pad - box_h, pad + max(bar, _width(text, font)) + 2 * pad, h - pad)
    north = (w - pad - font_px * 1.7, pad, w - pad, pad + font_px * 2.6)
    return top, scale, north


def _points(view, part, w: int, h: int, k: float) -> List[Tuple[float, float]]:
    out = []
    for lon, lat in part:
        fx, fy = view.to_frac(lon, lat)
        out.append((fx * w * k, fy * h * k))
    return out


def _clip_mask(comp: MapComposition, w: int, h: int):
    from PIL import Image, ImageDraw
    mask = Image.new("L", (w * _SS, h * _SS), 0)
    d = ImageDraw.Draw(mask)
    for kind, parts in maps.iter_rings(comp.clip_to):
        if kind == "polygon":
            for i, ring in enumerate(parts):
                d.polygon(_points(comp.view, ring, w, h, _SS), fill=0 if i else 255)
    return mask.resize((w, h), Image.LANCZOS)


def _panel(img, box, radius: int = 6) -> None:
    """A nearly opaque white plate, so text on imagery keeps its contrast."""
    from PIL import Image, ImageDraw
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    plate = Image.new("L", (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(plate).rounded_rectangle((0, 0, x1 - x0 - 1, y1 - y0 - 1), radius, fill=238)
    img.paste(Image.new("RGB", plate.size, "white"), (x0, y0), plate)


def _swatch(d, x: float, y: float, size: float, color: str) -> None:
    d.rectangle((x, y, x + size, y + size), fill=color, outline="#4a4a4a", width=2)


def draw_map(comp: MapComposition, w: int, h: int, font_px: int = MIN_TEXT_PX,
             legend_on_map: bool = True, lang: str = "pt", label: str = ""):
    """``comp`` as a Pillow image of ``w`` x ``h``: raster layers, outlines, scale bar, north mark."""
    from PIL import Image, ImageDraw

    view = comp.view
    img = Image.new("RGB", (w, h), "#f4f6f8")
    if comp.backdrop:
        back = Image.open(io.BytesIO(comp.backdrop)).convert("RGBA").resize((w, h), Image.LANCZOS)
        img.paste(back, (0, 0), back)
    mask = _clip_mask(comp, w, h) if comp.clip_to else None
    for data in comp.overlays:
        layer = Image.open(io.BytesIO(data)).convert("RGBA").resize((w, h), Image.NEAREST)
        alpha = layer.getchannel("A")
        if mask is not None:
            from PIL import ImageChops
            alpha = ImageChops.multiply(alpha, mask)
        img.paste(layer.convert("RGB"), (0, 0), alpha)

    lines = Image.new("RGBA", (w * _SS, h * _SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(lines)
    unit = font_px / 24 * _SS
    for layer in comp.vectors:
        for kind, parts in maps.iter_rings(layer.geojson):
            if kind == "point":
                (x, y), = _points(view, parts[0], w, h, _SS)
                r = layer.point_radius_pt * 2.2 * unit
                d.ellipse((x - r - 2 * unit, y - r - 2 * unit, x + r + 2 * unit, y + r + 2 * unit),
                          fill="#111111")
                d.ellipse((x - r, y - r, x + r, y + r), fill=layer.stroke)
                r *= 0.55
                d.ellipse((x - r, y - r, x + r, y + r), fill=layer.fill or layer.stroke)
                continue
            for part in parts:
                pts = _points(view, part, w, h, _SS)
                width = layer.width_pt * 2.6 * unit
                # a dark edge under every outline: it shows over snow and over forest alike
                d.line(pts, fill="#111111", width=int(width + 3 * unit), joint="curve")
                d.line(pts, fill=layer.stroke, width=max(1, int(width)), joint="curve")
    lines = lines.resize((w, h), Image.LANCZOS)
    img.paste(lines.convert("RGB"), (0, 0), lines.getchannel("A"))

    d = ImageDraw.Draw(img)
    font = _font(font_px)
    pad = int(font_px * 0.5)
    edge = pad
    label = clean(label)
    label_box, scale_box, north_box = _plates(view, w, h, font_px, label, lang)
    if label:                               # top left
        _panel(img, label_box)
        d.text((edge + pad, edge + (font_px * _LEAD + pad) / 2), label, font=font, fill="#111111", anchor="lm")
    # scale bar, bottom left
    bar, label = _scale(view, w, lang)
    x0, y0, x1, y1 = scale_box
    box_w, box_h = x1 - x0, y1 - y0
    _panel(img, scale_box)
    d.text((x0 + pad, y0 + pad / 2 + font_px * _LEAD / 2), label, font=font, fill="#111111", anchor="lm")
    by = y0 + box_h - pad - 0.2 * font_px
    thick = max(3, int(font_px * 0.16))
    tick = 0.32 * font_px
    d.line((x0 + pad, by, x0 + pad + bar, by), fill="#111111", width=thick)
    for x in (x0 + pad, x0 + pad + bar):
        d.line((x, by - tick, x, by + tick), fill="#111111", width=thick)
    # north, top right
    _panel(img, north_box)
    cx, top = (north_box[0] + north_box[2]) / 2, north_box[1] + 0.3 * font_px
    s = font_px
    d.polygon([(cx, top), (cx - 0.42 * s, top + 1.0 * s), (cx, top + 0.76 * s),
               (cx + 0.42 * s, top + 1.0 * s)], fill="#111111")
    d.text((cx, top + 1.55 * s), t("north", lang), font=_font(font_px, True), fill="#111111", anchor="mm")
    # what else is on the map, bottom right, as wide as the scale bar leaves
    if legend_on_map and comp.legend:
        room = w - 2 * edge - box_w - pad
        sw = int(font_px * 0.85)
        rows = [(it, wrap(it.label, font, room - 3 * pad - sw)) for it in comp.legend]
        lw = max(_width(line, font) for _, ls in rows for line in ls) + sw + 3 * pad
        lead = int(font_px * _LEAD)
        lh = sum(len(ls) for _, ls in rows) * lead + pad
        lx, ly = w - edge - lw, h - edge - lh
        _panel(img, (lx, ly, lx + lw, ly + lh))
        y = ly + pad / 2
        for it, ls in rows:
            _swatch(d, lx + pad, y + (lead - sw) / 2, sw, it.color)
            for line in ls:
                d.text((lx + 2 * pad + sw, y + lead / 2), line, font=font, fill="#111111", anchor="lm")
                y += lead
    d.rectangle((0, 0, w - 1, h - 1), outline=style.MUTED, width=2)
    return img


def _no_map(w: int, h: int, size: int, lang: str):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (w, h), _NO_MAP_BG)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, w - 1, h - 1), outline=style.MUTED, width=2)
    block = _text(t("map_not_loaded", lang), w * 0.8, size)
    font, y = _font(block.size), (h - block.height) / 2
    for line in block.lines:
        d.text((w / 2, y + block.lead / 2), line, font=font, fill=style.INK, anchor="mm")
        y += block.lead
    return img


# --------------------------------------------------------------------------- #
# Then and now, or one line
# --------------------------------------------------------------------------- #

class _Numbers:
    """The rows of a card. With ``track`` each has a line from 0 to ``scale_max``: an open dot for
    the first year and a full one for the last, told apart by shape and not by colour."""

    def __init__(self, card: ShareCard, width: int, size: int, track: bool):
        self.card, self.width, self.size, self.track = card, width, size, track
        self.rows = card.numbers[:3] + ([card.other] if card.other else [])
        self.pale = len(card.numbers[:3])       # rows from here on are the paler "other" one
        self.font, self.bold = _font(size), _font(size, True)
        heads = [clean(card.then_label), clean(card.now_label)]
        cell = [r.then_text for r in self.rows] + [r.now_text for r in self.rows] + heads
        dot = size * 0.9 if track else 0
        self.col = int(max(_width(clean(x), self.bold) for x in cell) + dot + size * 0.7)
        self.sw = int(size * 0.9)
        room = width - 2 * self.col - self.sw - int(size * 0.5)
        self.label_w = int(room * 0.5) if track else room - int(size * 0.3)
        self.labels = [wrap(r.label, self.font, self.label_w) for r in self.rows]
        self.lead = int(size * _LEAD)
        self.gap = int(size * 0.42)
        self.head_h = self.lead
        self.height = self.head_h + sum(max(1, len(x)) * self.lead + self.gap for x in self.labels)

    def _dot(self, img, x, y, r, full):
        from PIL import Image, ImageDraw
        k = 4
        side = int(2 * r + 6)
        dot = Image.new("RGBA", (side * k, side * k), (0, 0, 0, 0))
        c = side * k / 2
        ImageDraw.Draw(dot).ellipse((c - r * k, c - r * k, c + r * k, c + r * k),
                                    fill=style.INK if full else "#ffffff",
                                    outline=style.INK, width=int(self.size * k * 0.08))
        dot = dot.resize((side, side), Image.LANCZOS)
        img.paste(dot.convert("RGB"), (int(x - side / 2), int(y - side / 2)), dot.getchannel("A"))

    def draw(self, img, d, x: int, y: int) -> None:
        right = x + self.width
        x_now, x_then = right, right - self.col
        r = self.size * 0.26
        mid = y + self.head_h / 2
        for text, xe, full in ((self.card.then_label, x_then, False), (self.card.now_label, x_now, True)):
            text = clean(text)
            d.text((xe, mid), text, font=self.font, fill=style.MUTED, anchor="rm")
            if self.track:
                self._dot(img, xe - _width(text, self.font) - self.size * 0.55, mid, r, full)
        y += self.head_h
        tx0 = x + self.sw + int(self.size * 0.5) + self.label_w + int(self.size * 0.6)
        tx1 = x_then - self.col + int(self.size * 0.1)
        for i, (row, lines) in enumerate(zip(self.rows, self.labels)):
            pale = i >= self.pale
            ink = style.MUTED if pale else style.INK
            h = len(lines) * self.lead + self.gap
            mid = y + h / 2
            d.line((x, y, right, y), fill=style.RULE, width=2)
            _swatch(d, x, mid - self.sw / 2, self.sw, row.color)
            ty = mid - len(lines) * self.lead / 2
            for line in lines:
                d.text((x + self.sw + self.size * 0.5, ty + self.lead / 2), line, font=self.font,
                       fill=ink, anchor="lm")
                ty += self.lead
            d.text((x_then, mid), clean(row.then_text), font=self.font, fill=ink, anchor="rm")
            d.text((x_now, mid), clean(row.now_text), font=self.font if pale else self.bold, fill=ink,
                   anchor="rm")
            if self.track and not pale and tx1 - tx0 > 80:
                top = self.card.scale_max or 1.0
                at = lambda v: tx0 + r + (tx1 - tx0 - 2 * r) * min(1.0, max(0.0, v / top))  # noqa: E731
                d.line((tx0, mid, tx1, mid), fill=style.RULE, width=3)
                d.line((at(row.then), mid, at(row.now), mid), fill=style.INK, width=5)
                self._dot(img, at(row.then), mid, r * 1.45, False)     # still seen behind the full one
                self._dot(img, at(row.now), mid, r, True)
            y += h


class _Line:
    """One series as a line, with its first and last values written."""

    def __init__(self, card: ShareCard, width: int, size: int, height: int):
        self.s, self.width, self.size = card.series, width, size
        self.title = _text(self.s.label, width, size, color=style.INK, max_lines=2)
        self.height = max(height, self.title.height + size * 4)

    def draw(self, img, d, x: int, y: int) -> None:
        bottom = y + self.height
        y = self.title.draw(d, x, y)
        pts = sorted((float(a), float(b)) for a, b in self.s.points if b is not None and b == b)
        if not pts:
            return
        font, bold = _font(self.size), _font(self.size, True)
        first, last = clean(self.s.first_text), clean(self.s.last_text)
        x0 = x + _width(first, bold) + self.size * 0.6
        x1 = x + self.width - _width(last, bold) - self.size * 0.6
        lead = self.size * _LEAD
        y0, y1 = y + self.size * 0.6, bottom - lead - self.size * 0.4
        lo, hi = min(p[1] for p in pts), max(p[1] for p in pts)
        span_x = (pts[-1][0] - pts[0][0]) or 1.0
        px = [(x0 + (x1 - x0) * (a - pts[0][0]) / span_x, y1 - (y1 - y0) * (b - lo) / ((hi - lo) or 1.0))
              for a, b in pts]
        if len(px) > 1:
            d.line(px, fill=self.s.color, width=6, joint="curve")
        for (a, b), (year, _), text, anchor, dx in ((px[0], pts[0], first, "rm", -1), (px[-1], pts[-1], last, "lm", 1)):
            d.ellipse((a - 9, b - 9, a + 9, b + 9), fill=self.s.color)
            d.text((a + dx * self.size * 0.5, b), text, font=bold, fill=style.INK, anchor=anchor)
            d.text((a, bottom - lead / 2), f"{year:g}", font=font, fill=style.MUTED, anchor="mm")


# --------------------------------------------------------------------------- #
# The two shapes
# --------------------------------------------------------------------------- #

@dataclass
class _Plan:
    texts: List[Tuple[_Text, int, int]]        # block, x, y
    numbers: Any
    numbers_at: Tuple[int, int]
    map_box: Tuple[int, int, int, int]         # x, y, w, h
    footer: List[Tuple[_Text, int, int]]
    qr: Any
    qr_at: Tuple[int, int]
    fits: bool = True


def _readable_link(link: str) -> str:
    return link.split("://", 1)[-1]


def _footer(card: ShareCard, width: int, cell: int, attribution: str):
    qr = _qr_image(card.link, cell)
    room = width - (qr.width + 20 if qr else 0)
    blocks = [_text(card.source, room, MIN_TEXT_PX, color=style.MUTED)]
    if attribution:
        blocks.append(_text(attribution, room, MIN_TEXT_PX, color=style.MUTED))
    blocks.append(_text(_readable_link(card.link), room, MIN_TEXT_PX))
    blocks.append(_text(card.brand, room, MIN_TEXT_PX + 2, bold=True, color=card.accent))
    height = max(sum(b.height for b in blocks), qr.height if qr else 0)
    return blocks, qr, height


def _chart(card: ShareCard, width: int, size: int, track: bool, line_h: int):
    if card.numbers:
        return _Numbers(card, width, size, track)
    if card.series and card.series.points:
        return _Line(card, width, size, line_h)
    return None


def _plan(card: ShareCard, shape: str) -> _Plan:
    if shape not in SHAPES:
        raise ValueError(f"unknown shape {shape!r}: use one of {sorted(SHAPES)}")
    w, h = SHAPES[shape]
    attribution = card.map.attribution if card.map else ""
    phone = shape == "phone"
    m, gap = (44, 22) if phone else (30, 14)
    foot, qr, foot_h = _footer(card, w - 2 * m, 4 if phone else 3, attribution)
    foot_y = h - m - foot_h
    want_map = 470 if phone else 0
    plan = None
    # smaller text first; then, for the wide shape, a narrower map
    steps = [(k, 540) for k in (1.0, 0.92, 0.85, 0.78, 0.72, 0.66)] + [(0.66, 460), (0.6, 400), (0.55, 360)]
    for k, map_w in steps:
        col_x, col_w = (m, w - 2 * m) if phone else (m + map_w + 28, w - 2 * m - map_w - 28)
        title = _text(card.title, col_w, (60 if phone else 46) * k, bold=True,
                      color=card.accent, max_lines=3)
        context = _text(card.context, col_w, (28 if phone else 25) * k, color=style.MUTED)
        sentence = _text(card.sentence, col_w, (40 if phone else 31) * k)
        size = max(MIN_TEXT_PX, int((31 if phone else 28) * k))
        numbers = _chart(card, col_w, size, phone, 230 if phone else 150)
        n_h = numbers.height if numbers else 0
        text_h = title.height + context.height + sentence.height + gap
        texts, y = [], m
        for block, after in ((title, 0), (context, gap // 2), (sentence, gap // 2)):
            texts.append((block, col_x, y))
            y += block.height + after
        if phone:
            left = foot_y - gap - (n_h + gap if n_h else 0) - y - gap // 2
            box = (m, y + gap // 2, w - 2 * m, int(left))
            numbers_at = (m, int(box[1] + box[3] + gap))
            fits = left >= want_map
        else:
            space = foot_y - gap - m
            box = (m, m, map_w, int(space))
            numbers_at = (col_x, int(foot_y - gap - n_h))
            fits = text_h + n_h <= space
        plan = _Plan(texts, numbers, numbers_at, box, [], qr, (0, 0), fits)
        if fits:
            break
    y = foot_y + max(0, (foot_h - sum(b.height for b in foot)) // 2)
    for block in foot:
        plan.footer.append((block, m, y))
        y += block.height
    if qr:
        plan.qr_at = (w - m - qr.width, foot_y + (foot_h - qr.height) // 2)
    return plan


def map_box(card: ShareCard, shape: str, attribution: str = "") -> Tuple[int, int]:
    """Width and height in pixels of the map in this card. ``attribution`` is the credit line the
    map will carry: it takes room, so it has to be known before the map is fetched."""
    if attribution and card.map is None:
        card = dataclasses.replace(card, map=MapComposition(view=None, attribution=attribution))
    _, _, w, h = _plan(card, shape).map_box
    return w, h


def _png(img) -> bytes:
    out = io.BytesIO()
    img.save(out, "PNG", optimize=False, compress_level=7)
    return out.getvalue()


def render_share(card: ShareCard, shape: str = "phone") -> bytes:
    """The share image as PNG bytes. Raises ``ValueError`` when the text cannot fit."""
    from PIL import Image, ImageDraw

    plan = _plan(card, shape)
    x, y, w, h = plan.map_box
    if not plan.fits and (shape == "link" or h < 260):
        raise ValueError("the text of this share image does not fit")
    img = Image.new("RGB", SHAPES[shape], "white")
    d = ImageDraw.Draw(img)
    if card.map is None:
        img.paste(_no_map(w, h, 32 if shape == "phone" else 27, card.lang), (x, y))
    else:
        mw, mh = w, int(round(w * card.map.view.aspect))
        if mh > h:                          # fetched for another height: keep it whole, centred
            mw, mh = int(round(h / card.map.view.aspect)), h
        img.paste(draw_map(card.map, mw, mh, MIN_TEXT_PX, True, card.lang, card.map_label),
                  (x + (w - mw) // 2, y + (h - mh) // 2))
    for block, bx, by in (*plan.texts, *plan.footer):
        block.draw(d, bx, by)
    if plan.numbers:
        plan.numbers.draw(img, d, *plan.numbers_at)
    if plan.qr:
        img.paste(plan.qr, plan.qr_at)
    return _png(img)


# --------------------------------------------------------------------------- #
# The map alone
# --------------------------------------------------------------------------- #

_MAP_M = 40
#: Size in pixels of the map inside :func:`render_map_image`.
MAP_IMAGE_BOX = (MAP_IMAGE_W - 2 * _MAP_M, 1000)


def _legend_rows(items: Sequence[LegendItem], width: int, size: int):
    """The legend in columns: (item, lines, x, y) and the height it takes."""
    font = _font(size)
    lead, sw = int(size * _LEAD), int(size * 0.95)
    longest = max(_width(clean(it.label), font) for it in items) + sw + size * 1.6
    cols = max(1, min(4, int(width // longest), len(items)))
    col_w = width // cols
    placed, y = [], 0
    for i in range(0, len(items), cols):
        row = [(it, wrap(it.label, font, col_w - sw - size * 1.2)) for it in items[i:i + cols]]
        for j, (it, lines) in enumerate(row):
            placed.append((it, lines, j * col_w, y))
        y += max(len(lines) for _, lines in row) * lead + size // 4
    return placed, y


def render_map_image(comp: MapComposition, title: str, subtitle: str, notes: Sequence[str],
                     brand: str, lang: str = "pt", accent: str = "#1f6b3a") -> bytes:
    """One map, 1600 px wide, with everything needed to read it later: ``title`` (what is shown and
    the year), ``subtitle`` (the place), its legend and attribution, then ``notes`` (source, date,
    address), one paragraph each."""
    from PIL import Image, ImageDraw

    m, width = _MAP_M, MAP_IMAGE_W - 2 * _MAP_M
    size = 30
    head = [_text(title, width, 48, bold=True, color=accent, max_lines=3), _text(subtitle, width, 32)]
    foot = [_text(n, width, size, color=style.MUTED) for n in (comp.attribution, *notes) if n]
    foot.append(_text(brand, width, 32, bold=True, color=accent))
    map_h = int(round(width * comp.view.aspect))
    legend, legend_h = _legend_rows(comp.legend, width, size) if comp.legend else ([], 0)
    total = (m + sum(b.height for b in head) + 16 + map_h + 24 + legend_h + (16 if legend else 0)
             + sum(b.height for b in foot) + m)
    img = Image.new("RGB", (MAP_IMAGE_W, total), "white")
    d = ImageDraw.Draw(img)
    y = m
    for block in head:
        y = block.draw(d, m, y)
    y += 16
    img.paste(draw_map(comp, width, map_h, 32, False, lang), (m, y))
    y += map_h + 24
    lead, sw, font = int(size * _LEAD), int(size * 0.95), _font(size)
    for item, lines, lx, ly in legend:
        top = y + ly
        if item.kind == "line":
            d.line((m + lx, top + lead / 2, m + lx + sw, top + lead / 2), fill="#111111", width=9)
            d.line((m + lx, top + lead / 2, m + lx + sw, top + lead / 2), fill=item.color, width=4)
        else:
            _swatch(d, m + lx, top + (lead - sw) / 2, sw, item.color)
        for i, line in enumerate(lines):
            d.text((m + lx + sw + size * 0.5, top + lead * (i + 0.5)), line, font=font,
                   fill=style.INK, anchor="lm")
    y += legend_h + (16 if legend else 0)
    for block in foot:
        y = block.draw(d, m, y)
    return _png(img)
