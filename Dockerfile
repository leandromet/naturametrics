# Naturametrics — Cloud Run image
#
# Reflex's --single-port production mode: one process serves the compiled
# frontend and the backend on $PORT. Cloud Run injects $PORT and only routes to
# one port, so the dev-time split (3010/8011) does not apply here. The Reflex JS
# runtime rewrites ws://localhost/_event to wss://<cloud-run-host>/_event when
# the page is served over HTTPS, so the WebSocket follows automatically.
#
# This image is deliberately much lighter than Yvynation's:
#   * no chromium/kaleido — chart export is client-side (doc/11-exports.md §4)
#   * no GDAL — shapely and pyproj ship manylinux wheels with GEOS/PROJ bundled,
#     and geopandas is only used by the offline scripts, not at runtime

FROM python:3.12-slim

WORKDIR /app

# ── System dependencies ──────────────────────────────────────────────────────
# Only what Bun's installer needs. Everything else comes from wheels.
RUN apt-get update && apt-get install -y --no-install-recommends \
        curl unzip ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# ── Bun (Reflex's frontend build toolchain) ──────────────────────────────────
RUN curl -fsSL https://bun.sh/install | bash
ENV PATH="/root/.bun/bin:$PATH"

# ── Python dependencies (own layer, cached ahead of the code copy) ───────────
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip setuptools wheel \
    && pip install --no-cache-dir -r requirements.txt

# ── Application code ─────────────────────────────────────────────────────────
COPY . .

# The PDF report sends each chart back from the browser as its own socket
# message (report_kit.browser_capture, doc/14 §2.7). Reflex drops an incoming
# message over this size silently; R9-sized charts are 50-200 KB, 4 MB is headroom.
ENV REFLEX_SOCKET_MAX_HTTP_BUFFER_SIZE=4000000
ENV REFLEX_ENV=prod \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# ── Frontend toolchain + build, baked into the image ─────────────────────────
# `reflex init` installs node_modules under .web/. `reflex export --frontend-only`
# then runs the Vite production build once, here; serve.py only serves the result.
# The settings below end up inside the pages, so they must be present now. Keep them
# equal to --set-env-vars in cloudbuild.yaml (tests/test_dockerfile_settings.py).
# node_modules is only needed by the build.
ENV NM_GA_MEASUREMENT_ID=G-HKS5YTT9DP \
    NM_BASEMAP=google_hybrid \
    NM_SPOT_ENABLED=false
RUN reflex init \
    && BACKEND_PORT=8080 reflex export --frontend-only --no-zip \
    && rm -rf .web/node_modules

# ── Build-time smoke test ────────────────────────────────────────────────────
# Catches import errors and — importantly — Reflex event-handler signature
# mismatches, which otherwise kill the backend worker at runtime and present as
# a grey map with a failed WebSocket. Same check as tests/test_app_builds.py.
RUN python -c "\
from naturametrics.naturametrics import app; \
from naturametrics.pages.index import index; \
index().render(); \
print('App builds OK')"

# Cloud Run sets $PORT; 8080 is its default and a sane local fallback.
ENV PORT=8080
EXPOSE 8080

# Not `reflex run`: it would build the whole site again at every start (see serve.py).
CMD ["python", "serve.py"]
