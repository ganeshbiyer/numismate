"""Database creation, versioned migrations and automatic backups.

There is ONE source of truth for the schema: ``SCHEMA`` below. Its column
order matches the long-standing production ``Numis.db``.

How it works
------------
* ``PRAGMA user_version`` records which migrations a database has run.
* ``createDb()`` runs every pending migration inside a single transaction.
  If anything fails, the transaction is rolled back and the database is left
  exactly as it was.
* Before migrating an *existing* database, a timestamped copy is written to
  ``<app folder>/Backup`` (the last ``_BACKUPS_TO_KEEP`` copies are kept).

Adding a schema change later
----------------------------
1. Update ``SCHEMA`` (for new databases).
2. Write ``def _m00N_description(con)`` that changes existing databases.
3. Append it to ``_MIGRATIONS``. Never edit or reorder existing migrations.
"""

from __future__ import annotations

import csv
import glob
import os
import sqlite3
from datetime import datetime

from modules.config import config
from modules.logger import logger


class MigrationError(RuntimeError):
    """Raised when the database could not be created or migrated."""


_BACKUPS_TO_KEEP = 5

# ---------------------------------------------------------------------------
# Canonical schema (column order matters: it matches the production DB)
# ---------------------------------------------------------------------------

SCHEMA: dict[str, str] = {
    "Coins": """
        CREATE TABLE "Coins" (
            "id"               INTEGER,
            "country"          TEXT NOT NULL DEFAULT '',
            "continent"        TEXT DEFAULT '',
            "year"             INTEGER DEFAULT 0,
            "currency"         TEXT DEFAULT '',
            "denomination"     NUMERIC DEFAULT 0,
            "is_set"           TEXT DEFAULT '',
            "theme"            TEXT DEFAULT '',
            "rolls"            TEXT DEFAULT '',
            "count"            INTEGER DEFAULT 1,
            "grade"            TEXT DEFAULT '',
            "grader"           TEXT DEFAULT '',
            "material"         TEXT DEFAULT '',
            "is_commemorative" TEXT DEFAULT 'N',
            \"purchase_date\"    TEXT DEFAULT '',
            "purchase_price"   NUMERIC DEFAULT 0,
            "current_price"    NUMERIC DEFAULT 0,
            "location"         TEXT DEFAULT '',
            "sub_location"     TEXT DEFAULT '',
            "gift"             TEXT DEFAULT '',
            "front_image"      TEXT DEFAULT '',
            "back_image"       TEXT DEFAULT '',
            "comments"         TEXT DEFAULT '',
            "catalog_no"       TEXT DEFAULT '',
            PRIMARY KEY("id")
        )""",
    "Currencies": """
        CREATE TABLE "Currencies" (
            "id"             INTEGER,
            "country"        TEXT NOT NULL,
            "continent"      TEXT DEFAULT '',
            "year"           INTEGER DEFAULT 0,
            "currency"       TEXT DEFAULT '',
            "denomination"   NUMERIC DEFAULT 0,
            "is_set"         TEXT DEFAULT 'N',
            "theme"          TEXT DEFAULT '',
            "rolls"          TEXT DEFAULT 'N',
            "count"          INTEGER DEFAULT 1,
            "grade"          TEXT DEFAULT '',
            "grader"         TEXT DEFAULT '',
            "material"       TEXT DEFAULT '',
            "commer"         TEXT DEFAULT 'N',
            \"purchase_date\"  TEXT DEFAULT '',
            "purchase_price" NUMERIC DEFAULT 0,
            "current_price"  NUMERIC DEFAULT 0,
            "location"       TEXT DEFAULT '',
            "sub_location"   TEXT DEFAULT '',
            "gift"           TEXT DEFAULT '',
            "front_image"    TEXT DEFAULT '',
            "back_image"     TEXT DEFAULT '',
            "comments"       TEXT DEFAULT '',
            "issue_auth"     TEXT DEFAULT '',
            "signature"      TEXT DEFAULT '',
            "plate_number"   TEXT DEFAULT '',
            "series_number"  TEXT DEFAULT '',
            "front"          TEXT DEFAULT '',
            "back"           TEXT DEFAULT '',
            "catalog_no"     TEXT DEFAULT '',
            PRIMARY KEY("id")
        )""",
    "Postages": """
        CREATE TABLE "Postages" (
            "id"             INTEGER,
            "country"        TEXT NOT NULL,
            "continent"      TEXT NOT NULL DEFAULT '',
            "year"           INTEGER DEFAULT 0,
            "currency"       TEXT DEFAULT '',
            "denomination"   TEXT DEFAULT '',
            "is_card"        TEXT DEFAULT 'N',
            "is_env"         TEXT DEFAULT 'N',
            "is_set"         TEXT DEFAULT 'N',
            "theme"          TEXT DEFAULT '',
            "count"          INTEGER DEFAULT 1,
            \"purchase_date\"  TEXT DEFAULT '',
            "purchase_price" NUMERIC DEFAULT 0,
            "current_price"  NUMERIC DEFAULT 0,
            "location"       TEXT DEFAULT '',
            "material"       TEXT DEFAULT '',
            "comments"       TEXT DEFAULT '',
            "front_image"    TEXT DEFAULT '',
            "back_image"     TEXT DEFAULT '',
            PRIMARY KEY("id")
        )""",
    "Countries": """
        CREATE TABLE "Countries" (
            "country"    TEXT NOT NULL,
            "continent"  TEXT DEFAULT '',
            "count"      INTEGER DEFAULT 0,
            "ctry_group" TEXT DEFAULT '',
            PRIMARY KEY("country")
        )""",
    "Continents": """
        CREATE TABLE "Continents" (
            "continent" TEXT,
            PRIMARY KEY("continent")
        )""",
    "Grades": """
        CREATE TABLE "Grades" (
            "grade"      TEXT,
            "desc"       TEXT DEFAULT '',
            "collection" TEXT DEFAULT ''
        )""",
    "Grader": """
        CREATE TABLE "Grader" (
            "grader" TEXT
        )""",
    "Materials": """
        CREATE TABLE "Materials" (
            "material"   TEXT,
            "collection" TEXT DEFAULT '',
            PRIMARY KEY("material", "collection")
        )""",
}

