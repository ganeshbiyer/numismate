#!/usr/bin/env python3
import logging
import os
import shutil
import sys
import tempfile
from typing import cast

# UI files are loaded relative to the app folder (some at import time), so
# switch to it first: the app then also starts from any directory, a desktop
# menu, or a PyInstaller build (where the folder is the executable's).
os.chdir(
    os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
)

from PyQt6 import uic
from PyQt6.QtCore import QCoreApplication, QLibraryInfo, QSize, Qt, QTimer
from PyQt6.QtGui import QAction, QFont, QIcon, QPixmap, QResizeEvent
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStyleFactory,
    QVBoxLayout,
    QWidget,
)

from modules.about import About
from modules.common import (
    build_items_dict,
    exportToCsv,
    get_flag,
    get_continent,
    get_icon,
    get_table,
    import_countries_csv,
    set_icon,
)
from modules.create_pdf import CreatePDF
from modules.db import MigrationError, createDb
from modules.event import subscribe, unsubscribe
from modules.filter import Filter
from modules.config import config
from modules.globals import CollectionFor, SortOrder
from modules.item import new_item, prepare_item
from modules.logger import logger, setup_logging
from modules.settings import Setting
from modules.map_data import country_for_iso, iso_counts, load_db_to_iso, unmapped
from modules.map_view import MapView
from modules.grid_layout import images_per_row
from modules.repository import Repository
from modules.master_data import ContinentDialog, GradeDialog, MaterialDialog
from modules.workers import ItemLoadRunnable, item_load_pool
from widgets.tree import Tree


