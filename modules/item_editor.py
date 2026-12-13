"""Shared base class for the coin, currency, and postage item editors.

Captures the CRUD state machine (View/New/Edit/Duplicate), button state
management, image select/copy/thumbnail/delete, and event notification that
were duplicated across ``item_coin.py``, ``item_currency.py``, and
``item_postage.py``.

Subclasses must define the class attributes below and implement the abstract
hook methods marked ``raise NotImplementedError``.
"""

import os
import shutil

from PyQt6 import uic
from PyQt6.QtCore import Qt, pyqtSlot
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QDialog, QFileDialog, QPushButton

from modules.common import (
    get_continent,
    get_item,
    show_message_question,
)
from modules.event import post_event
from modules.config import config
from modules.globals import Action, CollectionFor, image_dir_for
from modules.logger import logger
from modules.repository import CollectionRepository, get_repository
from modules.thumbnails import resize_image


class ItemEditor(QDialog):
    """Base dialog for editing a single collection item.

    Class attributes (must be set by subclasses):
        COLLECTION_FOR  — CollectionFor enum value
        UI_FILE         — path to the .ui file
        TABLE_NAME      — SQLite table name ("Coins", "Currencies", "Postages")
    """

    COLLECTION_FOR: CollectionFor = CollectionFor.Undefined
    UI_FILE: str = ""
    TABLE_NAME: str = ""

    # UI widgets (set via findChild in subclass setup() or by uic.loadUi)
    btnNew: QPushButton
    btnEdit: QPushButton
    btnDup: QPushButton
    btnDelete: QPushButton
    btnSave: QPushButton
    btnCancel: QPushButton
    btnClose: QPushButton
    btnFrontSelectImage: QPushButton
    btnBackSelectImage: QPushButton
    btnFrontClear: QPushButton
    btnBackClear: QPushButton
    btnFrontOpenWith: QPushButton
    btnBackOpenWith: QPushButton

    @property
    def IMAGE_PATH(self) -> str:
        """Image folder for this collection, read from config each time."""
        return image_dir_for(self.COLLECTION_FOR)

    @property
    def repo(self) -> CollectionRepository:
        return get_repository(self.COLLECTION_FOR)

    prev_front_image: str = ""
    prev_back_image: str = ""
    row: dict

    def __init__(
        self, row: dict | None = None, country: str = "", continent: str = ""
    ):
        super().__init__()

        self.Action = Action.View if row else Action.New
        self.country = country
        self.continent = continent
        self.front_image = ""
        self.prev_front_image = ""
        self.back_image = ""
        self.prev_back_image = ""
        self.row = row or {}

        self.setup()

        if row:
            self.load_form()
            self.focus_primary_field()
        else:
            self.btn_new_clicked()
            if self.country:
                self.set_country_value(self.country)
                self.focus_year_field()
            if not self.continent:
                self.continent = get_continent(self.COLLECTION_FOR, self.country)
            self.set_continent_value(self.continent)

    # ------------------------------------------------------------------
    # Setup (subclasses call super().setup() then wire their widgets)
    # ------------------------------------------------------------------

    def setup(self) -> None:
        uic.loadUi(self.UI_FILE, self)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self._connect_common_buttons()

    def _connect_common_buttons(self) -> None:
        """Wire the standard CRUD buttons to the common handlers."""
        self.btnNew.clicked.connect(self.btn_new_clicked)
        self.btnEdit.clicked.connect(self.btn_edit_clicked)
        self.btnDup.clicked.connect(self.btn_dup_clicked)
        self.btnDelete.clicked.connect(self.btn_delete_clicked)
        self.btnSave.clicked.connect(self.btn_save_clicked)
        self.btnCancel.clicked.connect(self.btn_cancel_clicked)
        self.btnClose.clicked.connect(self.btn_close_clicked)

    # ------------------------------------------------------------------
    # Subclass hooks (must be implemented)
    # ------------------------------------------------------------------

    def make_readonly(self, what: bool = True) -> None:
        """Toggle field editability. Implemented by subclass."""
        raise NotImplementedError

    def load_form(self) -> None:
        """Populate fields from ``self.row``. Implemented by subclass."""
        raise NotImplementedError

    def clear_form(self) -> None:
        """Clear all fields for a new entry. Implemented by subclass."""
        raise NotImplementedError

    def validate_form(self) -> bool:
        """Validate fields before save. Implemented by subclass."""
        raise NotImplementedError

    def save_form_fields(self) -> dict:
        """Return field_name -> value dict for save. Implemented by subclass."""
        raise NotImplementedError

    def focus_primary_field(self) -> None:
        """Focus the primary field (usually country). Implemented by subclass."""
        raise NotImplementedError

    def focus_year_field(self) -> None:
        """Focus the year field. Implemented by subclass."""
        raise NotImplementedError

    def set_country_value(self, value: str) -> None:
        """Set the country field. Implemented by subclass."""
        raise NotImplementedError

    def set_continent_value(self, value: str) -> None:
        """Set the continent field. Implemented by subclass."""
        raise NotImplementedError

    def get_country_text(self) -> str:
        """Return the current country text for event notification."""
        raise NotImplementedError

    # ------------------------------------------------------------------
    # Button state machine (common to all three dialogs)
    # ------------------------------------------------------------------

    def set_buttons(self) -> None:
        """Enable/disable buttons based on the current Action."""
        view = self.Action == Action.View
        editing = self.Action in (Action.New, Action.Edit, Action.Duplicate)

        self.btnNew.setEnabled(view)
        self.btnEdit.setEnabled(view)
        self.btnDup.setEnabled(view)
        self.btnDelete.setEnabled(view)
        self.btnSave.setEnabled(editing)
        self.btnCancel.setEnabled(editing)

        # Image buttons enabled only when editing
        self._set_image_buttons(editing)

    def _set_image_buttons(self, enabled: bool) -> None:
        """Enable/disable image-related buttons. Override if widget names differ."""
        for attr in (
            "btnFrontSelectImage",
            "btnBackSelectImage",
            "btnFrontClear",
            "btnBackClear",
        ):
            btn = getattr(self, attr, None)
            if btn is not None:
                btn.setEnabled(enabled)

        # Open-with enabled in View mode, disabled when creating new
        for attr in ("btnFrontOpenWith", "btnBackOpenWith"):
            btn = getattr(self, attr, None)
            if btn is not None:
                btn.setEnabled(self.Action == Action.View)

    # ------------------------------------------------------------------
    # Common button handlers
    # ------------------------------------------------------------------

    @pyqtSlot()
    def btn_new_clicked(self) -> None:
        self.Action = Action.New
        self.clear_form()
        self.set_buttons()
        self.make_readonly(False)
        self.focus_primary_field()

    @pyqtSlot()
    def btn_edit_clicked(self) -> None:
        self.Action = Action.Edit
        self.set_buttons()
        self.make_readonly(False)
        self.focus_primary_field()

    @pyqtSlot()
    @pyqtSlot()
    def btn_dup_clicked(self) -> None:
        self.Action = Action.Duplicate
        self.set_buttons()
        self.make_readonly(False)
        self.focus_primary_field()

    @pyqtSlot()
    def btn_cancel_clicked(self) -> None:
        self.Action = Action.View
        self.make_readonly(True)
        self.set_buttons()

    @pyqtSlot()
    def btn_close_clicked(self) -> None:
        self.close()

    @pyqtSlot()
    def btn_delete_clicked(self) -> None:
        if not show_message_question("Question", "Do you want to delete this entry?"):
            return

        self.Action = Action.Delete
        item_id = int(self.row["id"])

        # Remove image files from disk
        self._delete_image_files(item_id)

        # Delete the row
        self._delete_from_db(item_id)

        post_event(
            f"{self.COLLECTION_FOR.name}_Item_Changed", self.get_country_text()
        )
        self.close()

    @pyqtSlot()
    def btn_save_clicked(self) -> None:
        if not self.validate_form():
            return

        self.save_form()
        self.Action = Action.View
        self.make_readonly(True)
        post_event(
            f"{self.COLLECTION_FOR.name}_Item_Changed", self.get_country_text()
        )
        self.set_buttons()

    # ------------------------------------------------------------------
    # Save flow (template method — subclasses provide field extraction)
    # ------------------------------------------------------------------

    def save_form(self) -> None:
        """Save the current form: insert/update through the repository,
        then copy the images under the row's id."""
        fields = self.save_form_fields()
        fields.pop("id", None)
        front_image = fields.pop("front_image", "") or ""
        back_image = fields.pop("back_image", "") or ""
        is_new = self.Action in (Action.New, Action.Duplicate)
        old_row = dict(self.row) if self.row else {}

        if is_new:
            # The database assigns the id (no more SELECT max(id) + 1).
            item_id = self.repo.insert(fields)
        else:
            item_id = int(self.row["id"])

        try:
            new_front = self._store_image(front_image, "F", fields, item_id, is_new)
            new_back = self._store_image(back_image, "B", fields, item_id, is_new)
        except Exception:
            if is_new:
                self.repo.delete(item_id)  # don't leave a half-saved row
            raise

        if is_new:
            self.repo.update(item_id, {"front_image": new_front, "back_image": new_back})
        else:
            fields["front_image"] = new_front
            fields["back_image"] = new_back
            self.repo.update(item_id, fields)
            # Remove image files this edit replaced or cleared.
            for key, new in (("front_image", new_front), ("back_image", new_back)):
                old = (old_row.get(key) or "").strip()
                if old and old != new:
                    self._remove_image_if_unused(old, exclude_id=item_id)

        for path in (front_image, back_image):
            self._discard_temp(path)

        # Re-read the saved row so Edit/Delete/Duplicate work right after a save.
        self.row = get_item(self.COLLECTION_FOR, item_id) or {}
        self.front_image = self.row.get("front_image", "") or ""
        self.back_image = self.row.get("back_image", "") or ""
        self.prev_front_image = self.front_image
        self.prev_back_image = self.back_image

    def _store_image(
        self, image: str, suffix: str, fields: dict, item_id: int, is_new: bool
    ) -> str:
        """Return the file name to store for one side's image.

        * empty -> ""
        * unchanged on an edit -> kept as is
        * a newly selected file, or the original's image on a duplicate ->
          copied into the collection folder under this row's id, with a
          thumbnail (a duplicate gets its own copy, so deleting one item never
          removes the other item's pictures).
        """
        image = (image or "").strip()
        if not image:
            return ""
        prev = self.prev_front_image if suffix == "F" else self.prev_back_image
        if image == prev and not is_new:
            return image
        source = image if os.path.isabs(image) else os.path.join(self.IMAGE_PATH, image)
        if not os.path.exists(source):
            logger.warning("Image not found, not stored: %s", source)
            return image if image == prev else ""
        return self._copy_and_resize_image(
            source,
            str(fields.get("country", "")),
            str(fields.get("year", "0")),
            str(fields.get("denomination", "")),
            str(fields.get("currency", "")),
            str(item_id),
            suffix,
        )

    def _discard_temp(self, path: str) -> None:
        """Delete a temp copy made by _select_image (only inside .tmp/)."""
        if not path or not os.path.isabs(path):
            return
        tmp_dir = os.path.abspath(config.TMP_DIR)
        if os.path.dirname(os.path.abspath(path)) == tmp_dir and os.path.exists(path):
            try:
                os.remove(path)
            except OSError as exc:
                logger.debug("Could not remove temp file %s: %s", path, exc)

    def _copy_and_resize_image(
        self, source: str, country: str, year: str, denomination: str,
        currency: str, item_id: str, suffix: str,
    ) -> str:
        """Copy an image into the collection folder and generate a thumbnail.

        Returns the basename of the copied file (suitable for DB storage).
        """
        _, ext = os.path.splitext(source)
        img_name = (
            f"{country}-{year}-{denomination}-{currency}-{item_id}-{suffix}{ext}"
        )
        img_name = img_name.replace(os.sep, "_")
        new_file = os.path.join(self.IMAGE_PATH, img_name)
        new_thumb = os.path.join(self.IMAGE_PATH, "thumb_" + img_name)

        if os.path.abspath(source) != os.path.abspath(new_file):
            os.makedirs(self.IMAGE_PATH, exist_ok=True)
            shutil.copy(source, new_file)
        resize_image(new_file, new_thumb)

        logger.debug(
            "Image copied: %s -> %s (thumb: %s)", source, new_file, new_thumb
        )
        return os.path.basename(new_file)

    def _image_in_use(self, image_name: str, exclude_id: int) -> bool:
        """True if another row of this collection points at ``image_name``."""
        table = self.repo._table
        rows = self.repo._query(
            f'SELECT 1 FROM "{table}" WHERE id <> ? AND '
            "(front_image = ? OR back_image = ?) LIMIT 1",
            (exclude_id, image_name, image_name),
        )
        return bool(rows)

    def _remove_image_if_unused(self, image_name: str, exclude_id: int) -> None:
        if self._image_in_use(image_name, exclude_id):
            logger.debug("Image %s is shared with another item; kept", image_name)
            return
        for prefix in ("", "Thumb_", "thumb_"):
            path = os.path.join(self.IMAGE_PATH, prefix + image_name)
            if os.path.exists(path):
                try:
                    os.remove(path)
                    logger.debug("Deleted image file: %s", path)
                except OSError as exc:
                    logger.warning("Failed to delete %s: %s", path, exc)

    def _delete_image_files(self, item_id: int) -> None:
        """Remove a row's images and thumbnails unless another row uses them."""
        row = get_item(self.COLLECTION_FOR, item_id)
        if not row:
            return
        for key in ("front_image", "back_image"):
            image_name = (row.get(key) or "").strip()
            if image_name:
                self._remove_image_if_unused(image_name, exclude_id=item_id)

    def _delete_from_db(self, item_id: int) -> None:
        self.repo.delete(item_id)

    # ------------------------------------------------------------------
    # Common image select/clear/open-with handlers
    # ------------------------------------------------------------------

    @pyqtSlot()
    def btn_front_select_image_clicked(self) -> None:
        self.front_image = self._select_image("Front")
        if self.front_image:
            self._set_pixmap("gvFrontImage", self.front_image)

    @pyqtSlot()
    def btn_back_select_image_clicked(self) -> None:
        self.back_image = self._select_image("Back")
        if self.back_image:
            self._set_pixmap("gvBackImage", self.back_image)

    @pyqtSlot()
    def btn_front_clear_clicked(self) -> None:
        self._clear_image("gvFrontImage")
        self.front_image = ""

    @pyqtSlot()
    def btn_back_clear_clicked(self) -> None:
        self._clear_image("gvBackImage")
        self.back_image = ""

    @pyqtSlot()
    def btn_front_open_with_clicked(self) -> None:
        self._open_with_images()

    @pyqtSlot()
    def btn_back_open_with_clicked(self) -> None:
        self._open_with_images()

    def _select_image(self, which: str) -> str:
        """Open a file dialog to select an image. Returns temp file path."""
        title = f"Select {self._collection_label()} {which} Image"
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            title,
            self.IMAGE_PATH,
            "All Files (*);;Png Files (*.png)",
        )
        if not file_name:
            return ""
        # Work on a copy inside the app's own .tmp/ folder (never /tmp).
        os.makedirs(config.TMP_DIR, exist_ok=True)
        base = os.path.basename(file_name)
        new_file_name = os.path.join(config.TMP_DIR, f"{os.getpid()}-{id(self)}-{which}-{base}")
        shutil.copy(file_name, new_file_name)
        logger.debug("Selected %s image: %s -> %s", which, file_name, new_file_name)
        return new_file_name

    def _set_pixmap(self, label_attr: str, image_path: str) -> None:
        label = getattr(self, label_attr, None)
        if label is not None and image_path:
            label.setPixmap(QPixmap(image_path))

    def _clear_image(self, label_attr: str) -> None:
        label = getattr(self, label_attr, None)
        if label is not None:
            label.clear()

    def _open_with_images(self) -> None:
        from modules.view_image import BigImage

        images = [self.front_image, self.back_image]
        country = self.get_country_text()
        BigImage(self.COLLECTION_FOR, images, country).exec()

    def _collection_label(self) -> str:
        """Human-readable collection name for dialog titles."""
        name = self.COLLECTION_FOR.name
        return name.capitalize()
