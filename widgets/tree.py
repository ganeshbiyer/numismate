"""Country tree backed by a QAbstractItemModel + QSortFilterProxyModel.

Replaces the previous QTreeWidget implementation. Exposes the same public API
used by ``numis.py`` (``set_header``, ``set_items``, ``set_expanded``) while
the selection signal now carries ``(country, continent)`` strings instead of a
``QTreeWidgetItem``.

Two modes are supported:
  * Tree  — two-level hierarchy: continent → country
  * List  — flat list of all countries
"""

from PyQt6.QtCore import (
    QAbstractItemModel,
    QModelIndex,
    QRegularExpression,
    QSize,
    QSortFilterProxyModel,
    Qt,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import QFont, QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QSizePolicy,
    QToolButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from typing import Any


class TreeMode:
    Tree = 1
    List = 2


class TreeItem:
    """A node in the tree model.

    Continent nodes have country children; country nodes are leaves and carry
    their continent name (used by the selection signal).
    """

    def __init__(
        self,
        name: str,
        icon: str | None = None,
        continent: str | None = None,
        parent: "TreeItem | None" = None,
    ) -> None:
        self.name = name
        self.icon = icon
        self.continent = continent  # meaningful for country nodes
        self.parent = parent
        self.children: list[TreeItem] = []

    def append_child(self, child: "TreeItem") -> None:
        self.children.append(child)

    def child(self, row: int) -> "TreeItem":
        return self.children[row]

    def child_count(self) -> int:
        return len(self.children)

    def row(self) -> int:
        if self.parent:
            return self.parent.children.index(self)
        return 0

    def column_count(self) -> int:
        return 1  # single column: country/continent name (icon shown as decoration)

    def data(self, column: int) -> Any:
        if column == 0:
            return self.name
        return self.icon


class CountryTreeModel(QAbstractItemModel):
    """Two-level (continent → country) or flat (list) model for country data.

    ``items`` is a dict ``{continent: [(country_name, icon_path), ...]}`` as
    produced by ``modules.common.build_items_dict``.
    """

    def __init__(self, items: dict | None = None, mode: int = TreeMode.Tree) -> None:
        super().__init__()
        self._root = TreeItem("ROOT")
        self._items = items or {}
        self._mode = mode
        self._header_text = ""
        self._rebuild()

    # ------------------------------------------------------------------
    # Rebuild
    # ------------------------------------------------------------------

    def set_items(self, items: dict, mode: int = TreeMode.Tree) -> None:
        self.beginResetModel()
        self._items = items or {}
        self._mode = mode
        self._rebuild()
        self.endResetModel()

    def _rebuild(self) -> None:
        self._root = TreeItem("ROOT")
        if not self._items:
            return
        if self._mode == TreeMode.Tree:
            for continent, countries in self._items.items():
                cont = TreeItem(continent, parent=self._root)
                self._root.append_child(cont)
                for country_name, icon in countries:
                    cont.append_child(
                        TreeItem(country_name, icon, continent=continent, parent=cont)
                    )
        else:  # List mode — flat
            for continent, countries in self._items.items():
                for country_name, icon in countries:
                    self._root.append_child(
                        TreeItem(country_name, icon, continent=continent, parent=self._root)
                    )

    # ------------------------------------------------------------------
    # QAbstractItemModel API
    # ------------------------------------------------------------------

    def index(
        self, row: int, column: int, parent: QModelIndex = QModelIndex()
    ) -> QModelIndex:
        if not self.hasIndex(row, column, parent):
            return QModelIndex()
        if not parent.isValid():
            parent_item = self._root
        else:
            parent_item = parent.internalPointer()
        child_item = parent_item.child(row)
        if child_item:
            return self.createIndex(row, column, child_item)
        return QModelIndex()

    def parent(self, index: QModelIndex) -> QModelIndex:  # type: ignore[override]
        if not index.isValid():
            return QModelIndex()
        child_item = index.internalPointer()
        parent_item = child_item.parent
        if parent_item == self._root or parent_item is None:
            return QModelIndex()
        return self.createIndex(parent_item.row(), 0, parent_item)

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.column() > 0:
            return 0
        if not parent.isValid():
            return self._root.child_count()
        item = parent.internalPointer()  # type: Any
        if item is None:
            return 0
        return item.child_count()  # type: ignore[no-any-return]

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 1

    def data(
        self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole
    ) -> Any:
        if not index.isValid():
            return None
        item = index.internalPointer()
        column = index.column()
        if role == Qt.ItemDataRole.DisplayRole and column == 0:
            return item.name
        if role == Qt.ItemDataRole.DecorationRole and column == 0:
            if item.icon:
                return QIcon(item.icon)
            return None
        return None

    def headerData(
        self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole
    ) -> Any:
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if section == 0:
            return self._header_text
        return None

    def set_header_text(self, text: str) -> None:
        self._header_text = text
        self.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, 0)

    def flags(self, index: QModelIndex) -> Qt.ItemFlag:
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        return Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled


