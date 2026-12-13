from PyQt6 import uic
from PyQt6.QtCore import QDate, QRegularExpression, QSize, Qt, pyqtSlot
from PyQt6.QtGui import QRegularExpressionValidator

from Modules.common import (
    date_to_storage,
    get_continents,
    set_icon,
    get_materials_master_for_collection,
    get_themes,
    set_image_label,
    storage_to_date,
)
from Modules.config import config
from Modules.globals import Action, CollectionFor
from Modules.item_editor import ItemEditor
from Modules.search import Search

# Load the .ui form class so widgets are available as direct attributes
# instead of repeated findChild() lookups.
Ui_PostageItem: type = uic.loadUiType("UI/postage_item.ui")[0]

# N = New Entry - all fields are editable and empty
# D = Duplicate existing - all fields except country are editable and empty.
# Country is same as that of Duplicated record.


class PostageItem(ItemEditor, Ui_PostageItem):
    COLLECTION_FOR = CollectionFor.Postage
    UI_FILE = "UI/postage_item.ui"
    TABLE_NAME = "Postages"

    def __init__(
        self, row: dict | None = None, country: str = "", continent: str = ""
    ):
        super().__init__(row, country, continent)

    def setup(self) -> None:
        self.setupUi(self)

        size = QSize(20, 20)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)

        # Tab1
        self.leCountry.setFocus()
        self.leYear.setValidator(
            QRegularExpressionValidator(QRegularExpression("[0-9]+"))
        )
        self.leDenomination.setValidator(
            QRegularExpressionValidator(QRegularExpression("[0-9.]+"))
        )
        self.cbThemes.currentTextChanged.connect(self.text_changed)

        # Tab2
        self.dePurchaseDate.setDisplayFormat("dd-MM-yyyy")

        # Tab3
        self.gvFrontImage.setFixedSize(
            QSize(self.gvFrontImage.height(), self.gvFrontImage.height())
        )
        self.btnFrontSelectImage.setText(" Select")
        set_icon(self.btnFrontSelectImage, "select")
        self.btnFrontSelectImage.setIconSize(size)
        self.btnFrontSelectImage.clicked.connect(
            self.btn_front_select_image_clicked
        )

        self.btnFrontScan = self.bnFrontScan  # .ui object name is "bnFrontScan"
        self.btnFrontScan.setText(" Scan")
        set_icon(self.btnFrontScan, "scan")
        self.btnFrontScan.setIconSize(size)
        self.btnFrontScan.clicked.connect(self.btn_front_scan_clicked)

        self.btnFrontOpenWith.setText(" View")
        set_icon(self.btnFrontOpenWith, "view_image")
        self.btnFrontOpenWith.setIconSize(size)
        self.btnFrontOpenWith.clicked.connect(self.btn_front_open_with_clicked)

        self.btnFrontClear.setText(" Clear")
        set_icon(self.btnFrontClear, "clear")
        self.btnFrontClear.setIconSize(size)
        self.btnFrontClear.clicked.connect(self.btn_front_clear_clicked)

        # Tab4
        self.gvBackImage.setFixedSize(
            QSize(self.gvBackImage.height(), self.gvBackImage.height())
        )
        self.btnBackSelectImage.setText(" Select")
        set_icon(self.btnBackSelectImage, "select")
        self.btnBackSelectImage.setIconSize(size)
        self.btnBackSelectImage.clicked.connect(
            self.btn_back_select_image_clicked
        )

        self.btnBackScan.setText(" Scan")
        set_icon(self.btnBackScan, "scan")
        self.btnBackScan.setIconSize(size)
        self.btnBackScan.clicked.connect(self.btn_back_scan_clicked)

        self.btnBackOpenWith.setText(" View")
        set_icon(self.btnBackOpenWith, "view_image")
        self.btnBackOpenWith.setIconSize(size)
        self.btnBackOpenWith.clicked.connect(self.btn_back_open_with_clicked)

        self.btnBackClear.setText(" Clear")
        set_icon(self.btnBackClear, "clear")
        self.btnBackClear.setIconSize(size)
        self.btnBackClear.clicked.connect(self.btn_back_clear_clicked)

        # Tab5
        # self.teComments already available

        # Buttons
        self.btnFind.setText(" Find")
        set_icon(self.btnFind, "search")
        self.btnFind.setIconSize(size)
        self.btnFind.clicked.connect(self.btn_find_clicked)

        self.btnNew.setText(" New")
        set_icon(self.btnNew, "new")
        self.btnNew.setIconSize(size)

        self.btnEdit.setText(" Edit")
        set_icon(self.btnEdit, "edit")
        self.btnEdit.setIconSize(size)

        self.btnDup.setText(" Duplicate")
        set_icon(self.btnDup, "duplicate")
        self.btnDup.setIconSize(size)

        self.btnDelete.setText(" Delete")
        set_icon(self.btnDelete, "delete")
        self.btnDelete.setIconSize(size)

        self.btnSave.setText(" Save")
        set_icon(self.btnSave, "save")
        self.btnSave.setIconSize(size)

        self.btnCancel.setText(" Cancel")
        set_icon(self.btnCancel, "restore")
        self.btnCancel.setIconSize(size)

        self.btnClose.setText(" Close")
        set_icon(self.btnClose, "close")
        self.btnClose.setIconSize(size)

        # Wire common buttons via base class
        self._connect_common_buttons()

        themes = get_themes(CollectionFor.Postage)
        self.cbThemes.addItems(themes)

        # load Continents
        self.cbContinent.clear()
        self.cbContinent.addItems(get_continents(CollectionFor.Postage))

        # load Postage Material
        self.cbMaterial.clear()
        self.cbMaterial.addItems(
            get_materials_master_for_collection(CollectionFor.Postage)
        )

        self.make_readonly(True)
        self.set_buttons()

    # ------------------------------------------------------------------
    # Subclass hooks
    # ------------------------------------------------------------------

    def make_readonly(self, what: bool = True) -> None:
        if self.Action != Action.New and self.Action != Action.Duplicate:
            self.leCountry.setReadOnly(what)
            self.cbContinent.setEnabled(not what)
        self.leYear.setReadOnly(what)
        self.leCurrency.setReadOnly(what)
        self.leDenomination.setReadOnly(what)
        self.cbCard.setEnabled(not what)
        self.cbSet.setEnabled(not what)
        self.cbEnvelope.setEnabled(not what)
        self.cbThemes.setEnabled(not what)
        self.leTheme.setReadOnly(what)
        self.sbCount.setReadOnly(what)
        self.lePurchasePrice.setReadOnly(what)
        self.dePurchaseDate.setReadOnly(what)
        self.leCurrentPrice.setReadOnly(what)
        self.leLocation.setReadOnly(what)
        self.cbMaterial.setEnabled(not what)
        self.teComments.setReadOnly(what)
        self.btnFrontClear.setEnabled(not what)
        self.btnFrontScan.setEnabled(not what)
        self.btnFrontSelectImage.setEnabled(not what)
        self.btnBackClear.setEnabled(not what)
        self.btnBackScan.setEnabled(not what)
        self.btnBackSelectImage.setEnabled(not what)

    def load_form(self) -> None:
        self.leCountry.setText(f"{self.row.get('country', '')}")
        self.cbContinent.setCurrentText(f"{self.row.get('continent', '')}")
        self.leYear.setText(f"{self.row.get('year', '')}")
        self.leCurrency.setText(f"{self.row.get('currency', '')}")
        self.leDenomination.setText(f"{self.row.get('denomination', '')}")
        if str(self.row.get('is_card', '')).strip() == "Y":
            self.cbCard.setChecked(True)
        if str(self.row.get('is_env', '')).strip() == "Y":
            self.cbEnvelope.setChecked(True)
        if str(self.row.get('is_set', '')).strip() == "Y":
            self.cbSet.setChecked(True)
        self.leTheme.setText(f"{self.row.get('theme', '')}")
        count_val = self.row.get('count', '')
        try:
            self.sbCount.setValue(int(count_val))
        except (TypeError, ValueError):
            self.sbCount.setValue(1)
        self.dePurchaseDate.setDate(
            storage_to_date(self.row.get('purchase_date', ''))
        )
        self.lePurchasePrice.setText(f"{self.row.get('purchase_price', '')}")
        self.leCurrentPrice.setText(f"{self.row.get('current_price', '')}")
        self.leLocation.setText(f"{self.row.get('location', '')}")
        self.cbMaterial.setCurrentText(f"{self.row.get('material', '')}")
        self.front_image = self.row.get('front_image', '')
        self.prev_front_image = self.row.get('front_image', '')
        self.back_image = self.row.get('back_image', '')
        self.prev_back_image = self.row.get('back_image', '')
        set_image_label(
            self.gvFrontImage, config.POSTAGE_IMAGE_PATH, self.front_image
        )
        set_image_label(
            self.gvBackImage, config.POSTAGE_IMAGE_PATH, self.back_image
        )
        self.teComments.setText(f"{self.row.get('comments', '')}")

    def clear_form(self) -> None:
        if self.Action == Action.New:
            self.leCountry.clear()
            self.leCountry.setReadOnly(False)
            self.cbContinent.setCurrentText(" ")
            self.cbContinent.setEnabled(True)
        else:
            self.leCountry.setReadOnly(True)
            self.cbContinent.setEnabled(False)

        self.leYear.clear()
        self.leCurrency.clear()
        self.leDenomination.clear()
        self.cbCard.setChecked(False)
        self.cbEnvelope.setChecked(False)
        self.cbSet.setChecked(False)
        self.leTheme.setText("")
        self.sbCount.setValue(1)
        self.lePurchasePrice.clear()
        self.dePurchaseDate.setDate(QDate.currentDate())
        self.leCurrentPrice.clear()
        self.leLocation.clear()
        self.cbMaterial.setCurrentText(" ")
        self.teComments.clear()

    def validate_form(self) -> bool:
        self.lblErrMsg.setText("")

        if not self.leCountry.text().strip():
            self.leCountry.setFocus()
            self.lblErrMsg.setText("Country is Required")
            self.widItem.setCurrentIndex(0)
            return False

        if not self.cbContinent.currentText().strip():
            self.cbContinent.setFocus()
            self.lblErrMsg.setText("Continent is Required")
            self.widItem.setCurrentIndex(0)
            return False

        if not self.leYear.text().strip():
            self.leYear.setFocus()
            self.lblErrMsg.setText("Year is Required")
            self.widItem.setCurrentIndex(0)
            return False

        if not self.leCurrency.text().strip():
            self.leCurrency.setFocus()
            self.lblErrMsg.setText("Currency is Required")
            self.widItem.setCurrentIndex(0)
            return False

        if not self.leDenomination.text().strip():
            self.leDenomination.setFocus()
            self.lblErrMsg.setText("Denomination is Required")
            self.widItem.setCurrentIndex(0)
            return False

        return True

    def save_form_fields(self) -> dict:
        pdate = date_to_storage(self.dePurchaseDate.date())
        pprice = self.lePurchasePrice.text()
        pprice = "0" if not pprice else pprice
        cprice = self.leCurrentPrice.text()
        cprice = "0" if not cprice else cprice
        location = self.leLocation.text()
        location = " " if location is None else location
        material = self.cbMaterial.currentText()
        is_card = "Y" if self.cbCard.isChecked() else "N"
        is_env = "Y" if self.cbEnvelope.isChecked() else "N"
        is_set = "Y" if self.cbSet.isChecked() else "N"

        return {
            "country": self.leCountry.text(),
            "continent": self.cbContinent.currentText(),
            "year": self.leYear.text() or "0",
            "currency": self.leCurrency.text(),
            "denomination": self.leDenomination.text(),
            "is_card": is_card,
            "is_env": is_env,
            "is_set": is_set,
            "theme": self.leTheme.text(),
            "count": self.sbCount.text(),
            "purchase_date": pdate,
            "purchase_price": pprice,
            "current_price": cprice,
            "location": location,
            "material": material,
            "front_image": self.front_image,
            "back_image": self.back_image,
            "comments": self.teComments.toPlainText(),
        }

    def focus_primary_field(self) -> None:
        self.leCountry.setFocus()

    def focus_year_field(self) -> None:
        self.leYear.setFocus()

    def set_country_value(self, value: str) -> None:
        self.leCountry.setText(value)

    def set_continent_value(self, value: str) -> None:
        self.cbContinent.setCurrentText(value)

    def get_country_text(self) -> str:
        return self.leCountry.text()  # type: ignore[no-any-return]

    # ------------------------------------------------------------------
    # Collection-specific CRUD
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # Collection-specific handlers
    # ------------------------------------------------------------------

    @pyqtSlot()
    def text_changed(self) -> None:
        cbtxt = self.cbThemes.currentText()
        letxt = self.leTheme.text().strip()
        if not letxt:
            letxt = cbtxt
        if cbtxt.strip() not in letxt.strip():
            letxt = letxt.strip() + ";" + cbtxt.strip()
        self.leTheme.setText(letxt)

    @pyqtSlot()
    def btn_find_clicked(self) -> None:
        searchList = [
            self.leCountry.text(),
            self.leYear.text(),
            self.leCurrency.text(),
            self.leDenomination.text(),
        ]
        Search(CollectionFor.Postage, searchList).exec()

    @pyqtSlot()
    def btn_front_scan_clicked(self) -> None:
        # Scanner not yet wired (see P4-3)
        pass

    @pyqtSlot()
    def btn_back_scan_clicked(self) -> None:
        # Scanner not yet wired (see P4-3)
        pass
