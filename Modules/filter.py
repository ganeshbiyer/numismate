from typing import Any

from PyQt6 import uic
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QCheckBox, QComboBox, QDialog, QLineEdit, QPushButton

from Modules.common import get_albums, get_grades, get_materials, get_themes, set_icon
from Modules.globals import CollectionFor


class Filter(QDialog):
    collectionFor: CollectionFor
    filter: str
    theme: str
    dbName: str
    params: tuple[Any, ...] = ()

    def __init__(
        self,
        collectionFor: CollectionFor,
        filter: str = "",
        params: tuple[Any, ...] = (),
        state: dict[str, Any] | None = None,
    ):
        """``filter``/``params``/``state`` are the filter currently applied:
        the dialog opens showing ``state``, and Close keeps all three."""
        super().__init__()
        self.collectionFor = collectionFor
        self.filter = filter
        self.params = tuple(params)
        self.state: dict[str, Any] = dict(state or {})
        self.setup()
        if self.state:
            self.set_state(self.state)

    def setup(self) -> None:
        uic.loadUi("UI/filter.ui", self)

        size = QSize(20, 20)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)

        self.cbMaterial = self.findChild(QComboBox, "cbMaterial")
        assert self.cbMaterial is not None
        self.cbOperator = self.findChild(QComboBox, "cbOperator")
        assert self.cbOperator is not None
        self.leYear = self.findChild(QLineEdit, "leYear")
        assert self.leYear is not None
        self.cbThemes = self.findChild(QComboBox, "cbThemes")
        assert self.cbThemes is not None
        self.cbThemes.currentTextChanged.connect(self.text_changed)
        self.leTheme = self.findChild(QLineEdit, "leTheme")
        assert self.leTheme is not None
        self.cbGrade = self.findChild(QComboBox, "cbGrade")
        assert self.cbGrade is not None
        self.cbLocation = self.findChild(QComboBox, "cbLocation")
        assert self.cbLocation is not None
        self.cbxDuplicates = self.findChild(QCheckBox, "cbxDuplicates")
        assert self.cbxDuplicates is not None
        self.cbxGift = self.findChild(QCheckBox, "cbxGift")
        assert self.cbxGift is not None
        self.cbxRolls = self.findChild(QCheckBox, "cbxRolls")
        assert self.cbxRolls is not None
        self.cbxComm = self.findChild(QCheckBox, "cbxComm")
        assert self.cbxComm is not None

        self.btnOk = self.findChild(QPushButton, "btnOk")
        assert self.btnOk is not None
        self.btnOk.clicked.connect(self.btnOk_clicked)
        set_icon(self.btnOk, "okay")
        self.btnOk.setIconSize(size)

        self.btnClose = self.findChild(QPushButton, "btnClose")
        assert self.btnClose is not None
        self.btnClose.clicked.connect(self.btnClose_clicked)
        set_icon(self.btnClose, "close")
        self.btnClose.setIconSize(size)

        self.cbMaterial.addItems(get_materials(self.collectionFor))
        self.cbOperator.addItems(["=", ">", "<", ">=", "<=", "!="])
        themes = get_themes(self.collectionFor)
        self.cbThemes.addItems(themes)
        self.cbGrade.addItems(get_grades())
        self.cbLocation.addItems(get_albums(self.collectionFor))


    def refresh(self) -> None:
        assert self.cbMaterial is not None
        assert self.cbOperator is not None
        assert self.cbThemes is not None
        assert self.cbGrade is not None
        assert self.cbLocation is not None
        self.cbMaterial.clear()
        self.cbMaterial.addItems(get_materials(self.collectionFor))
        self.cbOperator.clear()
        self.cbOperator.addItems(["=", ">", "<", ">=", "<=", "!="])
        self.cbThemes.clear()
        self.cbThemes.addItems(get_themes(self.collectionFor))
        self.cbGrade.clear()
        self.cbGrade.addItems(get_grades())
        self.cbLocation.clear()
        self.cbLocation.addItems(get_albums(self.collectionFor))

    def get_state(self) -> dict[str, Any]:
        """What is set in the dialog, so it can be shown again next time."""
        assert self.cbMaterial is not None and self.cbOperator is not None
        assert self.leYear is not None and self.leTheme is not None
        assert self.cbGrade is not None and self.cbLocation is not None
        assert self.cbxDuplicates is not None and self.cbxGift is not None
        assert self.cbxRolls is not None and self.cbxComm is not None
        return {
            "material": self.cbMaterial.currentText(),
            "operator": self.cbOperator.currentText(),
            "year": self.leYear.text(),
            "theme": self.leTheme.text(),
            "grade": self.cbGrade.currentText(),
            "location": self.cbLocation.currentText(),
            "duplicates": self.cbxDuplicates.isChecked(),
            "gift": self.cbxGift.isChecked(),
            "rolls": self.cbxRolls.isChecked(),
            "commemorative": self.cbxComm.isChecked(),
        }

    def set_state(self, state: dict[str, Any]) -> None:
        """Show a saved filter. A value no longer in a list (e.g. a material
        that was deleted) leaves that list at its first entry."""
        assert self.cbMaterial is not None and self.cbOperator is not None
        assert self.leYear is not None and self.leTheme is not None
        assert self.cbGrade is not None and self.cbLocation is not None
        assert self.cbThemes is not None
        assert self.cbxDuplicates is not None and self.cbxGift is not None
        assert self.cbxRolls is not None and self.cbxComm is not None

        def pick(combo: QComboBox, text: Any) -> None:
            index = combo.findText(str(text or ""))
            if index >= 0:
                combo.setCurrentIndex(index)

        pick(self.cbMaterial, state.get("material"))
        pick(self.cbOperator, state.get("operator"))
        pick(self.cbGrade, state.get("grade"))
        pick(self.cbLocation, state.get("location"))
        self.leYear.setText(str(state.get("year", "")))
        # Set the theme text directly: picking in cbThemes appends to it.
        self.leTheme.setText(str(state.get("theme", "")))
        self.cbxDuplicates.setChecked(bool(state.get("duplicates")))
        self.cbxGift.setChecked(bool(state.get("gift")))
        self.cbxRolls.setChecked(bool(state.get("rolls")))
        self.cbxComm.setChecked(bool(state.get("commemorative")))

    def text_changed(self) -> None:
        assert self.cbThemes is not None
        assert self.leTheme is not None
        cbtxt = self.cbThemes.currentText()
        letxt = self.leTheme.text().strip()
        if not letxt:
            letxt = cbtxt
        if cbtxt.strip() not in letxt.strip():
            letxt = letxt.strip() + ";" + cbtxt.strip()
        self.leTheme.setText(letxt)

    def btnOk_clicked(self) -> None:
        assert self.cbMaterial is not None
        assert self.cbOperator is not None
        assert self.leYear is not None
        assert self.leTheme is not None
        assert self.cbGrade is not None
        assert self.cbLocation is not None
        assert self.cbxDuplicates is not None
        assert self.cbxGift is not None
        assert self.cbxRolls is not None
        assert self.cbxComm is not None
        mt = self.cbMaterial.currentText()
        op = self.cbOperator.currentText()
        yr = self.leYear.text()
        th = self.leTheme.text()
        gr = self.cbGrade.currentText()
        lo = self.cbLocation.currentText()
        du = "Y" if self.cbxDuplicates.isChecked() else "N"
        gf = "Y" if self.cbxGift.isChecked() else "N"
        rl = "Y" if self.cbxRolls.isChecked() else "N"
        cm = "Y" if self.cbxComm.isChecked() else "N"

        wh = list()
        params = list()
        if mt.strip() != '-':
            wh.append("material = ?")
            params.append(mt)
        if yr:
            wh.append(f"year {op} ?")
            params.append(yr)
        if th.strip() != '-':
            themes = th.split(";")
            if len(themes) == 1:
                wh.append("theme like ?")
                params.append(f"%{themes[0]}%")
            else:
                parts = list()
                for t in themes:
                    parts.append("theme like ?")
                    params.append(f"%{t}%")
                wh.append("(" + " or ".join(parts) + ")")
        if gr.strip() != '-':
            wh.append("grade = ?")
            params.append(gr)
        if lo.strip() != '-':
           wh.append("location = ?")
           params.append(lo)
        if du == "Y":
            wh.append("count > 1")
        if gf == "Y":
            wh.append("gift = ?")
            params.append("Y")
        if rl == "Y":
            wh.append("rolls = ?")
            params.append("Y")
        if cm == "Y":
            wh.append("commer = ?")
            params.append("Y")

        self.filter = ""
        for w in wh:
            if not self.filter:
                self.filter = w
            else:
                self.filter = self.filter + " and " + w
        self.params = tuple(params)
        self.state = self.get_state()
        self.accept()

    def btnClose_clicked(self) -> None:
        # Close changes nothing: the filter that was applied stays applied.
        self.reject()

    def getFilter(self) -> str:
        return self.filter

    def getFilterParams(self) -> tuple:
        return self.params

    def getState(self) -> dict[str, Any]:
        return self.state
