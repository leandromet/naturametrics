# 04 — Data Sources

Every dataset the app touches, with the exact identifier, what it costs us, and what its
licence demands. **Verification date: 2026-08-18**, except §7a (live third-party feeds), verified
**2026-09-01**. Facts marked ⚠️ were not verified against a primary source and must be
confirmed before they are relied on in code.

---

## 1. MapBiomas — Brazil land use / land cover

The backbone of the whole product.

| Field | Value |
|---|---|
| EE asset | `projects/mapbiomas-public/assets/brazil/lulc/collection10_1/mapbiomas_brazil_collection10_1_coverage_v1` |
| Type | **`ee.Image`** — a single image, one band per year |
| Bands | `classification_1985` … `classification_2024` (40 bands) |
| Resolution | 30 m |
| Values | MapBiomas class codes (0–62, plus 146/435/466 in the label table) |
| Licence | CC-BY-SA, attribution: "MapBiomas Project – Collection 10.1" |

Older collections, kept for comparison work: collection 9
(`.../collection9/mapbiomas_collection90_integration_v1`) and collection 8
(`.../collection8/mapbiomas_collection80_integration_v1`).

**The single-image, one-band-per-year layout is the reason the batching trick in
[06-ee-layers.md](06-ee-layers.md) works.** All 40 years can be reduced in one call
because they are bands of one image, not elements of a collection.

Class labels and the official colour map are ported from Yvynation's
`config/config.py` (`MAPBIOMAS_LABELS`, `MAPBIOMAS_COLOR_MAP`, `MAPBIOMAS_PALETTE`);
`MAPBIOMAS_PALETTE` there is built as a dense 0–62 list with `#808080` filling the gaps,
which is exactly what `getMapId` needs. Portuguese labels must be added — Yvynation's
table is English-only.

---

## 2. Google Brazil Forest Imagery Dataset 2008 (SPOT)

Two sibling assets, both **`ee.Image`**, both derived from SPOT 2/4/5 acquisitions
between **2007-01-01 and 2009-11-26** (predominantly 2008). Coverage is ~68 % of Brazil
on average and ~93 % over priority deforestation regions — **the app must handle "no data
here" as a normal case, not an error.**

### 2a. Visual basemap
| Field | Value |
|---|---|
| Asset | `GOOGLE/BRAZIL_FOREST_2008/V1/VISUAL` |
| Bands | `R`, `G`, `B` (0–255), plus `date` (epoch seconds), `scale`, `satellite` (2/4/5), `coregistered` |
| Resolution | **5 m** |
| Vis | `{bands: ['R','G','B'], min: 0, max: 255}` |

### 2b. Analytic basemap
| Field | Value |
|---|---|
| Asset | `GOOGLE/BRAZIL_FOREST_2008/V1/ANALYTIC` |
| Bands | `G`, `R`, `N` (TOA reflectance ×10 000), plus `date`, `scale`, `satellite`, `coregistered` |
| Resolution | **10 m** |
| Vis (false colour N/R/G) | `min: [156, 62, 53]`, `max: [6408, 2584, 2211]`, `gamma: 0.9` |

The analytic bands allow an **NDVI for circa-2008** — `(N − R) / (N + R)` — which is
genuinely useful: it gives a pre-MapBiomas-modern-era vegetation reference at 10 m, far
finer than anything else in that period.

> ### ⚠️ Licence blocker
> These assets are **not open**. Access requires accepting the *"Brazil Forest Imagery
> Dataset 2008 license agreement"* via a Google form, and attribution is mandatory:
> *"Google LLC, Brazil Forest Imagery Dataset 2008 created from circa 2008 SPOT images"*.
> **Until the service account running Naturametrics has been granted access, these layers
> must be feature-flagged off and must fail closed with an explanatory message, never a
> stack trace.** This is a prerequisite task in [03-roadmap.md](03-roadmap.md), not a
> code detail.

