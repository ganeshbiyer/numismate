"""One place that opens SQLite connections for the app.

``connect()`` is a context manager that commits on success, rolls back on
error and always closes the connection (``sqlite3.connect`` used as a context
manager only commits; it never closes).
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from modules.config import config


def db_file() -> str:
    """Absolute path of the configured database, read at call time."""
    return os.path.join(str(config.DB_PATH), str(config.DB_NAME))


def open_connection(path: str | None = None) -> sqlite3.Connection:
    """Open a connection with the app's standard settings."""
    con = sqlite3.connect(path or db_file(), timeout=10)
    con.execute("PRAGMA foreign_keys = ON")
    return con


@contextmanager
def connect(path: str | None = None, rows_as_dicts: bool = False) -> Iterator[sqlite3.Connection]:
    con = open_connection(path)
    if rows_as_dicts:
        con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()