# Seed data, inserted only when the table is empty.
_SEEDS: dict[str, tuple[tuple[str, ...], list[tuple]]] = {
    "Grades": (
        ("grade", "desc", "collection"),
        [("Fine 12", "", "Coin")]
        + [
            (g, "", "Currency")
            for g in ("UNC", "AU", "AUNC", "XF", "VF", "F", "VG", "G", "Fair")
        ],
    ),
    "Grader": (
        ("grader",),
        [("PCGS",), ("NGC",), ("ANACS",), ("ICG",), ("ASA",), ("PCI",)],
    ),
    "Continents": (
        ("continent",),
        [
            ("Africa",), ("Asia",), ("Australia",), ("Central America",),
            ("Europe",), ("North America",), ("Oceania",), ("South America",),
        ],
    ),
    "Materials": (
        ("material", "collection"),
        [
            ("Paper", "Currency"), ("Polymer", "Currency"),
            ("Hybrid substrate", "Currency"), ("Copper", "Coin"),
        ],
    ),
}

# Reference list of countries (country, continent, ctry_group), shipped with
# the app and loaded into an empty Countries table.
COUNTRIES_SEED_CSV = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "resources", "Seed", "countries.csv",
)


def _country_seed_rows() -> list[tuple]:
    if not os.path.exists(COUNTRIES_SEED_CSV):
        logger.warning("Country seed file not found: %s", COUNTRIES_SEED_CSV)
        return []
    with open(COUNTRIES_SEED_CSV, newline="", encoding="utf-8") as fh:
        return [
            (r["country"].strip(), r["continent"].strip(), r["ctry_group"].strip())
            for r in csv.DictReader(fh)
            if r.get("country", "").strip()
        ]


# Values treated as "no data" when deciding whether a legacy column that is
# not in SCHEMA can be dropped safely during a table rebuild.
_BLANK_VALUES = ("", " ", "N", "0")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _q(name: str) -> str:
    """Quote an SQL identifier."""
    return '"' + name.replace('"', '""') + '"'


def _layout(con: sqlite3.Connection, table: str) -> list[tuple[str, int]]:
    """Return [(column, pk_position), ...] for a table, in column order."""
    return [(r[1], r[5]) for r in con.execute(f"PRAGMA table_info({_q(table)})")]


def _table_exists(con: sqlite3.Connection, table: str) -> bool:
    row = con.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone()
    return row is not None


def _expected_layout(table: str) -> list[tuple[str, int]]:
    """Layout SCHEMA[table] produces, read from a throwaway in-memory DB."""
    mem = sqlite3.connect(":memory:")
    try:
        mem.execute(SCHEMA[table])
        return _layout(mem, table)
    finally:
        mem.close()


def _column_has_data(con: sqlite3.Connection, table: str, column: str) -> bool:
    placeholders = ", ".join("?" for _ in _BLANK_VALUES)
    sql = (
        f"SELECT 1 FROM {_q(table)} WHERE {_q(column)} IS NOT NULL "
        f"AND trim(CAST({_q(column)} AS TEXT)) NOT IN ({placeholders}) LIMIT 1"
    )
    return con.execute(sql, _BLANK_VALUES).fetchone() is not None


