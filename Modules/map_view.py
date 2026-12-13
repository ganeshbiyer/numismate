"""Interactive world map view for browsing currencies by country.

The map is an SVG (``Resources/Maps/world.svg``) hosted inside a
``QWebEngineView`` (``Resources/Maps/map.html``).  Hovering over a country
shows its name; clicking a country notifies the host application through
``QWebChannel`` so the caller can load that country's currencies.

Communicates with Python via a ``mapHandler`` QWebChannel object exposing
``countrySelected(code, name)``.  The view re-emits this as the Qt signal
``country_selected(str code, str name)``.

The map fills the full height of its panel while preserving its native 2:1
aspect ratio so countries are never stretched or distorted.  Because a 2:1
map is wider than a typical landscape panel, the web view sits inside a
``QScrollArea`` so the map can be panned horizontally to reach every country.
"""

from __future__ import annotations

import json

import os
from typing import Any, cast

from PyQt6.QtCore import QObject, QUrl, pyqtSignal, pyqtSlot, QSize
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtGui import QResizeEvent
from PyQt6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from Modules.config import config

# The SVG world map is authored at 1000x500 (2:1).  Keep that aspect ratio so
# countries are never stretched/distorted.
_MAP_ASPECT_WIDTH = 1000
_MAP_ASPECT_HEIGHT = 500


class _MapHandler(QObject):
    """QWebChannel target called by the map's JavaScript."""

    country_selected = pyqtSignal(str, str)  # type: ignore[call-arg, unused-ignore]

    @pyqtSlot(str, str)
    def countrySelected(self, code: str, name: str) -> None:
        self.country_selected.emit(code, name)


class MapView(QWidget):
    """A widget displaying the interactive world map.

    Emits ``country_selected(code, name)`` when the user clicks a country.
    The map fits entirely within its panel at a 2:1 aspect ratio so
    countries are never stretched or distorted.
    """

    country_selected = pyqtSignal(str, str)  # type: ignore[call-arg, unused-ignore]

    def __init__(
        self, tree_widget: QWidget | None = None, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._view: QWebEngineView | None = None
        self._channel: QWebChannel | None = None
        self._handler: _MapHandler | None = None
        self._loaded = False
        self._tree_ref = tree_widget  # Countries Tree used as height reference
        self._setup()

    def _setup(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )

        self._view = QWebEngineView(self)
        self._view.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed
        )
        layout.addWidget(self._view)

        self._channel = QWebChannel()
        self._handler = _MapHandler()
        self._channel.registerObject("mapHandler", self._handler)
        self._page().setWebChannel(self._channel)

        self._page().loadFinished.connect(self._on_load_finished)
        self._handler.country_selected.connect(self.country_selected)

        html_path = os.path.join(config.BASE_DIR, "Resources", "Maps", "map.html")
        self._view.setUrl(QUrl.fromLocalFile(html_path))

    def _on_load_finished(self, _ok: bool) -> None:
        self._loaded = True

    # ------------------------------------------------------------------
    # Aspect-ratio handling (keep the 2:1 world map undistorted)
    # ------------------------------------------------------------------

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return int(width * _MAP_ASPECT_HEIGHT / _MAP_ASPECT_WIDTH)

    def sizeHint(self) -> QSize:
        return QSize(1000, 500)

    def minimumSizeHint(self) -> QSize:
        return QSize(400, 200)

    def resizeEvent(self, event: QResizeEvent | None) -> None:
        """Size the map using the Countries Tree height as reference, while
        preserving its native 2:1 aspect ratio so countries are never
        stretched, distorted, or cut off.  The map is centered both
        horizontally and vertically within the panel."""
        super().resizeEvent(event)
        if self._view is not None:
            # Use the Countries Tree height as the reference height.
            if self._tree_ref is not None:
                ref_height = self._tree_ref.height()
            else:
                ref_height = self.height()
            h = ref_height
            w = int(h * _MAP_ASPECT_WIDTH / _MAP_ASPECT_HEIGHT)
            # Constrain width to the panel width so nothing is cut off.
            if w > self.width():
                w = self.width()
                h = int(w * _MAP_ASPECT_HEIGHT / _MAP_ASPECT_WIDTH)
            self._view.setFixedSize(w, h)

    # ------------------------------------------------------------------
    # Data / interaction API
    # ------------------------------------------------------------------

    def set_country_data(
        self,
        counts: dict[str, int],
        label: tuple[str, str] = ("currency", "currencies"),
        others: list[tuple[str, int]] | None = None,
    ) -> None:
        """Color countries by item count using a gradient.

        ``counts`` maps ISO3 country code -> number of items. ``label`` is the
        (singular, plural) noun for the tooltip. ``others`` lists countries
        with items but no shape on the map (historical states etc.); they are
        shown in a clickable "Not on the map" panel. Safe to call before the
        page finishes loading: the call is deferred until it is ready.
        """
        counts_js = json.dumps({str(k): int(v) for k, v in counts.items()})
        label_js = json.dumps(list(label))
        others_js = json.dumps([[name, int(n)] for name, n in (others or [])])
        js = f"window.setCountryData({counts_js}, {label_js}, {others_js});"
        if self._loaded:
            self._apply_js(js)
        else:
            assert self._view is not None
            self._page().loadFinished.connect(
                lambda _ok: self._apply_js(js)
            )

    def set_highlighted(self, codes: list[str]) -> None:
        """Back-compat shim: highlight given countries (now just colors them).

        Prefer ``set_country_data`` for a count-driven gradient.
        """
        counts = {c: 1 for c in codes}
        self.set_country_data(counts)

    def clear_highlight(self) -> None:
        """Remove all country highlights / reset colors."""
        if self._loaded:
            self._apply_js("window.setCountryData({});")
        else:
            assert self._view is not None
            self._page().loadFinished.connect(
                lambda _ok: self._apply_js("window.setCountryData({});")
            )

    def _page(self) -> Any:
        """The view's page (never None once the view exists)."""
        assert self._view is not None
        page = self._view.page()
        assert page is not None
        return page

    def _apply_js(self, js: str) -> None:
        if self._view is not None:
            self._page().runJavaScript(js)

    # ------------------------------------------------------------------
    # Compatibility shim so callers can treat this like a QWebEngineView
    # for e.g. ``setUrl`` / ``url`` if needed.
    # ------------------------------------------------------------------
    def view(self) -> QWebEngineView:
        return cast(QWebEngineView, self._view)
