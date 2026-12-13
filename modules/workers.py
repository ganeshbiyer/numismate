"""Background workers backed by ``QThreadPool`` / ``QRunnable``.

Offload blocking SQLite queries and PIL thumbnail generation off the GUI
thread so the application stays responsive while a collection loads.

Only plain Python data crosses the thread boundary; all ``QPixmap`` /
``QWidget`` creation stays on the GUI thread, which receives results through
queued signals.
"""

from __future__ import annotations

import os

from PyQt6.QtCore import QObject, QRunnable, QThreadPool, pyqtSignal

from modules.thumbnails import resize_image
from modules.globals import CollectionFor, image_dir_for
from modules.logger import logger
from modules.repository import get_repository

class ItemLoadSignals(QObject):
    """Signals emitted by :class:`ItemLoadRunnable`, delivered to the GUI thread."""

    finished = pyqtSignal(object, object, str, str, arguments=[])  # rows, total, country, continent
    error = pyqtSignal(str, arguments=[])  # error message


class ItemLoadRunnable(QRunnable):
    """Fetch a country's items and generate missing thumbnails in a worker thread.

    The heavy work (SQLite query + PIL thumbnailing) runs off the GUI thread.
    On completion ``signals.finished`` carries the raw row dicts so the GUI
    thread can build ``QPixmap``/widgets from them.
    """

    def __init__(
        self,
        collection_for: CollectionFor,
        country: str,
        continent: str = "",
        filter_str: str = "",
        sort_order: int = 0,
        filter_params: tuple = (),
    ):
        super().__init__()
        self.collection_for = collection_for
        self.country = country
        self.continent = continent
        self.filter_str = filter_str
        self.sort_order = sort_order
        self.filter_params = filter_params
        self.signals = ItemLoadSignals()

    # ------------------------------------------------------------------
    # QRunnable entry point (runs in a worker thread)
    # ------------------------------------------------------------------

    def run(self) -> None:
        try:
            repo = get_repository(self.collection_for)
            continent = self.continent
            rows = repo.list_by_country(
                self.country,
                continent=continent,
                filter=self.filter_str,
                sort_order=self.sort_order,
                filter_params=self.filter_params,
            )
            total = repo.count_by_country(
                self.country,
                continent=continent,
                filter=self.filter_str,
                filter_params=self.filter_params,
            )
            # Thumbnail generation is CPU-heavy (PIL): do it off the GUI thread.
            self._ensure_thumbnails(rows)
            self.signals.finished.emit(rows, total, self.country, self.continent)
        except Exception as exc:
            logger.exception(
                "ItemLoadRunnable failed for %s / %s", self.collection_for, self.country
            )
            self.signals.error.emit(str(exc))

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _ensure_thumbnails(self, rows: list[dict]) -> None:
        """Generate any missing thumbnails for the given rows (worker thread)."""
        image_dir = image_dir_for(self.collection_for)
        if not image_dir:
            return
        for row in rows:
            front = row.get("front_image")
            if not front:
                continue
            thumb_path = os.path.join(image_dir, f"thumb_{front}")
            if os.path.exists(thumb_path):
                continue
            src_path = os.path.join(image_dir, front)
            if os.path.exists(src_path):
                try:
                    resize_image(src_path, thumb_path)
                except Exception:
                    logger.debug("Thumbnail generation failed for %s", front)


# Shared application-wide pool for item-loading workers.
item_load_pool: QThreadPool = QThreadPool.globalInstance()