class MainWindow(QMainWindow):
    collectionFor: CollectionFor = CollectionFor.Undefined
    imagesPerRow: int = 0
    filters: str = ""
    filter_params: tuple = ()
    filter_state: dict = {}  # what the Filter dialog showed for self.filters
    sortOrder: int = SortOrder.Denomination
    country: str = ""
    continent: str = ""
    _show_items_seq: int = 0
    _current_images_per_row: int = 0

    # Widgets populated by setup() via findChild + assert (non-None after init)
    actionCurrencies: QAction
    actionCoins: QAction
    actionPostages: QAction
    actionSetting: QAction
    actionImport_Countries: QAction
    actionExit: QAction
    actionAbout: QAction
    actionHelp: QAction
    actionMaster_Continent: QAction
    actionMaster_Grade: QAction
    actionMaster_Material: QAction
    actionMap: QAction
    hlNumis: QHBoxLayout
    central_widget: QWidget
    itemGrid: QGridLayout
    scrollArea: QScrollArea
    lblCountry: QLabel
    lblFlag: QLabel
    lblCount: QLabel
    cbSortOrder: QComboBox
    btnPdf: QPushButton
    btnCsv: QPushButton
    btnFilter: QPushButton
    cbxApplyFilter: QCheckBox
    btnNew: QPushButton
    btnRefresh: QPushButton
    btnClose: QPushButton
    btnGlobe: QPushButton
    treeLayout: QVBoxLayout
    verticalLayout_5: QVBoxLayout

    def __init__(self) -> None:
        super().__init__()

        # The database is created / migrated in __main__ (after the first-run
        # Settings check), before this window is built.

        self._show_items_seq = 0
        self._current_images_per_row = 0

        # Resizing fires many events; act once it settles (UI-1).
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.setInterval(150)
        self._resize_timer.timeout.connect(self._on_resize_settled)

        self.setup()

        # Events Dictionary.
        # Add events to be subscribed here and use later in the code
        self.refreshEvents: dict = {
            CollectionFor.Currency: ["Currency_Item_Changed", self.refresh_items],
            CollectionFor.Coin: ["Coin_Item_Changed", self.refresh_items],
            CollectionFor.Postage: ["Postage_Item_Changed", self.refresh_items],
        }

    def setup(self) -> None:
        uic.loadUi("ui/numis.ui", self)
        self.showMaximized()
        self.setWindowTitle("Numismatics & Philately Collection")

        size: QSize = QSize(20, 20)

        # Menu Actions
        self.actionCurrencies = cast(QAction, self.findChild(QAction, "actionCurrencies"))
        self.actionCoins = cast(QAction, self.findChild(QAction, "actionCoins"))
        self.actionPostages = cast(QAction, self.findChild(QAction, "actionPostages"))
        self.actionSetting = cast(QAction, self.findChild(QAction, "actionSetting"))
        self.actionImport_Countries = cast(
            QAction, self.findChild(QAction, "actionImport_Countries")
        )
        self.actionExit = cast(QAction, self.findChild(QAction, "actionExit"))
        self.actionAbout = cast(QAction, self.findChild(QAction, "actionAbout"))
        self.actionHelp = cast(QAction, self.findChild(QAction, "actionHelp"))
        self.actionMaster_Continent = cast(
            QAction, self.findChild(QAction, "actionMaster_Continent")
        )
        self.actionMaster_Grade = cast(
            QAction, self.findChild(QAction, "actionMaster_Grade")
        )
        self.actionMaster_Material = cast(
            QAction, self.findChild(QAction, "actionMaster_Material")
        )

        self.actionCurrencies.triggered.connect(
            lambda: self.collection_triggered(CollectionFor.Currency)
        )
        self.actionCoins.triggered.connect(
            lambda: self.collection_triggered(CollectionFor.Coin)
        )
        self.actionPostages.triggered.connect(
            lambda: self.collection_triggered(CollectionFor.Postage)
        )
        self.actionSetting.triggered.connect(self.actionSetting_triggered)
        self.actionImport_Countries.triggered.connect(import_countries_csv)
        self.actionExit.triggered.connect(self.actionExit_triggered)
        self.actionAbout.triggered.connect(self.actionAbout_triggered)
        self.actionHelp.triggered.connect(self.actionHelp_triggered)
        self.actionMaster_Continent.triggered.connect(
            lambda: self._open_master(ContinentDialog)
        )
        self.actionMaster_Grade.triggered.connect(
            lambda: self._open_master(GradeDialog)
        )
        self.actionMaster_Material.triggered.connect(
            lambda: self._open_master(MaterialDialog)
        )

        # Tools menu (added in code so numis.ui stays unchanged).
        menu_help = self.findChild(QMenu, "menuHelp")
        self.menuTools = QMenu("&Tools", self)
        self.actionCheck_Images = QAction("Check &Images…", self)
        self.actionCheck_Images.setStatusTip(
            "Find image files no item uses and items whose image is missing"
        )
        self.actionCheck_Images.triggered.connect(self.actionCheck_Images_triggered)
        self.menuTools.addAction(self.actionCheck_Images)
        menubar = self.menuBar()
        assert menubar is not None
        if menu_help is not None:
            menubar.insertMenu(menu_help.menuAction(), self.menuTools)
        else:
            menubar.addMenu(self.menuTools)

        self.actionMap = cast(QAction, self.findChild(QAction, "actionMap"))
        self.actionMap.triggered.connect(self.actionMap_triggered)
        # Enabled always; the handler auto-opens the Currency collection if
        # none is active (the map lives inside the central widget which starts
        # hidden). It is only meaningful for currencies.
        self.actionMap.setEnabled(True)

        # Initialize Master menu state: Continent always, Grade/Material only
        # when a collection is active.
        self._update_master_menu()

        self.hlNumis = cast(QHBoxLayout, self.findChild(QHBoxLayout, "hlNumis"))

        self.central_widget = cast(
            QWidget, self.findChild(QWidget, "centralwidget")
        )
        self.central_widget.setVisible(False)

        self.itemGrid = cast(QGridLayout, self.findChild(QGridLayout, "itemGrid"))

        self.scrollArea = cast(QScrollArea, self.findChild(QScrollArea, "scrollArea"))

        self.lblCountry = cast(QLabel, self.findChild(QLabel, "lblCountry"))
        self.lblFlag = cast(QLabel, self.findChild(QLabel, "lblFlag"))
        self.lblFlag.setGraphicsEffect(self.set_shadow())

        self.lblCount = cast(QLabel, self.findChild(QLabel, "lblCount"))
        self.cbSortOrder = cast(QComboBox, self.findChild(QComboBox, "cbSortOrder"))
        self.cbSortOrder.addItem("Year")
        self.cbSortOrder.addItem("Denomination")
        self.cbSortOrder.setCurrentIndex(SortOrder.Denomination)
        self.sortOrder = SortOrder.Denomination
        self.cbSortOrder.currentTextChanged.connect(self.sortOrder_changed)

        self.btnPdf = cast(QPushButton, self.findChild(QPushButton, "btnPdf"))
        self.btnPdf.setIconSize(size)
        set_icon(self.btnPdf, "pdf")
        self.btnPdf.clicked.connect(self.btnPdf_clicked)

        self.btnCsv = cast(QPushButton, self.findChild(QPushButton, "btnCsv"))
        self.btnCsv.setIconSize(size)
        set_icon(self.btnCsv, "csv")
        self.btnCsv.clicked.connect(self.btnCsv_clicked)

        self.btnFilter = cast(QPushButton, self.findChild(QPushButton, "btnFilter"))
        self.btnFilter.setIconSize(size)
        set_icon(self.btnFilter, "filter")
        self.btnFilter.clicked.connect(self.btnFilter_clicked)

        self.cbxApplyFilter = cast(
            QCheckBox, self.findChild(QCheckBox, "cbxApplyFilter")
        )
        self.cbxApplyFilter.setChecked(False)
        self.cbxApplyFilter.stateChanged.connect(self.cbxApplyFilter_state_changed)

        self.btnNew = cast(QPushButton, self.findChild(QPushButton, "btnNew"))
        self.btnNew.setIconSize(size)
        set_icon(self.btnNew, "new")
        self.btnNew.clicked.connect(self.btnNew_clicked)

        self.btnRefresh = cast(QPushButton, self.findChild(QPushButton, "btnRefresh"))
        self.btnRefresh.setIconSize(size)
        set_icon(self.btnRefresh, "refresh")
        self.btnRefresh.clicked.connect(self.btnRefresh_clicked)

        self.btnClose = cast(QPushButton, self.findChild(QPushButton, "btnClose"))
        self.btnClose.setIconSize(size)
        set_icon(self.btnClose, "close")
        self.btnClose.clicked.connect(self.btnClose_clicked)

        # Globe button: quick toggle of the world map (same as Ctrl+M menu).
        self.btnGlobe = cast(QPushButton, self.findChild(QPushButton, "btnGlobe"))
        self.btnGlobe.setIconSize(size)
        set_icon(self.btnGlobe, "globe")
        self.btnGlobe.setToolTip("World Map (Ctrl+M)")
        self.btnGlobe.clicked.connect(self.actionMap_triggered)
        self.treeLayout = cast(
            QVBoxLayout, self.findChild(QVBoxLayout, "treeLayout")
        )
        self.twCountries = Tree(
            "COUNTRIES",
            icons={"tree_icon": get_icon("tree"), "list_icon": get_icon("list")},
        )
        self.twCountries.tree_item_selected.connect(self.twCountries_selected)
        self.twCountries.setMinimumWidth(400)
        self.treeLayout.addWidget(self.twCountries)

        # World map panel (right side), shown via the "World Map" menu entry.
        self.verticalLayout_5 = cast(
            QVBoxLayout, self.findChild(QVBoxLayout, "verticalLayout_5")
        )
        self._map_view = MapView(tree_widget=self.twCountries)
        self._map_view.setVisible(False)
        self._map_view.country_selected.connect(self._on_map_country_selected)
        self.verticalLayout_5.addWidget(self._map_view, 1)

        # self.dash = Dashboard()
        # self.hlNumis.addWidget(self.dash)

    def set_shadow(self) -> QGraphicsDropShadowEffect:
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(8)
        shadow.setOffset(2)
        return shadow

    def collection_triggered(self, collectionFor: CollectionFor) -> None:
        if self.central_widget is None:
            return
        self.central_widget.setVisible(True)
        # Switching collections without closing: drop the previous handler.
        self._unsubscribe_refresh()
        if collectionFor != self.collectionFor:
            # A filter belongs to one collection (materials, albums differ).
            self.filters = ""
            self.filter_params = ()
            self.filter_state = {}
            self.cbxApplyFilter.blockSignals(True)
            self.cbxApplyFilter.setChecked(False)
            self.cbxApplyFilter.blockSignals(False)
        self.collectionFor = collectionFor
        # Subscribe to an event (subscribe() ignores duplicates)
        subscribe(
            self.refreshEvents[self.collectionFor][0],
            self.refreshEvents[self.collectionFor][1],
        )
        tw_list, num_countries = build_items_dict(self.collectionFor, show_missing=True)
        self.twCountries.set_header(f"COUNTRIES - {num_countries}")
        self.twCountries.set_items(tw_list)
        self.twCountries.set_expanded(first=True)

        # A collection is now active: enable collection-scoped Master entries.
        self._update_master_menu()

    def resizeEvent(self, event: QResizeEvent | None) -> None:
        super().resizeEvent(event)
        timer = getattr(self, "_resize_timer", None)
        if timer is not None and self.collectionFor != CollectionFor.Undefined:
            timer.start()  # restarts the 150 ms countdown

    def _widget_width(self) -> int:
        if self.collectionFor == CollectionFor.Coin:
            return int(config.COIN_WIDGET_WIDTH)
        if self.collectionFor == CollectionFor.Postage:
            return int(config.POSTAGE_WIDGET_WIDTH)
        return int(config.CURRENCY_WIDGET_WIDTH)

    def _images_per_row(self) -> int:
        viewport = self.scrollArea.viewport()
        assert viewport is not None
        return images_per_row(viewport.size().width(), self._widget_width())

    def _on_resize_settled(self) -> None:
        """Re-flow the existing item widgets if the column count changed.
        No database query and no widget rebuild."""
        per_row = self._images_per_row()
        if per_row == self._current_images_per_row:
            return
        self._current_images_per_row = per_row
        widgets = []
        while self.itemGrid.count():
            layout_item = self.itemGrid.takeAt(0)
            if layout_item is not None and layout_item.widget() is not None:
                widgets.append(layout_item.widget())
        self._place_widgets(widgets)

    def _place_widgets(self, widgets: list) -> None:
        per_row = max(1, self._current_images_per_row)
        for i, widget in enumerate(widgets):
            self.itemGrid.addWidget(
                widget,
                i // per_row,
                i % per_row,
                alignment=Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
            )

    def show_items(self, country: str) -> None:
        self.actionCurrencies.setEnabled(False)
        self.actionCoins.setEnabled(False)
        self.actionPostages.setEnabled(False)
        self.actionSetting.setEnabled(False)

        if country:
            self.lblCountry.setText(country)
            lf = QFont()  # System default font
            lf.setBold(True)
            lf.setUnderline(True)
            self.lblCountry.setFont(lf)

        imagesPerRow = self._images_per_row()

        self._show_items_seq += 1
        seq = self._show_items_seq
        self._current_images_per_row = imagesPerRow

        self.clear_layout(self.itemGrid)
        self.lblFlag.setPixmap(QPixmap(get_flag(country)))
        self.lblCount.setText("Loading...")

        # Load rows + generate missing thumbnails off the GUI thread. The GUI
        # thread only rebuilds the grid once results arrive (see _on_items_loaded).
        runnable = ItemLoadRunnable(
            self.collectionFor,
            country,
            self.continent,
            self.filters,
            self.sortOrder,
            self.filter_params,
        )
        runnable.signals.finished.connect(
            lambda rows, total, c, cont, s=seq: self._on_items_loaded(rows, total, c, cont, s)
        )
        runnable.signals.error.connect(self._on_items_error)
        item_load_pool.start(runnable)

    def _on_items_loaded(
        self, rows: list, total: int, country: str, continent: str, seq: int
    ) -> None:
        """Rebuild the item grid on the GUI thread once background load finishes."""
        # Ignore stale results from a superseded request (e.g. rapid country switches).
        if seq != self._show_items_seq:
            return
        if rows:
            self.lblCount.setText(f"Total: {total} Unique: {len(rows)}")
        else:
            self.lblCount.setText(f"Total: {0} Unique: {0}")

        self._place_widgets([prepare_item(self.collectionFor, item) for item in rows])

    def _on_items_error(self, message: str) -> None:
        logger.error("Failed to load collection items: %s", message)
        self.lblCount.setText("Error loading items")

    def actionSetting_triggered(self) -> None:
        Setting().exec()

    def actionExit_triggered(self) -> None:
        self.close()

    def sortOrder_changed(self) -> None:
        self.sortOrder = self.cbSortOrder.currentIndex()
        self.show_items(self.country)

    def btnPdf_clicked(self) -> None:
        CreatePDF(collectionFor=self.collectionFor).exec()

    def btnCsv_clicked(self) -> None:
        caption = "Save file"
        initial_dir = os.path.expanduser("~")
        filters = ";;".join(["Comma Separated Values (*.csv)"])
        filename, selected_filter = QFileDialog.getSaveFileName(
            self, caption=caption, directory=initial_dir, filter=filters
        )
        if filename and ".csv" not in filename:
            filename = filename.strip() + ".csv"
        if filename:
            exportToCsv(self.collectionFor, filename)

    def btnFilter_clicked(self) -> None:
        # Reopen showing the filter that is applied now (if any).
        fltr = Filter(
            self.collectionFor,
            self.filters,
            self.filter_params,
            self.filter_state if self.filters else None,
        )
        if fltr.exec() != QDialog.DialogCode.Accepted:
            return  # Close: keep the current filter
        old = (self.filters, self.filter_params)
        self.filters = fltr.getFilter()
        self.filter_params = fltr.getFilterParams()
        self.filter_state = fltr.getState()
        # Compare the values too: "year = 1990" -> "year = 2000" keeps the
        # same SQL text but is a different filter.
        if old != (self.filters, self.filter_params) and self.cbxApplyFilter.isChecked():
            self.cbxApplyFilter_state_changed()

    def btnNew_clicked(self) -> None:
        # new_item(self.collectionFor)
        new_item(self.collectionFor, self.country, self.continent)

    def btnRefresh_clicked(self) -> None:
        self.refresh_items()

    def _unsubscribe_refresh(self) -> None:
        event = self.refreshEvents.get(self.collectionFor)
        if event:
            unsubscribe(event[0], event[1])

    def btnClose_clicked(self) -> None:
        self.central_widget.setVisible(False)
        self._unsubscribe_refresh()
        self.collectionFor = CollectionFor.Undefined
        self.actionCurrencies.setEnabled(True)
        self.actionCoins.setEnabled(True)
        self.actionPostages.setEnabled(True)
        self.actionSetting.setEnabled(True)

        # No collection is active: only Continent remains available in Master.
        self._update_master_menu()

    _MAP_NOUNS = {
        CollectionFor.Currency: ("currency", "currencies"),
        CollectionFor.Coin: ("coin", "coins"),
        CollectionFor.Postage: ("stamp", "stamps"),
    }

    def _country_item_counts(self) -> dict[str, int]:
        """Live item count per DB country for the active collection."""
        table = get_table(self.collectionFor)
        if not table:
            return {}
        rows = Repository()._query(
            f'SELECT country, COUNT(*) FROM "{table}" GROUP BY country'
        )
        return {str(c): int(n) for c, n in rows if c}

    def _refresh_map(self) -> None:
        """Recolor the map from the database (no static files involved)."""
        counts = self._country_item_counts()
        db_to_iso = load_db_to_iso()
        self._map_view.set_country_data(
            iso_counts(counts, db_to_iso),
            label=self._MAP_NOUNS.get(self.collectionFor, ("item", "items")),
            others=unmapped(counts, db_to_iso),
        )

    def actionMap_triggered(self) -> None:
        """Toggle the world map in place of the item grid and color countries
        by how many currencies they have.

        When the map is already visible, toggling returns to the item grid.
        If no collection is active yet, open the Currency collection first so
        the central widget (which hosts the map) becomes visible.
        """
        try:
            if self._map_view.isVisible():
                # Already showing the map: toggle back to the item grid. The
                # grid state (last country / loaded items) is preserved.
                self._map_view.setVisible(False)
                self.scrollArea.show()
                self.verticalLayout_5.activate()
                self.updateGeometry()
                return

            if self.central_widget is None or not self.central_widget.isVisible():
                self.collection_triggered(CollectionFor.Currency)
            self.scrollArea.hide()
            self._map_view.setVisible(True)
            self._refresh_map()
            # Ensure the layout recalculates so the map view expands to fill
            # the panel now that the scroll area is hidden.
            self.verticalLayout_5.activate()
            self._map_view.updateGeometry()
            self.updateGeometry()
        except Exception as exc:  # pragma: no cover - defensive
            logger.error("Failed to toggle world map: %s", exc)
            self._map_view.setVisible(False)
            self.scrollArea.show()

    def _on_map_country_selected(self, code: str, name: str) -> None:
        """Switch back to the item grid and load the clicked country's items."""
        self._map_view.setVisible(False)
        self.scrollArea.show()
        if code:
            country = country_for_iso(
                code, name, self._country_item_counts(), load_db_to_iso()
            )
        else:  # clicked in the "Not on the map" list
            country = name
        self.country = country
        self.continent = get_continent(self.collectionFor, country) or ""
        self.lblCountry.setText(country)
        self.lblCountry.setVisible(True)
        self.lblFlag.setVisible(True)
        self.lblCount.setVisible(True)
        self.lblFlag.setPixmap(QPixmap(get_flag(country)))
        self.show_items(country)

    def cbxApplyFilter_state_changed(self) -> None:
        if self.cbxApplyFilter.isChecked():
            tw_list, num_countries = build_items_dict(
                self.collectionFor,
                self.filters,
                show_missing=True,
                params=self.filter_params,
            )
        else:
            # Clear any stored filter so show_items() doesn't apply stale
            # filter criteria when a country is selected.
            self.filters = ""
            self.filter_params = ()
            self.filter_state = {}
            tw_list, num_countries = build_items_dict(
                self.collectionFor, show_missing=True
            )
        self.twCountries.set_header(f"COUNTRIES - {num_countries}")
        self.twCountries.set_items(tw_list)

    def clear_layout(self, layout: QLayout) -> None:
        while layout.count():
            layoutItem = layout.takeAt(0)
            if layoutItem is None:
                continue
            widgetToRemove = layoutItem.widget()
            if widgetToRemove is not None:
                widgetToRemove.setParent(None)  # None detaches the widget
            else:
                childLayout = layoutItem.layout()
                if childLayout is not None:
                    self.clear_layout(childLayout)

    def twCountries_selected(self, country: str, continent: str = "") -> None:
        if country:
            self.country = country
            self.continent = continent or ""
            self.lblFlag.setVisible(True)
            self.lblCountry.setVisible(True)
            self.lblCount.setVisible(True)
            self.show_items(self.country)
        else:
            # A continent was clicked: clear the country selection
            self.country = ""
            self.continent = continent or ""
            self.lblCountry.setVisible(False)
            self.lblFlag.setVisible(False)
            self.lblCount.setVisible(False)
            self.clear_layout(self.itemGrid)

    # Called when Currency/Coin/Postage is added/updated/deleted
    def refresh_items(self, country: str = "") -> None:
        if self._map_view.isVisible():
            self._refresh_map()
        if self.cbxApplyFilter.isChecked():
            tw_list, num_countries = build_items_dict(
                self.collectionFor,
                self.filters,
                show_missing=True,
                params=self.filter_params,
            )
        else:
            tw_list, num_countries = build_items_dict(
                self.collectionFor, show_missing=True
            )
        self.twCountries.set_header(f"COUNTRIES - {num_countries}")
        self.twCountries.set_items(tw_list)

    def _update_master_menu(self) -> None:
        """Enable/disable Master menu actions based on collection state.

        Continent is global and always available. Grade and Material are
        collection-scoped, so they are only enabled when a collection is active.
        """
        collection_active = self.collectionFor != CollectionFor.Undefined
        self.actionMaster_Continent.setEnabled(True)
        self.actionMaster_Grade.setEnabled(collection_active)
        self.actionMaster_Material.setEnabled(collection_active)

    def _open_master(self, dialog_cls: type[QDialog]) -> None:
        collection_for = (
            self.collectionFor if self.collectionFor != CollectionFor.Undefined else None
        )
        dlg = dialog_cls(self, collection_for=collection_for)  # type: ignore[call-arg]
        dlg.exec()

    # TODO - About Screen
    def actionCheck_Images_triggered(self) -> None:
        from modules.image_check import ImageCheckDialog

        collection = (
            self.collectionFor
            if self.collectionFor != CollectionFor.Undefined
            else CollectionFor.Currency
        )
        ImageCheckDialog(collection).exec()
        if self.collectionFor != CollectionFor.Undefined and self.country:
            self.show_items(self.country)

    def actionAbout_triggered(self) -> None:
        About().exec()

    # TODO - Help Screen
    def actionHelp_triggered(self) -> None:
        pass


