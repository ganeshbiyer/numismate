"""Global constants, enums, and shared config access for the Numis app.

The old ``Globals`` singleton (class-level attributes backed by raw JSON
files) has been replaced by ``Modules.config.config`` — a pydantic-validated
configuration object backed by Qt's cross-platform QSettings. Import
``config`` from ``Modules.config`` and use ``config.DB_NAME`` etc. in place of
``Globals.DB_NAME``.

This module retains only enum classes, table-column index classes, and
application-wide constants that are not user-configurable.
"""

from __future__ import annotations

from enum import Enum, auto

from Modules.config import config


# --- Application-wide constants (non-configurable) ----------------------

CURRENCY_WIDGET_WIDTH = 330
COIN_WIDGET_WIDTH = 265
POSTAGE_WIDGET_WIDTH = 340

CONTINENTS = [
    "Africa",
    "Asia",
    "Australia",
    "Central America",
    "Europe",
    "North America",
    "Oceania",
    "South America",
]

# --- Enums --------------------------------------------------------------
# (Rows are always read by column name; there are no positional index classes.)

class Action(Enum):
    New = auto()
    Edit = auto()
    Delete = auto()
    View = auto()
    Duplicate = auto()
    Cancel = auto()


class Tables:
    Coins = "Coins"
    Currencies = "Currencies"
    Postages = "Postages"
    Countries = "Countries"
    Grades = "Grades"
    Graders = "Graders"


class CollectionFor(Enum):
    Flag = auto()
    Coin = auto()
    Currency = auto()
    Postage = auto()
    Undefined = auto()



def image_dir_for(collection_for: CollectionFor) -> str:
    """Image folder of a collection, read from config at call time."""
    if collection_for == CollectionFor.Currency:
        return config.CURRENCY_IMAGE_PATH
    if collection_for == CollectionFor.Coin:
        return config.COIN_IMAGE_PATH
    if collection_for == CollectionFor.Postage:
        return config.POSTAGE_IMAGE_PATH
    if collection_for == CollectionFor.Flag:
        return config.FLAG_IMAGE_PATH
    return ""


class PaperSizes:
    A0 = ["A0", 1189, 841]
    A1 = ["A1", 841, 594]
    A2 = ["A2", 594, 420]
    A3 = ["A3", 420, 297]
    A4 = ["A4", 297, 210]
    A5 = ["A5", 210, 148]
    A6 = ["A6", 148, 105]
    A7 = ["A7", 105, 74]
    A8 = ["A8", 74, 52]
    A9 = ["A9", 52, 37]
    A10 = ["A10", 37, 26]


class SortOrder:
    Year = 0
    Denomination = 1


class FontSizes:
    Size_10 = 10
    Size_11 = 11
    Size_12 = 12
    Size_13 = 13


class TreeMode:
    Tree = 1
    List = 2


# Config values are NOT mirrored here as module-level names: such copies go
# stale when Settings changes them. Always read ``config.X`` at use time.

# Expose the config instance itself for code that prefers config.X access.
__all__ = [
    "COIN_WIDGET_WIDTH",
    "CONTINENTS",
    "CURRENCY_WIDGET_WIDTH",
    "POSTAGE_WIDGET_WIDTH",
    "Action",
    "CollectionFor",
    "FontSizes",
    "PaperSizes",
    "SortOrder",
    "Tables",
    "TreeMode",
    "config",
    "image_dir_for",
]