Note: Yvynation's `config/config.py` already declares two SPOT asset paths
(`projects/google/brazil_forest_code/spot_bfc_rgb_mosaic_metadata_v03` and
`.../spot_bfc_ms_mosaic_v02`) but **never uses them**. Those look like the pre-publication
project paths; prefer the published catalogue IDs above, and treat the old paths as a
fallback only if the published ones are not visible to our account.

---

## 2b. MapBiomas — Deforestation & Secondary Vegetation ★

The authoritative basis for regrowth dating, and therefore for vegetation age.

| Field | Value |
|---|---|
| EE asset | `projects/mapbiomas-public/assets/brazil/lulc/collection10_1/mapbiomas_brazil_collection10_1_deforestation_secondary_vegetation_v3` |
| Type | `ee.Image` |
| Bands | `classification_1987` … `classification_2024` |
| Resolution | 30 m |
| Values | 0 Other · 1 Anthropic · **2 Primary veg** · **3 Secondary veg** · 4 Deforestation in primary *(event)* · **5 Regrowth** *(event)* · 6 Deforestation in secondary *(event)* · 7 Not applied |

Note the range starts at **1987**, not 1985 — year clamping is required. Classes 2 and 3
are *stable states* (roughly constant pixel counts over time); classes 4, 5 and 6 are
*annual events*. Confusing the two produces nonsense, and Yvynation's
`deforestation_timeline.py` carries an explicit comment about exactly that trap.

Why it matters: MapBiomas has already applied temporal consolidation to distinguish real
transitions from year-to-year classification flicker. Re-deriving regrowth from the raw
annual series means reinventing that filtering, badly. See
[10-forest-age.md](10-forest-age.md) §3.

## 2c. MapBiomas Fire — Collection 4

Used as a **qualifier** on vegetation age, not as an age input (§4 of
[10-forest-age.md](10-forest-age.md)).

| Product | Asset | Band |
|---|---|---|
| Fire frequency 1985–2025 | `projects/mapbiomas-public/assets/brazil/fire/collection5/mapbiomas_fire_collection5_fire_frequency_v1` | `fire_frequency_1985_2025` |
| Year of last fire | `.../mapbiomas_fire_collection5_year_last_fire_v1` | per-year `classification_{year}` bands |
| Annual burned scar size | `.../mapbiomas_fire_collection5_annual_burned_scar_size_range_v1` | `scar_area_ha_{year}`, classes 1–5 by size |

⚠️ Band naming in these assets is inconsistent between products; Yvynation resolves it at
runtime with a probing helper (`resolve_aux_band`) rather than trusting a fixed name. Port
that approach.

---

## 2d. Hansen — forest change

Two distinct product families, both already used by Yvynation, and they answer different
questions. **Keep them apart.**

### Global Forest Change (GFC) — the disturbance dater ★

| Field | Value |
|---|---|
| EE asset | `UMD/hansen/global_forest_change_2025_v1_13` (`ee.Image`) |
| Resolution | 30 m |
| `treecover2000` | Tree canopy cover in 2000, **0–100 %**. Vis: `min 0, max 100, palette ['black','green']` |
| `lossyear` | 0 = no loss; **1–25 → 2001–2025** (v1.13). Vis: `min 0, max 24, palette ['yellow','red']` |
| `gain` | 0/1 tree-cover gain **2000–2012 only**, no year resolution |
| `datamask` | 0 no data · 1 land · 2 water |
| Licence | CC-BY 4.0, cite Hansen et al. (2013), *Science* 342:850–853 |

**What it is good for here:** an independent, globally consistent **stand-replacement
disturbance date**. That is the only role it plays in the age estimator.

**What it is not:** a definition of forest. `treecover2000` is canopy cover percentage,
blind to what the trees are — eucalyptus plantations, tree crops and dense cerrado all
pass a 30 % threshold, while genuinely natural open formations fail it. Never substitute
it for the MapBiomas natural-vegetation mask.

