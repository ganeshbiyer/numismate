"""Master data CRUD dialogs for Continents, Grades, and Materials.

Provides a simple list-based interface to manage reference data used by
collection items. Each dialog shows existing entries in a QListWidget and
allows Add / Edit / Delete operations through a form area.

Grade and Material dialogs can be scoped to a specific collection
(Coin / Currency / Postage). When scoped, only entries for that
collection are shown and new entries are saved with that collection.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

from PyQt6 import uic
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QWidget,
)

from modules.common import (
    add_continent,
    add_grade,
    add_material,
    delete_continent,
    delete_grade,
    delete_material,
    get_continents_master,
    get_grades_master,
    get_materials_master,
    is_continent_in_use,
    is_grade_in_use,
    is_material_in_use,
    show_message_info,
    show_message_question,
    update_continent,
    update_grade,
    update_material,
)
from modules.globals import CollectionFor


class MasterDataDialog(QDialog):
    """Base dialog for master data CRUD.

    Subclasses must set:
        UI_FILE       — path to the .ui file
        WINDOW_TITLE  — dialog title
        LIST_NAME     — object name of the QListWidget
        EDIT_NAMES    — dict mapping form field names to their line edit object names
        FETCH_FUNC    — callable returning current master data
        ADD_FUNC      — callable to insert a new entry
        UPDATE_FUNC   — callable to update an entry
        DELETE_FUNC   — callable to delete an entry
        IN_USE_FUNC   — callable(item) -> bool, whether the item is referenced
                        by collection items (edit/delete blocked if True)
        ENTITY_NAME   — human-readable entity name for messages

    Subclasses may set:
        collection_for — CollectionFor when the dialog is scoped to a
                         collection (None for Continent which is global).
    """

    UI_FILE: str = ""
    WINDOW_TITLE: str = ""
    LIST_NAME: str = ""
    EDIT_NAMES: dict[str, str] = {}
    FETCH_FUNC: Callable = lambda: []
    ADD_FUNC: Callable = lambda *a, **k: True
    UPDATE_FUNC: Callable = lambda *a, **k: True
    DELETE_FUNC: Callable = lambda *a, **k: True
    IN_USE_FUNC: Callable = lambda *a, **k: False
    ENTITY_NAME: str = "entry"

    collection_for: CollectionFor | None = None

    # When True, only the Delete button is enabled (for cleaning up wrong
    # entries). Add and Edit are disabled. Continent keeps full CRUD.
    DELETE_ONLY: bool = False

    def __init__(
        self, parent: QWidget | None = None, collection_for: CollectionFor | None = None
    ) -> None:
        self.collection_for = collection_for
        super().__init__(parent)
        self.setup()
        self._selected_item: str | None = None
        self._load_list()

    def setup(self) -> None:
        uic.loadUi(self.UI_FILE, self)
        self.setWindowTitle(self.WINDOW_TITLE)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)

        self.list_widget: QListWidget = cast(
            QListWidget, self.findChild(QListWidget, self.LIST_NAME)
        )
        assert self.list_widget is not None
        self.list_widget.currentItemChanged.connect(self._on_selection_changed)

        # Wire form fields
        self.edit_fields: dict[str, QLineEdit] = {}
        for field_name, obj_name in self.EDIT_NAMES.items():
            field = self.findChild(QLineEdit, obj_name)
            assert field is not None
            self.edit_fields[field_name] = field

        # Buttons
        self.btnAdd = self.findChild(QPushButton, "btnAdd")
        assert self.btnAdd is not None
        self.btnAdd.clicked.connect(self._on_add)

        self.btnEdit = self.findChild(QPushButton, "btnEdit")
        assert self.btnEdit is not None
        self.btnEdit.clicked.connect(self._on_edit)

        self.btnDelete = self.findChild(QPushButton, "btnDelete")
        assert self.btnDelete is not None
        self.btnDelete.clicked.connect(self._on_delete)

        self.btnClose = self.findChild(QPushButton, "btnClose")
        assert self.btnClose is not None
        self.btnClose.clicked.connect(self.close)

        self._set_buttons(editing=False)

    # -- overridable hooks -------------------------------------------------

    def _fetch(self) -> list:
        """Return the list of master data entries to display."""
        return list(self.FETCH_FUNC())

    def _add(self, values: dict[str, str]) -> bool:
        """Insert a new entry from form values."""
        return cast(bool, self.ADD_FUNC(**values))

    def _update(self, selected: str, values: dict[str, str]) -> bool:
        """Update an existing entry from form values."""
        return cast(bool, self.UPDATE_FUNC(selected, **values))

    def _delete(self, selected: str) -> bool:
        """Delete an existing entry."""
        return cast(bool, self.DELETE_FUNC(selected))

    def _is_in_use(self, selected: str) -> bool:
        """Return True if the entry is referenced by collection items."""
        return cast(bool, self.IN_USE_FUNC(selected))

    # -- list / selection --------------------------------------------------

    def _load_list(self) -> None:
        assert self.list_widget is not None
        self.list_widget.clear()
        for item in self._fetch():
            if isinstance(item, dict):
                display = item.get("grade", str(item))
            else:
                display = str(item)
            self.list_widget.addItem(display)

    def _on_selection_changed(
        self, current: QListWidgetItem | None, _previous: QListWidgetItem | None
    ) -> None:
        if current is None:
            self._selected_item = None
            self._clear_fields()
            self._set_buttons(editing=False)
            return

        self._selected_item = current.text()
        self._populate_fields(self._selected_item)
        in_use = self._is_in_use(self._selected_item)
        self._set_buttons(editing=True, in_use=in_use)

    def _clear_fields(self) -> None:
        for field in self.edit_fields.values():
            field.clear()

    def _populate_fields(self, value: str) -> None:
        """Subclasses override to fill form fields for the selected item."""
        # Default: just put the value in the first field
        if self.edit_fields:
            first = next(iter(self.edit_fields.values()))
            first.setText(value)

    def _get_field_values(self) -> dict[str, str]:
        return {name: field.text().strip() for name, field in self.edit_fields.items()}

    def _set_buttons(self, editing: bool, in_use: bool = False) -> None:
        assert self.btnAdd is not None
        assert self.btnEdit is not None
        assert self.btnDelete is not None
        if self.DELETE_ONLY:
            self.btnAdd.setVisible(False)
            self.btnEdit.setVisible(False)
            self.btnDelete.setVisible(editing and not in_use)
            self.btnDelete.setEnabled(editing and not in_use)
        else:
            self.btnAdd.setVisible(True)
            self.btnAdd.setEnabled(True)
            self.btnEdit.setVisible(editing and not in_use)
            self.btnEdit.setEnabled(editing and not in_use)
            self.btnDelete.setVisible(editing and not in_use)
            self.btnDelete.setEnabled(editing and not in_use)

    # -- CRUD operations ---------------------------------------------------

    def _on_add(self) -> None:
        values = self._get_field_values()
        if not self._validate_add(values):
            return
        if not self._add(values):
            show_message_info(
                "Duplicate",
                f"The {self.ENTITY_NAME} already exists.",
            )
            return
        self._clear_fields()
        self._load_list()

    def _validate_add(self, values: dict[str, str]) -> bool:
        """Subclasses override to validate add input."""
        # Default: first field must be non-empty
        first = next(iter(values.values()), "")
        if not first:
            show_message_info(
                "Required",
                f"Please enter a {self.ENTITY_NAME}.",
            )
            return False
        return True

    def _on_edit(self) -> None:
        if self._selected_item is None:
            return
        if self._is_in_use(self._selected_item):
            show_message_info(
                "In Use",
                f"The {self.ENTITY_NAME} '{self._selected_item}' is referenced by "
                "collection items and cannot be edited.",
            )
            return
        values = self._get_field_values()
        if not self._validate_edit(values):
            return
        if not self._update(self._selected_item, values):
            show_message_info(
                "Duplicate",
                f"The {self.ENTITY_NAME} already exists.",
            )
            return
        self._selected_item = None
        self._clear_fields()
        self._load_list()
        self._set_buttons(editing=False)

    def _validate_edit(self, values: dict[str, str]) -> bool:
        return True

    def _on_delete(self) -> None:
        if self._selected_item is None:
            return
        if self._is_in_use(self._selected_item):
            show_message_info(
                "In Use",
                f"The {self.ENTITY_NAME} '{self._selected_item}' is referenced by "
                "collection items and cannot be deleted.",
            )
            return
        if not show_message_question(
            "Confirm Delete",
            f"Are you sure you want to delete '{self._selected_item}'?",
        ):
            return
        if not self._delete(self._selected_item):
            show_message_info(
                "In Use",
                f"The {self.ENTITY_NAME} is referenced by collection items "
                "and cannot be deleted.",
            )
            return
        self._selected_item = None
        self._clear_fields()
        self._load_list()
        self._set_buttons(editing=False)


class ContinentDialog(MasterDataDialog):
    """Dialog to manage the master Continents table.

    Continents are global (not collection-scoped).
    """

    UI_FILE = "ui/continent.ui"
    WINDOW_TITLE = "Continent Master"
    LIST_NAME = "lstContinents"
    EDIT_NAMES = {"continent": "leContinent"}
    FETCH_FUNC = staticmethod(get_continents_master)
    ADD_FUNC = staticmethod(add_continent)
    UPDATE_FUNC = staticmethod(update_continent)
    DELETE_FUNC = staticmethod(delete_continent)
    IN_USE_FUNC = staticmethod(is_continent_in_use)
    ENTITY_NAME = "continent"

    def _add(self, values: dict[str, str]) -> bool:
        return self.ADD_FUNC(values["continent"])

    def _update(self, selected: str, values: dict[str, str]) -> bool:
        return self.UPDATE_FUNC(selected, values["continent"])


class MaterialDialog(MasterDataDialog):
    """Dialog to manage the master Materials table.

    Scoped to a collection when ``collection_for`` is provided.
    Delete-only: entries are added inline from the item dialog, this
    dialog is only for removing wrong/unused entries.
    """

    DELETE_ONLY: bool = True

    UI_FILE = "ui/material.ui"
    WINDOW_TITLE = "Material Master"
    LIST_NAME = "lstMaterials"
    EDIT_NAMES = {"material": "leMaterial"}
    FETCH_FUNC = staticmethod(get_materials_master)
    ADD_FUNC = staticmethod(add_material)
    UPDATE_FUNC = staticmethod(update_material)
    DELETE_FUNC = staticmethod(delete_material)
    IN_USE_FUNC = staticmethod(is_material_in_use)
    ENTITY_NAME = "material"

    def _fetch(self) -> list[str]:
        assert self.collection_for is not None
        return get_materials_master(self.collection_for)

    def _add(self, values: dict[str, str]) -> bool:
        assert self.collection_for is not None
        return add_material(values["material"], collection=self.collection_for.name)

    def _update(self, selected: str, values: dict[str, str]) -> bool:
        assert self.collection_for is not None
        return update_material(
            selected,
            values["material"],
            collection=self.collection_for.name,
            collection_for=self.collection_for,
        )

    def _delete(self, selected: str) -> bool:
        assert self.collection_for is not None
        return delete_material(
            selected,
            collection=self.collection_for.name,
            collection_for=self.collection_for,
        )

    def _is_in_use(self, selected: str) -> bool:
        assert self.collection_for is not None
        return is_material_in_use(selected, self.collection_for)


class GradeDialog(MasterDataDialog):
    """Dialog to manage the master Grades table.

    Scoped to a collection when ``collection_for`` is provided.
    Delete-only: entries are added inline from the item dialog, this
    dialog is only for removing wrong/unused entries.
    """

    DELETE_ONLY: bool = True

    UI_FILE = "ui/grade.ui"
    WINDOW_TITLE = "Grade Master"
    LIST_NAME = "lstGrades"
    EDIT_NAMES = {
        "grade": "leGrade",
        "desc": "leDesc",
    }
    FETCH_FUNC = staticmethod(get_grades_master)
    ADD_FUNC = staticmethod(add_grade)
    UPDATE_FUNC = staticmethod(update_grade)
    DELETE_FUNC = staticmethod(delete_grade)
    IN_USE_FUNC = staticmethod(is_grade_in_use)
    ENTITY_NAME = "grade"

    def _fetch(self) -> list[dict]:
        assert self.collection_for is not None
        return get_grades_master(self.collection_for)

    def _add(self, values: dict[str, str]) -> bool:
        assert self.collection_for is not None
        return add_grade(
            grade=values["grade"],
            desc=values["desc"],
            collection=self.collection_for.name,
        )

    def _update(self, selected: str, values: dict[str, str]) -> bool:
        assert self.collection_for is not None
        return update_grade(
            selected,
            grade=values["grade"],
            desc=values["desc"],
            collection=self.collection_for.name,
            collection_for=self.collection_for,
        )

    def _delete(self, selected: str) -> bool:
        assert self.collection_for is not None
        return delete_grade(
            selected,
            collection=self.collection_for.name,
            collection_for=self.collection_for,
        )

    def _is_in_use(self, selected: str) -> bool:
        assert self.collection_for is not None
        return is_grade_in_use(selected, self.collection_for)

    def _load_list(self) -> None:
        assert self.list_widget is not None
        self.list_widget.clear()
        for item in self._fetch():
            grade = item.get("grade", "")
            self.list_widget.addItem(f"{grade}")

    def _on_selection_changed(
        self, current: QListWidgetItem | None, _previous: QListWidgetItem | None
    ) -> None:
        if current is None:
            self._selected_item = None
            self._clear_fields()
            self._set_buttons(editing=False)
            return

        # Extract grade name from display text
        grade_name = current.text()
        self._selected_item = grade_name

        # Find the full record
        for item in self._fetch():
            if item.get("grade") == grade_name:
                self.edit_fields["grade"].setText(item.get("grade", ""))
                self.edit_fields["desc"].setText(item.get("desc", ""))
                break

        self._set_buttons(editing=True, in_use=self._is_in_use(self._selected_item))

    def _get_field_values(self) -> dict[str, str]:
        values = super()._get_field_values()
        return values

    def _validate_add(self, values: dict[str, str]) -> bool:
        if not values.get("grade"):
            show_message_info("Required", "Please enter a grade name.")
            return False
        return True

    def _validate_edit(self, values: dict[str, str]) -> bool:
        return self._validate_add(values)