def _rebuild_table(con: sqlite3.Connection, table: str) -> None:
    """Recreate ``table`` with the canonical layout, copying data by column name.

    Columns that exist only in the old table are kept (appended at the end)
    if they hold real data, so nothing the user entered is ever lost.
    """
    expected_cols = [c for c, _ in _expected_layout(table)]
    old_cols = [c for c, _ in _layout(con, table)]
    extras = [
        c for c in old_cols
        if c not in expected_cols and _column_has_data(con, table, c)
    ]
    dropped = [c for c in old_cols if c not in expected_cols and c not in extras]

    tmp = f"{table}__rebuild"
    con.execute(f"DROP TABLE IF EXISTS {_q(tmp)}")
    con.execute(SCHEMA[table].replace(f'CREATE TABLE "{table}"', f"CREATE TABLE {_q(tmp)}", 1))
    for col in extras:
        con.execute(f"ALTER TABLE {_q(tmp)} ADD COLUMN {_q(col)} TEXT")

    common = [c for c in expected_cols if c in old_cols] + extras
    cols_sql = ", ".join(_q(c) for c in common)
    con.execute(
        f"INSERT INTO {_q(tmp)} ({cols_sql}) SELECT {cols_sql} FROM {_q(table)}"
    )
    con.execute(f"DROP TABLE {_q(table)}")
    con.execute(f"ALTER TABLE {_q(tmp)} RENAME TO {_q(table)}")

    logger.info(
        "Rebuilt table %s to the canonical layout (kept extra columns: %s; "
        "dropped empty legacy columns: %s)",
        table, extras or "none", dropped or "none",
    )


def _seed_if_empty(con: sqlite3.Connection, table: str) -> None:
    if table == "Countries":
        seed: tuple[tuple[str, ...], list[tuple]] = (
            ("country", "continent", "ctry_group"), _country_seed_rows()
        )
    elif table in _SEEDS:
        seed = _SEEDS[table]
    else:
        return
    if con.execute(f"SELECT COUNT(*) FROM {_q(table)}").fetchone()[0]:
        return
    cols, rows = seed
    if not rows:
        return
    cols_sql = ", ".join(_q(c) for c in cols)
    placeholders = ", ".join("?" for _ in cols)
    con.executemany(
        f"INSERT INTO {_q(table)} ({cols_sql}) VALUES ({placeholders})", rows
    )
    logger.info("Seeded %s with %d rows", table, len(rows))


# ---------------------------------------------------------------------------
# Migrations (append only)
# ---------------------------------------------------------------------------

def _m001_canonical_schema(con: sqlite3.Connection) -> None:
    """Bring any database (new, hand-evolved, or made by older versions of
    the app) to the canonical schema, then seed empty lookup tables.

    * Missing tables are created.
    * Tables whose columns or primary key differ from SCHEMA are rebuilt,
      copying data by column name. This fixes, for example, the old
      single-column primary key on Materials.
    """
    for table in SCHEMA:
        if not _table_exists(con, table):
            con.execute(SCHEMA[table])
            logger.info("Created table %s", table)
        elif _layout(con, table) != _expected_layout(table):
            _rebuild_table(con, table)
        _seed_if_empty(con, table)


# Indexes, (name, table, columns). A table rebuild drops its indexes, so any
# migration that rebuilds a table must call _ensure_indexes() afterwards.
INDEXES: list[tuple[str, str, str]] = [
    (f"idx_{t.lower()}_country", t, '"country", "continent"')
    for t in ("Currencies", "Coins", "Postages")
] + [
    (f"idx_{t.lower()}_continent", t, '"continent"')
    for t in ("Currencies", "Coins", "Postages")
]

_COLLECTION_TABLES = ("Coins", "Currencies", "Postages")


def _ensure_indexes(con: sqlite3.Connection) -> None:
    for name, table, cols in INDEXES:
        con.execute(f"CREATE INDEX IF NOT EXISTS {_q(name)} ON {_q(table)} ({cols})")


def _text_columns(con: sqlite3.Connection, table: str) -> list[str]:
    return [
        r[1] for r in con.execute(f"PRAGMA table_info({_q(table)})")
        if (r[2] or "").upper() == "TEXT"
    ]


