"""Stories of the UmaTerra portal near a place, from the public list its "near you" page reads.

Only the list is fetched, whole, once every few hours: the reader's place is never sent. Any failure means
no links. Rows: title, path, latitude, longitude, kind, cover (portal, ``src/lib/perto.ts``).
"""

from __future__ import annotations

import logging
import math
import re
import threading
import time

import requests

logger = logging.getLogger(__name__)

SITE = "https://umaterra.com.br"
LISTS = {"pt": "/historias/perto-de-voce/historias.json", "en": "/en/stories/near-you/stories.json"}
#: Kinds whose point is one place: capitals, animals, plants, rare earths, a story of its own. The others
#: (-1 in the list) stand for a river or a wide theme, and a distance to them would mean little.
KINDS = frozenset({0, 1, 2, 3, 4})
MAX_KM = 100.0
MOST = 2
KEEP_S, RETRY_S = 6 * 3600, 600

#: In Canada no link may name an Indigenous area. None does today; this keeps out one published later.
CANADA_BOX = (41.6, 84.0, -141.1, -52.5)
_NOT_IN_CANADA = re.compile(
    r"ind[ií]gen|first nation|primeiras na[cç]|povos? origin|aborigin|inuit|m[ée]tis|\breserve\b|\breserva\b|"
    r"\bterrit[oó]r|\bnunav|\bband\b", re.I)

_lists: dict[str, tuple[float, list]] = {}
_lock = threading.Lock()


def _clean(raw) -> list[tuple[str, str, float, float]]:
    out = []
    for row in raw if isinstance(raw, list) else []:
        try:
            title, path, lat, lon, kind = row[:5]
            lat, lon = float(lat), float(lon)
        except (TypeError, ValueError):
            continue
        if not (isinstance(title, str) and isinstance(path, str) and re.fullmatch(r"/[\w][\w/.-]*", path)):
            continue
        s, n, w, e = CANADA_BOX
        if kind not in KINDS or (s < lat < n and w < lon < e and _NOT_IN_CANADA.search(f"{title} {path}")):
            continue
        out.append((title, path, lat, lon))
    return out


def load(lang: str) -> None:
    """Fetch the list of a language when it is missing or old. Blocking: call it off the event loop."""
    lang = "pt" if lang == "pt" else "en"
    with _lock:
        until, kept = _lists.get(lang, (0.0, []))
        if time.time() < until:
            return
        try:
            r = requests.get(SITE + LISTS[lang], timeout=5)
            r.raise_for_status()
            _lists[lang] = (time.time() + KEEP_S, _clean(r.json()))
        except Exception as exc:  # noqa: BLE001
            logger.info("The list of stories did not load: %s", exc)
            _lists[lang] = (time.time() + RETRY_S, kept)


def _km(lat1, lon1, lat2, lon2) -> float:
    a, b = math.radians(lat1), math.radians(lat2)
    h = (math.sin((b - a) / 2) ** 2
         + math.cos(a) * math.cos(b) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 12742.0 * math.asin(math.sqrt(min(1.0, h)))


def near(lat: float, lon: float, lang: str) -> list[dict[str, str]]:
    """Up to two stories within ``MAX_KM``, nearest first; memory only."""
    lang = "pt" if lang == "pt" else "en"
    found = sorted((_km(lat, lon, s[2], s[3]), s) for s in _lists.get(lang, (0, []))[1])
    out = []
    for km, (title, path, _, _) in found[:MOST]:
        if km <= MAX_KM:
            far = ("a menos de 5 km" if lang == "pt" else "less than 5 km away") if km < 5 else (
                f"a {km:.0f} km" if lang == "pt" else f"{km:.0f} km away")
            out.append({"title": title, "url": SITE + path, "far": far})
    return out
