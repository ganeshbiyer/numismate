"""Application configuration using QSettings for persistence and pydantic for validation.

Replaces the old ``Globals`` singleton + hand-managed JSON files
(``numis.cfg`` / ``.numistheme``). All settings are stored in Qt's
QSettings in INI format, stored as numis.ini in the app folder on every OS
and validated through a pydantic model.

A module-level ``config`` instance replaces ``Globals`` for all config values.
Existing consumers can switch ``Globals.X`` → ``config.X`` with no semantic
change.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from pydantic import BaseModel, field_validator
from PyQt6.QtCore import QSettings


def _app_dir() -> str:
    """The application folder: the one containing numis.py, or, in a
    PyInstaller build, the one containing the Numismate executable."""
    if getattr(sys, "frozen", False):
        return str(Path(sys.executable).resolve().parent)
    return str(Path(__file__).resolve().parent.parent)


def _default_res_path() -> str:
    """Default resources directory: <app>/resources."""
    return os.path.join(_app_dir(), "resources")


# Folder settings are stored RELATIVE to the app folder whenever they point
# inside it ("." / "resources"), so moving or re-extracting the app folder
# never leaves numis.ini pointing at an old location. Folders outside the
# app folder (e.g. a DB on another drive) are stored as absolute paths.
_PATH_FIELDS = ("DB_PATH", "RES_PATH")

# Keys older versions wrote to numis.ini that nothing reads any more.
_OBSOLETE_KEYS = frozenset({"THEME_MODE", "DEFAULT_THEME", "resolved_theme"})


def to_absolute_path(path: str, default: str) -> str:
    """Resolve a stored folder setting to an absolute path."""
    if not path:
        return default
    path = os.path.expanduser(path)
    if not os.path.isabs(path):
        path = os.path.join(_app_dir(), path)
    return os.path.normpath(path)


def _renamed_folder(path: str) -> str:
    """The folders were renamed to lowercase (``Resources`` -> ``resources``).
    An older numis.ini on a case-sensitive file system may still name the old
    spelling; if that folder is gone but a folder differing only in case
    exists beside it, use that one."""
    if not path or os.path.isdir(path):
        return path
    parent, name = os.path.split(os.path.normpath(path))
    if not os.path.isdir(parent):
        return path
    matches = [e for e in os.listdir(parent)
               if e.lower() == name.lower() and os.path.isdir(os.path.join(parent, e))]
    return os.path.join(parent, matches[0]) if len(matches) == 1 else path


def to_stored_path(path: str) -> str:
    """Path as written to numis.ini: relative if inside the app folder."""
    if not path:
        return path
    absolute = os.path.normpath(os.path.abspath(os.path.expanduser(path)))
    try:
        rel = os.path.relpath(absolute, _app_dir())
    except ValueError:  # different drive on Windows
        return absolute
    if rel == os.pardir or rel.startswith(os.pardir + os.sep) or os.path.isabs(rel):
        return absolute
    return rel


class AppConfig(BaseModel):
    """Typed application settings with sensible defaults."""

    DB_NAME: str = "Numis.db"
    DB_PATH: str = _app_dir()
    RES_PATH: str = _default_res_path()
    FONT_SIZE: int = 10
    IMAGE_RESIZE_PERCENT: int = 40

    @field_validator("FONT_SIZE")
    @classmethod
    def _validate_font_size(cls, v: int) -> int:
        try:
            return int(v)
        except (TypeError, ValueError):
            return 10

    @field_validator("IMAGE_RESIZE_PERCENT")
    @classmethod
    def _validate_resize_percent(cls, v: int) -> int:
        try:
            v = int(v)
        except (TypeError, ValueError):
            return 40
        return max(1, min(100, v))


class Config:
    """Application configuration backed by QSettings.

    Replaces the old ``Globals`` singleton. Attribute access (``config.DB_NAME``)
    works the same way; values are read from / written to QSettings and
    validated through ``AppConfig``.
    """

    def __init__(self) -> None:
        # Always an INI file inside the app folder, on every OS. Nothing is
        # written to the registry, ~/Library or ~/.config.
        ini_path = os.path.join(self.BASE_DIR, "numis.ini")
        self._settings = QSettings(ini_path, QSettings.Format.IniFormat)
        self._config = AppConfig()
        self._load()

    # ------------------------------------------------------------------
    # Internal persistence
    # ------------------------------------------------------------------
    def _load(self) -> None:
        """Load values from QSettings into the pydantic config."""
        self._remove_obsolete_keys()
        renamed = False
        for field_name in AppConfig.model_fields:
            default = getattr(self._config, field_name)
            value = self._settings.value(field_name, default)
            if value is None or value == "":
                # Empty stored value (e.g. migrated from an older config where the
                # field was blank): fall back to the pydantic default so
                # path-dependent features such as image loading keep working.
                value = default
            field_type = AppConfig.model_fields[field_name].annotation
            if field_type is int:
                try:
                    value = int(value)
                except (TypeError, ValueError):
                    value = default
            else:
                value = str(value)
            if field_name in _PATH_FIELDS:
                value = to_absolute_path(value, str(default))
                fixed = _renamed_folder(value)
                if fixed != value:
                    value, renamed = fixed, True
            setattr(self._config, field_name, value)
        if renamed and self._settings.contains("RES_PATH"):
            self.save()  # write the new spelling back to numis.ini

    def _remove_obsolete_keys(self) -> None:
        """Drop numis.ini keys left by older versions (the removed theme
        support wrote THEME_MODE, DEFAULT_THEME and resolved_theme)."""
        stale = [k for k in self._settings.allKeys() if k in _OBSOLETE_KEYS]
        for key in stale:
            self._settings.remove(key)
        if stale:
            self._settings.sync()

    def save(self) -> None:
        """Persist the current config to QSettings."""
        for field_name in AppConfig.model_fields:
            value = getattr(self._config, field_name)
            if field_name in _PATH_FIELDS:
                value = to_stored_path(str(value))
            self._settings.setValue(field_name, value)
        self._settings.sync()

    # ------------------------------------------------------------------
    # Computed / derived paths (replaces Globals.*_PATH attributes)
    # ------------------------------------------------------------------
    @property
    def DATABASE(self) -> str:
        return os.path.join(str(self.DB_PATH), str(self.DB_NAME))

    @property
    def BASE_DIR(self) -> str:
        return _app_dir()

    # Everything the app writes on its own lives inside BASE_DIR.
    @property
    def BACKUP_DIR(self) -> str:
        return os.path.join(self.BASE_DIR, "Backup")

    @property
    def TMP_DIR(self) -> str:
        return os.path.join(self.BASE_DIR, ".tmp")

    @property
    def WEBENGINE_DIR(self) -> str:
        return os.path.join(self.BASE_DIR, ".webengine")

    @property
    def ICON_PATH(self) -> str:
        return os.path.join(self.BASE_DIR, "resources", "Icons")

    @property
    def FLAG_IMAGE_PATH(self) -> str:
        return os.path.join(self.RES_PATH, "Flags")

    @property
    def CURRENCY_IMAGE_PATH(self) -> str:
        return os.path.join(self.RES_PATH, "Currencies")

    @property
    def COIN_IMAGE_PATH(self) -> str:
        return os.path.join(self.RES_PATH, "Coins")

    @property
    def POSTAGE_IMAGE_PATH(self) -> str:
        return os.path.join(self.RES_PATH, "Postages")

    @property
    def SMALL_FLAG_PATH(self) -> str:
        return os.path.join(self.FLAG_IMAGE_PATH, "SmallFlags")

    # ------------------------------------------------------------------
    # Non-configurable UI constants (mirrored from modules.globals) so that
    # config.X access works for callers migrated from Globals.X.
    # ------------------------------------------------------------------
    CURRENCY_WIDGET_WIDTH = 330
    COIN_WIDGET_WIDTH = 265
    POSTAGE_WIDGET_WIDTH = 340

    # ------------------------------------------------------------------
    # Typed attribute access (replaces Globals.X)
    # ------------------------------------------------------------------
    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        return getattr(self._config, name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name in ("_settings", "_config"):
            super().__setattr__(name, value)
        else:
            setattr(self._config, name, value)


# Module-level config instance, replacing the Globals singleton for config values.
config = Config()