### GLAD GLCLU2020 — coarse land-cover strata

| Field | Value |
|---|---|
| Assets | `projects/glad/GLCLU2020/v2/LCLUC_{2000,2005,2010,2015,2020}`, plus `.../LCLUC` for change |
| Ocean mask | `projects/glad/OceanMask` — applied as `.lte(1)` |
| Values | 0–255 raw classes; Yvynation also ships an 11-stratum consolidation and a 256-entry palette |

5-yearly, so far too coarse in time to date establishment. Kept as a **map layer and
coarse cross-check only** — explicitly not part of the age estimator.

---

## 3. Sentinel-2

| Field | Value |
|---|---|
| Collection | `COPERNICUS/S2_SR_HARMONIZED` (surface reflectance, harmonised) |
| Resolution | 10 m (visible/NIR), 20 m (red-edge/SWIR) |
| Coverage | 2017-03 → present (L2A); L1C back to 2015-06 |
| Vis (true colour) | `bands: ['B4','B3','B2'], min: 0, max: 3000` |

**Cloud masking — use Cloud Score+, not the QA60 bitmask:**

| Field | Value |
|---|---|
| Collection | `GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED` |
| Bands | `cs` (spectral distance from a clear reference), `cs_cdf` (CDF rank of that score) |
| Linking | Shares `system:index` with the S2 assets → join via `linkCollection()` |
| Threshold | **0.60** (documented useful range 0.50–0.65; higher removes thin cloud, haze, cirrus shadow) |

The app composites a **median over a user-chosen date window** after masking with
`cs >= 0.60`.

---

## 4. Landsat

| Field | Value |
|---|---|
| Collections | `LANDSAT/LC09/C02/T1_L2` (2021→), `LANDSAT/LC08/C02/T1_L2` (2013→) |
| Resolution | 30 m |
| Scaling | Collection-2 L2 optical bands need `× 0.0000275 − 0.2` to reach reflectance |
| Vis (true colour, post-scaling) | `bands: ['SR_B4','SR_B3','SR_B2'], min: 0.0, max: 0.3` |
| Cloud mask | `QA_PIXEL` bits — cloud (3), cloud shadow (4), dilated cloud (1), cirrus (2) |

Earlier missions (`LT05/C02/T1_L2`, `LE07/C02/T1_L2`) matter for the pre-2013 era, where
they are the only 30 m optical option overlapping the early MapBiomas years. Band names
differ (`SR_B3/B2/B1` for true colour) — a per-mission band-alias table belongs in
`config/datasets.py`.

---

## 5. MODIS EVI

| Field | Value |
|---|---|
| Collection | `MODIS/061/MOD13Q1` (Terra Vegetation Indices) |
| Cadence | 16-day composite |
| Resolution | 250 m |
| Bands | `EVI`, `NDVI` — **scale factor 0.0001**, valid range −2000…10000 |
| Coverage | 2000-02 → present |

Its role here is **temporal, not spatial**: at 250 m it is useless for a 1 km buffer as
imagery, but a 16-day EVI series 2000→present over a buffer is a strong companion to the
annual MapBiomas columns — it shows intra-annual dynamics (cropping cycles, drought,
burn recovery) that annual classification cannot.

`MODIS/061/MYD13Q1` (Aqua) can be interleaved for effective 8-day cadence — a later
refinement.

---

## 6. IFN — Inventário Florestal Nacional

Full treatment in [05-ifn.md](05-ifn.md). Summary of what we take:

| Dataset (CKAN slug) | Role | Format | Size |
|---|---|---|---|
| `unidades-amostrais-por-uf-ifn` | **Primary point geometry** — one row set per *unidade amostral*, with `lat_pc`/`lon_pc`, `bioma`, `uf`, `mun`, measurement `data` | CSV per UF (served under `.xlsx` names) | ~12–115 kB/UF |
| `ifn-uso-do-solo-e-observacao-do-entorno_disp-set2025` | Land use + surroundings observation per point (socio-environmental survey) | CSV per UF, `;`-delimited | ~50–200 kB/UF |
| `ifn-uso-da-terra-por-uf_disp-set2025` | Land-use class per *subparcela* — finest granularity | XLSX per UF | 140 kB–~1 MB/UF |

