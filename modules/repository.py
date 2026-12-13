"""Data access layer for the Numis application.

Centralizes all raw SQL in one place so UI dialogs no longer contain
scattered ``INSERT``/``UPDATE``/``DELETE``/``SELECT`` statements.

Provides:
* ``Repository`` base class with shared SQLite connection handling.
* ``CurrencyRepository``, ``CoinRepository``, ``PostageRepository`` — CRUD
  methods returning plain ``dict`` rows keyed by column name.
* Lookup helpers (continents, countries, grades, graders, themes,
  materials, albums) previously in ``modules/common.py``.

The existing ``modules/common.py`` functions are kept as thin wrappers
around this layer so nothing breaks during the gradual migration.
"""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, cast

from modules.dbconn import connect as _db_connect
from modules.globals import CollectionFor

_TABLE_FOR = {
    CollectionFor.Currency: "Currencies",
    CollectionFor.Coin: "Coins",
    CollectionFor.Postage: "Postages",
}


class Repository:
    """Base repository with shared DB connection handling.

    Subclasses set ``_table`` to the SQLite table name they operate on.
    """

    _table: str = ""

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Open a connection; commit on success, roll back on error, and
        always close it (sqlite3's own context manager never closes)."""
        with _db_connect() as con:
            yield con

    def _exec(self, sql: str, params: tuple = (), commit: bool = False) -> int:
        """Execute one statement. Returns the number of rows changed.

        Changes are committed when the statement succeeds; ``commit`` is
        kept for backwards compatibility.
        """
        with self._connect() as con:
            return con.execute(sql, params).rowcount

    def _query(self, sql: str, params: tuple = ()) -> list[tuple]:
        with self._connect() as con:
            return con.execute(sql, params).fetchall()

    def _query_dicts(self, sql: str, params: tuple = ()) -> list[dict]:
        with self._connect() as con:
            con.row_factory = sqlite3.Row
            rows = con.execute(sql, params).fetchall()
            return [dict(r) for r in rows]


class CollectionRepository(Repository):
    """CRUD repository for one of the three collection tables."""

    _table: str = ""

    def collection_for(self) -> CollectionFor:
        for cf, table in _TABLE_FOR.items():
            if table == self._table:
                return cf
        return CollectionFor.Undefined

    def get_by_id(self, id: int) -> dict | None:
        rows = self._query_dicts(
            f'SELECT * FROM "{self._table}" WHERE id = ?', (id,)
        )
        return rows[0] if rows else None

    def list_by_country(
        self,
        country: str,
        continent: str = "",
        filter: str = "",
        sort_order: int = 0,
        filter_params: tuple = (),
    ) -> list[dict]:
        sql = f'SELECT * FROM "{self._table}" WHERE country = ?'
        params: list = [country]
        if continent:
            sql += " AND continent = ?"
            params.append(continent)
        if filter:
            sql += f" AND {filter}"
            params.extend(filter_params)
        if sort_order == 0:  # SortOrder.Year
            sql += " ORDER BY year, denomination"
        elif sort_order == 1:  # SortOrder.Denomination
            sql += " ORDER BY denomination"
        return self._query_dicts(sql, tuple(params))

    def count_by_country(self, country: str, **kwargs: Any) -> int:
        """Return SUM(count) for items in a country (used for totals)."""
        sql = f'SELECT SUM(count) FROM "{self._table}" WHERE country = ?'
        params: list = [country]
        if kwargs.get("continent"):
            sql += " AND continent = ?"
            params.append(kwargs["continent"])
        if kwargs.get("filter"):
            sql += f" AND {kwargs['filter']}"
            params.extend(kwargs.get("filter_params", ()))
        with self._connect() as con:
            row = con.execute(sql, tuple(params)).fetchone()
        return int(row[0] or 0)

    @staticmethod
    def _clean(fields: dict) -> dict:
        """Strip text values so the DB never stores padded strings."""
        return {k: v.strip() if isinstance(v, str) else v for k, v in fields.items()}

    def insert(self, fields: dict) -> int:
        """Insert a row and return its id (the DB assigns it)."""
        fields = self._clean(fields)
        columns = ", ".join(f'"{c}"' for c in fields)
        placeholders = ", ".join("?" for _ in fields)
        sql = f'INSERT INTO "{self._table}" ({columns}) VALUES ({placeholders})'
        with self._connect() as con:
            cur = con.execute(sql, tuple(fields.values()))
            return int(cur.lastrowid or 0)

    def update(self, id: int, fields: dict) -> None:
        """Update a row by id."""
        fields = self._clean(fields)
        set_clause = ", ".join(f'"{c}" = ?' for c in fields)
        sql = f'UPDATE "{self._table}" SET {set_clause} WHERE id = ?'
        params = tuple(fields.values()) + (id,)
        with self._connect() as con:
            con.execute(sql, params)

    def delete(self, id: int) -> None:
        """Delete a row by id."""
        sql = f'DELETE FROM "{self._table}" WHERE id = ?'
        with self._connect() as con:
            con.execute(sql, (id,))


class CurrencyRepository(CollectionRepository):
    _table = "Currencies"


class CoinRepository(CollectionRepository):
    _table = "Coins"


class PostageRepository(CollectionRepository):
    _table = "Postages"


def get_repository(collection_for: CollectionFor) -> CollectionRepository:
    """Factory returning the repository for a collection type."""
    if collection_for == CollectionFor.Currency:
        return CurrencyRepository()
    if collection_for == CollectionFor.Coin:
        return CoinRepository()
    if collection_for == CollectionFor.Postage:
        return PostageRepository()
    raise ValueError(f"Unknown collection: {collection_for}")


# ---------------------------------------------------------------------------
# Lookup helpers (previously in modules/common.py)
# ---------------------------------------------------------------------------

def get_continents(collection_for: CollectionFor, where: str = "", params: tuple = ()) -> list[str]:
    table = _TABLE_FOR[collection_for]
    sql = f'SELECT DISTINCT continent FROM "{table}"'
    if where:
        sql += f" WHERE {where}"
    sql += " ORDER BY continent"
    rows = Repository()._query(sql, params)
    return [r[0] for r in rows]


def get_continent(collection_for: CollectionFor, country: str) -> str:
    if not country:
        return ""
    table = _TABLE_FOR[collection_for]
    # NOTE: uses parameterized query (fixes a previous SQL-injection vector)
    sql = f'SELECT continent FROM "{table}" WHERE country = ?'
    rows = Repository()._query(sql, (country,))
    return rows[0][0] if rows else ""


def get_countries(
    collection_for: CollectionFor,
    continent: str = "",
    where: str = "",
    order_by: str = "country",
    params: tuple = (),
) -> list[str]:
    table = _TABLE_FOR[collection_for]
    sql = f'SELECT DISTINCT country FROM "{table}"'
    all_params = list(params)
    if where and continent:
        sql += f" WHERE {where} AND continent = ?"
        all_params.append(continent)
    elif where:
        sql += f" WHERE {where}"
    elif continent:
        sql += " WHERE continent = ?"
        all_params.append(continent)
    if order_by:
        sql += f" ORDER BY {order_by}"
    rows = Repository()._query(sql, tuple(all_params))
    return [r[0] for r in rows]


def get_missing_countries(collection_for: CollectionFor) -> list[str]:
    table = _TABLE_FOR[collection_for]
    sql = (
        f'SELECT country FROM Countries '
        f"WHERE country NOT IN (SELECT DISTINCT(country) FROM \"{table}\") "
        f"ORDER BY Country"
    )
    rows = Repository()._query(sql)
    return [r[0] for r in rows]


def get_images(collection_for: CollectionFor, id: int) -> tuple:
    table = _TABLE_FOR[collection_for]
    sql = f'SELECT front_image, back_image FROM "{table}" WHERE id = ?'
    rows = Repository()._query(sql, (id,))
    return rows[0] if rows else ()


def get_grades() -> list[str]:
    sql = "SELECT grade FROM Grades ORDER BY grade"
    rows = Repository()._query(sql)
    return ["-"] + [r[0] for r in rows]


def get_graders() -> list[str]:
    sql = "SELECT grader FROM Grader WHERE grader <> '' ORDER BY grader"
    rows = Repository()._query(sql)
    return [""] + [r[0] for r in rows]  # "" = not graded


def get_themes(collection_for: CollectionFor, continent: str = "", country: str = "") -> list[str]:
    table = _TABLE_FOR[collection_for]
    params: tuple[str, ...]
    if country:
        sql = f'SELECT DISTINCT theme FROM "{table}" WHERE country = ? ORDER BY theme'
        params = (country,)
    elif continent:
        sql = f'SELECT DISTINCT theme FROM "{table}" WHERE continent = ? ORDER BY theme'
        params = (continent,)
    else:
        sql = f'SELECT DISTINCT theme FROM "{table}" ORDER BY theme'
        params = ()
    themes: set[str] = set()
    for row in Repository()._query(sql, params):
        for part in row[0].split(";"):
            themes.add(part.strip())
    return ["-"] + sorted(themes)


def get_materials(
    collection_for: CollectionFor, continent: str = "", country: str = ""
) -> list[str]:
    table = _TABLE_FOR[collection_for]
    params: tuple[str, ...]
    if country:
        sql = (
            f'SELECT DISTINCT material FROM "{table}" '
            "WHERE country = ? ORDER BY material"
        )
        params = (country,)
    elif continent:
        sql = (
            f'SELECT DISTINCT material FROM "{table}" '
            "WHERE continent = ? ORDER BY material"
        )
        params = (continent,)
    else:
        sql = f'SELECT DISTINCT material FROM "{table}" ORDER BY material'
        params = ()
    rows = Repository()._query(sql, params)
    return ["-"] + [r[0] for r in rows]


def get_albums(collection_for: CollectionFor, continent: str = "", country: str = "") -> list[str]:
    table = _TABLE_FOR[collection_for]
    params: tuple[str, ...]
    if country:
        sql = (
            f'SELECT DISTINCT location AS loc FROM "{table}" '
            "WHERE country = ? ORDER BY loc"
        )
        params = (country,)
    elif continent:
        sql = (
            f'SELECT DISTINCT location AS loc FROM "{table}" '
            "WHERE continent = ? ORDER BY loc"
        )
        params = (continent,)
    else:
        sql = f'SELECT DISTINCT location AS loc FROM "{table}" ORDER BY loc'
        params = ()
    rows = Repository()._query(sql, params)
    return ["-"] + [r[0] for r in rows]


# ---------------------------------------------------------------------------
# Master data CRUD (Continents, Grades, Materials)
# ---------------------------------------------------------------------------

def get_continents_master() -> list[str]:
    """Return all continents from the master Continents table."""
    rows = Repository()._query('SELECT continent FROM "Continents" ORDER BY continent')
    return [r[0] for r in rows]


def add_continent(continent: str) -> bool:
    """Insert a new continent. Returns False if it already exists."""
    try:
        Repository()._exec(
            'INSERT INTO "Continents" (continent) VALUES (?)', (continent.strip(),), commit=True
        )
        return True
    except sqlite3.IntegrityError:
        return False


def update_continent(old_name: str, new_name: str) -> bool:
    """Rename a continent. Returns False if in use or new name already exists."""
    if is_continent_in_use(old_name):
        return False
    try:
        Repository()._exec(
            'UPDATE "Continents" SET continent = ? WHERE continent = ?',
            (new_name.strip(), old_name),
            commit=True,
        )
        return True
    except sqlite3.IntegrityError:
        return False


def delete_continent(continent: str) -> bool:
    """Delete a continent. Returns False if referenced by collection items."""
    if is_continent_in_use(continent):
        return False
    try:
        Repository()._exec(
            'DELETE FROM "Continents" WHERE continent = ?', (continent,), commit=True
        )
        return True
    except sqlite3.IntegrityError:
        return False


def get_grades_master(collection_for: CollectionFor | None = None) -> list[dict]:
    """Return all grades from the master Grades table.

    When ``collection_for`` is given, returns grades for that collection
    (collection = collection name) plus global grades (collection = "").
    """
    if collection_for is None:
        collection_name = ""
    else:
        collection_name = collection_for.name
    sql = (
        'SELECT grade, "desc", collection FROM "Grades" '
        "WHERE collection IN (?, ?) ORDER BY grade"
    )
    return Repository()._query_dicts(sql, (collection_name, ""))


def get_grades_master_for_collection(collection_for: CollectionFor) -> list[str]:
    """Return grades for a collection from the master Grades table.

    Returns collection-scoped grades plus global grades (collection = ""),
    ordered by grade. Prefixes with a "-" placeholder.
    """
    collection_name = collection_for.name
    sql = (
        'SELECT grade FROM "Grades" '
        "WHERE collection IN (?, ?) ORDER BY grade"
    )
    rows = Repository()._query(sql, (collection_name, ""))
    return ["-"] + [r[0] for r in rows if r[0].strip()]


def add_grade(
    grade: str, desc: str = "", collection: str = ""
) -> bool:
    """Insert a new grade. Returns False if it already exists."""
    try:
        Repository()._exec(
            'INSERT INTO "Grades" (grade, "desc", collection) VALUES (?, ?, ?)',
            (grade.strip(), desc, collection),
            commit=True,
        )
        return True
    except sqlite3.IntegrityError:
        return False


def update_grade(
    old_grade: str, grade: str, desc: str,
    collection: str = "", collection_for: CollectionFor | None = None
) -> bool:
    """Update an existing grade. Returns False if in use or name conflicts."""
    if collection_for is not None and is_grade_in_use(old_grade, collection_for):
        return False
    try:
        Repository()._exec(
            'UPDATE "Grades" SET grade = ?, "desc" = ?, collection = ? '
            "WHERE grade = ? AND collection = ?",
            (grade.strip(), desc, collection, old_grade, collection),
            commit=True,
        )
        return True
    except sqlite3.IntegrityError:
        return False


def delete_grade(
    grade: str, collection: str = "", collection_for: CollectionFor | None = None
) -> bool:
    """Delete a grade. Returns False if referenced by collection items."""
    if collection_for is not None and is_grade_in_use(grade, collection_for):
        return False
    try:
        Repository()._exec(
            'DELETE FROM "Grades" WHERE grade = ? AND collection = ?',
            (grade, collection),
            commit=True,
        )
        return True
    except sqlite3.IntegrityError:
        return False


def get_materials_master(collection_for: CollectionFor | None = None) -> list[str]:
    """Return all materials from the master Materials table.

    When ``collection_for`` is given, returns materials for that collection
    (collection = collection name) plus global materials (collection = "").
    """
    if collection_for is None:
        collection_name = ""
    else:
        collection_name = collection_for.name
    rows = Repository()._query(
        'SELECT material FROM "Materials" WHERE collection IN (?, ?) ORDER BY material',
        (collection_name, ""),
    )
    return [r[0] for r in rows]


def get_materials_master_for_collection(collection_for: CollectionFor) -> list[str]:
    """Return materials for a collection from the master Materials table.

    Returns collection-scoped materials plus global materials (collection = ""),
    ordered by material. Prefixes with a "-" placeholder.
    """
    collection_name = collection_for.name
    rows = Repository()._query(
        'SELECT material FROM "Materials" WHERE collection IN (?, ?) ORDER BY material',
        (collection_name, ""),
    )
    return ["-"] + [r[0] for r in rows if r[0].strip()]


def get_grades_for_collection(
    collection_for: CollectionFor, country: str = ""
) -> list[str]:
    """Return distinct grades used in a collection's items."""
    table = _TABLE_FOR[collection_for]
    params: tuple[str, ...]
    if country:
        sql = (
            f'SELECT DISTINCT grade FROM "{table}" '
            "WHERE country = ? AND grade != '' ORDER BY grade"
        )
        params = (country,)
    else:
        sql = (
            f'SELECT DISTINCT grade FROM "{table}" '
            "WHERE grade != '' ORDER BY grade"
        )
        params = ()
    rows = Repository()._query(sql, params)
    return [r[0] for r in rows]


def get_materials_for_collection(
    collection_for: CollectionFor, country: str = ""
) -> list[str]:
    """Return distinct materials used in a collection's items."""
    table = _TABLE_FOR[collection_for]
    params: tuple[str, ...]
    if country:
        sql = (
            f'SELECT DISTINCT material FROM "{table}" '
            "WHERE country = ? AND material != '' ORDER BY material"
        )
        params = (country,)
    else:
        sql = (
            f'SELECT DISTINCT material FROM "{table}" '
            "WHERE material != '' ORDER BY material"
        )
        params = ()
    rows = Repository()._query(sql, params)
    return [r[0] for r in rows]


def add_material(material: str, collection: str = "") -> bool:
    """Insert a new material. Returns False if it already exists."""
    try:
        Repository()._exec(
            'INSERT INTO "Materials" (material, collection) VALUES (?, ?)',
            (material.strip(), collection),
            commit=True,
        )
        return True
    except sqlite3.IntegrityError:
        return False


def update_material(
    old_name: str, new_name: str, collection: str = "",
    collection_for: CollectionFor | None = None
) -> bool:
    """Rename a material. Returns False if in use or new name already exists."""
    if collection_for is not None and is_material_in_use(old_name, collection_for):
        return False
    try:
        Repository()._exec(
            'UPDATE "Materials" SET material = ?, collection = ? '
            "WHERE material = ? AND collection = ?",
            (new_name.strip(), collection, old_name, collection),
            commit=True,
        )
        return True
    except sqlite3.IntegrityError:
        return False


def delete_material(
    material: str, collection: str = "",
    collection_for: CollectionFor | None = None
) -> bool:
    """Delete a material. Returns False if referenced by collection items."""
    if collection_for is not None and is_material_in_use(material, collection_for):
        return False
    try:
        Repository()._exec(
            'DELETE FROM "Materials" WHERE material = ? AND collection = ?',
            (material, collection),
            commit=True,
        )
        return True
    except sqlite3.IntegrityError:
        return False


# ---------------------------------------------------------------------------
# In-use checks (master data referenced by collection items)
# ---------------------------------------------------------------------------

def is_continent_in_use(continent: str) -> bool:
    """Return True if the continent is referenced by any collection item."""
    count = cast(list[tuple[int]], Repository()._query(
        '''
        SELECT COUNT(*) FROM (
            SELECT 1 FROM "Coins" WHERE continent = ?
            UNION ALL
            SELECT 1 FROM "Currencies" WHERE continent = ?
            UNION ALL
            SELECT 1 FROM "Postages" WHERE continent = ?
        ) LIMIT 1
        ''', (continent, continent, continent)
    ))
    return count[0][0] > 0


def is_grade_in_use(grade: str, collection_for: CollectionFor, country: str = "") -> bool:
    """Return True if the grade is referenced by any item in the collection.

    The Postages table has no grade column, so Postage always returns False.
    """
    if collection_for == CollectionFor.Postage:
        return False
    table = _TABLE_FOR[collection_for]
    params: tuple[str, ...]
    if country:
        sql = f'SELECT COUNT(*) FROM "{table}" WHERE grade = ? AND country = ? LIMIT 1'
        params = (grade, country)
    else:
        sql = f'SELECT COUNT(*) FROM "{table}" WHERE grade = ? LIMIT 1'
        params = (grade,)
    count = cast(list[tuple[int]], Repository()._query(sql, params))
    return count[0][0] > 0


def is_material_in_use(material: str, collection_for: CollectionFor, country: str = "") -> bool:
    """Return True if the material is referenced by any item in the collection."""
    table = _TABLE_FOR[collection_for]
    params: tuple[str, ...]
    if country:
        sql = (
            f'SELECT COUNT(*) FROM "{table}" WHERE material = ? AND country = ? LIMIT 1'
        )
        params = (material, country)
    else:
        sql = f'SELECT COUNT(*) FROM "{table}" WHERE material = ? LIMIT 1'
        params = (material,)
    count = cast(list[tuple[int]], Repository()._query(sql, params))
    return count[0][0] > 0
