"""Tools > Check Images: orphaned image files and items with missing images."""

from __future__ import annotations

import os

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from Modules import image_audit
from Modules.common import show_message_info, show_message_question
from Modules.event import post_event
from Modules.globals import CollectionFor, image_dir_for

_ROLE = Qt.ItemDataRole.UserRole


class ImageCheckDialog(QDialog):
    def __init__(self, collection: CollectionFor = CollectionFor.Currency) -> None:
        super().__init__()
        self.setWindowTitle("Check Images")
        self.resize(760, 560)

        self.cbCollection = QComboBox()
        for cf in image_audit.COLLECTIONS:
            self.cbCollection.addItem(cf.name, cf)
        if collection in image_audit.COLLECTIONS:
            self.cbCollection.setCurrentIndex(image_audit.COLLECTIONS.index(collection))
        self.cbCollection.currentIndexChanged.connect(self.reload)

        self.lblOrphans = QLabel()
        self.lwOrphans = QListWidget()
        self.lwOrphans.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.btnDelete = QPushButton("Delete selected files")
        self.btnDelete.clicked.connect(self.delete_selected)

        self.lblMissing = QLabel()
        self.lwMissing = QListWidget()
        self.btnRelink = QPushButton("Relink to a file…")
        self.btnRelink.clicked.connect(self.relink_selected)
        self.btnForget = QPushButton("Remove reference")
        self.btnForget.clicked.connect(self.forget_selected)

        self.btnClose = QPushButton("Close")
        self.btnClose.clicked.connect(self.close)

        top = QHBoxLayout()
        top.addWidget(QLabel("Collection:"))
        top.addWidget(self.cbCollection)
        top.addStretch()

        orphan_btns = QHBoxLayout()
        orphan_btns.addStretch()
        orphan_btns.addWidget(self.btnDelete)

        missing_btns = QHBoxLayout()
        missing_btns.addStretch()
        missing_btns.addWidget(self.btnRelink)
        missing_btns.addWidget(self.btnForget)

        bottom = QHBoxLayout()
        bottom.addStretch()
        bottom.addWidget(self.btnClose)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.lblOrphans)
        layout.addWidget(self.lwOrphans)
        layout.addLayout(orphan_btns)
        layout.addWidget(self.lblMissing)
        layout.addWidget(self.lwMissing)
        layout.addLayout(missing_btns)
        layout.addLayout(bottom)

        self.reload()

    @property
    def collection(self) -> CollectionFor:
        return self.cbCollection.currentData()  # type: ignore[no-any-return]

    def reload(self) -> None:
        orphans = image_audit.orphan_files(self.collection)
        self.lwOrphans.clear()
        self.lwOrphans.addItems(orphans)
        self.lblOrphans.setText(
            f"Files no item uses ({len(orphans)}). Thumbnails are listed too."
        )
        self.btnDelete.setEnabled(bool(orphans))

        missing = image_audit.missing_images(self.collection)
        self.lwMissing.clear()
        for m in missing:
            side = "front" if m.column == "front_image" else "back"
            item = QListWidgetItem(f"{m.label}  ({side}: {m.file_name})")
            item.setData(_ROLE, m)
            self.lwMissing.addItem(item)
        text = f"Items whose image file is missing ({len(missing)})"
        if missing and len(missing) * 2 > image_audit.reference_count(self.collection):
            # Most files missing usually means Settings points at the wrong
            # Resources folder, not that the pictures are gone.
            text += (
                f" — most images are missing. Check that the Resources folder "
                f"in Settings is right ({image_dir_for(self.collection)})."
            )
        self.lblMissing.setText(text)
        self.lblMissing.setWordWrap(True)
        self.btnRelink.setEnabled(bool(missing))
        self.btnForget.setEnabled(bool(missing))

    def delete_selected(self) -> None:
        names = [i.text() for i in self.lwOrphans.selectedItems()]
        if not names:
            show_message_info("Check Images", "Select the files to delete first.")
            return
        if not show_message_question(
            "Delete files", f"Delete {len(names)} file(s) from disk? This can't be undone."
        ):
            return
        deleted = image_audit.delete_files(self.collection, names)
        show_message_info("Check Images", f"Deleted {deleted} file(s).")
        self.reload()

    def _selected_missing(self) -> image_audit.MissingImage | None:
        item = self.lwMissing.currentItem()
        if item is None:
            show_message_info("Check Images", "Select an item first.")
            return None
        return item.data(_ROLE)  # type: ignore[no-any-return]

    def relink_selected(self) -> None:
        missing = self._selected_missing()
        if missing is None:
            return
        source, _ = QFileDialog.getOpenFileName(
            self,
            f"Image for {missing.label}",
            image_dir_for(self.collection),
            "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif);;All Files (*)",
        )
        if not source or not os.path.isfile(source):
            return
        image_audit.relink(missing, source)
        self._changed()

    def forget_selected(self) -> None:
        missing = self._selected_missing()
        if missing is None:
            return
        if not show_message_question(
            "Remove reference",
            f"Remove the missing {missing.file_name} from {missing.label}?",
        ):
            return
        image_audit.clear_reference(missing)
        self._changed()

    def _changed(self) -> None:
        post_event(f"{self.collection.name}_Item_Changed", "")
        self.reload()