Portal: `https://dados.florestal.gov.br` — CKAN, so
`/api/3/action/package_show?id=<slug>` gives machine-readable resource lists. 60 datasets
published; ~19 are IFN. Licence **CC-BY** (*Creative Commons Atribuição*).

Methodology reference: `https://www.gov.br/florestal/pt-br/assuntos/ifn/metodologia`.
Portal: `https://snif.florestal.gov.br/pt-br/temas-florestais/ifn`.

---

## 6a. Own Earth Engine assets — IFN points and IBGE biomes

Three assets live in **our own** Earth Engine project (`ee-leandromet`): two uploaded
2026-08-19 from shapefiles, and one derived from them. Everything else this app reads is
public, so these are the only layers that break if the app is ever run under a different
`GCP_PROJECT_ID` without the assets being shared with it.

| Asset | Geometry | Features | Fields | Read by |
|---|---|---|---|---|
| `…/sfb_ifn_conglomerados_pontos` | MultiPoint | 17 495 | `co_pontos_`, `no_conglom`, `cd_mun`, `nm_mun`, `sigla_uf`, `nm_regiao`, `cod_mun_su` | the join script only |
| `…/sfb_ifn_conglomerados_pontos_bioma` ★ | MultiPoint | 17 479 | the above **plus** `bioma`, `dominio_fito`, `regiao_natural` | **the map** |
| `…/ibge_biome_domain_250k` | Polygon | 271 | `cd_bm`/`nm_bm`, `gl_dom`, `gm_dom`, `vg_dom`, `pd_dom`, `cd_dm_fito`/`nm_dm_fito`/`tp_dm_fito`, `cd_reg_nat`/`nm_reg_nat`/`tp_reg_nat` | the map, and the join |

All three under `projects/ee-leandromet/assets/`. The ★ asset is **derived** — written by
`scripts/join_ifn_biomes.py --export-asset`, not uploaded. Rebuild it whenever either
source asset is replaced.

Licences: SFB IFN **CC-BY** (as §6); IBGE biomes/domains **CC-BY** (IBGE open data).
Attribution strings are in `config/datasets.py` and are what the map's attribution
control shows.

### 6a.1 Known defects in the point asset

Verified against the asset, not assumed:

- **16 features have an empty `MultiPoint` geometry** — no coordinates at all. They are
  the same features that carry blank `sigla_uf`/`nm_mun`/`nm_regiao` (RJ and ES
  conglomerados). They cannot be drawn, joined or filtered. `scripts/join_ifn_biomes.py`
  drops them explicitly; without that they crash the join in `centroid()` with
  *"List is empty (index is 1)"*.
- **24 features have a blank UF** (the 16 above plus 8 with real geometry). Those 8 are
  on the map whenever no administrative filter is active, and invisible to the filters
  by construction. 5 of them also fall outside every biome polygon.
- **Usable total: 17 479.** That is the number the app counts and the number in the
  filter index.

### 6a.2 Why the biome is joined ahead of time, and not filtered spatially

The uploaded point asset carries **no biome column**, and the obvious fix — filter the
points with `filterBounds` against the biome outline — does not work:

| Biome | Points | `filterBounds` |
|---|---|---|
| Caatinga, Pampa, Pantanal | 2 367 / 523 / 374 | works |
| **Amazônia, Cerrado, Mata Atlântica** | 5 801 / 4 898 / 3 511 | **fails** — `Description length exceeds maximum` |

