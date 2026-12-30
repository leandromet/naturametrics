"""report_kit.share: the share image and the map image, drawn from synthetic parts (no network)."""

import io
import itertools
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

Image = pytest.importorskip("PIL.Image")

from naturametrics import report_kit as rk  # noqa: E402
from naturametrics.report_kit import share  # noqa: E402

LONG = "São José do Vale do Rio Preto da Serra dos Órgãos e Santo Antônio do Descoberto, Rio Grande do Norte"
LINK = "https://naturametrics.umaterra.com.br/canada/?lat=-49.88123&lon=-119.49123&r=10&lang=pt"
AREA = {"type": "Polygon", "coordinates": [[[-60.1, -3.2], [-59.9, -3.2], [-59.9, -3.0], [-60.1, -3.0], [-60.1, -3.2]]]}


def _png(color, size=(40, 30)):
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, "PNG")
    return out.getvalue()


def _card(**kw):
    base = dict(
        title="Manaus, Amazonas", context="Brasil · 3,1° S, 60° O · círculo com 10 km de raio",
        sentence="A área construída cobria 45% deste círculo em 1985 e 60% em 2025.",
        source="Fonte: MapBiomas Coleção 11 (CC BY-SA 4.0), 1985 e 2025.", link=LINK,
        brand="UmaTerra · Naturametrics", then_label="1985", now_label="2025", map_label="Mapa de 2025",
        numbers=[share.ThenNow("Área construída", 45, 60, "45%", "60%", "#c3208d"),
                 share.ThenNow("Floresta", 26, 14, "26%", "14%", "#083518"),
                 share.ThenNow("Água", 25, 24, "25%", "24%", "#003be6")],
        other=share.ThenNow("Outras classes", 4, 2, "4%", "2%", "#e6e6e6"))
    base.update(kw)
    return share.ShareCard(**base)


def _comp(w, h, **kw):
    return rk.MapComposition(view=share.view_for([AREA], w, h), backdrop=_png("#335533"),
                             overlays=[_png("#c3208d")], clip_to=AREA,
                             vectors=[rk.VectorLayer(AREA, stroke="#ffffff")],
                             attribution="Fundo: contém dados Copernicus Sentinel modificados (2024–2026).", **kw)


def _with_map(card, shape):
    credit = "Fundo: contém dados Copernicus Sentinel modificados (2024–2026)."
    card.map = _comp(*share.map_box(card, shape, credit))
    return card


@pytest.mark.parametrize("shape, size", [("phone", (1080, 1350)), ("link", (1200, 630))])
def test_the_image_has_the_size_asked_with_and_without_a_map(shape, size):
    for card in (_card(), _with_map(_card(), shape)):
        img = Image.open(io.BytesIO(rk.render_share(card, shape)))
        assert img.format == "PNG" and img.size == size


def test_an_unknown_shape_is_refused():
    with pytest.raises(ValueError):
        rk.render_share(_card(), "square")


def _boxes(card, shape):
    """Every block of the plan as (name, x0, y0, x1, y1)."""
    p = share._plan(card, shape)
    out = [("map", p.map_box[0], p.map_box[1], p.map_box[0] + p.map_box[2], p.map_box[1] + p.map_box[3])]
    for block, x, y in (*p.texts, *p.footer):
        width = max([share._width(line, share._font(block.size, block.bold)) for line in block.lines] or [0])
        out.append((" ".join(block.lines)[:20], x, y, x + width, y + block.height))
    if p.numbers:
        x, y = p.numbers_at
        out.append(("numbers", x, y, x + p.numbers.width, y + p.numbers.height))
    if p.qr:
        out.append(("qr", *p.qr_at, p.qr_at[0] + p.qr.width, p.qr_at[1] + p.qr.height))
    return p, out


@pytest.mark.parametrize("shape", ["phone", "link"])
@pytest.mark.parametrize("title", ["Nigéria", LONG])
@pytest.mark.parametrize("sentence", [
    "A água cobria 3% deste círculo em 1985 e 9% em 2025.",
    "Solo exposto e rocha cobriam menos de 1% deste quadrado em 1985 e 100% em 2025, com o ponto mais "
    "baixo em 2003: menos de 1%."])
def test_nothing_overlaps_or_leaves_the_image(shape, title, sentence):
    card = _with_map(_card(title=title, sentence=sentence), shape)
    plan, boxes = _boxes(card, shape)
    assert plan.fits
    w, h = share.SHAPES[shape]
    for name, x0, y0, x1, y1 in boxes:
        assert 0 <= x0 and 0 <= y0 and x1 <= w and y1 <= h, (name, x0, y0, x1, y1)
    for a, b in itertools.combinations(boxes, 2):
        apart = a[3] <= b[1] or b[3] <= a[1] or a[4] <= b[2] or b[4] <= a[2]
        assert apart, (a, b)
    assert not any("…" in line for block, _, _ in plan.texts for line in block.lines)


