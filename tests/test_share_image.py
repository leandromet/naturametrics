"""services/share_image.py: the words, numbers and address of a share image, on the four pages.

No Earth Engine: the place lookup and the pictures are replaced. The layout is tested in
test_report_kit_share.py.
"""

import io
import itertools
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

Image = pytest.importorskip("PIL.Image")

from naturametrics.canada.config import aafc  # noqa: E402
from naturametrics.canada.services import share_image as ca  # noqa: E402
from naturametrics.components.place_link import set_url_script  # noqa: E402
from naturametrics.config import mapbiomas as mb  # noqa: E402
from naturametrics.services import share_image as si  # noqa: E402
from naturametrics.translations.share_image import SHARE_EN, SHARE_PT  # noqa: E402
from naturametrics.usa.config import nlcd  # noqa: E402
from naturametrics.usa.services import share_image as us  # noqa: E402
from naturametrics.world.config import countries, glc  # noqa: E402
from naturametrics.world.services import share_image as wo  # noqa: E402

PAGES = {"br": si.BRAZIL, "ca": ca.CANADA, "us": us.USA, "world": wo.WORLD}


def _history(rows, radius=5.0):
    """{year: {class: ha}} as the long frame of the pages."""
    return pd.DataFrame([{"radius_km": radius, "year": y, "class_id": c, "area_ha": float(a)}
                         for y, classes in rows.items() for c, a in classes.items()])


def _request(rows, lang="pt", **kw):
    return si.ShareRequest(-3.1, -60.0, 5.0, lang, si.result_url("/", {"lat": -3.1, "lon": -60.0, "r": 5.0, "lang": lang}),
                           _history(rows), **kw)


def _say(rows, lang="pt", page=si.BRAZIL, **kw):
    return si.sentence(si.finding(si.shares(page, _request(rows, lang))), lang, **kw)


def test_the_sentence_tells_the_largest_change():
    rows = {1985: {3: 61, 15: 30, 33: 9}, 2025: {3: 38, 15: 52, 33: 10}}
    assert _say(rows) == "A floresta cobria 61% deste círculo em 1985 e 38% em 2025."
    assert _say(rows, "en") == "Forest covered 61% of this circle in 1985 and 38% in 2025."
    assert _say(rows, square=True).count("deste quadrado") == 1


def test_a_peak_between_the_ends_is_named():
    rows = {1985: {3: 20, 15: 40, 33: 40}, 2003: {3: 5, 15: 55, 33: 40}, 2025: {3: 30, 15: 34, 33: 36}}
    assert _say(rows) == ("A floresta cobria 20% deste círculo em 1985 e 30% em 2025, "
                          "com o ponto mais baixo em 2003: 5%.")
    small = {1985: {3: 20, 15: 40, 33: 40}, 2003: {3: 17, 15: 43, 33: 40}, 2025: {3: 30, 15: 34, 33: 36}}
    assert "ponto mais" not in _say(small)


def test_a_place_that_hardly_changed_is_told_by_its_largest_group():
    rows = {1985: {3: 90.0, 33: 10.0}, 2025: {3: 90.2, 33: 9.8}}
    assert _say(rows) == "A floresta cobria 90% deste círculo em 1985 e também em 2025."
    assert _say(rows, "en") == "Forest covered 90% of this circle in 1985 and also in 2025."


def test_a_share_under_one_percent_is_said_in_words():
    f = si.Finding("built", 1985, 2025, 0.4, 40.0)
    assert si.sentence(f, "pt") == "A área construída cobria menos de 1% deste círculo em 1985 e 40% em 2025."


def test_the_sentence_never_gives_a_cause():
    words = re.compile(r"porque|causa|devido|por conta|because|cause|due to|driven", re.I)
    for table in si.TEXT.values():
        assert not any(words.search(v) for v in table.values())


def test_years_that_do_not_cover_the_circle_are_left_out():
    rows = {2009: {210: 20}, 2011: {210: 60, 120: 40}, 2025: {210: 50, 120: 50}}
    table = si.shares(ca.CANADA, _request(rows))
    assert list(table.index) == [2011, 2025]


def test_no_data_is_in_no_percentage():
    table = si.shares(wo.WORLD, _request({2000: {0: 50, 51: 25, 190: 25}, 2022: {250: 50, 51: 25, 190: 25}}))
    assert table.loc[2000, "forest"] == pytest.approx(50.0)


@pytest.mark.parametrize("key, codes", [
    ("br", set(mb._legend.COLORS) - set(mb.NO_DATA)),
    ("ca", set(aafc.ACI_LABELS_EN) - set(aafc.NO_DATA)),
    ("us", set(nlcd.NLCD_LABELS_EN)),
    ("world", {int(c) for c in glc._legend()["legend"]} - set(glc.NO_DATA)),
])
def test_every_class_is_in_one_group(key, codes):
    page = PAGES[key]
    seen = [c for g in page.groups.values() for c in g]
    assert len(seen) == len(set(seen))
    if key == "br":                                         # codes of older collections stay "other"
        codes = {c for c in codes if c in {3, 4, 5, 6, 7, 9, 11, 12, 15, 20, 21, 23, 24, 25, 29, 30, 31, 32, 33,
                                           35, 39, 40, 41, 46, 47, 48, 49, 50, 62, 75, 77, 84, 91}}
    assert codes <= set(seen), sorted(codes - set(seen))
    for group in page.groups:
        assert group in si.GROUP_COLORS
        assert all(group in si.GROUP_TEXT[lang] for lang in ("pt", "en"))