The three largest biomes have 1:250 000 outlines too long for Earth Engine's filter
machinery. It is not a request-size problem on our side (the serialised request is 1 369
characters either way) and it is unaffected by passing the `FeatureCollection` instead of
its `.geometry()`. Simplifying the outline would fix the request and quietly misassign
every point within the tolerance of a boundary — a silent correctness bug traded for a
size limit.

The symptom is worth recognising: the layer works for small biomes and silently draws
nothing for large ones, which reads as a zoom or density problem rather than a filter
failure.

So the intersection runs **once**, at full resolution, in
`scripts/join_ifn_biomes.py --export-asset`, and its result is stored as the ★ asset
above. In that asset `bioma` is a plain string property, so all four map filters are the
same `ee.Filter.eq`, and request size no longer depends on the size of the biome. The
same run also writes `data/ifn_filter_index.csv` (see `data/README.md`), so the asset and
the index the UI counts from are two outputs of one join and cannot disagree.

### 6a.3 How each is drawn

| Layer | Delivery | Why |
|---|---|---|
| IFN conglomerados | **Earth Engine tiles** — `FeatureCollection.style()` → `getMapId` | 17 479 points as GeoJSON is megabytes *per filter change*; as tiles it is a URL. All four filters are applied server-side, so each combination is its own cached tile URL. |
| IBGE biomes | **Browser vector layer**, fetched from the backend at `/_biomes.geojson` | The layer has to name itself on hover, and a tile is pixels. Simplified to 1.5 km and rounded to 2 dp: ~2.5 MB of JSON, **531 KiB gzipped**, fetched once and browser-cached. |

⚠️ **The served biome polygons are approximate to roughly a kilometre.** They are for
display and hover only, and nothing decides anything from them — the one place that
question is asked, which biome each IFN point sits in, was answered at full resolution by
the join above.

---

## 6b. FUNAI terras indígenas and CNUC unidades de conservação — local, committed

657 terras indígenas (FUNAI) and 3 247 unidades de conservação (CNUC/ICMBio), 2026-05
snapshot. **Reference layers and a search resolver, nothing else** — they are not an input
to any number this app reports.

| | |
|---|---|
| Sources | FUNAI — Terras Indígenas (poligonais e portarias); MMA/ICMBio — Cadastro Nacional de Unidades de Conservação (CNUC) |
| Built by | `scripts/fetch_territorios.py`, offline, from two GeoPackages |
| Committed | `data/territorios.csv` (775 KiB), `data/terras_indigenas.geojson.gz` (0.34 MB), `data/unidades_conservacao.geojson.gz` (1.06 MB) |
| Licence | Public data with attribution |

### 6b.1 Why they are committed rather than fetched

Reading a GeoPackage needs geopandas/fiona, which are deliberately absent from
`requirements.txt` ([08-dev-environment.md](08-dev-environment.md) §3), and the source
files are not in this repo — so unlike the biome layer there is nothing a deploy could
rebuild them from. The script needs neither: a GeoPackage *is* a SQLite database and its
geometry column is WKB behind a small documented header, so `sqlite3` + `shapely` read it
directly. Same argument as `data/ifn_points.csv` under the policy in
[data/README.md](../data/README.md): small, static, derived, unrebuildable at deploy time.

### 6b.2 How each is drawn

Same delivery as the IBGE biome layer above — **browser vector layers**, fetched from the
backend at `/_terras_indigenas.geojson` and `/_unidades_conservacao.geojson`, because each
polygon has to name itself on hover and carry a permanent on-map label, and a tile is
pixels. Unlike the biome route these serve a *committed* pre-gzipped file rather than an
Earth Engine build, so even a cold start's first request is a file read.

One hue per layer, not a palette: **gold** (`d4af37`) for terras indígenas, **dark purple**
(`4b0082`) for unidades de conservação, ~35% fill, full-strength outline, so the two are
told apart without a legend lookup. Labels are the *short* name (`rotulo`, written by the
build script) rather than the official one — "RESERVA PARTICULAR DO PATRIMÔNIO NATURAL TOCA
FURADA" wraps to eight lines in a 92 px label block; the tooltip and the search list keep
the full name. Hidden below zoom 8 regardless of the toggle.

