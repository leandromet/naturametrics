"""assets/sitemap.xml and robots.txt list the routes the app registers, with the canonical
trailing-slash URL the head of each page names."""
import re
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
SITE = "https://naturametrics.umaterra.com.br"
ROUTES = ['/', '/canada', '/usa', '/mundo', '/demonstracao', '/walkthrough', '/walkthrough/brazil', '/walkthrough/usa']


def test_sitemap_lists_the_canonical_url_of_every_route():
    text = (ASSETS / "sitemap.xml").read_text(encoding="utf-8")
    assert sorted(re.findall(r"<loc>([^<]+)</loc>", text)) == sorted(
        SITE + (r.rstrip("/") + "/") for r in ROUTES
    )


def test_sitemap_routes_are_registered_with_a_canonical():
    src = next(Path(__file__).resolve().parent.parent.glob("*/naturametrics.py")).read_text(encoding="utf-8")
    for r in ROUTES:
        assert f'"{r}"' in src, r


def test_robots_points_at_the_sitemap_and_keeps_the_socket_out():
    text = (ASSETS / "robots.txt").read_text(encoding="utf-8")
    assert f"Sitemap: {SITE}/sitemap.xml" in text
    assert "Disallow: /_event" in text