def _prepare_app_folder() -> None:
    """Keep every file the app writes inside its own folder.

    * Temp files (image picks, PDF thumbnails) go to <app>/.tmp, which is
      emptied at start-up and on exit.
    * Qt's shader disk cache (normally ~/.cache/...) is disabled, and Mesa's
      goes to <app>/.tmp/mesa.
    """
    tmp_dir = config.TMP_DIR
    shutil.rmtree(tmp_dir, ignore_errors=True)
    os.makedirs(tmp_dir, exist_ok=True)
    tempfile.tempdir = tmp_dir
    os.environ.setdefault("QT_DISABLE_SHADER_DISK_CACHE", "1")
    # Mesa (Linux OpenGL drivers, used by the map) keeps its own shader cache
    # in ~/.cache/mesa_shader_cache*; keep it inside the app folder instead.
    os.environ.setdefault("MESA_SHADER_CACHE_DIR", os.path.join(config.BASE_DIR, ".tmp", "mesa"))


def _configure_webengine_storage() -> None:
    """Point QtWebEngine's cache/storage at <app>/.webengine (not ~/.local)."""
    try:
        from PyQt6.QtWebEngineCore import QWebEngineProfile
    except ImportError:  # WebEngine not installed: map/browser unavailable
        return
    profile = QWebEngineProfile.defaultProfile()
    if profile is None:
        return
    web_dir = config.WEBENGINE_DIR
    os.makedirs(web_dir, exist_ok=True)
    profile.setPersistentStoragePath(os.path.join(web_dir, "storage"))
    profile.setCachePath(os.path.join(web_dir, "cache"))
    profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
    profile.setPersistentCookiesPolicy(
        QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies
    )


