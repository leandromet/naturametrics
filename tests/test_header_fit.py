"""The four headers on a phone: every button says something, and the actions are icons below 1280 px."""

import importlib

import pytest

from naturametrics.components import header_fit

LINKS = {"": ("CA", "US"), "canada.": ("BR", "US"), "usa.": ("BR", "CA"), "world.": ("BR", "CA", "US")}


@pytest.mark.parametrize("page", LINKS)
def test_header_has_the_phone_forms(page):
    drawn = str(importlib.import_module(f"naturametrics.{page}components.layout").header())
    for code in LINKS[page]:
        assert f'"{code}"' in drawn
    assert "max-width: 767px" in drawn


def test_words_wait_for_room():
    assert header_fit.ACTION_TEXT.index("block") == 4 and header_fit.SUBTITLE.index("block") == 5