def test_no_text_is_smaller_than_the_minimum():
    for shape in share.SHAPES:
        plan, _ = _boxes(_with_map(_card(title=LONG), shape), shape)
        assert min(b.size for b, _, _ in (*plan.texts, *plan.footer)) >= share.MIN_TEXT_PX
        assert plan.numbers.size >= share.MIN_TEXT_PX


def test_the_text_colours_have_contrast():
    def light(c):
        v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    for ink in (share.style.INK, share.style.MUTED, _card().accent):
        for paper in ("#ffffff", share._NO_MAP_BG):
            assert (light(paper) + 0.05) / (light(ink) + 0.05) >= 4.5, (ink, paper)


def test_without_a_map_the_box_says_so():
    plan = share._plan(_card(), "phone")
    x, y, w, h = plan.map_box
    img = Image.open(io.BytesIO(rk.render_share(_card(), "phone"))).convert("RGB")
    inside = img.crop((x + 10, y + 10, x + w - 10, y + h - 10))
    assert len(inside.getcolors(100000)) > 5                # text on the plate, not one flat colour
    for lang in ("pt", "en", "es", "fr"):
        assert share.t("map_not_loaded", lang)


def test_a_series_can_take_the_place_of_the_numbers():
    line = share.Series("Chuva por ano, em mm", [(y, 1000 + y % 7) for y in range(1990, 2025)], "1.002 mm", "1.001 mm")
    for shape in share.SHAPES:
        data = rk.render_share(_with_map(_card(numbers=[], other=None, series=line), shape), shape)
        assert Image.open(io.BytesIO(data)).size == share.SHAPES[shape]


def test_characters_the_font_lacks_are_never_drawn_as_boxes():
    assert share.clean("−3 °C → 中") == "-3 °C -"
    assert share.clean("Kahnawà:ke São Tomé ʻEwa") == "Kahnawà:ke São Tomé ʻEwa"


def test_a_long_address_breaks_after_its_separators():
    font = share._font(24)
    lines = share.wrap(LINK, font, 500)
    assert "".join(lines) == LINK and len(lines) > 1
    assert all(line[-1] in "?&/" for line in lines[:-1])
    assert all(share._width(line, font) <= 500 for line in lines)


def test_the_qr_code_is_a_code_and_has_a_quiet_margin():
    matrix = share.qr_matrix(LINK)
    n = len(matrix)
    assert (n - 17) % 4 == 0 and all(len(row) == n for row in matrix)
    finder = [[True] * 7, [True] + [False] * 5 + [True]]
    assert [c for c in matrix[0][:7]] == finder[0] and [c for c in matrix[1][:7]] == finder[1]
    img = share._qr_image(LINK, 3)
    assert img.getpixel((11, 11)) == (255, 255, 255) and img.getpixel((12, 12)) == (0, 0, 0)


def test_the_map_image_is_1600_wide_and_grows_with_its_legend():
    w, h = share.MAP_IMAGE_BOX
    few = _comp(w, h, legend=[rk.LegendItem("#083518", "Floresta (14%)")])
    many = _comp(w, h, legend=[rk.LegendItem("#083518", f"Uma classe de nome bem comprido {i}") for i in range(18)])
    sizes = [Image.open(io.BytesIO(rk.render_map_image(c, "Cobertura da terra em 2025", LONG, ["Fonte", LINK], "UmaTerra"))).size
             for c in (few, many)]
    assert sizes[0][0] == sizes[1][0] == share.MAP_IMAGE_W and sizes[1][1] > sizes[0][1]


def test_the_view_has_exactly_the_pixels_asked():
    view = share.view_for([AREA], 992, 517)
    assert (view.px_w, view.px_h) == (992, 517) and view.aspect == pytest.approx(517 / 992)


def _circle(lat, lon, km, n=96):
    import math
    k = km / 111.32
    return {"type": "Polygon", "coordinates": [[
        [lon + k * math.cos(2 * math.pi * i / n) / math.cos(math.radians(lat)), lat + k * math.sin(2 * math.pi * i / n)]
        for i in range(n + 1)]]}


@pytest.mark.parametrize("km", [0.5, 1.0, 2.0, 5.0, 10.0])
@pytest.mark.parametrize("lat", [-3.1, 49.88, 68.0])
@pytest.mark.parametrize("title", ["Manaus, Amazonas", LONG])
@pytest.mark.parametrize("shape", ["phone", "link"])
def test_no_plate_covers_the_outline_of_the_circle(shape, title, lat, km):
    card = _card(title=title, map_label="Mapa de 2025")
    w, h = share.map_box(card, shape, "Fundo: contém dados Copernicus Sentinel modificados (2024–2026).")
    area = _circle(lat, -60.0, km)
    view = share.view_for([area], w, h, label=card.map_label, lang="pt")
    assert (view.px_w, view.px_h) == (w, h)
    assert not share._under_plates(view, [area], w, h, card.map_label, "pt", share.MIN_TEXT_PX)
