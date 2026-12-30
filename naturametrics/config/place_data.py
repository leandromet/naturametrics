"""The "more about this place" themes: assets, native grids, years. Texts are in
``translations/place_data.py``; every asset, unit and licence was checked in the Earth Engine
catalogue on 2026-12-29."""

from __future__ import annotations

from .settings import HANSEN_TREECOVER_THRESHOLD  # noqa: F401

THEMES = ("city", "heat", "water", "lights", "drivers")

#: Pages where the number of PEOPLE is not calculated nor shown (built area is). The owner decides
#: later; to show it, take the page key out. A point in Canada opened on the world page follows "ca".
POPULATION_HIDDEN_ON: frozenset[str] = frozenset({"ca"})

GHSL_BUILT = "JRC/GHSL/P2023A/GHS_BUILT_S"          # band built_surface, m² of building per 100 m cell
GHSL_POP = "JRC/GHSL/P2023A/GHS_POP"                # band population_count, people per 100 m cell
#: 2025 and 2030 are in the collection too, and are projections: left out.
GHSL_YEARS = tuple(range(1975, 2021, 5))
#: Origin and size of the Mollweide grid. Counts are only right when they are summed on it.
GHSL_TRANSFORM = [100, 0, -18041000, 0, -100, 9000000]

LST = "MODIS/061/MYD11A2"                           # 8-day means, 926.6 m, kelvin × 50
LST_YEARS = tuple(range(2003, 2026))
LST_MIN_WEEKS = 5                                   # fewer good 8-day periods than this: no value for the year
LST_DRIFT_YEAR = 2022                               # Aqua left its fixed hour

JRC_WATER = "JRC/GSW1_4/YearlyHistory"              # 0 no data, 1 land, 2 part of the year, 3 all year; ends in 2021
JRC_WATER_YEARS = tuple(range(1984, 2022))
WATER_MAX_NO_DATA_PCT = 5.0                         # a year with more of the area unseen is left out
MAPBIOMAS_WATER = ("projects/mapbiomas-public/assets/brazil/water/collection5/"
                   "mapbiomas_brazil_collection5_water_annual_v4")
MAPBIOMAS_WATER_YEARS = tuple(range(1985, 2026))

LIGHTS = "NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG"       # avg_rad, nW/cm²/sr, 463.8 m
LIGHTS_YEARS = tuple(range(2014, 2026))             # full years

DRIVERS = "projects/landandcarbon/assets/wri_gdm_drivers_forest_loss_1km/v1_3_2001_2025"
HANSEN = "UMD/hansen/global_forest_change_2025_v1_13"
DRIVER_KEYS = {1: "farm", 2: "commodity", 3: "shifting", 4: "logging", 5: "wildfire", 6: "settlement",
               7: "natural", 0: "unknown"}

#: Smallest radius (km) with a few whole cells inside.
MIN_RADIUS_KM = {"city": 0.5, "heat": 2.0, "water": 0.5, "lights": 1.0, "drivers": 1.0}

DATASETS = {"city": f"{GHSL_BUILT}; {GHSL_POP}", "heat": LST, "water": JRC_WATER,
            "water_br": MAPBIOMAS_WATER, "lights": LIGHTS, "drivers": f"{DRIVERS}; {HANSEN}"}
