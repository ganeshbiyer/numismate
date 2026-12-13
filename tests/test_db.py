# mypy: disallow-untyped-defs=False
"""Schema, migration and backup tests (no GUI needed).

Run:  QT_QPA_PLATFORM=offscreen pytest -q
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from Modules import db  # noqa: E402
from Modules.config import Config  # noqa: E402


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def backup_dir(tmp_path, monkeypatch):
    """Send backups to a temp folder instead of <app>/Backup."""
    target = tmp_path / "Backup"
    monkeypatch.setattr(Config, "BACKUP_DIR", property(lambda self: str(target)))
    return target


def layout(con: sqlite3.Connection, table: str) -> list[tuple[str, int]]:
    return [(r[1], r[5]) for r in con.execute(f'PRAGMA table_info("{table}")')]


def assert_canonical(path: Path) -> None:
    con = sqlite3.connect(path)
    try:
        assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
        for table in db.SCHEMA:
            assert layout(con, table) == db._expected_layout(table), table
    finally:
        con.close()


# Schema produced by the OLD db.py on a fresh install (before this fix):
# mintmark at index 6, Grades without "desc", Materials keyed on material only.
OLD_FRESH_INSTALL_DDL = [
    'CREATE TABLE "Coins" ("id" INTEGER, "country" TEXT NOT NULL DEFAULT " ", '
    '"continent" TEXT DEFAULT " ", "year" INTEGER DEFAULT 0, "currency" TEXT DEFAULT " ", '
    '"denomination" INTEGER DEFAULT 0, "mintmark" TEXT DEFAULT " ", "is_set" TEXT DEFAULT " ", '
    '"theme" TEXT DEFAULT " ", "rolls" TEXT DEFAULT " ", "count" INTEGER DEFAULT 1, '
    '"grade" TEXT DEFAULT " ", "grader" TEXT DEFAULT " ", "material" TEXT DEFAULT " ", '
    '"purchase_date" INTEGER DEFAULT 0, "purchase_price" INTEGER DEFAULT 0, '
    '"current_price" INTEGER DEFAULT 0, "location" TEXT DEFAULT " ", "gift" TEXT DEFAULT " ", '
    '"front_image" TEXT DEFAULT " ", "back_image" TEXT DEFAULT " ", "comments" TEXT DEFAULT " ", '
    '"is_commemorative" TEXT DEFAULT "N", "sub_location" TEXT DEFAULT " ", '
    '"catalog_no" TEXT DEFAULT " ", PRIMARY KEY("id"))',
    'CREATE TABLE "Postages" ("id" INTEGER, "country" TEXT NOT NULL, "continent" TEXT NOT NULL, '
    '"year" INTEGER, "currency" TEXT, "denomination" TEXT, "is_card" TEXT, "is_env" TEXT, '
    '"is_set" TEXT, "theme" TEXT, "count" INTEGER, "purchase_date" INTEGER, '
    '"purchase_price" INTEGER, "current_price" INTEGER, "location" TEXT, "front_image" TEXT, '
    '"back_image" TEXT, "comments" TEXT, PRIMARY KEY("id"))',
    'CREATE TABLE "Grades" ("grade" TEXT, "collection" TEXT DEFAULT "")',
    'CREATE TABLE "Materials" ("material" TEXT PRIMARY KEY, "collection" TEXT DEFAULT "")',
]


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------

def test_fresh_database_is_canonical_and_seeded(tmp_path):
    path = tmp_path / "Numis.db"
    assert db.createDb(str(path))
    assert_canonical(path)

    con = sqlite3.connect(path)
    grades = con.execute(
        "SELECT COUNT(*) FROM Grades WHERE collection = 'Currency'"
    ).fetchone()[0]
    assert grades == 9  # DB-3: seed used to fail silently
    assert con.execute("SELECT COUNT(*) FROM Materials").fetchone()[0] == 4
    # DB-4: the same material can now exist for two collections.
    con.execute("INSERT INTO Materials VALUES ('Paper', 'Postage')")
    assert con.execute("SELECT COUNT(*) FROM Continents").fetchone()[0] == 8
    countries = con.execute("SELECT COUNT(*) FROM Countries").fetchone()[0]
    assert countries == 304
    assert con.execute(
        "SELECT continent FROM Countries WHERE country = 'Afghanistan'"
    ).fetchone() == ("Asia",)
    # A clean database has no collection items.
    for table in ("Currencies", "Coins", "Postages"):
        assert con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
    con.close()


def test_fresh_database_makes_no_backup(tmp_path, backup_dir):
    db.createDb(str(tmp_path / "Numis.db"))
    assert not backup_dir.exists() or not any(backup_dir.iterdir())


def test_rows_read_by_name_land_in_the_right_fields(tmp_path):
    """DB-1/DB-2: a fresh DB's columns line up with what the editors read."""
    path = tmp_path / "Numis.db"
    db.createDb(str(path))
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute(
        'INSERT INTO Coins (id, country, year, is_commemorative, catalog_no) '
        "VALUES (1, 'India', 1947, 'Y', 'KM-1')"
    )
    row = dict(con.execute("SELECT * FROM Coins WHERE id = 1").fetchone())
    assert row["country"] == "India"
    assert row["is_commemorative"] == "Y"
    assert row["catalog_no"] == "KM-1"
    assert "mintmark" not in row
    con.close()


