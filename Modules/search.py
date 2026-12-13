"""Find dialog: catalogue links for an item, plus best-effort Google results.

The Numista / Colnect / Google links are always shown. Google results from
googlesearch-python are fetched in a background thread with a timeout (it
scrapes Google and is often blocked), so the dialog never freezes.
"""

from __future__ import annotations

from typing import Any

from PyQt6 import uic
from PyQt6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QDialog, QListWidget, QListWidgetItem, QPushButton

from Modules.common import set_icon
from Modules.globals import CollectionFor
from Modules.logger import logger
from Modules.search_links import build_query, direct_links

_ROLE = Qt.ItemDataRole.UserRole


class _GoogleSignals(QObject):
    done = pyqtSignal(list, str, arguments=[])  # urls, error message ("" when ok)


class _GoogleSearch(QRunnable):
    def __init__(self, query: str) -> None:
        super().__init__()
        self.query = query
        self.signals = _GoogleSignals()

    def run(self) -> None:
        try:
            from googlesearch import search  # optional, scraping-based

            urls = [str(u) for u in search(self.query, num_results=10, timeout=8)]
            self.signals.done.emit(urls, "")
        except Exception as exc:  # blocked, offline, not installed...
            logger.info("Google search failed: %s", exc)
            self.signals.done.emit([], str(exc) or exc.__class__.__name__)


class Search(QDialog):
    def __init__(self, collection_for: CollectionFor, parts: list[str]):
        super().__init__()
        self.kind = collection_for.name
        self.query = build_query(parts)
        self.country = str(parts[0] if parts else "").strip()
        self._pending: QListWidgetItem | None = None
        self.setup()

    def setup(self) -> None:
        uic.loadUi("UI/search.ui", self)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setWindowTitle(f"Find: {self.query}")
        size = QSize(20, 20)

        self.lwSearchRes = self.findChild(QListWidget, "lwSearchRes")
        assert self.lwSearchRes is not None
        self.lwSearchRes.itemDoubleClicked.connect(self.item_clicked)
        self.btnGo = self.findChild(QPushButton, "btnGo")
        assert self.btnGo is not None
        self.btnGo.clicked.connect(self.btnGo_clicked)
        set_icon(self.btnGo, "web")
        self.btnGo.setIconSize(size)
        self.btnExit = self.findChild(QPushButton, "btnExit")
        assert self.btnExit is not None
        self.btnExit.clicked.connect(self.btnExit_clicked)
        set_icon(self.btnExit, "close")
        self.btnExit.setIconSize(size)

        for label, url in direct_links(self.kind, self.query, self.country):
            self._add(label, url)
        self.lwSearchRes.setCurrentRow(0)

        self._pending = QListWidgetItem("Searching Google…")
        self._pending.setFlags(Qt.ItemFlag.NoItemFlags)
        self.lwSearchRes.addItem(self._pending)
        job = _GoogleSearch(self.query)
        job.signals.done.connect(self._google_done)
        self._job = job  # keep the signals object alive
        QThreadPool.globalInstance().start(job)

    def _add(self, label: str, url: str) -> None:
        assert self.lwSearchRes is not None
        item = QListWidgetItem(label)
        item.setData(_ROLE, url)
        item.setToolTip(url)
        self.lwSearchRes.addItem(item)

    def _google_done(self, urls: list, error: str) -> None:
        if self._pending is not None and self.lwSearchRes is not None:
            row = self.lwSearchRes.row(self._pending)
            self.lwSearchRes.takeItem(row)
            self._pending = None
        if urls:
            for url in urls:
                self._add(url, url)
            return
        note = QListWidgetItem(
            "Google results unavailable (Google often blocks automated searches). "
            "Use the links above."
        )
        note.setFlags(Qt.ItemFlag.NoItemFlags)
        note.setToolTip(error)
        assert self.lwSearchRes is not None
        self.lwSearchRes.addItem(note)

    def btnGo_clicked(self) -> None:
        assert self.lwSearchRes is not None
        item = self.lwSearchRes.currentItem()
        if item is not None:
            self.item_clicked(item)

    def btnExit_clicked(self) -> None:
        self.close()

    def item_clicked(self, item: Any) -> None:
        url = item.data(_ROLE)
        if url:
            QDesktopServices.openUrl(QUrl(url))