⚠️ **The served polygons are simplified to ~200 m and rounded to ~110 m.** They are for
display, hover and framing only. They must never be used to decide whether a study point
falls inside a terra indígena or a unidade de conservação, and nothing in the app asks them
to. The bbox in `territorios.csv` is the exception that proves it: it is computed from the
*original* geometry, so framing the map on a search hit is exact even though the drawn
outline is not.

---

## 7. Basemaps

Plain XYZ tiles, no Earth Engine involved. **Esri World Imagery is the default** —
measured ~4x faster to first byte than the Google endpoints (67 ms vs 257 ms median).
Google Maps, Satellite, Hybrid and Terrain are offered alongside it and OSM.

| Key | Source |
|---|---|
| `google_maps` | `https://mt1.google.com/vt/lyrs=r&x={x}&y={y}&z={z}` |
| `google_satellite` | `…lyrs=s…` |
| `google_hybrid` | `…lyrs=y…` |
| `google_terrain` | `…lyrs=p…` |
| `esri_imagery` *(default)* | `https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}` |
| `esri_topo` | `…/World_Topo_Map/…` |
| `osm` | `https://tile.openstreetmap.org/{z}/{x}/{y}.png` |

Overridable with `NM_BASEMAP`.

**Default: `google_hybrid`.** The study points are identified by município and UF, and a
satellite basemap with no labels makes confirming that you are where you think you are
impossible.

Two further options are **Earth Engine**, not XYZ, and so are minted per session rather
than being a URL in config (`EE_BASEMAPS`, `services/layers.ee_basemap_spec`):

| Key | Asset | Vis |
|---|---|---|
| `spot_2008_visual` | `GOOGLE/BRAZIL_FOREST_2008/V1/VISUAL` | `R,G,B` 0–255 |
| `spot_2008_analytic` | `GOOGLE/BRAZIL_FOREST_2008/V1/ANALYTIC` | `N,R,G`, per-band min/max, gamma 0.9 — NIR in the red channel, so 2008 vegetation reads bright red |

⚠️ The SPOT mosaic is **partial**: circa-2008 imagery over Brazil's forest areas only. It
is therefore drawn *over* the last plain basemap rather than replacing it — otherwise
everything outside its footprint goes blank and reads as a broken layer. Verified minting
against this project's service account on 2026-08-19; if an account has not accepted the
dataset licence the selection reverts and the panel says why, rather than showing a dead
map.

**The `mt1.google.com` endpoints are not a documented Google Maps Platform API in
their own right** — the same undocumented tile servers Yvynation uses. As of 2026-09,
the GCP project backing this app's Cloud Run deployment has the Google Maps API
activated, which is the account-level cover D10 called for; `google_hybrid` is now
the production default (cloudbuild.yaml). Esri/OSM remain available as fallback
options in `BASEMAPS`.

**Measured** (cache-disabled load, 1440×900, 2026-08-18): basemap tiles are **20
requests / 187 kB / ~0.13 s** — they are not a meaningful share of load time. The
cost on a hard reload is **4 MB across 34 JS module requests**, which is Vite dev
mode serving unbundled ESM and does not exist in a production build.

## 7a. Live third-party feeds — IBAMA and GBIF

**Verification date: 2026-09-01.** Everything in this section was measured against the
live services on that date.

Three layers are not Earth Engine and not a local table: they are queried over HTTP, per
viewport, on every map movement, against a service someone else operates. They share one
pipeline — `"dynamic": True` in the vector spec, a bbox in the query string, a short TTL
cache, and a hard rule that **the fetch function never raises**, because it is called
silently on every pan with nowhere to surface an exception. Failures come back as
`properties.error` on an empty FeatureCollection instead.

### IBAMA — áreas embargadas and autos de infração

