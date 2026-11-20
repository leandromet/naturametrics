"""Landscape metrics from the latest categorical MapBiomas classification."""

from __future__ import annotations

import logging
import math
from typing import Any

import pandas as pd

from ..config import mapbiomas as mb
from ..config.settings import (
    BUFFER_RADII_KM, EE_DEFAULT_SCALE_M, EE_MAX_PIXELS, EE_TILE_SCALE,
)
from .buffers import (
    BufferMode, BufferShape, buffer_collection,
    full_area_bbox, full_area_collection, full_area_geojson,
)
from .ee_client import get_ee
from .geo import Point, validate_for_analysis
from .provenance import Provenance

logger = logging.getLogger(__name__)


#: The per-radius summary — one row per buffer (or, in full-area mode, one row
#: for the single outer box). Diversity indices (shannon/simpson/
#: simpson_evenness) are always computed from HISTOGRAM_COLUMNS by
#: :func:`_diversity`, in :func:`_landscape_metrics_from_collection` for a
#: single point/full-area and in :func:`aggregate_landscape_metrics` for a
#: multi-selection sum — the *same* formula in both cases, applied to whatever
#: histogram is at hand, rather than a per-point value that a sum would then
#: have to (wrongly) average.
#:
#: ``meff_ha`` is the effective mesh size (Jaeger 2000) — a fragmentation/
#: connectivity proxy: the size a patch would need to be, alone in the
#: landscape, for a randomly placed pair of points to have the same chance of
#: falling in the same patch as they do here. It falls out of the same
#: vectorised patches already counted for ``largest_patch_ha``
#: (:func:`_vector_patch_stats`, one call for all three), which
#: is why it is always computed rather than gated behind its own button the
#: way the costlier true nearest-neighbour distance is (services.connectivity).
#: ``patch_area_sq_ha`` is the Σ(patch area²) numerator behind it, kept as its
#: own column for the same reason ``edge_m`` sits next to ``edge_density``: a
#: multi-selection sum can add it across independent buffers and only divide
#: once, at the end (see :func:`aggregate_landscape_metrics`).
METRIC_COLUMNS = [
    "radius_km", "area_ha", "patches", "patch_density",
    "largest_patch_ha", "largest_patch_pct", "edge_m", "edge_density",
    "mean_patch_ha", "patch_area_sq_ha", "meff_ha", "shannon", "simpson",
    "simpson_evenness",
]

#: The per-class histogram behind the summary above — same long format as
#: mapbiomas_history.land_cover_history, minus the year axis (this reads one
#: classification year, not a 40-year series).
HISTOGRAM_COLUMNS = ["radius_km", "class_id", "pixels", "area_ha"]


def _vector_patch_stats(image, fc, scale, tile_scale, max_pixels):
    """Patch count, largest patch and Σ(patch pixels²) for each zone of ``fc``.

    Patches are the 8-connected regions of one class of ``image`` *clipped to
    each zone*, vectorised with ``reduceToVectors`` and counted by
    ``countEvery``. This replaced ``connectedComponents`` /
    ``connectedPixelCount``, which (a) stop counting at 1024 pixels — Earth
    Engine's ceiling, ~92 ha at 30 m — so every larger patch read as ~92 ha and
    the largest-patch and effective-mesh figures were truncated, and (b) ran on
    the unclipped image, so a patch running past the zone counted its full
    size (a 0.5 km disc reported a largest patch of 117% of itself). Here a
    patch cut by the zone edge is cut, as in FRAGSTATS.

    Returns features with the property names the old reducers produced —
    ``countDistinct`` (patches), ``max`` (largest, pixels) and ``sum``
    (Σ pixels²) — plus the zone's own properties, and no geometry. Measured
    2026-10-27 on five discs up to 10 km: 0.3–0.7 s for all of them.
    """
    import ee

    def stats(feature):
        geom = feature.geometry()
        counts = image.clip(geom).reduceToVectors(
            reducer=ee.Reducer.countEvery(), geometry=geom, scale=scale,
            geometryType="polygon", eightConnected=True, labelProperty="class",
            maxPixels=max_pixels, tileScale=tile_scale,
        ).aggregate_array("count")
        return ee.Feature(None, feature.toDictionary().combine({
            "countDistinct": counts.size(),
            "max": counts.reduce(ee.Reducer.max()),
            "sum": counts.map(lambda c: ee.Number(c).pow(2)).reduce(ee.Reducer.sum()),
        }))

    return fc.map(stats)


