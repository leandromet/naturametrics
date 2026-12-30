"""services/result_view.py: sentence, simple classes and "then and now" on the four pages."""

import re
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from naturametrics.canada.services.share_image import CANADA  # noqa: E402
from naturametrics.canada.config import aafc  # noqa: E402
from naturametrics.config import mapbiomas as mb  # noqa: E402
from naturametrics.services import result_view as rv  # noqa: E402
from naturametrics.services.share_image import BRAZIL  # noqa: E402
from naturametrics.translations.result_view import VIEW_EN, VIEW_PT  # noqa: E402
from naturametrics.usa.config import nlcd  # noqa: E402
from naturametrics.usa.services.share_image import USA  # noqa: E402
from naturametrics.world.config import glc  # noqa: E402
from naturametrics.world.services.share_image import WORLD  # noqa: E402

PAGES = {"br": BRAZIL, "ca": CANADA, "us": USA, "world": WORLD}


def _every_class(page):
    """Two years with every class the page groups, one unknown class and the "no data" codes."""
    codes = sorted({c for g in page.groups.values() for c in g} | set(page.no_data) | {9999})
    return pd.DataFrame([{"radius_km": r, "year": y, "class_id": c, "area_ha": 10.0 + i * (1 + y - 2000) * r}
                         for r in (1.0, 5.0) for y in (2000, 2001) for i, c in enumerate(codes)])


@pytest.mark.parametrize("key", PAGES)
def test_simple_and_full_classes_have_the_same_total(key):
    page, df = PAGES[key], _every_class(PAGES[key])
    for r in (1.0, 5.0):
        full = df[df["radius_km"] == r].groupby("year")["area_ha"].sum()
        simple = rv.simple_history(page, df, r).groupby("year")["area_ha"].sum()
        assert simple.to_dict() == pytest.approx(full.to_dict())
        fig = rv.simple_figure(page, df, r, "pt")
        drawn = [sum(t.y[i] for t in fig.data) for i in range(2)]
        assert drawn == pytest.approx(list(full))
        pct = rv.simple_figure(page, df, r, "pt", normalise=True)
        assert [sum(t.y[i] for t in pct.data) for i in range(2)] == pytest.approx([100, 100])


@pytest.mark.parametrize("key", PAGES)
def test_no_class_is_in_two_groups(key):
    codes = [c for g in PAGES[key].groups.values() for c in g]
    assert len(codes) == len(set(codes))


ROWS = pd.DataFrame([{"radius_km": 5.0, "year": y, "class_id": c, "area_ha": a}
                     for y, v in {1985: {3: 20, 15: 40, 33: 40}, 2003: {3: 5, 15: 55, 33: 40},
                                  2025: {3: 30, 15: 34, 33: 36}}.items() for c, a in v.items()])


def test_the_opening_names_the_low_point_and_the_kind_of_area():
    assert rv.opening(BRAZIL, ROWS, 5.0, "pt") == (
        "A floresta cobria 20% deste círculo em 1985 e 30% em 2025, com o ponto mais baixo em 2003: 5%.")
    assert "of the chosen area" in rv.opening(BRAZIL, ROWS, 5.0, "en", area=VIEW_EN["area_chosen"])
    assert rv.opening(BRAZIL, [], 5.0, "pt") == rv.opening(BRAZIL, ROWS, 2.0, "pt") == ""


def test_the_table_and_the_two_dots_say_the_same():
    rows = rv.then_now_rows(BRAZIL, ROWS, 5.0, "pt")
    assert [r["name"] for r in rows] == ["Agropecuária", "Água", "Floresta"]
    assert rows[2] == {"name": "Floresta", "color": rows[2]["color"], "then": "20,0%", "now": "30,0%", "diff": "+10,0"}
    assert rv.years(BRAZIL, ROWS, 5.0) == ("1985", "2025")
    fig = rv.then_now_figure(BRAZIL, ROWS, 5.0, "pt")
    then, now = [t for t in fig.data if t.mode == "markers"]
    assert dict(zip(then.y, then.x))["Floresta"] == 20 and dict(zip(now.y, now.x))["Floresta"] == 30


def test_both_languages_have_the_same_words():
    assert VIEW_PT.keys() == VIEW_EN.keys()


@pytest.mark.parametrize("path, name", [("naturametrics.state", "AppState"), ("naturametrics.canada.state", "CanadaState"),
                                        ("naturametrics.usa.state", "USState"), ("naturametrics.world.state", "WorldState")])
def test_the_page_redraws_when_the_result_the_radius_or_the_language_changes(path, name):
    import importlib
    state = getattr(importlib.import_module(path), name)
    for var in ("opening_sentence", "then_now_figure", "then_now_rows", "history_figure", "summary_rows"):
        deps = set().union(*state.computed_vars[var]._deps(objclass=state).values())
        assert {"_history", "selected_radius"} <= deps or {"_history", "_chart_radius"} <= deps, (var, deps)
    deps = set().union(*state.computed_vars["history_figure"]._deps(objclass=state).values())
    assert {"class_view", "language"} <= deps