| Field | Embargos | Autos de infração |
|---|---|---|
| Service | ArcGIS MapServer, `pamgia.ibama.gov.br` | same |
| Geometry | Polygons | Points |
| Nationwide count | 91 120 | 709 803 |
| Min zoom | 8 | 8 |
| Page cap | 2 × 2 000 | 2 × 2 000 |
| Licence | Open data — IBAMA | Open data — IBAMA |

They are **different things and must not be conflated**: an *auto de infração* is the
citation itself, an *embargo* is the follow-on restriction on the land, and not every
citation carries one. The WFS endpoint for the points is unusable — it emits
`"geometry":{"type":"Point",}` with no `coordinates` key for any record lacking a
coordinate, which is not valid JSON — so the plain REST `/query` endpoint is used.

### GBIF — species occurrences

| Field | Value |
|---|---|
| Endpoint | `api.gbif.org/v1/occurrence/search` (plus `/species/*` for the taxonomy) |
| Scope | `country=BR`, `has_coordinate=true`, `has_geospatial_issue=false` |
| Brazil records | 43 825 433 (33 790 335 with usable coordinates) |
| Min zoom | **10** — denser per viewport than anything else the app draws |
| Page cap | 1 × 300 (GBIF's own hard ceiling per page) |
| Licence | ⚠️ **Mixed** — see below |

**Licence caveat.** GBIF is an aggregator; its constituent datasets are CC0, CC-BY **and
CC-BY-NC**. This app's query does *not* filter on the `license` field, so results can
include non-commercial-only records. Anyone publishing from them must cite
`GBIF.org (dd mmm yyyy) GBIF Occurrence Search` with the access date and credit the source
datasets. GBIF's Brazilian node is **SiBBr**, whose ALA-hub advanced search is the model
for this layer's own filter panel.

**Why not the BigQuery public dataset.** The original plan was
`bigquery-public-data.gbif.occurrences`. Measured, that table is **3.93 billion rows**,
BigQuery bills *logical* bytes, and clustering is undocumented for it — so a viewport
query needing `decimallatitude`, `decimallongitude` and 8–10 taxonomy columns is a
full-column scan of all 3.93 B rows: **150–400 GB, about US$1–2.50 per map pan** at
$6.25/TiB, exhausting the 1 TiB/month free tier in roughly four pans. Brazil is 1.1 % of
that table, so the affordable BigQuery route was always a *materialised Brazil subset*
(~5 GB, clustered by tile and taxon), not the public table. The REST API reaches the same
1.1 % for nothing, always fresh, with no derived table to build, refresh or pay storage
on. **BigQuery remains the upgrade path** if bulk export or unlimited point density is
ever needed; nothing in the current design forecloses it.

**Two measurements shaped the implementation:**

* One page of 300 occurrences is **2.2 MB** of verbatim Darwin Core and takes 2.19 s
  (against 1.60 s for 100). Only ~18 fields are ever drawn, so `services/gbif.py` slims
  every record server-side — measured **199 KB instead of 2.2 MB**, an 11× reduction. That
  is why this layer is proxied through `/_gbif.geojson` rather than fetched by Leaflet
  directly.
* Aggregates are free: `limit=0` with `facet=` returns counts without retrieving records,
  and `facet=scientificName` returns readable names rather than keys. The
  species-in-buffer tab is therefore **one ~1.1 s request per buffer** (2.0 s for all five,
  fanned out) rather than paging thousands of records.

**Known data-quality hazards, and what is done about them:**

* Some publishers' records arrive with unrelated content packed into fields that should
  hold one or two words — a mapping error between the collection and GBIF. Controlled
  fields (`kingdom`, `family`, `basisOfRecord`, …) over 60 characters are therefore
  **dropped, not truncated**: a 400-character "kingdom" is not a kingdom, and trimming it
  would launder corrupt data into something that reads as real. Free-text fields are
  truncated at 180.
* When a record is determined only to family or genus level, GBIF legitimately sets
  `scientificName` **to** that family or genus, so a tooltip would print the same word
  twice. `leaflet_map.js::tooltipHtml` de-duplicates values within one tooltip.
* GBIF rejects a clockwise WKT exterior ring outright (`HTTP 400`), so buffer polygons are
  wound counter-clockwise.
* The facet ceiling is 1500 rows. A well-sampled 10 km buffer (INPA, Manaus) hits it, so
  richness is reported as `1500+` rather than as a count.

---

## 7b. More about this place — five themes, on request

`config/place_data.py` (datasets, years, limits), `services/place_data.py` (Earth Engine), `services/place_view.py`
(words, table, chart, tabs). A button per theme on the four pages, never on a click; one answer is kept 24 h in memory.

| Theme | Asset | Years | Licence | Watch out |
|---|---|---|---|---|
| City and people | `JRC/GHSL/P2023A/GHS_BUILT_S`, `GHS_POP` | 1975–2020, every 5 | open, with citation | the collection also has projections (2025, 2030): never used. Totals are summed on the native 100 m grid. Curitiba 2010: 1,802,655 against 1,751,907 in the census (+2.9%) |
| Ground heat | `MODIS/061/MYD11A2` | 2003–2025 | no restriction | surface, not air; Aqua's overpass drifts later since 2022: compare circle with ring |
| Water | `JRC/GSW1_4/YearlyHistory`; Brazil: MapBiomas Water C5 | 1984–2021; 1985–2025 | open with "Source: EC JRC/Google"; CC BY-SA 4.0 | years with >5% unseen of the cells ever wet are skipped |
| Night lights | `NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG` | 2014–2025 | public domain | LED lamps emit less of what the sensor sees |
| Causes of tree loss | WRI/Google DeepMind drivers v1.3, 1 km, over Hansen v1.13 | 2001–2025 | CC BY 4.0 | a model's estimate, always beside Hansen |

**People in Canada**: `POPULATION_HIDDEN_ON` in `config/place_data.py` leaves the number of people out on the Canada
page and for a point in Canada opened on another page; built area stays. Empty the set to show it.

## 7c. Stories near this place

`services/stories.py` reads the public list of the portal's "near you" page (`/historias/perto-de-voce/historias.json`,
`/en/stories/near-you/stories.json`), whole, every 6 hours; the reader's place is never sent. Up to two links within
100 km. In Canada a title that names an Indigenous area is left out. If the portal renames the lists, no link is shown.