# Machado et al. 2009, severity 1; distance in OKLab x 100 (the measure of the portal's stories)
_CVD = {
    "normal": None,
    "deuter": ((.367322, .860646, -.227968), (.280085, .672501, .047413), (-.011820, .042940, .968881)),
    "protan": ((.152286, 1.052583, -.204868), (.114503, .786281, .099216), (-.003882, -.048116, 1.051998)),
    "tritan": ((1.255528, -.076749, -.178779), (-.078411, .930809, .147602), (.004733, .691367, .303900)),
}


def _oklab(color, matrix):
    rgb = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    rgb = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]
    if matrix:
        rgb = [min(1, max(0, sum(a * b for a, b in zip(row, rgb)))) for row in matrix]
    r, g, b = rgb
    l, m, s = ((x * r + y * g + z * b) ** (1 / 3) for x, y, z in (
        (.4122214708, .5363325363, .0514459929), (.2119034982, .6806995451, .1073969566),
        (.0883024619, .2817188376, .6299787005)))
    return (.2104542553 * l + .793617785 * m - .0040720468 * s,
            1.9779984951 * l - 2.428592205 * m + .4505937099 * s,
            .0259040371 * l + .7827717662 * m - .808675766 * s)


def test_the_group_colours_differ_for_colour_blind_readers():
    colors = {**si.GROUP_COLORS, "other": si.OTHER_COLOR}
    for sight, matrix in _CVD.items():
        for a, b in itertools.combinations(colors, 2):
            x, y = _oklab(colors[a], matrix), _oklab(colors[b], matrix)
            distance = 100 * sum((p - q) ** 2 for p, q in zip(x, y)) ** .5
            assert distance >= 6, (sight, a, b, round(distance, 1))


def test_the_address_is_the_one_the_page_writes():
    params = {"lat": 49.88, "lon": -119.49, "r": 10.0, "lang": "en"}
    url = si.result_url("/canada/", params)
    assert url == "https://naturametrics.umaterra.com.br/canada/?lat=49.88&lon=-119.49&r=10&lang=en"
    script = set_url_script(params)
    for part in url.split("?")[1].split("&"):
        name, value = part.split("=")
        assert f'"{name}": "{value}"' in script


def test_coordinates_in_words():
    assert si.coordinates(-3.1, -60.0, "pt") == "3,1° S, 60° O"
    assert si.coordinates(6.52, 3.37, "pt") == "6,52° N, 3,37° L"
    assert si.coordinates(49.88, -119.49, "en") == "49.88° N, 119.49° W"


def test_canada_is_never_named_below_the_province(monkeypatch):
    monkeypatch.setattr(ca, "_province", lambda lat, lon: "British Columbia")
    assert ca.place(49.88, -119.49, "pt") == "Colúmbia Britânica"
    assert ca.place(49.88, -119.49, "en") == "British Columbia"
    assert "Nunavut" not in ca.PROVINCES_PT and len(ca.PROVINCES_PT) == 12
    source = Path(ca.__file__).read_text(encoding="utf-8")
    assert re.findall(r'"([\w/]+ADM\d)"', source) == ["WM/geoLab/geoBoundaries/600/ADM1"]


def test_country_names():
    assert countries.name_of("Nigeria", "pt") == "Nigéria" and countries.name_of("Nigeria", "en") == "Nigeria"
    assert countries.name_of("Burma", "en") == "Myanmar"
    assert countries.name_of("Abyei (disp)", "en") == "" and countries.name_of("", "pt") == ""


ROWS = {1985: {3: 45, 24: 30, 33: 20, 15: 3, 23: 2}, 2025: {3: 20, 24: 50, 33: 20, 15: 8, 23: 2}}


@pytest.fixture
def offline(monkeypatch):
    def png(color):
        out = io.BytesIO()
        Image.new("RGB", (30, 20), color).save(out, "PNG")
        return out.getvalue()
    monkeypatch.setattr(si, "_municipality", lambda lat, lon: "Manaus, Amazonas")
    monkeypatch.setattr(si, "_ready_ee", lambda: None)
    monkeypatch.setattr(si, "_fetch", lambda *a: (png("#224422"), png("#c3208d")))