def test_old_fresh_install_schema_is_repaired_without_data_loss(tmp_path, backup_dir):
    path = tmp_path / "Numis.db"
    con = sqlite3.connect(path)
    for ddl in OLD_FRESH_INSTALL_DDL:
        con.execute(ddl)
    con.execute(
        'INSERT INTO Coins (id, country, year, mintmark, is_commemorative, catalog_no) '
        "VALUES (7, 'Iceland', 2011, ' ', 'Y', 'KM-37')"
    )
    con.execute(
        'INSERT INTO Postages (id, country, continent, year, front_image) '
        "VALUES (3, 'India', 'Asia', 1950, 'f.jpg')"
    )
    con.execute("INSERT INTO Materials VALUES ('Paper', 'Currency')")
    con.commit()
    con.close()

    db.createDb(str(path))
    assert_canonical(path)
    assert len(list(backup_dir.iterdir())) == 1  # BK-1

    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    coin = dict(con.execute("SELECT * FROM Coins WHERE id = 7").fetchone())
    assert (coin["country"], coin["year"], coin["is_commemorative"], coin["catalog_no"]) == (
        "Iceland", 2011, "Y", "KM-37",
    )
    assert "mintmark" not in coin  # blank legacy column dropped
    stamp = dict(con.execute("SELECT * FROM Postages WHERE id = 3").fetchone())
    assert stamp["front_image"] == "f.jpg" and stamp["material"] == ""
    # Empty lookup tables are seeded (old Grades table was empty).
    assert con.execute("SELECT COUNT(*) FROM Grades").fetchone()[0] == 10
    con.close()


def test_legacy_column_with_data_is_kept(tmp_path):
    path = tmp_path / "Numis.db"
    con = sqlite3.connect(path)
    con.execute(OLD_FRESH_INSTALL_DDL[0])
    con.execute("INSERT INTO Coins (id, country, mintmark) VALUES (1, 'USA', 'D')")
    con.commit()
    con.close()

    db.createDb(str(path))
    con = sqlite3.connect(path)
    assert con.execute("SELECT mintmark FROM Coins WHERE id = 1").fetchone() == ("D",)
    con.close()


def test_real_database_migrates_safely(tmp_path, backup_dir):
    """Runs against a copy of the shipped Numis.db when it is present."""
    src = ROOT / "Numis.db"
    if not src.exists():
        pytest.skip("No Numis.db next to the app")
    with sqlite3.connect(src) as probe:
        if probe.execute("PRAGMA user_version").fetchone()[0] >= db.SCHEMA_VERSION:
            pytest.skip("Numis.db is already at the current schema version")
    path = tmp_path / "Numis.db"
    shutil.copy(src, path)

    def norm(col: str, v):
        # What m002 changes on purpose: trimmed text, ISO purchase dates,
        # numbers compared by value, the blank "no grader" row removed.
        if col == "purchase_date":
            d = str(v).strip().replace("-", "")
            ok = len(d) == 8 and d.isdigit() and d != "00000000"
            return f"{d[:4]}-{d[4:6]}-{d[6:]}" if ok else ""
        if isinstance(v, str):
            return v.strip()
        if isinstance(v, float) and v.is_integer():
            return int(v)
        return v

    def snapshot(p: Path) -> dict[str, list]:
        c = sqlite3.connect(p)
        c.row_factory = sqlite3.Row
        out = {}
        for t in ("Currencies", "Coins", "Postages", "Countries", "Grades",
                  "Materials", "Continents", "Grader"):
            rows = [
                tuple(sorted((k, norm(k, r[k])) for k in r.keys()))  # noqa: SIM118 (Row iterates values)
                for r in c.execute(f'SELECT * FROM "{t}"')
            ]
            if t == "Grader":
                rows = [r for r in rows if r[0][1] != ""]
            out[t] = sorted(map(repr, rows))
        c.close()
        return out

    before = snapshot(path)
    db.createDb(str(path))
    assert_canonical(path)
    assert snapshot(path) == before  # same data, only normalized
    con = sqlite3.connect(path)
    idx = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    assert {"idx_currencies_country", "idx_coins_country", "idx_postages_country"} <= idx
    assert con.execute(
        "SELECT COUNT(*) FROM Currencies WHERE purchase_date <> '' "
        "AND purchase_date NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'"
    ).fetchone()[0] == 0
    con.close()
    assert len(list(backup_dir.iterdir())) == 1

    # Second start: nothing to do, no new backup.
    db.createDb(str(path))
    assert len(list(backup_dir.iterdir())) == 1


