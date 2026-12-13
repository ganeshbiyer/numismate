"""Qt-free helpers for the PDF export (unit-testable without a display)."""

from __future__ import annotations

import math
from dataclasses import dataclass


def build_filter(**fields: str) -> tuple[str, tuple]:
    """Build a parameterized WHERE clause from non-empty field values.

    >>> build_filter(continent="Africa", country="Côte d'Ivoire", theme="")
    ('continent = ? AND country = ?', ('Africa', "Côte d'Ivoire"))
    """
    allowed = {"continent", "country", "theme", "material"}
    clauses: list[str] = []
    params: list[str] = []
    for name, value in fields.items():
        if name not in allowed:
            raise ValueError(f"Unsupported filter field: {name}")
        if value:
            clauses.append(f"{name} = ?")
            params.append(value)
    return " AND ".join(clauses), tuple(params)


def pages_needed(item_count: int, items_per_page: int) -> int:
    """Number of pages for ``item_count`` items (0 items -> 0 pages)."""
    if item_count <= 0:
        return 0
    return math.ceil(item_count / items_per_page)


def needs_new_page(index: int, item_count: int, items_per_page: int) -> bool:
    """True when item ``index`` (1-based) fills a page AND more items follow.

    Prevents the trailing blank page the old code added whenever the item
    count was an exact multiple of the page size.
    """
    return index % items_per_page == 0 and index < item_count


def pdf_text(value: object) -> str:
    """Text safe for fpdf2's built-in (latin-1) fonts.

    ``None`` becomes "", numbers are printed without a trailing ``.0``, and
    characters outside latin-1 are replaced with "?" instead of raising.
    """
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).strip()
    return text.encode("latin-1", errors="replace").decode("latin-1")


# ---------------------------------------------------------------------------
# Per-collection layout (PDF-3)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PdfSpec:
    table: str
    title: str  # page header
    noun: str  # used in "No ... match the selected filters."
    box_w: float  # picture box, mm
    box_h: float
    order_by: str


PDF_SPECS: dict[str, PdfSpec] = {
    "Currency": PdfSpec("Currencies", "CURRENCIES", "currencies", 65, 35,
                        "year, currency, denomination"),
    "Coin": PdfSpec("Coins", "COINS", "coins", 35, 35,
                    "year, currency, denomination"),
    "Postage": PdfSpec("Postages", "STAMPS", "stamps", 60, 35,
                       "year, currency, denomination"),
}


def _flag(value: object) -> bool:
    return pdf_text(value).upper() in ("Y", "YES", "1", "TRUE")


def detail_lines(kind: str, row: dict) -> list[str]:
    """Text printed between an item's front and back pictures."""
    def f(key: str) -> str:
        return pdf_text(row.get(key))

    year = f("year")
    denomination = f("denomination")
    lines = [
        f"Year: {'' if year == '0' else year}",
        f"Denomination: {'' if denomination == '0' else denomination}",
        f"Currency: {f('currency')}",
    ]
    if kind == "Currency":
        lines += [
            f"Grade: {f('grade')}",
            f"Material: {f('material')}",
            f"Commemorative: {'Yes' if _flag(row.get('commer')) else ''}",
            f"Catalog: {f('catalog_no')}",
        ]
    elif kind == "Coin":
        lines += [
            f"Grade: {f('grade')}",
            f"Grader: {f('grader')}",
            f"Material: {f('material')}",
            f"Commemorative: {'Yes' if _flag(row.get('is_commemorative')) else ''}",
            f"Catalog: {f('catalog_no')}",
        ]
    elif kind == "Postage":
        kinds = [name for key, name in (("is_card", "Card"), ("is_env", "Envelope"),
                                        ("is_set", "Set")) if _flag(row.get(key))]
        lines += [
            f"Type: {', '.join(kinds) or 'Stamp'}",
            f"Theme: {f('theme').replace(';', ', ')}",
            f"Material: {f('material')}",
        ]
    count = row.get("count")
    try:
        if int(count or 0) > 1:
            lines.append(f"Count: {int(count or 0)}")
    except (TypeError, ValueError):
        pass
    # Year, Denomination and Currency always print; other empty fields are left out.
    return [line for n, line in enumerate(lines) if n < 3 or not line.endswith(": ")]
