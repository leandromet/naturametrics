"""Naturametrics — land-use history and landscape analysis.

App entry point. See doc/ for premises, architecture and roadmap.
"""

from __future__ import annotations

import logging

import reflex as rx

from .api import register as register_api
from .canada.pages.index import canada_index
from .canada.state import CanadaState
from .usa.pages.index import usa_index
from .usa.state import USState
from .world.pages.index import world_index
from .world.state import WorldState
from .components.layout import ACCENT
from .config.settings import GA_MEASUREMENT_ID
from .pages.demonstracao import demonstracao, walkthrough, walkthrough_brasil, walkthrough_usa
from .pages.index import index
from .state import AppState

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


def _ga_head_components() -> list[rx.Component]:
    """GA4 tag, only when NM_GA_MEASUREMENT_ID is set (empty in local dev)."""
    if not GA_MEASUREMENT_ID:
        return []
    return [
        rx.el.script(src=f"https://www.googletagmanager.com/gtag/js?id={GA_MEASUREMENT_ID}", async_=True),
        rx.el.script(f"""
            window.dataLayer = window.dataLayer || [];
            function gtag(){{ dataLayer.push(arguments); }}
            gtag('js', new Date());
            gtag('config', '{GA_MEASUREMENT_ID}');
        """),
    ]


app = rx.App(
    theme=rx.theme(appearance="light", accent_color=ACCENT, radius="medium"),
    style={"fontFamily": "Inter, system-ui, sans-serif"},
    head_components=[
        # Without this, mobile browsers lay the page out at ~980px and then zoom
        # out to fit — every responsive breakpoint would evaluate as "desktop"
        # and the whole mobile layout would never appear.
        rx.el.meta(
            name="viewport",
            content="width=device-width, initial-scale=1, viewport-fit=cover",
        ),
        rx.el.meta(name="theme-color", content="#ffffff"),
        *_ga_head_components(),
        # Idle tabs otherwise keep the Reflex WebSocket reconnecting forever,
        # which pins a billed Cloud Run instance with nobody using it — see
        # assets/idle_guard.js and assets/paused.html.
        # Reflex serves the app-root assets/ folder at the site root, so the
        # file is /idle_guard.js — the old /assets/idle_guard.js fell through
        # to the SPA's HTML ("Unexpected token '<'") and the guard never ran.
        rx.el.script(src="/idle_guard.js", defer=True),
    ],
)


# Link previews (LinkedIn, WhatsApp, Slack, X) read Open Graph tags before any JavaScript runs;
# without them Reflex falls back to og:image="favicon.ico". Each country page gets its own
# 1200x630 share image from assets/og/ (served at /og/), cut from the page's own map:
# brasil (an IFN plot), canada (Kelowna), usa (Paradise, CA), mundo (the world land-cover map).
SITE = "https://naturametrics.umaterra.com.br"


def _share(route: str, title: str, description: str, image: str, locale: str) -> dict:
    url = SITE + (route.rstrip("/") + "/")
    image_url = f"{SITE}/og/{image}.jpg"
    return {
        "route": route,
        "title": title,
        "description": description,
        "image": image_url,
        "meta": [
            *_canonical(route),
            rx.el.meta(property="og:type", content="website"),
            rx.el.meta(property="og:site_name", content="Naturametrics · UmaTerra"),
            rx.el.meta(property="og:title", content=title),
            rx.el.meta(property="og:description", content=description),
            rx.el.meta(property="og:url", content=url),
            rx.el.meta(property="og:image:width", content="1200"),
            rx.el.meta(property="og:image:height", content="630"),
            rx.el.meta(property="og:locale", content=locale),
            rx.el.meta(name="twitter:card", content="summary_large_image"),
            rx.el.meta(name="twitter:title", content=title),
            rx.el.meta(name="twitter:description", content=description),
            rx.el.meta(name="twitter:image", content=image_url),
        ],
    }

# Search engines and AI answer tools read these before any JavaScript runs. Reflex adds no
# canonical link of its own, and the server answers /x with a redirect to /x/, so every page
# names its trailing-slash URL as canonical. assets/sitemap.xml lists exactly these URLs
# (tests/test_seo.py keeps the two in step).
SEO_SITE = "https://naturametrics.umaterra.com.br"


def _canonical(route: str) -> list:
    return [rx.el.link(rel="canonical", href=SEO_SITE + (route.rstrip("/") + "/"))]


app.add_page(
    index,
    **_share(
        "/",
        "Naturametrics — História de uso da terra",
        (
            "Análise da história de uso da terra e da paisagem no Brasil a partir de "
            "MapBiomas, Hansen e Earth Engine."
        ),
        "brasil",
        "pt_BR",
    ),
    on_load=[AppState.adopt_url_params, AppState.detect_language],
)