def _diversity(hist_df: pd.DataFrame, radius_km: float) -> dict[str, float]:
    """Shannon / Gini-Simpson / Simpson's evenness for one radius's class-area
    histogram. The one formula, used identically for a single point's own
    classes and for several points' classes already pooled — see
    :func:`aggregate_landscape_metrics`.
    """
    sub = hist_df[hist_df["radius_km"] == radius_km] if not hist_df.empty else hist_df
    total = float(sub["area_ha"].sum()) if not sub.empty else 0.0
    if total <= 0:
        return {"shannon": 0.0, "simpson": 0.0, "simpson_evenness": 0.0}
    proportions = (sub["area_ha"] / total).to_numpy()
    shannon = -sum(p * math.log(p) for p in proportions if p > 0)
    simpson = 1.0 - float(sum(p * p for p in proportions))
    richness = int((proportions > 0).sum())
    evenness = simpson / (1.0 - 1.0 / richness) if richness > 1 else 0.0
    return {"shannon": shannon, "simpson": simpson, "simpson_evenness": evenness}


def _summary_from_properties(
    props: dict[str, Any], radius: float, pixel_area_m2: float, pixel_scale_m: float,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """One radius's summary row, plus its class histogram as long-format records."""
    histogram = props.get("histogram") or {}
    counts = {int(float(k)): float(v) for k, v in histogram.items() if float(v) > 0}
    pixels = sum(counts.values())
    area_ha = pixels * pixel_area_m2 / 10_000.0
    patches = float(props.get("patches") or 0)
    largest_pixels = float(props.get("largest_patch") or 0)
    edge_fraction = float(props.get("edge_fraction") or 0)
    largest_ha = largest_pixels * pixel_area_m2 / 10_000.0
    # Edge pixels converted to metres of edge via the native pixel scale — a
    # raster edge-density estimate, not a vector perimeter (kept as a raw
    # length, edge_m, alongside the ratio, so a multi-selection sum can add
    # lengths and areas separately and only divide once, at the end).
    edge_m = edge_fraction * pixels * pixel_scale_m
    # Σ(patch pixel-count²) across the buffer — see _vector_patch_stats: the
    # sum of each vectorised patch's pixel count squared, the *same* patches
    # as largest_patch above, equals
    # Σ(patch area²) once scaled by pixel_area_m2² (each patch's n_i pixels
    # each carry the value n_i, so summing them gives n_i² per patch).
    patch_size_sum = float(props.get("patch_size_sum") or 0)
    patch_area_sq_ha = patch_size_sum * (pixel_area_m2 ** 2) / 1e8
    summary = {
        "radius_km": float(radius),
        "area_ha": area_ha,
        "patches": patches,
        "patch_density": patches / max(area_ha, 1e-9),
        "largest_patch_ha": largest_ha,
        "largest_patch_pct": largest_ha / max(area_ha, 1e-9) * 100.0,
        "edge_m": edge_m,
        "edge_density": edge_m / max(area_ha, 1e-9),
        "mean_patch_ha": area_ha / max(patches, 1.0),
        "patch_area_sq_ha": patch_area_sq_ha,
        "meff_ha": patch_area_sq_ha / max(area_ha, 1e-9),
    }
    hist_records = [
        {"radius_km": float(radius), "class_id": class_id,
         "pixels": count, "area_ha": count * pixel_area_m2 / 10_000.0}
        for class_id, count in counts.items()
    ]
    return summary, hist_records


def _pixel_area_reduce(image: Any, fc: Any) -> Any:
    """Mean true pixel area (m²) per zone, measured on the grid of ``image`` — the image whose pixels
    the histogram, the patches and the edge count.

    ``pixelArea()`` reduced without ``crs`` is sampled on a lat/long grid, where a "30 m" pixel covers
    900 m² only at the equator (790 m² at 28°N, 580 m² at 50°N), while NLCD and the AAFC inventory
    (both Albers) count true 900 m² pixels: every area on the USA and Canada pages came out low, by
    1.14× at Aransas and 1.55× on Vancouver Island (found 2026-11-16; same cause as
    canada/services/aci_history._pixel_area_call, found 2026-10-29). MapBiomas is natively lat/long,
    so the Brazil page's numbers do not change.
    """
    import ee

    return ee.Image.pixelArea().reduceRegions(
        collection=fc, reducer=ee.Reducer.mean(),
        scale=EE_DEFAULT_SCALE_M, tileScale=EE_TILE_SCALE,
        # a stacked image carries one projection per band (all the same grid): read the first
        crs=image.select(0).projection())


def _landscape_metrics_from_collection(
    fc: Any,
    *,
    geometry: dict[str, Any] | None,
    point_label: str,
    mode: str,
    shape: str,
    radii_km: tuple[float, ...],
    year: int,
    image: Any = None,
    dataset_id: str | None = None,
    band_name: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, Provenance]:
    """Shared reduce/parsing body behind :func:`landscape_metrics` and
    :func:`full_area_landscape_metrics` — generic over where ``fc``'s geometry
    came from, same split as mapbiomas_history._history_from_collection.
    """
    import ee

    if image is None:       # MapBiomas, the Brazil page's default
        image = ee.Image(mb.MAPBIOMAS_COLLECTIONS[mb.MAPBIOMAS_DEFAULT_COLLECTION]).select(
            mb.band_for_year(year)).rename("class")
    neighbours = image.neighborhoodToBands(ee.Kernel.plus(1))
    edge = neighbours.neq(image).reduce(ee.Reducer.sum()).gt(0).rename("edge")

    reduced = image.reduceRegions(collection=fc, reducer=ee.Reducer.frequencyHistogram(),
                                  scale=EE_DEFAULT_SCALE_M, tileScale=EE_TILE_SCALE)
    # one call for patches, largest patch and Σ size² (see _vector_patch_stats)
    patch_reduced = _vector_patch_stats(image, fc, EE_DEFAULT_SCALE_M, EE_TILE_SCALE, EE_MAX_PIXELS)
    edge_reduced = edge.reduceRegions(collection=fc, reducer=ee.Reducer.mean(),
                                      scale=EE_DEFAULT_SCALE_M, tileScale=EE_TILE_SCALE)
    area_reduced = _pixel_area_reduce(image, fc)

    hist_info = reduced.getInfo()
    patch_info = largest_info = mesh_info = patch_reduced.getInfo()
    edge_info = edge_reduced.getInfo()
    area_info = area_reduced.getInfo()

    summaries: list[dict[str, Any]] = []
    hist_records: list[dict[str, Any]] = []
    for index, feature in enumerate(hist_info.get("features", [])):
        props = feature.get("properties", {})
        radius = float(props.get("radius_km", sorted(radii_km)[index]))
        patch_props = patch_info["features"][index].get("properties", {})
        largest_props = largest_info["features"][index].get("properties", {})
        mesh_props = mesh_info["features"][index].get("properties", {})
        edge_props = edge_info["features"][index].get("properties", {})
        area_props = area_info["features"][index].get("properties", {})
        summary, records = _summary_from_properties(
            {"histogram": props.get("histogram"),
             "patches": patch_props.get("countDistinct", patch_props.get("count")),
             "largest_patch": largest_props.get("max"),
             "patch_size_sum": mesh_props.get("sum"),
             "edge_fraction": edge_props.get("mean")},
            radius, float(area_props.get("mean") or 900.0), EE_DEFAULT_SCALE_M,
        )
        summaries.append(summary)
        hist_records.extend(records)

    summary_cols = [c for c in METRIC_COLUMNS if c not in ("shannon", "simpson", "simpson_evenness")]
    summary_df = pd.DataFrame.from_records(summaries, columns=summary_cols)
    hist_df = pd.DataFrame.from_records(hist_records, columns=HISTOGRAM_COLUMNS)

    # Diversity is computed here — not carried in `summaries` above — so that
    # a single point, a full-area box and a multi-selection sum
    # (aggregate_landscape_metrics) all get it from the exact same formula
    # applied to whatever histogram is at hand, rather than three subtly
    # different code paths.
    if not summary_df.empty:
        diversity = [_diversity(hist_df, r) for r in summary_df["radius_km"]]
        summary_df["shannon"] = [d["shannon"] for d in diversity]
        summary_df["simpson"] = [d["simpson"] for d in diversity]
        summary_df["simpson_evenness"] = [d["simpson_evenness"] for d in diversity]
    else:
        for col in ("shannon", "simpson", "simpson_evenness"):
            summary_df[col] = pd.Series(dtype="float64")
    summary_df = summary_df[METRIC_COLUMNS]

    prov = Provenance(
        name="landscape_metrics",
        dataset_id=dataset_id or mb.MAPBIOMAS_COLLECTIONS[mb.MAPBIOMAS_DEFAULT_COLLECTION],
        bands=[band_name or mb.band_for_year(year)], scale_m=EE_DEFAULT_SCALE_M,
        reducer="frequencyHistogram + reduceToVectors patches + neighbourhood edge",
        pixel_area_basis="mean ee.Image.pixelArea() per buffer, on the land-cover image's own grid",
        max_pixels=EE_MAX_PIXELS, tile_scale=EE_TILE_SCALE,
        geometry=geometry,
        extra={"year": year, "buffer_mode": mode, "buffer_shape": shape,
               "radii_km": list(radii_km), "point": point_label,
               "connectivity": "8-neighbour", "edge_basis": "native raster pixels",
               # patches vectorised per zone, no size cap (_vector_patch_stats)
               "patches": "reduceToVectors, 8-connected, clipped to each zone",},
    )
    logger.info("Landscape metrics for %s: %s radii, %s classes", point_label,
                len(summary_df), len(hist_df))
    return summary_df, hist_df, prov


def landscape_metrics_on(
    p: Point,
    image: Any,
    *,
    dataset_id: str,
    band_name: str,
    radii_km: tuple[float, ...] = BUFFER_RADII_KM,
    mode: BufferMode = "disc",
    shape: BufferShape = "circle",
) -> tuple[pd.DataFrame, pd.DataFrame, Provenance]:
    """The same metrics on any single-band categorical image (NLCD, AAFC, …), renamed ``class``
    by the caller. Patches, edge and diversity are computed the same way as for MapBiomas.
    The caller validates the point against its own country (this module is the Brazil page's)."""
    get_ee()
    fc = buffer_collection(p, radii_km, mode, shape)
    return _landscape_metrics_from_collection(
        fc, geometry=p.to_geojson(), point_label=str(p), mode=mode, shape=shape,
        radii_km=radii_km, year=0, image=image, dataset_id=dataset_id, band_name=band_name,
    )


def landscape_metrics(
    p: Point,
    radii_km: tuple[float, ...] = BUFFER_RADII_KM,
    mode: BufferMode = "disc",
    shape: BufferShape = "circle",
    year: int = mb.MAPBIOMAS_YEAR_END,
) -> tuple[pd.DataFrame, pd.DataFrame, Provenance]:
    """Landscape metrics for one point's buffers.

    Patches are contiguous 8-neighbour regions of equal MapBiomas class. NP and
    LPI come from patches vectorised per buffer (_vector_patch_stats, no size
    cap); ED is the native-raster boundary
    estimate. Diversity metrics (shannon/simpson/simpson_evenness) are computed
    from the returned histogram by :func:`_diversity`, not carried as columns
    here — see :func:`aggregate_landscape_metrics` for why.
    """
    get_ee()
    validate_for_analysis(p)
    fc = buffer_collection(p, radii_km, mode, shape)
    return _landscape_metrics_from_collection(
        fc, geometry=p.to_geojson(), point_label=str(p), mode=mode, shape=shape,
        radii_km=radii_km, year=year,
    )


def full_area_landscape_metrics(
    points: list[Point],
    radii_km: tuple[float, ...] = BUFFER_RADII_KM,
    shape: BufferShape = "circle",
    year: int = mb.MAPBIOMAS_YEAR_END,
) -> tuple[pd.DataFrame, pd.DataFrame, Provenance]:
    """Landscape metrics over the single bounding box enclosing every selected
    point's outer buffer.

    Unlike a per-point sum, patch identity here is unambiguous: there is
    exactly one region, so NP/LPI/ED mean exactly what they mean for a single
    point — this is the "área total" reading of landscape metrics, not an
    aggregation across separate landscapes.
    """
    get_ee()
    bbox = full_area_bbox(points, radii_km, shape)
    fc = full_area_collection(points, radii_km, shape, bbox=bbox)
    summary_df, hist_df, prov = _landscape_metrics_from_collection(
        fc, geometry=full_area_geojson(points, radii_km, shape, bbox=bbox),
        point_label=f"{len(points)} points (full area)", mode="full_area",
        shape=shape, radii_km=radii_km, year=year,
    )
    prov.extra["n_points"] = len(points)
    prov.extra["outer_radius_km"] = max(radii_km)
    prov.extra["bbox_wgs84"] = list(bbox)
    return summary_df, hist_df, prov


def region_landscape_metrics(
    geom: Any,
    label: str,
    year: int = mb.MAPBIOMAS_YEAR_END,
) -> tuple[pd.DataFrame, pd.DataFrame, Provenance]:
    """Landscape metrics over a user-drawn/uploaded region — the polygon
    counterpart of :func:`full_area_landscape_metrics`. Patch identity is
    unambiguous here for the same reason it is in full-area mode: exactly one
    region, so NP/LPI/ED mean exactly what they mean for a single point.
    """
    from .region_geometry import region_collection, region_geojson

    get_ee()
    fc = region_collection(geom, label)
    summary_df, hist_df, prov = _landscape_metrics_from_collection(
        fc, geometry=region_geojson(geom, label), point_label=label,
        mode="region", shape="polygon", radii_km=(0.0,), year=year,
    )
    prov.extra["region_label"] = label
    return summary_df, hist_df, prov


def aggregate_landscape_metrics(
    summaries: list[pd.DataFrame], histograms: list[pd.DataFrame],
) -> pd.DataFrame:
    """Sum several conglomerados' landscape metrics into one, per radius.

    ``area_ha``, ``patches``, ``edge_m`` and ``patch_area_sq_ha`` **add** — the
    same "sum over sampling units, overlap counted in each" reading
    ``aggregate_histories`` gives the land-cover sum (patches at different
    points are, by construction, never the same patch, so Σ(patch area²) over
    the combined set is simply the sum of each point's own Σ(patch area²)).
    ``largest_patch_ha`` takes the **max** across points (the single biggest
    patch found in any contributing buffer — a sum or average of "the
    largest" would not describe anything real). ``meff_ha`` is **recomputed**
    from the summed ``patch_area_sq_ha``/``area_ha``, same reasoning as
    ``edge_density``/``patch_density``/``mean_patch_ha`` below. Shannon/
    Simpson/evenness are **recomputed from the pooled class-area histogram**,
    not averaged: an average of diversity indices is not the diversity of the
    combined landscape, the same reasoning that keeps area_pct out of the
    per-point land-cover frames and recomputes it after summing.
    """
    summaries = [s for s in summaries if s is not None and not s.empty]
    histograms = [h for h in histograms if h is not None and not h.empty]
    if not summaries:
        return pd.DataFrame(columns=METRIC_COLUMNS)

    combined_summary = pd.concat(summaries, ignore_index=True)
    combined_hist = (pd.concat(histograms, ignore_index=True) if histograms
                     else pd.DataFrame(columns=HISTOGRAM_COLUMNS))

    agg = combined_summary.groupby("radius_km", as_index=False).agg(
        area_ha=("area_ha", "sum"),
        patches=("patches", "sum"),
        edge_m=("edge_m", "sum"),
        patch_area_sq_ha=("patch_area_sq_ha", "sum"),
        largest_patch_ha=("largest_patch_ha", "max"),
    )
    safe_area = agg["area_ha"].clip(lower=1e-9)
    agg["patch_density"] = agg["patches"] / safe_area
    agg["largest_patch_pct"] = agg["largest_patch_ha"] / safe_area * 100.0
    agg["edge_density"] = agg["edge_m"] / safe_area
    agg["mean_patch_ha"] = agg["area_ha"] / agg["patches"].clip(lower=1.0)
    agg["meff_ha"] = agg["patch_area_sq_ha"] / safe_area

    diversity = [_diversity(combined_hist, r) for r in agg["radius_km"]]
    agg["shannon"] = [d["shannon"] for d in diversity]
    agg["simpson"] = [d["simpson"] for d in diversity]
    agg["simpson_evenness"] = [d["simpson_evenness"] for d in diversity]

    return agg[METRIC_COLUMNS].sort_values("radius_km").reset_index(drop=True)
