"""The share image of the Canada page (see ``services/share_image.py``).

The place is named down to the province and no further. A smaller name could be that of a specific
Indigenous area, and this app does not name, map or analyse those; the coordinates follow the
province. Nunavut is left out of the list for the same reason: there the title says the coordinates.
"""

from __future__ import annotations

from functools import lru_cache

from ...services.share_image import Page
from ..config import aafc

#: Open boundaries (geoBoundaries, CC BY 4.0), used only to look up the province's name.
PROVINCES_ASSET = "WM/geoLab/geoBoundaries/600/ADM1"
PROVINCES_PT = {
    "Alberta": "Alberta", "British Columbia": "Colúmbia Britânica", "Manitoba": "Manitoba",
    "New Brunswick": "Nova Brunswick", "Newfoundland and Labrador": "Terra Nova e Labrador",
    "Northwest Territories": "Territórios do Noroeste", "Nova Scotia": "Nova Escócia",
    "Ontario": "Ontário", "Prince Edward Island": "Ilha do Príncipe Eduardo", "Quebec": "Quebec",
    "Saskatchewan": "Saskatchewan", "Yukon": "Yukon",
}


@lru_cache(maxsize=2048)
def _province(lat: float, lon: float) -> str:
    import ee

    from ...services.ee_client import get_ee
    get_ee()
    names = (ee.FeatureCollection(PROVINCES_ASSET).filter(ee.Filter.eq("shapeGroup", "CAN"))
             .filterBounds(ee.Geometry.Point([lon, lat])).aggregate_array("shapeName").getInfo())
    return next((n for n in names if n in PROVINCES_PT), "")


def place(lat: float, lon: float, lang: str) -> str:
    name = _province(round(lat, 2), round(lon, 2))
    return PROVINCES_PT[name] if name and lang == "pt" else name


def _image(year: int, lat: float, lon: float, bbox):
    from .aci_history import aci_year_image
    return aci_year_image(year).select(0)


CANADA = Page(
    key="ca", path="/canada/", country={"pt": "Canadá", "en": "Canada"},
    groups={
        "forest": aafc.FOREST, "wetland": aafc.WETLAND, "open": aafc.GRASS_SHRUB,
        "farm": aafc.CROPLAND, "built": aafc.URBAN, "water": aafc.WATER,
        "bare": aafc.BARREN, "burnt": aafc.BURNT,
    },
    no_data=aafc.NO_DATA,
    source={"pt": "Inventário Anual de Culturas, Agriculture and Agri-Food Canada (licença aberta do Canadá)",
            "en": "Annual Crop Inventory, Agriculture and Agri-Food Canada (Open Government Licence)"},
    vis=aafc.ACI_VIS, label=aafc.label, color=aafc.color, image=_image, place=place)
