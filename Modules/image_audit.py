"""Find image files no item points to, and items whose image files are gone.

Qt-free so it can be unit tested; the dialog lives in ``image_check.py``.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass

from Modules.globals import CollectionFor, image_dir_for
from Modules.logger import logger
from Modules.repository import get_repository
from Modules.thumbnails import resize_image

COLLECTIONS = (CollectionFor.Currency, CollectionFor.Coin, CollectionFor.Postage)
IMAGE_COLUMNS = ("front_image", "back_image")
_THUMB_PREFIXES = ("thumb_", "Thumb_")


@dataclass(frozen=True)
class MissingImage:
    collection: CollectionFor
    item_id: int
    column: str  # front_image or back_image
    file_name: str
    label: str  # country, year, denomination, currency


def _referenced(collection: CollectionFor) -> set[str]:
    repo = get_repository(collection)
    rows = repo._query(f'SELECT front_image, back_image FROM "{repo._table}"')
    return {(v or "").strip() for row in rows for v in row if (v or "").strip()}


def reference_count(collection: CollectionFor) -> int:
    """How many image references (front + back) the collection's rows hold."""
    repo = get_repository(collection)
    rows = repo._query(f'SELECT front_image, back_image FROM "{repo._table}"')
    return sum(1 for row in rows for v in row if (v or "").strip())


def _base_name(file_name: str) -> str:
    for prefix in _THUMB_PREFIXES:
        if file_name.startswith(prefix):
            return file_name[len(prefix):]
    return file_name


def orphan_files(collection: CollectionFor) -> list[str]:
    """Image files (and thumbnails) in the collection folder that no row uses."""
    folder = image_dir_for(collection)
    if not os.path.isdir(folder):
        return []
    used = _referenced(collection)
    orphans = []
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if name.startswith(".") or not os.path.isfile(path):
            continue  # .gitkeep and sub-folders are not images
        if _base_name(name) not in used:
            orphans.append(name)
    return orphans


def missing_images(collection: CollectionFor) -> list[MissingImage]:
    """Rows whose front or back image file does not exist."""
    folder = image_dir_for(collection)
    repo = get_repository(collection)
    rows = repo._query_dicts(
        f'SELECT id, country, year, denomination, currency, front_image, back_image '
        f'FROM "{repo._table}" ORDER BY country, year'
    )
    out = []
    for row in rows:
        for column in IMAGE_COLUMNS:
            name = (row.get(column) or "").strip()
            if name and not os.path.isfile(os.path.join(folder, name)):
                label = " ".join(
                    str(row.get(k) or "").strip()
                    for k in ("country", "year", "denomination", "currency")
                ).strip()
                out.append(MissingImage(collection, int(row["id"]), column, name, label))
    return out


def delete_files(collection: CollectionFor, names: list[str]) -> int:
    """Delete the given orphan files; refuses anything still referenced."""
    folder = image_dir_for(collection)
    used = _referenced(collection)
    deleted = 0
    for name in names:
        if os.path.basename(name) != name or _base_name(name) in used:
            logger.warning("Not deleting %s: it is in use or not a plain file name", name)
            continue
        path = os.path.join(folder, name)
        try:
            os.remove(path)
            deleted += 1
        except OSError as exc:
            logger.warning("Could not delete %s: %s", path, exc)
    return deleted


def relink(item: MissingImage, source: str) -> str:
    """Copy ``source`` into the collection folder for this item and point the
    row at it. Keeps the recorded name (only the extension follows the new
    file). Returns the stored file name."""
    folder = image_dir_for(item.collection)
    stem, _ = os.path.splitext(item.file_name)
    _, ext = os.path.splitext(source)
    new_name = stem + ext
    target = os.path.join(folder, new_name)
    os.makedirs(folder, exist_ok=True)
    if os.path.abspath(source) != os.path.abspath(target):
        shutil.copy(source, target)
    resize_image(target, os.path.join(folder, "thumb_" + new_name))
    get_repository(item.collection).update(item.item_id, {item.column: new_name})
    return new_name


def clear_reference(item: MissingImage) -> None:
    """Forget a missing image: set the row's column to ''."""
    get_repository(item.collection).update(item.item_id, {item.column: ""})
