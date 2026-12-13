from PyQt6 import uic
from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QToolButton,
)

from Modules.common import (
    set_icon,
    show_message_info,
)
from Modules.config import config
from Modules.globals import FontSizes
from Modules.logger import logger


class Setting(QDialog):
    def __init__(self, first_run: bool = False) -> None:
        super().__init__()
        # On first run the database is created right after this dialog
        # closes, using the values saved here, so no restart is needed.
        self.first_run = first_run
        self.setup()

    def setup(self) -> None:
        uic.loadUi("UI/setting.ui", self)

        size: QSize = QSize(20, 20)

        self.leDbName = self.findChild(QLineEdit, "leDbName")
        self.leDbPath = self.findChild(QLineEdit, "leDbPath")
        self.btnDbPath = self.findChild(QToolButton, "btnDbPath")
        self.leResourcePath = self.findChild(QLineEdit, "leResourcePath")
        self.btnResourcePath = self.findChild(QToolButton, "btnResourcePath")
        self.rb10 = self.findChild(QRadioButton, "rb10")
        self.rb11 = self.findChild(QRadioButton, "rb11")
        self.rb12 = self.findChild(QRadioButton, "rb12")
        self.rb13 = self.findChild(QRadioButton, "rb13")

        self.btnLoad = self.findChild(QPushButton, "btnLoad")
        assert self.btnLoad is not None
        self.btnLoad.setIconSize(size)
        set_icon(self.btnLoad, "load")
        self.btnSave = self.findChild(QPushButton, "btnSave")
        assert self.btnSave is not None
        self.btnSave.setIconSize(size)
        set_icon(self.btnSave, "save")
        self.btnClose = self.findChild(QPushButton, "btnClose")
        assert self.btnClose is not None
        self.btnClose.setIconSize(size)
        set_icon(self.btnClose, "close")

        self.lblError = self.findChild(QLabel, "lblError")
        assert self.lblError is not None

        self.btnDbPath = self.findChild(QToolButton, "btnDbPath")
        assert self.btnDbPath is not None
        self.btnResourcePath = self.findChild(QToolButton, "btnResourcePath")
        assert self.btnResourcePath is not None
        self.btnDbPath.clicked.connect(lambda: self.getPath("DB"))
        self.btnResourcePath.clicked.connect(lambda: self.getPath("RESOURCE"))
        self.btnLoad.clicked.connect(self.btnLoad_clicked)
        self.btnSave.clicked.connect(self.btnSave_clicked)
        self.btnClose.clicked.connect(self.btnClose_clicked)

        self.btnLoad_clicked()

    def btnLoad_clicked(self) -> None:
        assert self.leDbName is not None
        assert self.leDbPath is not None
        assert self.leResourcePath is not None
        assert self.rb10 is not None
        assert self.rb11 is not None
        assert self.rb12 is not None
        assert self.rb13 is not None
        self.leDbName.setText(config.DB_NAME)
        self.leDbPath.setText(config.DB_PATH)
        self.leResourcePath.setText(config.RES_PATH)
        if config.FONT_SIZE == FontSizes.Size_10:
            self.rb10.setChecked(True)
        elif config.FONT_SIZE == FontSizes.Size_11:
            self.rb11.setChecked(True)
        elif config.FONT_SIZE == FontSizes.Size_12:
            self.rb12.setChecked(True)
        elif config.FONT_SIZE == FontSizes.Size_13:
            self.rb13.setChecked(True)

    def validate_form(self) -> bool:
        assert self.lblError is not None
        assert self.leDbName is not None
        self.lblError.setText("")
        if not self.leDbName.text():
            self.lblError.setText("Database Name required.")
            self.leDbName.setFocus()
            return False

        return True

    def btnSave_clicked(self) -> None:
        if not self.validate_form():
            return

        assert self.leDbName is not None
        assert self.leDbPath is not None
        assert self.leResourcePath is not None
        assert self.rb10 is not None
        assert self.rb11 is not None
        assert self.rb12 is not None
        assert self.rb13 is not None
        # Persist through the validated pydantic config.
        config.DB_NAME = self.leDbName.text()
        config.DB_PATH = self.leDbPath.text()
        config.RES_PATH = self.leResourcePath.text()
        if self.rb10.isChecked():
            config.FONT_SIZE = FontSizes.Size_10
        elif self.rb11.isChecked():
            config.FONT_SIZE = FontSizes.Size_11
        elif self.rb12.isChecked():
            config.FONT_SIZE = FontSizes.Size_12
        elif self.rb13.isChecked():
            config.FONT_SIZE = FontSizes.Size_13

        config.save()

        if self.first_run:
            self.accept()
            return

        show_message_info(
            "Settings Saved",
            "The settings have been saved.\n\n"
            "Please restart the application, for the settings to take effect",
        )

    def btnClose_clicked(self) -> None:
        self.close()

    def getPath(self, what: str) -> str | None:
        assert self.leDbPath is not None
        assert self.leResourcePath is not None
        if what == "DB":
            folderName = self.selectFolder(getFile=False)
            if folderName:
                self.leDbPath.setText(folderName)
        if what == "RESOURCE":
            folderName = self.selectFolder(getFile=False)
            if folderName:
                self.leResourcePath.setText(folderName)
        return None

    def selectFolder(self, getFile: bool = True) -> str | None:
        from pathlib import Path

        home_dir = str(Path.home())
        if getFile:
            folderName = QFileDialog.getOpenFileName(self, "Select file", home_dir)[0]
        else:
            folderName = QFileDialog.getExistingDirectory(
                self, "Select folder", home_dir
            )
            logger.debug("Selected folder: %s", folderName)

        if folderName:
            return folderName
        return None
