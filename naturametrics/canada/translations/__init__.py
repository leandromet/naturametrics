"""UI text for the Canada page.

English is canonical here — the inverse of the Brazil page, where Portuguese is.
That is not an inconsistency to tidy up: each page's source language is the one
its data speaks. The AAFC and NTEMS legends are published in English/French, so
English is where the vocabulary is unambiguous, and Portuguese is the
translation. On the Brazil page it is the other way round.

Missing keys fall back to English, so an incomplete language shows real text
rather than a blank or a raw key.
"""

from __future__ import annotations

from ...translations.place_data import PLACE_EN, PLACE_PT
from ...translations.result_view import VIEW_EN, VIEW_PT
from ...translations.share_image import SHARE_EN, SHARE_PT
from .en import TRANSLATIONS_EN
from .pt import TRANSLATIONS_PT

TRANSLATIONS_PT = {**TRANSLATIONS_PT, **SHARE_PT, **VIEW_PT, **PLACE_PT}
TRANSLATIONS_EN = {**TRANSLATIONS_EN, **SHARE_EN, **VIEW_EN, **PLACE_EN}

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": TRANSLATIONS_EN,
    "pt": TRANSLATIONS_PT,
}


def get_translations(lang: str) -> dict[str, str]:
    """All keys for ``lang``, with English filling in anything missing."""
    overrides = TRANSLATIONS.get(lang)
    if not overrides or lang == "en":
        return TRANSLATIONS_EN
    return {**TRANSLATIONS_EN, **overrides}


def t(key: str, lang: str) -> str:
    return get_translations(lang).get(key, key)


def missing_keys() -> dict[str, set[str]]:
    """Keys each non-reference language is missing or has extra, vs. English."""
    ref = set(TRANSLATIONS_EN)
    out = {}
    for lang, table in TRANSLATIONS.items():
        if lang == "en":
            continue
        diff = ref ^ set(table)
        if diff:
            out[lang] = diff
    return out