## 8. Storage footprint and git policy

| Artefact | Where | In git? |
|---|---|---|
| IFN raw CSV/XLSX (27 UF × 3 datasets) | `data/raw/ifn/` | **No** |
| IFN metadata PDFs | `data/raw/ifn/` | **No** |
| Derived deduplicated point catalogue | `data/ifn_points.csv` + `.meta.json` | **Yes** — CSV chosen over GeoJSON (~99 B/point vs ~281 B/point), **D9** |
| GeoJSON copy of the catalogue | `data/cache/ifn_points.geojson` | **No** — QGIS convenience only |
| FUNAI/CNUC GeoPackages, as downloaded | outside the repo (or `data/raw/`) | **No** |
| Territory catalogue (search + bbox) | `data/territorios.csv` | **Yes** — §6b, a deploy cannot rebuild it |
| Simplified territory overlays, pre-gzipped | `data/terras_indigenas.geojson.gz`, `data/unidades_conservacao.geojson.gz` | **Yes** — same reason, and served byte-for-byte |
| MapBiomas class/colour tables + natural-class groups | `naturametrics/config/mapbiomas.py` | **Yes** (code) |
| Hansen palettes / stratum tables | `naturametrics/config/datasets.py` | **Yes** (code) |
| EE tile-URL cache | in-memory only | n/a |
| Any GeoTIFF / EE export | `data/cache/` | **No** |

Enforced by the `.gitignore` rules described in [data/README.md](../data/README.md).
