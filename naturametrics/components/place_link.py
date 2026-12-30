"""One link format for the UmaTerra platforms: every result has an address that opens it again.

The address bar is the share link. An app calls :func:`set_url_script` after each analysis, and the
result's parameters are written there without reloading (``history.replaceState``). Names, the same in
all apps; an app writes only those it can read back:

==========  ==========================================================================
``lat lon``  the place, decimal degrees, five decimals at most
``r``        radius in km
``y y2``     year, and the year it is compared with
``layer``    the map layer
``lang``     the reader's language (Yvynation keeps it in the path and passes none)
==========  ==========================================================================

plus one identifier of the app's own: ``ifn`` (Naturametrics), ``car`` / ``pid`` (Camposcope),
``area`` (Yvynation).

:func:`place_script` is mounted once per page. It carries the place (``lat``, ``lon``, nothing else)
from this address to the links between the platforms, which ``suite_links.py`` marks with
``data-uma-href``. A property or territory code never travels to another platform.

Shared and checked by hash like ``suite_links.py``: edit the copy in Naturametrics, then run
``scripts/sync_shared_files.py``. It reads no app state.
"""

from __future__ import annotations

import json
import math
from typing import Any, Mapping, Optional

import reflex as rx

#: Every name this format owns. Names outside it (utm_…, region) are left as they are.
PARAMS = ("lat", "lon", "r", "y", "y2", "layer", "lang", "ifn", "car", "pid", "area")

_LANGS = ("en", "pt", "es", "fr")
COPY = {"en": "Copy link", "pt": "Copiar link", "es": "Copiar enlace", "fr": "Copier le lien"}
COPIED = {"en": "Link copied", "pt": "Link copiado", "es": "Enlace copiado", "fr": "Lien copié"}
FAILED = {"en": "Copy it from the address bar", "pt": "Copie da barra de endereço",
          "es": "Cópielo de la barra de direcciones", "fr": "Copiez-le depuis la barre d'adresse"}


def parse_place(lat: Any, lon: Any) -> Optional[tuple[float, float]]:
    """The place in a link, or ``None`` when it is missing, not a number or not on Earth."""
    try:
        a, b = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(a) and math.isfinite(b) and -90 <= a <= 90 and -180 <= b <= 180):
        return None
    return a, b


def _text(name: str, value: Any) -> str:
    if name in ("lat", "lon"):
        return f"{float(value):.5f}".rstrip("0").rstrip(".")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def set_url_script(params: Mapping[str, Any]) -> str:
    """JavaScript that makes the address describe this result: each of :data:`PARAMS` given is written,
    each one absent (or ``None``/empty) is removed. ``lang`` is kept when it is not mentioned."""
    unknown = set(params) - set(PARAMS)
    if unknown:
        raise ValueError(f"not in the link format: {sorted(unknown)}")
    given = {k: _text(k, v) for k, v in params.items() if v is not None and v != ""}
    drop = [p for p in PARAMS if p not in given and not (p == "lang" and "lang" not in params)]
    return ("(function(){var u=new URL(window.location.href),g=" + _js(given) + ",d=" + _js(drop) + ";"
            "d.forEach(function(k){u.searchParams.delete(k);});"
            "Object.keys(g).forEach(function(k){u.searchParams.set(k,g[k]);});"
            "window.history.replaceState(window.history.state,'',u.pathname+u.search+u.hash);})()")


def _js(value: Any) -> str:
    """JSON that is also safe inside a ``<script>``."""
    return json.dumps(value).replace("<", "\\u003c")


_PLACE_JS = """(function(){
if(window.__umaPlace)return;window.__umaPlace=true;
function withPlace(h){var q=new URLSearchParams(window.location.search),a=q.get('lat'),o=q.get('lon');
if(!a||!o||!isFinite(a)||!isFinite(o))return h;var u=new URL(h,window.location.href);
if(u.hostname.split('.')[0]==='umaterra')return h;
u.searchParams.set('lat',a);u.searchParams.set('lon',o);return u.href;}
function find(e){return e.target&&e.target.closest?e.target.closest('[data-uma-href]'):null;}
function fresh(e){var n=find(e);if(n&&n.tagName==='A')n.href=withPlace(n.getAttribute('data-uma-href'));}
document.addEventListener('pointerdown',fresh,true);document.addEventListener('focusin',fresh,true);
document.addEventListener('click',function(e){var n=find(e);if(!n||n.tagName==='A')return;
var h=n.getAttribute('data-uma-href'),w=withPlace(h);if(w===h)return;
e.preventDefault();e.stopPropagation();window.location.assign(w);},true);
})()"""


def place_script() -> rx.Component:
    """Mount once per page that shows ``suite_links``."""
    return rx.script(_PLACE_JS)


def _by_lang(table: Mapping[str, str], language):
    return rx.match(language, *[(c, table[c]) for c in _LANGS[1:]], table["en"])


def copy_link_button(language, *, warning: Optional[Mapping[str, str]] = None, **props) -> rx.Component:
    """Copies the address of the result on screen. Show it only when there is a result.

    The button's own label answers "copied" for two seconds, so no toast provider is needed.
    A page may hold it twice (side column and phone sheet): the one on screen answers.
    ``warning`` (en/pt/es/fr) is shown on hover and read by screen readers, for a link that
    identifies something, such as a rural property."""
    script = ("(function(b){if(!b)return;var s=b.querySelector('[data-uma-label]'),t=s.textContent;"
              "if(b.dataset.busy)return;b.dataset.busy='1';"
              "function say(m){s.textContent=m;setTimeout(function(){s.textContent=t;delete b.dataset.busy;},2000);}"
              "var p=navigator.clipboard?navigator.clipboard.writeText(window.location.href):Promise.reject();"
              "p.then(function(){say(b.dataset.ok);},function(){say(b.dataset.no);});"
              "})(Array.from(document.querySelectorAll('[data-uma-copy]')).find("
              "function(b){return b.getClientRects().length;}))")
    tip = {c: COPY[c] + (f". {warning[c]}" if warning else "") for c in _LANGS}
    return rx.button(
        rx.icon("link", size=14),
        rx.el.span(_by_lang(COPY, language), custom_attrs={"data-uma-label": ""}, aria_live="polite"),
        on_click=rx.call_script(script), title=_by_lang(tip, language),
        custom_attrs={"data-uma-copy": "", "data-ok": _by_lang(COPIED, language), "data-no": _by_lang(FAILED, language)},
        **{"size": "1", "variant": "soft", **props},
    )