if __name__ == "__main__":
    # NUMIS_SMOKE_TEST=<seconds>: start without dialogs, build the main
    # window, quit after that many seconds (used by packaging CI).
    _smoke = os.environ.get("NUMIS_SMOKE_TEST", "")
    _smoke_errors: list[str] = []
    if _smoke:
        _prev_hook = sys.excepthook

        def _smoke_hook(etype, value, tb):  # type: ignore[no-untyped-def]
            _smoke_errors.append(f"{etype.__name__}: {value}")
            _prev_hook(etype, value, tb)

        sys.excepthook = _smoke_hook
    _prepare_app_folder()

    # QtWebEngine (used by the Browser dialog) must be initialized before
    # QApplication is created.
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)

    # On Linux, probe common distro plugin paths so Qt can discover styles
    # such as Breeze that live outside the default plugin directory.
    if sys.platform.startswith("linux"):
        qt_major = QLibraryInfo.version().majorVersion()  # e.g. 6
        candidate_paths = [
            f"/usr/lib/x86_64-linux-gnu/qt{qt_major}/plugins",
            f"/usr/lib64/qt{qt_major}/plugins",
            f"/usr/lib/qt{qt_major}/plugins",
            f"/usr/local/lib/qt{qt_major}/plugins",
        ]
        for path in candidate_paths:
            if os.path.isdir(os.path.join(path, "styles")):
                QApplication.addLibraryPath(path)

    app = QApplication(sys.argv)
    _configure_webengine_storage()
    app.aboutToQuit.connect(lambda: shutil.rmtree(config.TMP_DIR, ignore_errors=True))

    # Set the application icon with multiple resolutions so the taskbar /
    # window decoration stays crisp at any size.
    app_icon = QIcon()
    for _size in (16, 32, 48, 64, 128, 256, 512):
        _icon_path = os.path.join(config.BASE_DIR, "app_icons", f"numis-{_size}.png")
        if os.path.exists(_icon_path):
            app_icon.addFile(_icon_path)
    if app_icon.isNull():
        # Fallback to single SVG if PNGs are missing
        _svg_path = os.path.join(config.BASE_DIR, "app_icons", "numis.svg")
        if os.path.exists(_svg_path):
            app_icon = QIcon(_svg_path)
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)

    # Use the system's native style (Breeze on KDE) when available.
    _available_styles = {s.lower(): s for s in QStyleFactory.keys()}  # noqa: SIM118 (static Qt method)
    if "breeze" in _available_styles:
        app.setStyle(_available_styles["breeze"])
    elif "fusion" in _available_styles:
        app.setStyle(_available_styles["fusion"])

    setup_logging()
    logger = logging.getLogger("numis")
    logger.info("Numis application starting")

    # First-time launch (no numis.ini yet), or a configured folder is
    # missing: show Settings BEFORE anything is created on disk.
    def _paths_valid() -> bool:
        if not os.path.exists(os.path.join(config.BASE_DIR, "numis.ini")):
            return False
        if not config.DB_PATH or not os.path.isdir(config.DB_PATH):
            return False
        return bool(config.RES_PATH) and os.path.isdir(config.RES_PATH)

    if not _paths_valid() and not _smoke:
        # Prefilled with the app folder ("." for the DB, "resources" for
        # images); Save writes numis.ini, Close keeps those defaults.
        Setting(first_run=True).exec()

    # Create the database if needed and run pending migrations (an existing
    # database is backed up to <app>/Backup first).
    try:
        createDb()
    except MigrationError as exc:
        QMessageBox.critical(
            None,
            "Database error",
            f"{exc}\n\nYour data has not been changed. "
            f"See numis.log in the application folder for details.",
        )
        sys.exit(1)

    win = MainWindow()
    win.setWindowIcon(app_icon)

    # Apply font after settings so user's saved font size takes effect.
    # Uses system default font family with the configured point size.
    font = QFont()  # System default font
    font.setPointSize(int(config.FONT_SIZE))
    app.setFont(font)

    win.show()

    if _smoke:
        QTimer.singleShot(int(float(_smoke) * 1000), app.quit)
    app.exec()
    if _smoke:
        # Also written to a file: a windowed Windows build has no stdout.
        _result = "SMOKE FAILED: " + "; ".join(_smoke_errors) if _smoke_errors else "SMOKE OK"
        print(_result)
        with open(os.path.join(config.BASE_DIR, "smoke-result.txt"), "w") as _fh:
            _fh.write(_result + "\n")
        sys.exit(1 if _smoke_errors else 0)