@pytest.mark.parametrize("lang", ["pt", "en"])
@pytest.mark.parametrize("kind", si.KINDS)
def test_every_image_is_built(offline, lang, kind):
    data, name = si.build(si.BRAZIL, _request(ROWS, lang), kind)
    size = Image.open(io.BytesIO(data)).size
    assert size == {"phone": (1080, 1350), "link": (1200, 630)}.get(kind, (1600, size[1]))
    assert name.startswith("naturametrics_s3.1000_s60.0000_") and name.endswith(".png")


def test_the_card_carries_place_years_source_and_link(offline):
    card, groups, year = si.build_card(si.BRAZIL, _request(ROWS))
    assert card.title == "Manaus, Amazonas" and card.context == "Brasil · 3,1° S, 60° O · círculo com 5 km de raio"
    assert groups == ["forest", "built", "water"] and year == 2025
    assert (card.then_label, card.now_label) == ("1985", "2025")
    assert [(r.then_text, r.now_text) for r in card.numbers] == [("45%", "20%"), ("30%", "50%"), ("20%", "20%")]
    assert (card.other.then_text, card.other.now_text) == ("5%", "10%")
    assert "MapBiomas" in card.source and "CC BY-SA 4.0" in card.source
    assert card.link.endswith("/?lat=-3.1&lon=-60&r=5&lang=pt")
    assert card.brand == "UmaTerra · Naturametrics"


def test_a_failed_map_leaves_an_image_that_says_so(offline, monkeypatch):
    def broken(*a):
        raise OSError("no network")
    monkeypatch.setattr(si, "_fetch", broken)
    seen = {}
    real = si.rk.render_share
    monkeypatch.setattr(si.rk, "render_share", lambda card, shape: seen.update(card=card) or real(card, shape))
    data, _ = si.build(si.BRAZIL, _request(ROWS), "phone")
    assert seen["card"].map is None and Image.open(io.BytesIO(data)).size == (1080, 1350)
    with pytest.raises(OSError):                            # a map image without a map is no image
        si.build(si.BRAZIL, _request(ROWS), "map")


def test_a_failed_place_lookup_leaves_the_coordinates(offline, monkeypatch):
    def broken(lat, lon):
        raise RuntimeError("down")
    monkeypatch.setattr(si, "_municipality", broken)
    assert si.build_card(si.BRAZIL, _request(ROWS))[0].title == "3,1° S, 60° O"
    assert si.build_card(si.BRAZIL, _request(ROWS, name="Coari, AM"))[0].title == "Coari, AM"


def test_no_land_cover_means_no_image(offline):
    for kind in si.KINDS:
        with pytest.raises(si.ShareImageError):
            si.build(si.BRAZIL, _request({}), kind)


def test_the_interface_text_exists_on_the_four_pages():
    from naturametrics import translations as br
    from naturametrics.canada import translations as cat
    from naturametrics.usa import translations as ust
    from naturametrics.world import translations as wot
    assert set(SHARE_PT) == set(SHARE_EN)
    for module in (br, cat, ust, wot):
        assert module.get_translations("pt")["share_button"] == "Baixar imagem"
        assert module.get_translations("en")["share_button"] == "Download image"


def _states():
    from naturametrics.canada.state import CanadaState
    from naturametrics.state import AppState
    from naturametrics.usa.state import USState
    from naturametrics.world.state import WorldState
    return {"br": AppState, "ca": CanadaState, "us": USState, "world": WorldState}


@pytest.mark.parametrize("key", ["br", "ca", "us", "world"])
def test_a_page_offers_the_image_only_for_the_result_on_screen(key):
    state = _states()[key]()
    assert state._share_page() is PAGES[key]
    assert state._share_blocked() == "share_waiting"
    state.has_point = state.has_result = True
    assert state._share_blocked() == "share_no_cover"
    state._history = [{"radius_km": 1.0, "year": 2020, "class_id": 3, "area_ha": 1.0}]
    assert state._share_blocked() == "" and state.share_reason == ""
    state.analysis_running = True                           # a new point: the old numbers are not its own
    assert state._share_blocked() == "share_waiting"


def test_a_request_takes_the_result_on_screen():
    state = _states()["ca"]()
    state.has_point = state.has_result = True
    state.study_lat, state.study_lon, state.selected_radius = 49.88, -119.49, 10.0
    state._history = [{"radius_km": 10.0, "year": 2020, "class_id": 200, "area_ha": 1.0}]
    state.aci_year, state.show_aci = 2020, True
    state.language = "en"
    req = state._share_request()
    assert req.link == "https://naturametrics.umaterra.com.br/canada/?lat=49.88&lon=-119.49&r=10&lang=en"
    assert (req.lang, req.map_year, req.square, req.name) == ("en", 2020, False, "")
    state.show_aci = False
    assert state._share_request().map_year is None


def test_every_export_gives_the_public_address():
    from naturametrics.config import citation
    from naturametrics.services import report
    assert citation.APP_URL == si.SITE == "https://naturametrics.umaterra.com.br"
    assert "run.app" not in citation.CITATION_TEXT + citation.BIBTEX
    assert report._meta(report.ReportData(), "pt", None).app_url == si.SITE