class Tree(QWidget):
    header_text: str = ""
    items: dict = {}
    current_tree_mode: int = TreeMode.Tree
    tree_item_selected = pyqtSignal(str, str, arguments=[])  # (country, continent)
    current_item: str = ""
    max_width: int = 0
    tree_icon: str = ""
    list_icon: str = ""

    def __init__(
        self, header_text: str, items: dict = dict(), icons: dict = dict()
    ):
        super().__init__()
        self.header_text = header_text
        self.items = items
        self.current_tree_mode = TreeMode.Tree
        if icons:
            self.tree_icon = icons.get("tree_icon", "")
            self.list_icon = icons.get("list_icon", "")
        self.__setup()
        self.__populate_tree()

    def __setup(self) -> None:
        self.icon_size: QSize = QSize(20, 20)

        self.tree_vbox = QVBoxLayout()
        self.tree_hbox = QHBoxLayout()
        self.tree_widget = QTreeView()
        self.tree_search = QLineEdit()
        self.tree_mode = QToolButton()

        self.tree_search.setClearButtonEnabled(True)
        self.tree_search.setPlaceholderText("Search a country ...")
        self.tree_search.setSizePolicy(
            QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed
        )
        self.tree_search.textChanged.connect(self.__search_text_changed)
        QShortcut(QKeySequence("Ctrl+F"), self.tree_search, self.__set_search_focus)
        self.tree_mode.setIconSize(self.icon_size)
        if self.list_icon:
            self.tree_mode.setIcon(QIcon(self.list_icon))
        else:
            self.tree_mode.setText("L")
        self.tree_mode.clicked.connect(self.__tree_mode_clicked)

        # Model / proxy / view
        self._source_model = CountryTreeModel(self.items, self.current_tree_mode)
        self._source_model.set_header_text(self.header_text)
        self._proxy = QSortFilterProxyModel()
        self._proxy.setSourceModel(self._source_model)
        self._proxy.setFilterKeyColumn(0)
        self._proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.tree_widget.setModel(self._proxy)

        header = self.tree_widget.header()
        assert header is not None
        font: QFont = header.font()
        font.setBold(True)
        header.setFont(font)
        self.tree_widget.setSortingEnabled(True)
        self.tree_widget.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        # React to selection changes from both mouse clicks and keyboard
        # navigation (arrow keys) so the current country changes without
        # requiring a mouse click.
        selection_model = self.tree_widget.selectionModel()
        if selection_model is not None:
            selection_model.currentChanged.connect(
                lambda current, _previous: self.item_selected(current)
            )
        self.tree_widget.setAlternatingRowColors(False)
        self.tree_widget.setContentsMargins(2, 2, 2, 2)
        self.tree_widget.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.tree_widget.expandAll()

        self.tree_hbox.addWidget(self.tree_search)
        self.tree_hbox.addWidget(self.tree_mode)
        self.tree_vbox.addLayout(self.tree_hbox)
        self.tree_vbox.addWidget(self.tree_widget)

        self.setLayout(self.tree_vbox)
        self.show()

    def __set_search_focus(self) -> None:
        self.tree_search.setFocus()

    def set_header(self, header: str) -> None:
        self.header_text = header
        self._source_model.set_header_text(header)

    def set_items(self, items: dict) -> None:
        self.items = items
        self._source_model.set_items(items, self.current_tree_mode)
        self.position_to(self.current_item)

    def set_expanded(self, first: bool = True, full: bool = False) -> None:
        if full:
            self.tree_widget.expandAll()
            self.tree_widget.setFocus()

        if self.current_tree_mode == TreeMode.Tree and first:
            first_continent = next(iter(self.items.keys())) if self.items else ""
            if first_continent:
                cont_idx = self.__find_index(first_continent, column=0, parent_is_continent=True)
                if cont_idx.isValid():
                    self.tree_widget.setExpanded(cont_idx, True)
                    # Defer country selection until after the model reset settles.
                    # Emitting tree_item_selected during beginResetModel/endResetModel
                    # (via setCurrentIndex inside position_to) crashes Qt, so schedule
                    # it for the next event-loop iteration.
                    QTimer.singleShot(
                        0,
                        lambda idx=cont_idx: self._auto_select_first_country(idx),
                    )
                    self.tree_widget.setFocus()

    def _auto_select_first_country(self, cont_proxy_idx: QModelIndex) -> None:
        """Select the first country leaf under a continent and emit its selection."""
        country_idx = self.__first_country_under(cont_proxy_idx)
        if country_idx.isValid():
            # setCurrentIndex triggers currentChanged → item_selected above.
            self.tree_widget.setCurrentIndex(country_idx)

    def __first_country_under(self, continent_proxy_idx: QModelIndex) -> QModelIndex:
        """Return the proxy index of the first country leaf under a continent."""
        src = self._proxy.mapToSource(continent_proxy_idx)
        cont = src.internalPointer()
        if cont is None or cont.child_count() == 0:
            return QModelIndex()
        c_idx = self._source_model.index(0, 0, src)
        return self._proxy.mapFromSource(c_idx)

    def position_to(self, search_item: str) -> None:
        idx = self.__find_index(search_item)
        if idx.isValid():
            self.tree_widget.setCurrentIndex(idx)
        else:
            self.set_expanded(first=True)

    def item_selected(self, index: QModelIndex) -> None:
        if not index.isValid():
            return
        source_idx = self._proxy.mapToSource(index)
        item = source_idx.internalPointer()
        if item is None:
            return
        self.current_item = item.name
        if item.child_count() == 0:
            # Country leaf
            self.tree_item_selected.emit(item.name, item.continent or "")
        else:
            # Continent node — select the continent, clear country
            self.tree_item_selected.emit("", item.name)

    def __tree_mode_clicked(self) -> None:
        if self.current_tree_mode == TreeMode.List:
            self.current_tree_mode = TreeMode.Tree
        else:
            self.current_tree_mode = TreeMode.List
        self.__populate_tree()
        tw_item = self.__find_index(self.current_item)
        if tw_item.isValid():
            self.tree_widget.setCurrentIndex(tw_item)

    def __populate_tree(self) -> None:
        self._source_model.set_items(self.items, self.current_tree_mode)
        self.tree_widget.expandAll()
        self.position_to(self.current_item)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def __find_index(
        self, name: str, column: int = 0, parent_is_continent: bool = False
    ) -> QModelIndex:
        """Return a proxy model index matching ``name``.

        If ``parent_is_continent`` is set, matches a continent node; otherwise
        matches a country leaf.
        """
        root = self._source_model._root
        for c in range(root.child_count()):
            cont = root.child(c)
            cont_idx = self._source_model.index(c, column, QModelIndex())
            if parent_is_continent:
                if cont.name == name:
                    return self._proxy.mapFromSource(cont_idx)
            else:
                # country leaf under this continent
                for r in range(cont.child_count()):
                    country = cont.child(r)
                    if country.name == name:
                        c_idx = self._source_model.index(r, column, cont_idx)
                        return self._proxy.mapFromSource(c_idx)
        return QModelIndex()

    def __search_text_changed(self) -> None:
        text = self.tree_search.text().strip()
        self._proxy.setFilterRegularExpression(
            QRegularExpression(text) if text else QRegularExpression()
        )
        if text:
            idx = self.__find_index(text)
            if idx.isValid():
                self.tree_widget.setCurrentIndex(idx)
