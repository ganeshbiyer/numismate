"""Qt-free data helpers for the world map (live counts, ISO mapping)."""

from __future__ import annotations

import json
import os

from modules.config import config


def codes_file() -> str:
    return os.path.join(config.BASE_DIR, "resources", "Maps", "country_codes.json")


def load_db_to_iso(path: str | None = None) -> dict[str, str]:
    """DB country name -> ISO3 code of its shape on the map."""
    with open(path or codes_file(), encoding="utf-8") as fh:
        data = json.load(fh)
    return {k.strip(): v for k, v in data.get("db_to_iso", {}).items()}


def iso_counts(country_counts: dict[str, int], db_to_iso: dict[str, str]) -> dict[str, int]:
    """Sum item counts per ISO code (England + Scotland + Wales -> GBR)."""
    out: dict[str, int] = {}
    for country, n in country_counts.items():
        iso = db_to_iso.get(country.strip())
        if iso and n:
            out[iso] = out.get(iso, 0) + n
    return out


def unmapped(country_counts: dict[str, int], db_to_iso: dict[str, str]) -> list[tuple[str, int]]:
    """Countries with items but no shape on the map, most items first."""
    rows = [
        (country, n)
        for country, n in country_counts.items()
        if n and country.strip() not in db_to_iso
    ]
    return sorted(rows, key=lambda r: (-r[1], r[0]))


def country_for_iso(
    iso: str,
    name: str,
    country_counts: dict[str, int],
    db_to_iso: dict[str, str],
) -> str:
    """DB country to open when a map shape is clicked.

    When several DB countries share the shape (e.g. GBR), open the one with
    the most items; with no items, fall back to the map's own name.
    """
    candidates = [c for c, code in db_to_iso.items() if code == iso]
    if not candidates:
        return name
    return max(candidates, key=lambda c: (country_counts.get(c, 0), c == name))
