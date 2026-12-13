from PyQt6 import uic
from PyQt6.QtCore import QDate, QRegularExpression, QSize, Qt, pyqtSlot
from PyQt6.QtGui import QRegularExpressionValidator

from Modules.common import (
    add_grade,
    add_material,
    date_to_storage,
    get_continents,
    get_grades_master_for_collection,
    get_themes,
    set_icon,
    get_materials_master_for_collection,
    set_image_label,
    storage_to_date,
)
from Modules.config import config
from Modules.globals import Action, CollectionFor
from Modules.search import Search
from Modules.item_editor import ItemEditor

# Load the .ui form class so widgets are available as direct attributes
# instead of repeated findChild() lookups.
Ui_CurrencyItem: type = uic.loadUiType("UI/currency_item.ui")[0]

# N = New Entry - all fields are editable and empty
# D = Duplicate existing - all fields except country are editable and empty.
# Country is same as that of Duplicated record.


class CurrencyItem(ItemEditor, Ui_CurrencyItem):
    COLLECTION_FOR = CollectionFor.Currency
    UI_FILE = "UI/currency_item.ui"
    TABLE_NAME = "Currencies"

    def __init__(
        self, row: dict | None = None, country: str = "", continent: str = ""
    ):
        super().__init__(row, country, continent)

    def setup(self) -> None:
        self.setupUi(self)

        size: QSize = QSize(20, 20)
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

        # Wire common buttons via base class; btnFind is currency-specific
        self._connect_common_buttons()

        # Load Grades
        self.cbGrade.clear()
        self.cbGrade.addItems(
            get_grades_master_for_collection(CollectionFor.Currency)
        )

        # Load Themes
        self.cbThemes.clear()
        self.cbThemes.addItems(get_themes(CollectionFor.Currency))

        # Load Continents
        self.cbContinent.clear()
        self.cbContinent.addItems(get_continents(CollectionFor.Currency))

        # Load Currency Material
        self.cbMaterial.clear()
        self.cbMaterial.addItems(
            get_materials_master_for_collection(CollectionFor.Currency)
        )

        # Wire up auto-save for new Grade / Material entries typed into
        # the editable combo boxes.
        self.cbGrade.lineEdit().editingFinished.connect(
            self._on_grade_editing_finished
        )
        self.cbMaterial.lineEdit().editingFinished.connect(
            self._on_material_editing_finished
        )

        self.make_readonly(True)
        self.set_buttons()

    def _on_grade_editing_finished(self) -> None:
        """Auto-save a new grade typed into the editable combo box."""
        text = self.cbGrade.currentText().strip()
        if not text:
            return
        # Skip if already in the list
        existing = [
            self.cbGrade.itemText(i) for i in range(self.cbGrade.count())
        ]
        if text in existing:
            return

        if add_grade(grade=text, desc=text, collection="Currency"):
            self.cbGrade.addItem(text)
            self.cbGrade.setCurrentText(text)

    def _on_material_editing_finished(self) -> None:
        """Auto-save a new material typed into the editable combo box."""
        text = self.cbMaterial.currentText().strip()
        if not text:
            return
        # Skip if already in the list
        existing = [
            self.cbMaterial.itemText(i) for i in range(self.cbMaterial.count())
        ]
        if text in existing:
            return

        if add_material(text, collection="Currency"):
            self.cbMaterial.addItem(text)
            self.cbMaterial.setCurrentText(text)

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
        self.leIssueAuth.setReadOnly(what)
        self.leSignature.setReadOnly(what)
        self.lePlateNo.setReadOnly(what)
        self.leSeries.setReadOnly(what)
        self.leFront.setReadOnly(what)
        self.leBack.setReadOnly(what)
        self.cbCmmr.setEnabled(not what)
        self.leCatalogNo.setReadOnly(what)
        self.cbSet.setEnabled(not what)
        self.cbRolls.setEnabled(not what)
        self.cbGrade.setEnabled(not what)
        self.cbThemes.setEnabled(not what)
        self.leTheme.setReadOnly(what)
        self.sbCount.setReadOnly(what)
        self.lePurchasePrice.setReadOnly(what)
        self.dePurchaseDate.setReadOnly(what)
        self.leCurrentPrice.setReadOnly(what)
        self.leLocation.setReadOnly(what)
        self.leSubLocation.setReadOnly(what)
        self.cbMaterial.setEnabled(not what)
        self.cbGift.setEnabled(not what)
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
        self.leTheme.setText(f"{self.row.get('theme', '')}")

        self.leCatalogNo.setText(f"{self.row.get('catalog_no', '')}")
        self.leIssueAuth.setText(f"{self.row.get('issue_auth', '')}")
        self.leSignature.setText(f"{self.row.get('signature', '')}")
        self.lePlateNo.setText(f"{self.row.get('plate_number', '')}")
        self.leSeries.setText(f"{self.row.get('series_number', '')}")
        self.leFront.setText(f"{self.row.get('front', '')}")
        self.leBack.setText(f"{self.row.get('back', '')}")

        if self.row.get('commer', '') == "Y":
            self.cbCmmr.setChecked(True)

        if self.row.get('is_set', '') == "Y":
            self.cbSet.setChecked(True)

        if self.row.get('rolls', '') == "Y":
            self.cbRolls.setChecked(True)

        if self.row.get('gift', '') == "Y":
            self.cbGift.setChecked(True)

        count_val = self.row.get('count', '')
        try:
            self.sbCount.setValue(int(count_val))
        except (TypeError, ValueError):
            self.sbCount.setValue(1)
        self.cbGrade.setCurrentText(f"{self.row.get('grade', '')}")
        self.dePurchaseDate.setDate(
            storage_to_date(self.row.get('purchase_date', ''))
        )
        self.lePurchasePrice.setText(f"{self.row.get('purchase_price', '')}")
        self.leCurrentPrice.setText(f"{self.row.get('current_price', '')}")
        self.leLocation.setText(f"{self.row.get('location', '')}")
        self.leSubLocation.setText(f"{self.row.get('sub_location', '')}")
        self.cbMaterial.setCurrentText(f"{self.row.get('material', '')}")
        self.front_image = self.row.get('front_image', '')
        self.prev_front_image = self.row.get('front_image', '')
        self.back_image = self.row.get('back_image', '')
        self.prev_back_image = self.row.get('back_image', '')
        set_image_label(
            self.gvFrontImage, config.CURRENCY_IMAGE_PATH, self.front_image
        )
        set_image_label(
            self.gvBackImage, config.CURRENCY_IMAGE_PATH, self.back_image
        )
        self.teComments.setText(f"{self.row.get('comments', '')}")
        self.lblNotes.setText(f"{self.row.get('comments', '')}")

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
        self.leCatalogNo.clear()
        self.leIssueAuth.clear()
        self.leSignature.clear()
        self.lePlateNo.clear()
        self.leSeries.clear()
        self.leFront.clear()
        self.leBack.clear()
        self.cbSet.setChecked(False)
        self.cbRolls.setChecked(False)
        self.cbCmmr.setChecked(False)
        self.cbGrade.setCurrentText("")
        self.leTheme.setText("")
        self.sbCount.setValue(1)
        self.lePurchasePrice.clear()
        self.dePurchaseDate.setDate(QDate.currentDate())
        self.leCurrentPrice.clear()
        self.leLocation.clear()
        self.leSubLocation.clear()
        self.cbMaterial.setCurrentText(" ")
        self.cbGift.setChecked(False)
        self.teComments.clear()

    @pyqtSlot()
    def text_changed(self) -> None:
        cbtxt = self.cbThemes.currentText()
        letxt = self.leTheme.text().strip()
        if not letxt:
            letxt = cbtxt
        if cbtxt.strip() not in letxt.strip():
            letxt = letxt.strip() + ";" + cbtxt.strip()
        self.leTheme.setText(letxt)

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
        pprice = self.lePurchasePrice.text().strip()
        pprice = "0" if not pprice else pprice
        cprice = self.leCurrentPrice.text().strip()
        cprice = "0" if not cprice else cprice
        location = self.leLocation.text().strip()
        sub_location = self.leSubLocation.text().strip()
        material = self.cbMaterial.currentText().strip()
        location = location or " "
        sub_location = sub_location or " "
        is_gift = "Y" if self.cbGift.isChecked() else "N"
        front_image = self.front_image.strip() if self.front_image else ""
        back_image = self.back_image.strip() if self.back_image else ""
        comment = self.teComments.toPlainText().strip()

        return {
            "country": self.leCountry.text().strip(),
            "continent": self.cbContinent.currentText().strip(),
            "year": self.leYear.text().strip() or "0",
            "currency": self.leCurrency.text().strip(),
            "denomination": self.leDenomination.text().strip(),
            "issue_auth": self.leIssueAuth.text().strip(),
            "signature": self.leSignature.text().strip(),
            "plate_number": self.lePlateNo.text().strip(),
            "series_number": self.leSeries.text().strip(),
            "front": self.leFront.text().strip(),
            "back": self.leBack.text().strip(),
            "commer": "Y" if self.cbCmmr.isChecked() else "N",
            "catalog_no": self.leCatalogNo.text().strip(),
            "is_set": "Y" if self.cbSet.isChecked() else "N",
            "rolls": "Y" if self.cbRolls.isChecked() else "N",
            "grade": self.cbGrade.currentText().strip(),
            "theme": self.leTheme.text().strip(),
            "count": self.sbCount.text().strip(),
            "purchase_date": pdate,
            "purchase_price": pprice,
            "current_price": cprice,
            "location": location,
            "sub_location": sub_location,
            "material": material,
            "gift": is_gift,
            "front_image": front_image,
            "back_image": back_image,
            "comments": comment,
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
    def btn_find_clicked(self) -> None:
        # Find used to do nothing for currencies.
        Search(
            CollectionFor.Currency,
            [
                self.leCountry.text(),
                self.leYear.text(),
                self.leDenomination.text(),
                self.leCurrency.text(),
            ],
        ).exec()

    @pyqtSlot()
    def btn_front_scan_clicked(self) -> None:
        # Scanner not yet wired (see P4-3)
        pass

    @pyqtSlot()
    def btn_back_scan_clicked(self) -> None:
        # Scanner not yet wired (see P4-3)
        pass
