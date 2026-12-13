# mypy: disallow-untyped-defs=False
"""Repository CRUD, filters and master-data rules against a temp database."""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from Modules import db, repository
from Modules.config import Config, config
from Modules.globals import CollectionFor
from Modules.pdf_layout import build_filter


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    """Point config at a fresh, seeded database in a temp folder."""
    monkeypatch.setattr(Config, "BACKUP_DIR", property(lambda self: str(tmp_path / "Backup")))
    old = (config.DB_PATH, config.DB_NAME)
    config.DB_PATH, config.DB_NAME = str(tmp_path), "Test.db"
    db.createDb()
    yield
    config.DB_PATH, config.DB_NAME = old


COLLECTIONS = [
    (CollectionFor.Currency, {"denomination": 10, "commer": "N"}),
    (CollectionFor.Coin, {"denomination": 5, "is_commemorative": "Y"}),
    (CollectionFor.Postage, {"denomination": "2 Annas", "is_card": "N"}),
]


@pytest.mark.parametrize(("collection", "extra"), COLLECTIONS)
def test_crud_round_trip(collection, extra):
    repo = repository.get_repository(collection)
    fields = {"country": "Côte d'Ivoire", "continent": "Africa", "year": 1999,
              "theme": "O'Brien", "count": 2, **extra}
    new_id = repo.insert(fields)
    assert new_id > 0

    row = repo.get_by_id(new_id)
    assert row is not None
    for key, value in fields.items():
        assert row[key] == value

    repo.update(new_id, {"year": 2001})
    assert repo.get_by_id(new_id)["year"] == 2001

    assert repo.count_by_country("Côte d'Ivoire") == 2
    rows = repo.list_by_country("Côte d'Ivoire", filter="theme = ?", filter_params=("O'Brien",))
    assert [r["id"] for r in rows] == [new_id]

    repo.delete(new_id)
    assert repo.get_by_id(new_id) is None


def test_insert_returns_the_new_rows_id_not_the_max():
    repo = repository.get_repository(CollectionFor.Currency)
    repo.insert({"id": 50, "country": "India"})
    new_id = repo.insert({"country": "Nepal"})
    assert repo.get_by_id(new_id)["country"] == "Nepal"


def test_pdf_filter_handles_apostrophes():
    """PDF-1: names with quotes no longer break the export query."""
    repo = repository.get_repository(CollectionFor.Currency)
    repo.insert({"country": "Côte d'Ivoire", "continent": "Africa", "theme": "King's Head"})
    where, params = build_filter(continent="Africa", country="Côte d'Ivoire",
                                 theme="King's Head", material="")
    rows = repo._query(f"SELECT COUNT(*) FROM Currencies WHERE {where}", params)
    assert rows[0][0] == 1
    assert repository.get_countries(CollectionFor.Currency, where=where, params=params) == [
        "Côte d'Ivoire"
    ]


def test_build_filter_rejects_unknown_fields():
    with pytest.raises(ValueError):
        build_filter(**{"country; DROP TABLE Currencies": "x"})


def test_master_data_in_use_cannot_be_deleted_or_renamed():
    repo = repository.get_repository(CollectionFor.Currency)
    repo.insert({"country": "India", "continent": "Asia", "grade": "UNC", "material": "Paper"})

    assert repository.is_continent_in_use("Asia")
    assert not repository.delete_continent("Asia")
    assert not repository.update_continent("Asia", "Asia Minor")
    assert repository.delete_continent("Oceania")  # unused

    assert repository.is_grade_in_use("UNC", CollectionFor.Currency)
    assert not repository.is_grade_in_use("UNC", CollectionFor.Coin)
    assert not repository.delete_material("Paper", "Currency", CollectionFor.Currency)
    assert repository.delete_material("Polymer", "Currency", CollectionFor.Currency)


def test_same_material_for_two_collections():
    """DB-4: composite key lets Paper exist for Currency and Postage."""
    assert repository.add_material("Paper", "Postage")
    assert not repository.add_material("Paper", "Postage")  # duplicate
    assert "Paper" in repository.get_materials_master_for_collection(CollectionFor.Postage)


def test_connections_are_closed():
    import gc
    import sqlite3
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("error", ResourceWarning)
        for _ in range(50):
            repository.get_grades()
        gc.collect()
    assert sqlite3.connect(os.path.join(config.DB_PATH, config.DB_NAME)).execute(
        "PRAGMA integrity_check"
    ).fetchone() == ("ok",)
