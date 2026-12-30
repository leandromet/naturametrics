"""City and people, ground heat, water, night lights and causes of tree loss, for one area, on request.

One Earth Engine request per theme, only when the reader asks, kept in memory afterwards. Each function
returns plain rows; the words, the chart and the table are made from them by ``place_view.py``.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict
from typing import Any

from ..config import place_data as cfg
from .buffers import buffer_geometries
from .ee_client import get_ee
from .geo import Point, point

logger = logging.getLogger(__name__)

_TTL_S = 24 * 3600
_MAX = 256
_cache: "OrderedDict[tuple, tuple[float, dict]]" = OrderedDict()
_lock = threading.Lock()


class AreaTooSmall(ValueError):
    """The cells of this theme are too large for the area."""


def _area(p: Point, radius_km: float, square: bool):
    return buffer_geometries(p, (float(radius_km),), "disc", "square" if square else "circle")[0][1]


def hides_population(page: str, p: Point) -> bool:
    """See ``config.place_data.POPULATION_HIDDEN_ON``. When the country is not known, hidden."""
    if page in cfg.POPULATION_HIDDEN_ON:
        return True
    if "ca" not in cfg.POPULATION_HIDDEN_ON or page == "br":
        return False
    from ..canada.services.geo import in_canada
    if not in_canada(p):
        return False
    try:
        from ..world.services.share_image import place
        return place(p.lat, p.lon, "en") in ("", "Canada")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Country lookup failed: %s", exc)
        return True


def _city(p, radius_km, square, page) -> dict:
    import ee

    geom = _area(p, radius_km, square)
    first, last = f"{cfg.GHSL_YEARS[0]}-01-01", f"{cfg.GHSL_YEARS[-1] + 1}-01-01"
    built = ee.ImageCollection(cfg.GHSL_BUILT).select("built_surface").filterDate(first, last).toBands()
    people = not hides_population(page, p)
    stack = built
    if people:
        stack = built.addBands(ee.ImageCollection(cfg.GHSL_POP).filterDate(first, last).toBands())
    # Each cell is a count: summed on its own grid, a cell cut by the edge counts by the part inside.
    grid = ee.Image(ee.ImageCollection(cfg.GHSL_BUILT).first()).projection()
    got = stack.addBands(ee.Image.pixelArea().rename("area")).reduceRegion(
        reducer=ee.Reducer.sum(), geometry=geom, crs=grid.wkt(), crsTransform=cfg.GHSL_TRANSFORM,
        maxPixels=1e9).getInfo()
    total = float(got["area"])
    rows = []
    for y in cfg.GHSL_YEARS:
        b = got.get(f"{y}_built_surface")
        if b is None:
            continue
        row = {"year": y, "built_ha": float(b) / 1e4, "built_pct": 100 * float(b) / total}
        if people:
            row["people"] = float(got.get(f"{y}_population_count") or 0.0)
        rows.append(row)
    if not any(r["built_ha"] or r.get("people") for r in rows):
        rows = []
    return {"rows": rows, "people_hidden": not people, "scale_m": 100}


def _heat(p, radius_km, square, page) -> dict:
    import ee

    inside = _area(p, radius_km, square)
    ring = _area(p, 2 * radius_km, square).difference(inside, 10)
    col = ee.ImageCollection(cfg.LST)

    def good(image):
        def one(band, qc):
            q = image.select(qc)
            # bits 0-1: 0 good, 1 usable, 2-3 no value; bits 6-7: error up to 1, 2, 3, over 3 K
            keep = q.bitwiseAnd(3).lte(1).And(q.rightShift(6).bitwiseAnd(3).lte(1))
            return image.select(band).updateMask(keep).multiply(0.02).subtract(273.15)
        return one("LST_Day_1km", "QC_Day").rename("day").addBands(one("LST_Night_1km", "QC_Night").rename("night"))

    parts = []
    for y in cfg.LST_YEARS:
        s = col.filterDate(f"{y}-01-01", f"{y + 1}-01-01").map(good)
        n = s.count()
        parts.append(s.mean().updateMask(n.gte(cfg.LST_MIN_WEEKS)).rename([f"day_{y}", f"night_{y}"]))
    found = ee.Image.cat(parts).reduceRegions(
        collection=ee.FeatureCollection([ee.Feature(inside, {"w": "in"}), ee.Feature(ring, {"w": "out"})]),
        reducer=ee.Reducer.mean(), crs=ee.Image(col.first()).select(0).projection(), tileScale=4).getInfo()
    v = {f["properties"]["w"]: f["properties"] for f in found["features"]}
    rows = []
    for y in cfg.LST_YEARS:
        row = {"year": y}
        for t in ("day", "night"):
            a, b = v["in"].get(f"{t}_{y}"), v["out"].get(f"{t}_{y}")
            row[t], row[f"{t}_ring"] = a, b
            row[f"{t}_diff"] = a - b if a is not None and b is not None else None
        if any(row[k] is not None for k in ("day", "night")):
            rows.append(row)
    return {"rows": rows, "scale_m": 927}


def _water(p, radius_km, square, page) -> dict:
    import ee

    geom, area = _area(p, radius_km, square), ee.Image.pixelArea()
    if page == "br":
        years = cfg.MAPBIOMAS_WATER_YEARS
        water = ee.Image(cfg.MAPBIOMAS_WATER).select([f"classification_{y}" for y in years])
        got = water.eq(1).unmask(0).multiply(area).reduceRegion(
            reducer=ee.Reducer.sum(), geometry=geom, scale=30, maxPixels=1e9, tileScale=4).getInfo()
        rows = [{"year": y, "water_ha": float(got.get(f"classification_{y}") or 0) / 1e4} for y in years]
        return {"rows": rows if any(r["water_ha"] for r in rows) else [], "source": "water_br", "scale_m": 30}
    years = cfg.JRC_WATER_YEARS
    # Cells never seen with water are masked: "no data" (0) exists only where water was seen in some year,
    # so what a year missed is measured against those cells.
    col = ee.ImageCollection(cfg.JRC_WATER)
    parts = []
    for y in years:
        w = ee.Image(col.filter(ee.Filter.eq("system:index", str(y))).first())
        parts += [w.eq(c).multiply(area).rename(f"{k}_{y}") for c, k in ((0, "none"), (1, "land"), (2, "part"), (3, "all"))]
    got = ee.Image.cat(parts).reduceRegion(
        reducer=ee.Reducer.sum(), geometry=geom, scale=30, maxPixels=1e9, tileScale=4).getInfo()
    rows, skipped = [], []
    for y in years:
        none, land, part, all_year = (float(got.get(f"{k}_{y}") or 0) / 1e4 for k in ("none", "land", "part", "all"))
        seen = none + land + part + all_year
        if not seen:
            continue
        if 100 * none / seen > cfg.WATER_MAX_NO_DATA_PCT:
            skipped.append(y)
            continue
        rows.append({"year": y, "all_ha": all_year, "part_ha": part, "water_ha": part + all_year})
    return {"rows": rows if any(r["water_ha"] for r in rows) else [], "skipped": skipped, "scale_m": 30}


def _lights(p, radius_km, square, page) -> dict:
    import ee

    col = ee.ImageCollection(cfg.LIGHTS)

    def clear(image):
        return image.select("avg_rad").updateMask(image.select("cf_cvg").gt(0))

    parts = [col.filterDate(f"{y}-01-01", f"{y + 1}-01-01").map(clear).median().rename(f"y{y}")
             for y in cfg.LIGHTS_YEARS]
    got = ee.Image.cat(parts).reduceRegion(
        reducer=ee.Reducer.mean(), geometry=_area(p, radius_km, square),
        crs=ee.Image(col.first()).select(0).projection(), maxPixels=1e9).getInfo()
    rows = [{"year": y, "light": max(0.0, float(got[f"y{y}"]))} for y in cfg.LIGHTS_YEARS
            if got.get(f"y{y}") is not None]
    return {"rows": rows, "scale_m": 464}


def _drivers(p, radius_km, square, page) -> dict:
    import ee

    gfc = ee.Image(cfg.HANSEN)
    lost = gfc.select("loss").eq(1).And(gfc.select("treecover2000").gte(cfg.HANSEN_TREECOVER_THRESHOLD))
    cause = ee.Image(cfg.DRIVERS).select("classification").unmask(0)
    got = ee.Image.pixelArea().updateMask(lost).addBands(cause).reduceRegion(
        reducer=ee.Reducer.sum().group(groupField=1, groupName="c"), geometry=_area(p, radius_km, square),
        scale=30, maxPixels=1e9, tileScale=4).getInfo()
    rows = [{"cause": cfg.DRIVER_KEYS.get(int(g["c"]), "unknown"), "loss_ha": float(g["sum"]) / 1e4}
            for g in got.get("groups") or []]
    total = sum(r["loss_ha"] for r in rows)
    for r in rows:
        r["loss_pct"] = 100 * r["loss_ha"] / total if total else 0.0
    rows.sort(key=lambda r: (r["cause"] == "unknown", -r["loss_ha"]))
    return {"rows": rows if total >= 0.05 else [], "total_ha": total, "scale_m": 30}


_RUN = {"city": _city, "heat": _heat, "water": _water, "lights": _lights, "drivers": _drivers}


def fetch(theme: str, lat: float, lon: float, radius_km: float, square: bool = False, page: str = "br") -> dict[str, Any]:
    """One theme for one area. Blocking: run it off the event loop."""
    if float(radius_km) < cfg.MIN_RADIUS_KM[theme]:
        raise AreaTooSmall(theme)
    # the page changes the answer only for the source of water and for the number of people
    key = (theme, round(lat, 5), round(lon, 5), float(radius_km), bool(square), page)
    with _lock:
        hit = _cache.get(key)
        if hit and time.time() - hit[0] < _TTL_S:
            _cache.move_to_end(key)
            return hit[1]
    get_ee()
    t0 = time.time()
    out = _RUN[theme](point(lat=lat, lon=lon), float(radius_km), bool(square), page)
    out.update(theme=theme, dataset=cfg.DATASETS[out.get("source", theme)], radius_km=float(radius_km),
               square=bool(square))
    logger.info("Place data %s: %.1f s", key, time.time() - t0)
    with _lock:
        _cache[key] = (time.time(), out)
        while len(_cache) > _MAX:
            _cache.popitem(last=False)
    return out
