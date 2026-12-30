"""The share image of the USA page (see ``services/share_image.py``): county and state, NLCD."""

from __future__ import annotations

from functools import lru_cache

from ...services.geo import point
from ...services.share_image import Page
from ..config import nlcd

#: U.S. Census Bureau boundaries (public domain), used only to look up a name.
COUNTIES_ASSET = "TIGER/2026/Counties"
#: State FIPS code → (English, Portuguese where it differs).
STATES = {
    "01": ("Alabama",), "02": ("Alaska", "Alasca"), "04": ("Arizona",), "05": ("Arkansas",),
    "06": ("California", "Califórnia"), "08": ("Colorado",), "09": ("Connecticut",), "10": ("Delaware",),
    "11": ("District of Columbia", "Distrito de Colúmbia"), "12": ("Florida", "Flórida"),
    "13": ("Georgia", "Geórgia"), "15": ("Hawaii", "Havaí"), "16": ("Idaho",), "17": ("Illinois",),
    "18": ("Indiana",), "19": ("Iowa",), "20": ("Kansas",), "21": ("Kentucky",),
    "22": ("Louisiana", "Luisiana"), "23": ("Maine",), "24": ("Maryland",), "25": ("Massachusetts",),
    "26": ("Michigan",), "27": ("Minnesota",), "28": ("Mississippi",), "29": ("Missouri",),
    "30": ("Montana",), "31": ("Nebraska",), "32": ("Nevada",), "33": ("New Hampshire",),
    "34": ("New Jersey", "Nova Jersey"), "35": ("New Mexico", "Novo México"),
    "36": ("New York", "Nova York"), "37": ("North Carolina", "Carolina do Norte"),
    "38": ("North Dakota", "Dakota do Norte"), "39": ("Ohio",), "40": ("Oklahoma",), "41": ("Oregon",),
    "42": ("Pennsylvania", "Pensilvânia"), "44": ("Rhode Island",),
    "45": ("South Carolina", "Carolina do Sul"), "46": ("South Dakota", "Dakota do Sul"),
    "47": ("Tennessee",), "48": ("Texas",), "49": ("Utah",), "50": ("Vermont",),
    "51": ("Virginia", "Virgínia"), "53": ("Washington",), "54": ("West Virginia", "Virgínia Ocidental"),
    "55": ("Wisconsin",), "56": ("Wyoming",),
}


@lru_cache(maxsize=2048)
def _county(lat: float, lon: float) -> tuple[str, str]:
    import ee

    from ...services.ee_client import get_ee
    get_ee()
    got = (ee.FeatureCollection(COUNTIES_ASSET).filterBounds(ee.Geometry.Point([lon, lat]))
           .first().toDictionary(["NAMELSAD", "STATEFP"]).getInfo())
    return got["NAMELSAD"], got["STATEFP"]


def place(lat: float, lon: float, lang: str) -> str:
    county, fips = _county(round(lat, 4), round(lon, 4))
    names = STATES.get(fips)
    if not names:
        return county
    if lang == "pt" and county.endswith(" County"):
        county = "Condado de " + county.removesuffix(" County")
    return f"{county}, {names[-1] if lang == 'pt' else names[0]}"


def _image(year: int, lat: float, lon: float, bbox):
    from .geo import region_of
    from .nlcd_history import nlcd_year_image
    return nlcd_year_image(year, region_of(point(lat=lat, lon=lon)) or "conus")


USA = Page(
    key="us", path="/usa/", country={"pt": "Estados Unidos", "en": "United States"},
    groups={
        "forest": nlcd.FOREST, "wetland": nlcd.WETLAND, "open": nlcd.GRASS_SHRUB,
        "farm": nlcd.CROPLAND, "built": nlcd.URBAN, "water": nlcd.WATER,
        "bare": frozenset({31}), "ice": frozenset({12}),
    },
    no_data=nlcd.NO_DATA,
    source={"pt": "USGS, NLCD (domínio público)", "en": "USGS, NLCD (public domain)"},
    vis=nlcd.NLCD_VIS, label=nlcd.label, color=nlcd.color, image=_image, place=place)
