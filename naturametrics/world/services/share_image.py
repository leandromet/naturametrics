"""The share image of the world page (see ``services/share_image.py``): the country, GLC-FCS30D."""

from __future__ import annotations

from functools import lru_cache

from ...services.share_image import Page
from ..config import glc
from ..config.countries import name_of

#: U.S. Department of State boundaries (public domain), used only to look up a name.
COUNTRIES_ASSET = "USDOS/LSIB/2017"


@lru_cache(maxsize=2048)
def _country(lat: float, lon: float) -> str:
    import ee

    from ...services.ee_client import get_ee
    get_ee()
    names = (ee.FeatureCollection(COUNTRIES_ASSET).filterBounds(ee.Geometry.Point([lon, lat]))
             .aggregate_array("COUNTRY_NA").getInfo())
    return names[0] if len(set(names)) == 1 else ""


def place(lat: float, lon: float, lang: str) -> str:
    """The country; empty over the sea and in a disputed area, where the title says the coordinates."""
    return name_of(_country(round(lat, 4), round(lon, 4)), lang)


def _image(year: int, lat: float, lon: float, bbox):
    from .glc_history import glc_year_image
    return glc_year_image(year, bbox)


WORLD = Page(
    key="world", path="/mundo/", country={},
    groups={
        "forest": glc.FOREST, "wetland": glc.WETLAND, "open": glc.GRASS_SHRUB,
        "farm": glc.CROPLAND, "built": glc.URBAN, "water": glc.WATER,
        "bare": frozenset({200, 201, 202}), "ice": frozenset({220}),
    },
    no_data=glc.NO_DATA,
    source={"pt": "GLC-FCS30D, Zhang e outros, 2021 (CC BY 4.0)",
            "en": "GLC-FCS30D, Zhang and others, 2021 (CC BY 4.0)"},
    vis=glc.GLC_VIS, label=glc.label, color=glc.color, image=_image, place=place)