# The scrolling walkthrough of one real point (doc in pages/demonstracao.py).
# Its numbers come over HTTP from /_demonstracao/naturametrics.json, so the
# page has no state of its own and no on_load.
app.add_page(
    demonstracao,
    route="/demonstracao",
    meta=_canonical("/demonstracao"),
    title="Naturametrics — demonstração passo a passo",
    description=(
        "Como ler a paisagem em volta de um ponto, raio por raio: MapBiomas, "
        "pixel do ponto, mudança desde 2008, idade da vegetação, métricas de "
        "paisagem, biomassa, IBGE e IBAMA, com um conglomerado real do IFN."
    ),
)

app.add_page(
    walkthrough,
    route="/walkthrough",
    meta=_canonical("/walkthrough"),
    title="Naturametrics — step-by-step walkthrough",
    description=(
        "How to read the landscape around a point, one radius at a time: the "
        "AAFC crop inventory, the point's pixel, NTEMS stand age and Hansen "
        "forest loss, on a real point in the forest above Kelowna."
    ),
)

app.add_page(
    walkthrough_usa,
    route="/walkthrough/usa",
    meta=_canonical("/walkthrough/usa"),
    title="Naturametrics — step-by-step walkthrough (USA)",
    description=(
        "How to read the landscape around a point in the United States, one layer at a time: "
        "Annual NLCD, the point's pixel, LCMS disturbance, MTBS fire severity, time since "
        "disturbance, tree canopy and Hansen forest loss, on Paradise, California."
    ),
)

app.add_page(
    walkthrough_brasil,
    route="/walkthrough/brazil",
    meta=_canonical("/walkthrough/brazil"),
    title="Naturametrics — step-by-step walkthrough (Brazil)",
    description=(
        "How to read the landscape around a point, one radius at a time: "
        "MapBiomas, the point's pixel, change since 2008, vegetation age, "
        "landscape metrics, biomass, IBGE and IBAMA, on a real inventory plot."
    ),
)

# The Canada page is a self-contained sibling under naturametrics/canada/ — its
# own state root, services, components and translations. It shares the Earth
# Engine client, the buffer geometry, the tile cache, the ODS writer and the
# Leaflet component, and nothing else: the two countries' datasets have
# different years, extents and legends, so a shared state root would mean every
# var carrying a "which country" qualifier.
app.add_page(
    canada_index,
    **_share(
        "/canada",
        "Naturametrics Canada — Crop inventory and forest change",
        (
            "Land-use history, forest stand age and forest change anywhere in "
            "Canada, from the AAFC Annual Crop Inventory, NTEMS and Hansen Global "
            "Forest Change on Earth Engine."
        ),
        "canada",
        "en_CA",
    ),
    on_load=[CanadaState.adopt_lang_param, CanadaState.detect_language],
)

# The USA page (lower 48) is a sibling of the Canada page, forked from it: its own state
# root, services, components and translations, sharing only the Earth Engine client,
# buffer geometry, tile cache, ODS writer and Leaflet component. Annual NLCD replaces
# the AAFC crop inventory; there is no stand-age panel (NTEMS is Canadian).
app.add_page(
    usa_index,
    **_share(
        "/usa",
        "Naturametrics USA — Land cover and forest change",
        (
            "Land-cover history, disturbance, fire and forest change anywhere in the United States "
            "(lower 48, Alaska and Hawaii), from USGS Annual NLCD, USFS LCMS, MTBS and Hansen "
            "Global Forest Change on Earth Engine."
        ),
        "usa",
        "en_US",
    ),
    on_load=[USState.adopt_lang_param, USState.detect_language],
)

# The world page (/mundo): the same data as muda-clima's world view — Global land cover in four
# GLC-FCS30D tile groups, and climate, fire weather, Köppen and relief at any clicked point. A
# sibling package like Canada and the USA: its own state root, data reader and translations.
app.add_page(
    world_index,
    **_share(
        "/mundo",
        "Naturametrics — World land cover and climate",
        (
            "Land cover, terrain, climate, fire weather and Köppen-Geiger class anywhere on Earth, "
            "from GLC-FCS30D, Copernicus GLO-30, NASA NEX-GDDP and Beck et al. 2023."
        ),
        "mundo",
        "en_US",
    ),
    on_load=[WorldState.adopt_url_params, WorldState.detect_language],
)

# The biome polygons are fetched by the browser over HTTP, not pushed through
# the WebSocket — see naturametrics/api/__init__.py for why.
register_api(app)
