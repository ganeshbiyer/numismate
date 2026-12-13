"""Catalogue search links for an item (Qt-free, unit tested).

Google scraping (googlesearch-python) is best effort: Google blocks it often.
These direct links always work and open in the system browser.
"""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote_plus

# Search-list kind (first element the editors pass) -> site categories.
_NUMISTA_TYPE = {"Currency": "banknote", "Coin": "coin"}
_COLNECT_CATEGORY = {"Currency": "banknotes", "Coin": "coins", "Postage": "stamps"}


def build_query(parts: list[str]) -> str:
    """Join non-empty parts with spaces ('0' years are left out)."""
    words = []
    for part in parts:
        text = str(part or "").strip()
        if text and text != "0":
            words.append(text)
    return " ".join(words)


def numista_url(kind: str, query: str) -> str | None:
    """Numista covers coins and banknotes, not stamps."""
    ct = _NUMISTA_TYPE.get(kind)
    if ct is None:
        return None
    return f"https://en.numista.com/catalogue/index.php?r={quote_plus(query)}&ct={ct}"


def colnect_url(kind: str, query: str) -> str | None:
    category = _COLNECT_CATEGORY.get(kind)
    if category is None:
        return None
    return f"https://colnect.com/en/{category}/list/q/{quote_plus(query)}"


def google_url(query: str) -> str:
    return f"https://www.google.com/search?q={quote_plus(query)}"


_BANKNOTE_WS = Path(__file__).with_name("banknote_ws.json")


def _norm(name: str) -> str:
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().upper()
    text = text.replace("&", " AND ")
    return re.sub(r"[^A-Z0-9]+", " ", text).strip()


@lru_cache(maxsize=1)
def _banknote_ws_index() -> dict[str, str]:
    """Normalised country name -> banknote.ws country page."""
    try:
        data = json.loads(_BANKNOTE_WS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    pages: dict[str, str] = data.get("countries", {})
    index = {_norm(name): url for name, url in pages.items()}
    for name, target in data.get("aliases", {}).items():
        url = pages.get(target)
        if url:
            index[_norm(name)] = url
    return index


def banknote_ws_url(kind: str, country: str) -> str | None:
    """banknote.ws (Bank Note Museum) has banknotes only and no search page,
    so link the country's page; unknown countries get a Google site search."""
    if kind != "Currency" or not country.strip():
        return None
    url = _banknote_ws_index().get(_norm(country))
    if url:
        return url
    return google_url(f"site:banknote.ws {country.strip()}")


def direct_links(kind: str, query: str, country: str = "") -> list[tuple[str, str]]:
    """[(label, url), ...] for the item's kind: Numista, Colnect,
    banknote.ws (banknotes, by country) and Google."""
    links = []
    url = numista_url(kind, query)
    if url:
        links.append((f"Open on Numista: {query}", url))
    url = colnect_url(kind, query)
    if url:
        links.append((f"Open on Colnect: {query}", url))
    url = banknote_ws_url(kind, country)
    if url:
        links.append((f"Open on banknote.ws: {country.strip()}", url))
    links.append((f"Open Google search: {query}", google_url(query)))
    return links
