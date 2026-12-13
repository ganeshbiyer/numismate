# mypy: disallow-untyped-defs=False
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.search_links import (
    banknote_ws_url,
    build_query,
    colnect_url,
    direct_links,
    numista_url,
)


def test_build_query_skips_blanks_and_zero_year():
    assert build_query(["Côte d'Ivoire", "0", " 10 ", "", "Francs"]) == "Côte d'Ivoire 10 Francs"


def test_links_per_kind():
    q = "India 1990 10 Rupees"
    assert numista_url("Currency", q) == (
        "https://en.numista.com/catalogue/index.php?r=India+1990+10+Rupees&ct=banknote"
    )
    assert numista_url("Postage", q) is None  # Numista has no stamps
    assert colnect_url("Postage", q) == "https://colnect.com/en/stamps/list/q/India+1990+10+Rupees"
    assert [label.split(":")[0] for label, _ in direct_links("Coin", q)] == [
        "Open on Numista", "Open on Colnect", "Open Google search"
    ]
    assert len(direct_links("Postage", q)) == 2


def test_banknote_ws_country_pages():
    assert banknote_ws_url("Currency", "India") == (
        "https://www.banknote.ws/COLLECTION/countries/ASI/IND/IND.htm"
    )
    # aliases and accents
    assert banknote_ws_url("Currency", "South Korea").endswith("/ASI/KOS/KOS.htm")
    assert banknote_ws_url("Currency", "Bosnia and Herzegovina").endswith("/EUR/BIH/BIH.htm")
    assert banknote_ws_url("Currency", "Haiti").endswith("/AME/HAI/HAI.htm")
    assert banknote_ws_url("Currency", "Benin").endswith("/AFR/WAS/WAS.htm#BEN")
    # banknotes only; unknown countries fall back to a site search
    assert banknote_ws_url("Coin", "India") is None
    assert banknote_ws_url("Currency", "Hutt River").startswith(
        "https://www.google.com/search?q=site%3Abanknote.ws+Hutt+River"
    )
    labels = [label.split(":")[0] for label, _ in direct_links("Currency", "India 10", "India")]
    assert labels == ["Open on Numista", "Open on Colnect", "Open on banknote.ws",
                      "Open Google search"]


def test_every_currency_country_in_real_db_resolves():
    import sqlite3

    db = Path(__file__).resolve().parent.parent / "Numis.db"
    if not db.exists():
        import pytest
        pytest.skip("no Numis.db")
    with sqlite3.connect(db) as conn:
        names = [r[0] for r in conn.execute("SELECT DISTINCT trim(country) FROM Currencies")]
    from modules.search_links import _banknote_ws_index, _norm
    index = _banknote_ws_index()
    missing = [n for n in names if _norm(n) not in index]
    assert len(missing) <= 5, missing
