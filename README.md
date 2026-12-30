# Naturametrics

**Land-use history and landscape analysis for Brazil.**

Click anywhere on a map of Brazil — or pick a National Forest Inventory sampling point —
and get the full MapBiomas land-cover trajectory (1985–2025, Collection 11) for concentric buffers around
that location, an estimate of how old the surrounding forest and natural vegetation is,
and satellite context imagery from Google Earth Engine.

**Live:** <https://naturametrics.umaterra.com.br>, part of the [UmaTerra](https://umaterra.com.br) suite.

![A point near Santa Teresa (ES): circles of 0.5 to 10 km on the map, land cover by year below](doc/img/app_santa_teresa.jpg)

*A point near Santa Teresa (Espírito Santo). In 2025, 62.7% of the 10 km circle was forest formation (MapBiomas Collection 11). 30 December 2026.*

Naturametrics is a sibling of [Yvynation](https://github.com/leandromet/yvynation), not a fork of
it: Yvynation monitors *protected and Indigenous territories*, which are known polygons;
Naturametrics studies *any location*, entered as a coordinate. They share engineering —
Earth Engine access patterns, tile caching, the Reflex state structure — not a product.

---

## What it does

- **Land-use history** for circles of 0.5, 1, 2, 5 and 10 km around any point, year by year
- **Vegetation age**, showing the share that cannot be dated because it is older than the record
- **Landscape metrics**, biomass (ESA CCI) and Hansen forest loss
- **National Forest Inventory**: 17,479 sampling points to start from
- **Species records** from GBIF, with the quality of each record
- **Reference layers**: IBGE biomes and vegetation, IBAMA embargoes, protected areas and Indigenous lands
- **Exports**: PDF and HTML report, spreadsheets and data files with their sources
- **Other countries**: separate pages for Canada, the United States and the world

The phase plan and its history are in [`doc/03-roadmap.md`](doc/03-roadmap.md).

---

## Quick start

Requires **Python 3.12**, **Node ≥ 18**, and Earth Engine access to the
`ee-leandromet` project.

```bash
git clone <this-repo> naturametrics
cd naturametrics

python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -r requirements.txt

cp .env.example .env        # then edit — see "Configuration" below

reflex run                  # first run installs the frontend toolchain (a few minutes)
```

Then open **http://localhost:3010**.

> The **first** `reflex run` downloads and compiles the frontend toolchain, which takes a
> few minutes. Subsequent starts take seconds.

### Earth Engine authentication

Locally the simplest path is Application Default Credentials:

```bash
earthengine authenticate          # once; writes ~/.config/earthengine/credentials
export GCP_PROJECT_ID=ee-leandromet
```

`services/ee_client.py` tries three sources in order — an env-var service account
(the deployment path), ADC (local), then a service-account JSON file. If none work it
fails loudly at startup rather than silently serving a map with no data.

---

## Configuration

All settings are environment variables with working defaults; put them in `.env`.

| Variable | Default | Purpose |
|---|---|---|
| `GCP_PROJECT_ID` | `ee-leandromet` | Earth Engine project. **The Partner-tier grant is attached to this project** — a different one silently drops to contributor limits. |
| `NM_EE_TIER` | `partner` | `partner` \| `contributor`. Sizes the request pool. |
| `NM_EE_CONCURRENCY` | `64` | Simultaneous Earth Engine requests. |
| `NM_BASEMAP` | `esri_imagery` | `esri_imagery`, `esri_topo`, `osm`, `google_maps`, `google_satellite`, `google_hybrid`, `google_terrain` |
| `NM_SPOT_ENABLED` | `false` | SPOT 2008 layers — licence-gated, see below. |
| `NM_HANSEN_TREECOVER_THRESHOLD` | `30` | Tree-cover % defining Hansen forest. |
| `NM_IFN_CATALOG` | `data/ifn_points.csv` | Derived IFN point catalogue. |
| `NM_GBIF_MIN_ZOOM` | `10` | Below this the GBIF layer is removed entirely. |
| `NM_GBIF_MAX_PAGES` | `1` | Pages of 300 occurrences fetched per viewport. |
| `NM_GBIF_CACHE_TTL_S` | `900` | Viewport-result cache. |
| `PORT` / `BACKEND_PORT` | `3010` / `8011` | Frontend / backend ports. |

---

## Commands

```bash
reflex run                   # dev server with hot reload
reflex run --env prod        # production build locally
pip install -r requirements-dev.txt   # pytest + odfpy (test-only)
pytest -m "not ee"           # fast tests (no network)
pytest -m ee                 # tests that hit the live Earth Engine API
pytest                       # everything

# Offline data preparation (never run by the app itself)
python scripts/fetch_ifn.py --list
python scripts/fetch_ifn.py --all --build-catalog
python scripts/fetch_municipios.py          # data/municipios.csv, 5 571 rows
```

> The derived tables in `data/` are **committed** (decision D9) — a fresh clone
> needs none of these scripts. Re-run one only to refresh its source. If the app
> raises `FileNotFoundError: data/… não encontrado`, that file is missing from
> the checkout: run the script named in the message, then commit the result, or
> the next deploy fails the same way (the image builds from the git checkout).

---

## How it works

```
click on map
   │  Leaflet → Reflex event (lat, lon)
   ▼
services/geo.py          validate: in Brazil? lat/lon swapped?
   ▼
services/buffers.py      0.5/1/2/5/10 km discs — drawn locally, instantly
   ▼
services/mapbiomas_history.py
   │  ONE reduceRegions over 5 buffers × 41 year-bands
   ▼
Plotly stacked columns + summary + provenance
```

Two design choices carry most of the weight:

**One persistent map, never rebuilt.** Layers are diffed in place by
[`components/map/leaflet_map.js`](naturametrics/components/map/leaflet_map.js), so
changing the MapBiomas year never moves the viewport. Tile URLs for all 41 years are
minted concurrently at startup (~1.4 s), which makes the year slider a dictionary lookup.

**Batch what is one query; fan out everything else.** MapBiomas ships 41 years as 41
bands of one image, so the whole 41 × 5 matrix is a single round-trip (~1.8 s) instead of
205 sequential ones. Everything independent goes out concurrently on a 64-worker pool.
The Partner tier makes Earth Engine compute effectively free here; wall-clock latency is
the only budget that matters.

---

## Repository layout

```
naturametrics/
├─ naturametrics/          the Reflex application
│  ├─ config/              dataset IDs, MapBiomas legend, settings
│  ├─ services/            Earth Engine, geometry, analysis  (no UI)
│  ├─ state/               AppState, composed from mixins
│  ├─ components/          map, charts, panels
│  └─ pages/               routes
├─ scripts/                offline data preparation (IFN, municípios)
├─ data/                   ifn_points.csv committed; raw/ and cache/ gitignored
├─ tests/
└─ doc/                    premises, architecture, roadmap, methodology
```

Start with [`doc/README.md`](doc/README.md).

---

## Data sources & licences

| Source | Licence |
|---|---|
| **MapBiomas** Collection 11 (LULC, Deforestation & Secondary Vegetation) and Fire Collection 5 | CC-BY-SA — *MapBiomas Project* |
| **Hansen Global Forest Change** | CC-BY 4.0 — Hansen et al. (2013) *Science* 342:850–853 |
| **IFN** (Inventário Florestal Nacional) | CC-BY — *Serviço Florestal Brasileiro* |
| **Sentinel-2** | Copernicus / ESA |
| **Landsat**, **MODIS** | USGS / NASA |
| **SPOT — Brazil Forest Imagery 2008** | ⚠️ **Restricted** — requires accepting Google's licence agreement, granted to the service account. Disabled by default (`NM_SPOT_ENABLED=false`). |
| **IBAMA** (áreas embargadas, autos de infração) | Open data — *IBAMA*. Queried live per map view against the PAMGIA map service. |
| **IBGE** (biomas, vegetação 2022, malhas municipais) | Open data — *IBGE* |
| **GBIF** occurrences | ⚠️ **Mixed** — constituent datasets are CC0, CC-BY **and CC-BY-NC**; the query does not exclude the non-commercial ones. Cite `GBIF.org (dd mmm yyyy) GBIF Occurrence Search` with the access date. |
| Basemaps | Esri, OpenStreetMap, Google |

Details and caveats in [`doc/04-data-sources.md`](doc/04-data-sources.md).

⚠️ The Google `mt1.google.com` tile endpoints are not a licensed public API. They are
available but not the default; before a public deployment use a Google Maps Platform key
or stay on Esri/OSM.

---

## Deployment

Target is **Cloud Run**, continuously deployed from `main`, pointed at the same
`ee-leandromet` Earth Engine project. Cloud Run has no ADC file, so the container
authenticates with `EE_PRIVATE_KEY` + `EE_SERVICE_ACCOUNT_EMAIL` from Secret Manager, and
binds `PORT` (frontend) and `BACKEND_PORT` (backend) separately. See **D10** in
[`doc/09-open-decisions.md`](doc/09-open-decisions.md).

---

## Troubleshooting

**Grey map, and the browser console shows `can't establish a connection to
ws://localhost:8011/_event/`.** The backend worker has died — the frontend still serves,
so it looks like a rendering problem rather than a crash. Check the terminal for
`Unexpected exit from worker`. The usual cause is a Reflex event-handler signature that
does not match what a component's trigger emits; `pytest tests/test_app_builds.py`
catches that class of error before it reaches the server.

**`Address already in use`.** Another process holds 3010 or 8011. Set `PORT` /
`BACKEND_PORT`, or find the holder with `ss -tlnp | grep 8011`.

**`React is not defined` in the browser.** Custom JS injected into a Reflex page must use
the bare hook names (`useEffect`, `useRef`), not the `React.*` namespace, and must declare
them in the component's `add_imports`.

---

## Licence

**Code: GNU GPL v3** — see [LICENSE](LICENSE). The same licence covers Camposcope and
Yvynation, the two sibling apps this codebase shares engineering with.

**Outputs: CC BY 4.0** — the land-cover analyses, figures, and exported files (ODS
workbooks, HTML reports, CSVs) this application generates are public, open and free to use
with attribution, independent of the upstream licence on each input dataset (see
[Data sources & licences](#data-sources--licences) above, which those inputs keep — GBIF's
mixed CC0/CC-BY/CC-BY-NC status in particular).
