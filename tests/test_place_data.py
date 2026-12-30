"""City, ground heat, water, night lights, causes of tree loss. Offline: rows as fetched on 2026-12-30."""

import pytest

from naturametrics.config import place_data as cfg
from naturametrics.services import place_data as pd_
from naturametrics.services import place_view as pv
from naturametrics.translations.place_data import PLACE_EN, PLACE_PT

BASE = {"radius_km": 10.0, "square": False, "scale_m": 100, "dataset": "x", "people_hidden": False, "skipped": []}
ROWS = {
    "city": [{"year": 1975, "built_ha": 1204.2, "built_pct": 3.8, "people": 348123.0},
             {"year": 2020, "built_ha": 6241.4, "built_pct": 19.9, "people": 1818222.0}],
    "heat": [{"year": 2003, "day": 30.0, "day_ring": 28.4, "day_diff": 1.6, "night": 23.0, "night_ring": 22.5, "night_diff": .5},
             {"year": 2025, "day": 31.1, "day_ring": 28.6, "day_diff": 2.5, "night": 23.5, "night_ring": 22.5, "night_diff": 1.0}],
    "water": [{"year": 1985, "water_ha": 7757.0, "all_ha": 7000.0, "part_ha": 757.0},
              {"year": 2021, "water_ha": 7489.0, "all_ha": 7100.0, "part_ha": 389.0}],
    "lights": [{"year": 2014, "light": 37.9}, {"year": 2025, "light": 40.0}],
    "drivers": [{"cause": "settlement", "loss_ha": 1158.0, "loss_pct": 82.0}, {"cause": "farm", "loss_ha": 254.0, "loss_pct": 18.0}],
}


def result(theme, **kw):
    return {**BASE, "theme": theme, "rows": ROWS[theme], "source": theme, "total_ha": 1412.0, **kw}


@pytest.mark.parametrize("lang", ["pt", "en"])
@pytest.mark.parametrize("theme", cfg.THEMES)
def test_every_theme_has_words_table_chart_and_sheet(theme, lang):
    r = result(theme)
    say = pv.sentence(r, lang)
    assert say and "{" not in say + pv.source_line(r, lang) + pv.limits(r, lang) + pv.caption(r, lang)
    heads, rows = pv.heads(r, lang), pv.table(r, lang)
    assert len(rows) == 2 and all(len(x) == len(heads) for x in rows)
    assert pv.figure(r, lang).data
    sheets = pv.sheets([r], lang)
    assert len(sheets) == 2 and len({s.name for s in sheets}) == 2
    empty = result(theme, rows=[])
    assert pv.sentence(empty, lang).startswith(pv.words(lang)[f"{theme}_empty"])
    assert not pv.figure(empty, lang).data and len(pv.sheets([empty], lang)) == 1


def test_sentences():
    assert "1.820.000" in pv.sentence(result("city"), "pt")
    assert "2.5 °C warmer by day and 1.0 °C warmer by night" in pv.sentence(result("heat"), "en")
    assert "82% of that loss is: towns and roads" in pv.sentence(result("drivers"), "en")
    assert "2 years" in pv.sentence(result("water", skipped=[1984, 1986]), "en")


def test_both_languages_have_the_same_keys():
    assert PLACE_PT.keys() == PLACE_EN.keys()
    assert all(f"cause_{k}" in PLACE_PT for k in cfg.DRIVER_KEYS.values())


def test_people_are_not_shown_in_canada():
    assert cfg.POPULATION_HIDDEN_ON == frozenset({"ca"})
    rows = [{k: v for k, v in r.items() if k != "people"} for r in ROWS["city"]]
    r = result("city", rows=rows, people_hidden=True)
    for lang in ("pt", "en"):
        W = pv.words(lang)
        assert W["city_people"] not in pv.heads(r, lang)
        assert W["city_people_hidden"] in pv.limits(r, lang)
        assert "348" not in pv.sentence(r, lang)
        assert W["city_people"] not in str(pv.figure(r, lang))


def test_people_stay_hidden_when_the_country_is_unknown(monkeypatch):
    from naturametrics.services.geo import point
    assert pd_.hides_population("ca", point(lat=50.0, lon=-100.0))
    assert not pd_.hides_population("br", point(lat=-3.1, lon=-60.0))


def test_small_radius_is_refused():
    with pytest.raises(pd_.AreaTooSmall):
        pd_.fetch("heat", -3.1, -60.0, 0.5, False, "br")


def test_only_observed_years_and_known_epochs():
    assert max(cfg.GHSL_YEARS) == 2020 and min(cfg.GHSL_YEARS) == 1975
    assert max(cfg.JRC_WATER_YEARS) == 2021


def test_the_report_has_the_themes_asked_for():
    from naturametrics.services import report as R
    d = R.ReportData(lat=-3.1, lon=-60.0, place_data=[result("heat"), result("drivers")])
    for lang in ("pt", "en"):
        assert {"place_heat", "place_drivers"} <= {s.key for s in R.figure_specs(d, lang)}


def test_the_report_says_when_no_theme_was_asked_for():
    from naturametrics.services import report as R
    with_themes = R.build_report(R.ReportData(lat=-3.1, lon=-60.0, place_data=[result("heat")]))
    assert "2,5 °C mais quente" in repr(with_themes)
    assert "nenhum tema foi calculado" in repr(R.build_report(R.ReportData(lat=-3.1, lon=-60.0)))
