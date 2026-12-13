"""Pure helpers for the item grid (no Qt, so they can be unit tested)."""

from __future__ import annotations

import os

GRID_MARGIN = 50


def images_per_row(viewport_width: int, widget_width: int, margin: int = GRID_MARGIN) -> int:
    """How many item widgets fit side by side; never less than 1."""
    if widget_width <= 0:
        return 1
    return max(1, (viewport_width - margin) // widget_width)


def item_caption(
    denomination: object, currency: str, year: object, count: object, catalog_no: str = ""
) -> str:
    """Caption under an item's picture, e.g. '10 Rupees (1990) 2 Nos [P-12]'.

    The year is shown when it is a positive number and the count when it is
    more than 1. (The old currency caption went blank whenever count was 0,
    and the coin caption ran the count into the currency name.)
    """
    def as_int(value: object) -> int:
        try:
            return int(str(value).strip() or 0)
        except ValueError:
            return 0

    parts = [f"{denomination} {currency}".strip()]
    if as_int(year) > 0:
        parts.append(f"({as_int(year)})")
    if as_int(count) > 1:
        parts.append(f"{as_int(count)} Nos")
    caption = " ".join(p for p in parts if p)
    if catalog_no and catalog_no.strip():
        caption += f"   [{catalog_no.strip()}]"
    return caption


def existing_thumbnail(image_dir: str, front_image: str) -> str:
    """Path of the item's thumbnail if it exists, else ''.

    Thumbnails are generated only by the background loader (workers.py); the
    GUI thread just loads what is there.
    """
    if not front_image:
        return ""
    path = os.path.join(image_dir, f"thumb_{front_image}")
    return path if os.path.exists(path) else ""