def _m002_types_dates_indexes(con: sqlite3.Connection) -> None:
    """DB-7 and DB-8.

    * denomination and the prices become NUMERIC (0.25 and 50 stay exact;
      whole numbers stay integers).
    * purchase_date becomes ISO text 'YYYY-MM-DD' ('' = no date) instead of
      the integer YYYYMMDD with 0 for "no date".
    * Leading/trailing spaces are trimmed from every text value once, and the
      old ' ' placeholders become '', so queries no longer need trim().
    * Indexes on country/continent for all three collections.
    """
    for table in _COLLECTION_TABLES:
        _rebuild_table(con, table)
        con.execute(
            f"""UPDATE {_q(table)} SET purchase_date = CASE
                WHEN length(trim(purchase_date)) = 8
                     AND trim(purchase_date) NOT GLOB '*[^0-9]*'
                     AND trim(purchase_date) <> '00000000'
                THEN substr(trim(purchase_date), 1, 4) || '-' ||
                     substr(trim(purchase_date), 5, 2) || '-' ||
                     substr(trim(purchase_date), 7, 2)
                WHEN trim(purchase_date) GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
                THEN trim(purchase_date)
                ELSE '' END"""
        )
        cols = [c for c in _text_columns(con, table) if c != "purchase_date"]
        if cols:
            sets = ", ".join(f"{_q(c)} = trim({_q(c)})" for c in cols)
            con.execute(f"UPDATE {_q(table)} SET {sets}")
    for table in ("Countries", "Continents", "Grades", "Grader", "Materials"):
        cols = _text_columns(con, table)
        if cols:
            sets = ", ".join(f"{_q(c)} = trim({_q(c)})" for c in cols)
            con.execute(f"UPDATE OR IGNORE {_q(table)} SET {sets}")
    con.execute("DELETE FROM \"Grader\" WHERE grader IS NULL OR grader = ''")
    _ensure_indexes(con)


_MIGRATIONS = [
    _m001_canonical_schema,
    _m002_types_dates_indexes,
]

SCHEMA_VERSION = len(_MIGRATIONS)


# ---------------------------------------------------------------------------
# Backup
# ---------------------------------------------------------------------------

def backup_database(db_file: str) -> str:
    """Copy ``db_file`` to <app folder>/Backup/<name>-YYYYMMDD-HHMMSS.db.

    Uses SQLite's online backup API, so the copy is consistent. Keeps the
    newest ``_BACKUPS_TO_KEEP`` backups of this database. Returns the path.
    """
    os.makedirs(config.BACKUP_DIR, exist_ok=True)
    stem = os.path.splitext(os.path.basename(db_file))[0]
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = os.path.join(config.BACKUP_DIR, f"{stem}-{stamp}.db")

    src = sqlite3.connect(db_file)
    dst = sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    old = sorted(glob.glob(os.path.join(config.BACKUP_DIR, f"{stem}-*.db")))
    for path in old[:-_BACKUPS_TO_KEEP]:
        try:
            os.remove(path)
        except OSError as exc:
            logger.warning("Could not remove old backup %s: %s", path, exc)

    logger.info("Database backed up to %s", target)
    return target


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def createDb(db_file: str | None = None) -> bool:
    """Create the database if needed and run pending migrations.

    Raises ``MigrationError`` if the database cannot be opened or migrated;
    in that case the database is unchanged (and a backup exists if it was
    an existing database).
    """
    db_file = db_file or os.path.join(config.DB_PATH, config.DB_NAME)
    db_dir = os.path.dirname(os.path.abspath(db_file))
    if not os.path.isdir(db_dir):
        raise MigrationError(f"Database folder does not exist: {db_dir}")

    existed = os.path.exists(db_file) and os.path.getsize(db_file) > 0

    try:
        con = sqlite3.connect(db_file, isolation_level=None)  # explicit transactions
    except sqlite3.Error as exc:
        raise MigrationError(f"Unable to open database {db_file}: {exc}") from exc

    try:
        version = con.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise MigrationError(
                f"{db_file} was created by a newer version of Numismate "
                f"(schema {version}, this app supports {SCHEMA_VERSION})."
            )
        if version == SCHEMA_VERSION:
            return True

        if existed:
            con.close()
            backup_database(db_file)
            con = sqlite3.connect(db_file, isolation_level=None)

        con.execute("BEGIN IMMEDIATE")
        try:
            for step_no in range(version, SCHEMA_VERSION):
                step = _MIGRATIONS[step_no]
                logger.info("Running migration %d: %s", step_no + 1, step.__name__)
                step(con)
            con.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            con.execute("COMMIT")
        except Exception as exc:
            con.execute("ROLLBACK")
            logger.exception("Migration failed; database left unchanged")
            raise MigrationError(f"Database migration failed: {exc}") from exc

        logger.info("Database %s is at schema version %d", db_file, SCHEMA_VERSION)
        return True
    finally:
        con.close()
