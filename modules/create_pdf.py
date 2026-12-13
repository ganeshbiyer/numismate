import os
import tempfile
from typing import cast

from fpdf import FPDF
from PyQt6 import uic
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QToolButton,
)

from modules.common import (
    get_continents,
    get_countries,
    set_icon,
    get_materials,
    get_themes,
    show_message_info,
)
from modules.config import config
from modules.thumbnails import pdf_image
from modules.globals import CollectionFor, image_dir_for
from modules.pdf_layout import (
    PDF_SPECS,
    PdfSpec,
    build_filter,
    detail_lines,
    needs_new_page,
    pages_needed,
    pdf_text,
)
from modules.repository import Repository


class CreatePDF(QDialog):
    leSaveFile: QLineEdit
    btnSaveFile: QToolButton
    cbContinents: QComboBox
    cbCountries: QComboBox
    cbThemes: QComboBox
    cbMaterials: QComboBox
    sbSize: QSpinBox
    lbMessage: QLabel
    btnSave: QPushButton
    btnClose: QPushButton
    pbProgress: QProgressBar

    Pdf: FPDF

    country: str = ""
    continent: str = ""
    theme: str = ""
    material: str = ""
    singleCountry: str = ""
    sqlWhere: str = ""
    sqlParams: tuple = ()
    PageW: int = 0
    PageH: int = 0
    Spacing: int = 0
    NumberOfPages: int = 0
    PageNo: int = 0
    ItemsPerPage: int = 0
    numRec: int = 0
    counter: int = 0
    actualPage: int = 0

    def __init__(
        self,
        orientation: str = "P",
        unit: str = "mm",
        size: str = "A4",
        collectionFor: CollectionFor = CollectionFor.Currency,
    ) -> None:
        super().__init__()
        self.Pdf = FPDF(orientation=orientation, unit=unit, format=size)
        self.collectionFor = collectionFor
        self.PageW = 210
        self.PageH = 297
        self.Spacing = 5
        self.NumberOfPages = 0
        self.PageNo = 0
        self.ItemsPerPage = 6
        self.numRec = 0
        self.counter = 0
        self.singleCountry = ""
        self.actualPage = 0
        self.sqlWhere = ""
        self.setup()

    def setup(self) -> None:
        uic.loadUi("ui/save_pdf.ui", self)

        size = QSize(20, 20)

        self.setWindowTitle("Save PDF file")
        self.setWindowModality(Qt.WindowModality.ApplicationModal)

        self.leSaveFile = cast(
            QLineEdit, self.findChild(QLineEdit, "leSaveFile")
        )
        self.btnSaveFile = cast(
            QToolButton, self.findChild(QToolButton, "btnSaveFile")
        )
        self.btnSaveFile.clicked.connect(self.btnSaveFile_clicked)

        self.cbContinents = cast(
            QComboBox, self.findChild(QComboBox, "cbContinents")
        )
        self.cbContinents.currentTextChanged.connect(self.cbContinents_changed)
        self.cbCountries = cast(
            QComboBox, self.findChild(QComboBox, "cbCountries")
        )
        self.cbCountries.currentTextChanged.connect(self.cbCountries_changed)
        self.cbThemes = cast(QComboBox, self.findChild(QComboBox, "cbThemes"))
        self.cbMaterials = cast(
            QComboBox, self.findChild(QComboBox, "cbMaterials")
        )
        self.sbSize = cast(QSpinBox, self.findChild(QSpinBox, "sbSize"))

        self.lbMessage = cast(QLabel, self.findChild(QLabel, "lbMessage"))

        self.btnSave = cast(QPushButton, self.findChild(QPushButton, "btnSave"))
        set_icon(self.btnSave, "save")
        self.btnSave.setIconSize(size)
        self.btnSave.clicked.connect(self.btnSave_clicked)

        self.btnClose = cast(QPushButton, self.findChild(QPushButton, "btnClose"))
        set_icon(self.btnClose, "close")
        self.btnClose.setIconSize(size)
        self.btnClose.clicked.connect(self.btnClose_clicked)

        lst = list([""])
        lst.extend(get_continents(self.collectionFor))
        self.cbContinents.clear()
        self.cbContinents.addItems(lst)

        lst = list([""])
        lst.extend(get_countries(self.collectionFor))
        self.cbCountries.clear()
        self.cbCountries.addItems(lst)

        lst = list([""])
        lst.extend(get_materials(self.collectionFor))
        self.cbMaterials.clear()
        self.cbMaterials.addItems(lst)

        lst = list([""])
        lst.extend(get_themes(self.collectionFor))
        self.cbThemes.clear()
        self.cbThemes.addItems(lst)

    def btnSaveFile_clicked(self) -> None:
        fileName = self.save_file("Save File", filter="*.pdf")
        if fileName:
            if ".pdf" not in fileName:
                fileName = fileName.strip() + ".pdf"
            self.leSaveFile.setText(fileName)

    def btnSave_clicked(self) -> None:
        self.country = self.cbCountries.currentText()
        self.continent = self.cbContinents.currentText()
        self.theme = self.cbThemes.currentText()
        self.material = self.cbMaterials.currentText()

        self.create()
        self.close()

    def btnClose_clicked(self) -> None:
        self.close()

    def cbContinents_changed(self) -> None:
        self.cbCountries.clear()
        self.cbMaterials.clear()
        self.cbThemes.clear()

        if self.cbContinents.currentText():
            lst = list([""])
            lst.extend(
                get_countries(
                    self.collectionFor, continent=self.cbContinents.currentText()
                )
            )
            self.cbCountries.addItems(lst)
            lst = list([""])
            lst.extend(
                get_materials(
                    self.collectionFor, continent=self.cbContinents.currentText()
                )
            )
            self.cbMaterials.addItems(lst)
            lst = list([""])
            lst.extend(
                get_themes(
                    self.collectionFor, continent=self.cbContinents.currentText()
                )
            )
            self.cbThemes.addItems(lst)
        else:
            lst = list([""])
            lst.extend(get_countries(self.collectionFor))
            self.cbCountries.addItems(lst)
            lst = list([""])
            lst.extend(get_materials(self.collectionFor))
            self.cbMaterials.addItems(lst)
            lst = list([""])
            lst.extend(get_themes(self.collectionFor))
            self.cbThemes.addItems(lst)

    def cbCountries_changed(self) -> None:
        self.cbMaterials.clear()
        self.cbThemes.clear()

        if self.cbCountries.currentText():
            lst = list([""])
            lst.extend(
                get_materials(
                    self.collectionFor, country=self.cbCountries.currentText()
                )
            )
            self.cbMaterials.addItems(lst)
            lst = list([""])
            lst.extend(
                get_themes(self.collectionFor, country=self.cbCountries.currentText())
            )
            self.cbThemes.addItems(lst)
        else:
            lst = list([""])
            lst.extend(get_materials(self.collectionFor))
            self.cbMaterials.addItems(lst)
            lst = list([""])
            lst.extend(get_themes(self.collectionFor))
            self.cbThemes.addItems(lst)

    def box(self, lineWidth: float, startX: float, startY: float, endX: float, endY: float) -> None:
        self.Pdf.set_line_width(lineWidth)
        self.Pdf.line(startX, startY, endX, startY)
        self.Pdf.line(startX, endY, endX, endY)
        self.Pdf.line(startX, startY, startX, endY)
        self.Pdf.line(endX, startY, endX, endY)

    @property
    def kind(self) -> str:
        return self.collectionFor.name

    @property
    def spec(self) -> PdfSpec:
        return PDF_SPECS[self.kind]

    def create(self) -> None:  # type: ignore[override]
        if self.kind not in PDF_SPECS:
            return
        fileName = self.leSaveFile.text().strip()
        if not fileName:
            show_message_info("Information", "Please choose where to save the PDF.")
            return

        if not self.items_to_pdf():
            return
        self.lbMessage.setText("Saving PDF ....")
        self.Pdf.output(fileName)
        self.lbMessage.setText("Saved PDF ....")
        show_message_info("Information", "PDF Generated")

    def items_to_pdf(self) -> bool:
        """Lay out all matching items. Returns False if nothing matched."""
        self.sqlWhere, self.sqlParams = build_filter(
            continent=self.continent,
            country=self.singleCountry or self.country,
            theme=self.theme,
            material=self.material,
        )
        where_sql = f" WHERE {self.sqlWhere}" if self.sqlWhere else ""
        repo = Repository()
        self.numRec = repo._query(
            f'SELECT COUNT(*) FROM "{self.spec.table}"{where_sql}', self.sqlParams
        )[0][0]

        if self.numRec == 0:
            show_message_info(
                "Information", f"No {self.spec.noun} match the selected filters."
            )
            return False

        self.lbMessage.setText("Creating PDF ....")

        countries = get_countries(
            self.collectionFor,
            where=self.sqlWhere,
            orderBy="continent,country",
            params=self.sqlParams,
        )

        self.counter = 0
        self.pbProgress.setMinimum(0)
        self.pbProgress.setMaximum(self.numRec)

        for country in countries:
            self.PageNo = 0
            self.process_country(country)
        return True

    # Kept for callers of the old names.
    def currencies_to_pdf(self) -> bool:
        return self.items_to_pdf()

    def coins_to_pdf(self) -> bool:
        return self.items_to_pdf()

    def postages_to_pdf(self) -> bool:
        return self.items_to_pdf()

    def page_header(self) -> None:
        self.Pdf.add_page()
        self.PageNo = self.PageNo + 1
        self.actualPage += 1
        # Every cell gets an explicit height so its text sits above the rule.
        self.Pdf.set_xy(10, 7)
        self.Pdf.set_font("Helvetica", "", 10)
        self.Pdf.cell(text=f"{self.actualPage}", w=0, h=7)
        self.Pdf.set_xy(10, 7)
        self.Pdf.set_font("Helvetica", "B", 14)
        self.Pdf.cell(text=self.spec.title, w=self.PageW - 20, h=7, align="C")
        self.Pdf.set_xy(185, 7)
        self.Pdf.set_font("Helvetica", "", 10)
        self.Pdf.cell(text=f"{self.PageNo}/{self.NumberOfPages}", w=20, h=7, align="R")
        self.Pdf.line(5, 15, 205, 15)

    def country_title(self, country: str, continent: str) -> None:
        ctry = country.replace(" ", "_")
        flag = os.path.join(config.SMALL_FLAG_PATH, ctry.strip() + ".jpg")
        if os.path.exists(flag):
            self.Pdf.image(flag, x=7, y=16.5, h=12, w=18)
        self.Pdf.set_xy(27, 16.5)
        self.Pdf.set_font("Helvetica", "B", 14)
        self.Pdf.cell(text=pdf_text(country).upper(), w=0, h=7)
        self.Pdf.set_xy(27, 23.5)
        self.Pdf.set_font("Helvetica", "B", 12)
        self.Pdf.cell(text=f"({pdf_text(continent)})", w=0, h=5.5)
        self.Pdf.line(5, 30, 205, 30)

    # Old names
    currencies_header = page_header
    currencies_title = country_title

    def _draw_image(self, image_name: str, x: float, y: float, w: float, h: float) -> None:
        """Draw a resized copy of an image, keeping its proportions.
        The temporary copy lives in the app's own .tmp/ folder."""
        if not image_name:
            return
        path = os.path.join(image_dir_for(self.collectionFor), image_name)
        if not os.path.exists(path):
            return
        os.makedirs(config.TMP_DIR, exist_ok=True)
        fd, thumb = tempfile.mkstemp(suffix=".jpg", dir=config.TMP_DIR)
        os.close(fd)
        try:
            if not pdf_image(path, thumb, w, h, resize_perc=self.sbSize.value()):
                return
            self.Pdf.image(thumb, x=x, y=y, h=h, w=w, keep_aspect_ratio=True)
        finally:
            if os.path.exists(thumb):
                os.remove(thumb)

    def process_country(self, country: str) -> None:
        clauses = ["country = ?"]
        params: list = [country]
        if self.sqlWhere:
            clauses.append(f"({self.sqlWhere})")
            params.extend(self.sqlParams)
        rows = Repository()._query_dicts(
            f'SELECT * FROM "{self.spec.table}" WHERE '
            + " AND ".join(clauses)
            + f" ORDER BY {self.spec.order_by}",
            tuple(params),
        )
        numRec = len(rows)
        if numRec == 0:
            return
        self.NumberOfPages = pages_needed(numRec, self.ItemsPerPage)

        continent = rows[0]["continent"] or ""

        self.page_header()
        self.country_title(country, continent)

        # in mm: front picture on the left, details in the middle, back on the right
        boxWidth = self.spec.box_w
        boxHeight = self.spec.box_h
        leftX = 5.0
        rightX = 205.0 - boxWidth
        textX = leftX + boxWidth + 4
        top = 32.0
        y = top

        for i, row in enumerate(rows, start=1):
            self.counter += 1
            self.pbProgress.setValue(self.counter)

            lines = detail_lines(self.kind, row)
            line_h = min(4.0, (boxHeight - 2) / max(1, len(lines)))

            self.box(0.0, leftX, y, leftX + boxWidth, y + boxHeight)
            self._draw_image(
                row["front_image"], leftX + 1, y + 1, boxWidth - 2, boxHeight - 2
            )
            back = (row.get("back_image") or "").strip()
            if back:
                self.Pdf.line(leftX + boxWidth + 1, y + boxHeight, rightX, y + boxHeight)
                self.box(0.0, rightX, y, rightX + boxWidth, y + boxHeight)
                self._draw_image(back, rightX + 1, y + 1, boxWidth - 2, boxHeight - 2)
            else:  # no back picture: no empty box, the rule runs to the margin
                self.Pdf.line(leftX + boxWidth + 1, y + boxHeight, 205.0, y + boxHeight)

            self.Pdf.set_font("Helvetica", "", 8)
            for n, line in enumerate(lines):
                self.Pdf.set_xy(textX, y + 2 + line_h * n)
                self.Pdf.cell(text=line, w=rightX - textX - 2)

            if i % self.ItemsPerPage == 0:
                y = top
                if needs_new_page(i, numRec, self.ItemsPerPage):
                    self.page_header()
                    self.country_title(country, continent)
            else:
                y += boxHeight + 4

    # Old name
    process_currencies = process_country

    # Show Save File Dialog
    def save_file(self, caption: str, filter: str) -> str:
        home_dir = os.path.expanduser("~")
        fileName = QFileDialog.getSaveFileName(
            caption=caption, filter=f"({filter})", directory=home_dir
        )[0]
        return fileName
