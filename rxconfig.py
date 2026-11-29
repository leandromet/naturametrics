"""Reflex configuration.

Ports avoid every other project on this machine (Yvynation 3000/8000; terra_web
3000/3003/3004/3005) — see doc/08-dev-environment.md §5.

Cloud Run (decision D10) injects ``PORT``; the backend must bind a *different*
port or the two fight for the same socket.
"""

import os

import reflex as rx

config = rx.Config(
    app_name="naturametrics",
    app_module_import="naturametrics.naturametrics",
    db_url=os.environ.get("REFLEX_DB_URL", "sqlite:///reflex.db"),
    log_level=os.environ.get("REFLEX_LOG_LEVEL", "info"),
    frontend_port=int(os.environ.get("PORT", 3010)),
    backend_port=int(os.environ.get("BACKEND_PORT", 8011)),
    # The theme lives here since Reflex 0.9 (App(theme=...) is deprecated). The accent
    # matches components/layout.py ACCENT; rxconfig cannot import the app package.
    plugins=[
        rx.plugins.RadixThemesPlugin(
            theme=rx.theme(appearance="light", accent_color="jade", radius="medium"),
        ),
    ],
    # sitemap.xml is our own, so Reflex's generator stays off.
    disable_plugins=[rx.plugins.SitemapPlugin],
    # Cloud Run puts exactly one proxy (Google's front end) in front of the app; it
    # appends the visitor's address to X-Forwarded-For. Since Reflex 0.10.1 that
    # header is ignored unless trusted, and router.session.client_ip (the export
    # rate limit's key) would be Google's address for every visitor.
    trusted_proxy_hops=int(os.environ.get("TRUSTED_PROXY_HOPS", "1")),
)
