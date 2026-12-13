# mypy: disallow-untyped-defs=False
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules import map_data  # noqa: E402

CODES = {"England": "GBR", "Scotland": "GBR", "Wales": "GBR", "India": "IND"}


def test_counts_are_summed_per_shape():
    counts = {"England": 3, "Scotland": 2, "Wales": 1, "India": 13, "Yugoslavia": 31}
    assert map_data.iso_counts(counts, CODES) == {"GBR": 6, "IND": 13}


def test_unmapped_countries_are_listed_most_items_first():
    counts = {"India": 13, "Yugoslavia": 31, "Zaire": 2, "Testland": 0}
    assert map_data.unmapped(counts, CODES) == [("Yugoslavia", 31), ("Zaire", 2)]


def test_click_opens_the_country_with_most_items():
    counts = {"England": 3, "Scotland": 9}
    assert map_data.country_for_iso("GBR", "United Kingdom", counts, CODES) == "Scotland"
    assert map_data.country_for_iso("FRA", "France", counts, CODES) == "France"


def test_every_country_in_the_real_db_is_mapped_or_listed():
    """MAP-2: nothing with items silently disappears from the map."""
    db = ROOT / "Numis.db"
    codes = map_data.load_db_to_iso()
    if not db.exists():
        return
    con = sqlite3.connect(db)
    counts = dict(con.execute("SELECT country, COUNT(*) FROM Currencies GROUP BY country"))
    con.close()
    shown = sum(map_data.iso_counts(counts, codes).values())
    listed = sum(n for _, n in map_data.unmapped(counts, codes))
    assert shown + listed == sum(counts.values())


def test_mapped_codes_exist_on_the_map():
    import re

    html = (ROOT / "resources" / "Maps" / "map.html").read_text(encoding="utf-8")
    shapes = set(re.findall(r'class="country" id="([A-Z]{3})"', html))
    missing = {c: i for c, i in map_data.load_db_to_iso().items() if i not in shapes}
    assert missing == {}