def test_failed_migration_rolls_back(tmp_path, monkeypatch):
    path = tmp_path / "Numis.db"
    con = sqlite3.connect(path)
    con.execute(OLD_FRESH_INSTALL_DDL[3])  # old Materials
    con.execute("INSERT INTO Materials VALUES ('Paper', 'Currency')")
    con.commit()
    con.close()

    def boom(c: sqlite3.Connection) -> None:
        db._m001_canonical_schema(c)
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(db, "_MIGRATIONS", [boom])
    with pytest.raises(db.MigrationError):
        db.createDb(str(path))

    con = sqlite3.connect(path)
    assert con.execute("PRAGMA user_version").fetchone()[0] == 0
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert tables == {"Materials"}  # nothing else was created
    assert layout(con, "Materials") == [("material", 1), ("collection", 0)]
    con.close()


def test_newer_schema_is_refused(tmp_path):
    path = tmp_path / "Numis.db"
    con = sqlite3.connect(path)
    con.execute(f"PRAGMA user_version = {db.SCHEMA_VERSION + 1}")
    con.close()
    with pytest.raises(db.MigrationError):
        db.createDb(str(path))


def test_backups_are_pruned(tmp_path, backup_dir):
    path = tmp_path / "Numis.db"
    sqlite3.connect(path).execute("CREATE TABLE t (x)").connection.close()
    backup_dir.mkdir()
    for i in range(7):
        (backup_dir / f"Numis-20260101-00000{i}.db").write_bytes(b"")
    db.backup_database(str(path))
    assert len(list(backup_dir.glob("Numis-*.db"))) == 5


def test_app_writes_stay_in_app_folder():
    """Config, backups, temp and web cache paths all live in the app folder."""
    from Modules.config import config

    base = Path(config.BASE_DIR).resolve()
    for attr in ("TMP_DIR", "WEBENGINE_DIR"):
        assert base in Path(getattr(config, attr)).resolve().parents
    assert Path(config._settings.fileName()).resolve().parent == base


def test_folder_settings_are_stored_relative_to_app_folder(tmp_path):
    from Modules import config as cfg

    base = cfg._app_dir()
    assert cfg.to_stored_path(base) == "."
    assert cfg.to_stored_path(os.path.join(base, "Resources")) == "Resources"
    outside = str(tmp_path)
    assert cfg.to_stored_path(outside) == os.path.normpath(outside)
    assert cfg.to_absolute_path(".", "x") == os.path.normpath(base)
    assert cfg.to_absolute_path("Resources", "x") == os.path.join(base, "Resources")
    assert cfg.to_absolute_path("", "fallback") == "fallback"


def test_obsolete_ini_keys_are_removed(tmp_path, monkeypatch):
    import Modules.config as cfg
    monkeypatch.setattr(cfg, "_app_dir", lambda: str(tmp_path))
    (tmp_path / "numis.ini").write_text(
        "[General]\nDB_PATH=.\nTHEME_MODE=auto\nDEFAULT_THEME=Default\n"
        "resolved_theme=dark\nFONT_SIZE=11\n"
    )
    c = cfg.Config()
    text = (tmp_path / "numis.ini").read_text()
    assert "THEME" not in text and "resolved_theme" not in text
    assert "FONT_SIZE=11" in text
    assert c.FONT_SIZE == 11
