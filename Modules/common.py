import csv
import os
import sys

import pandas as pd
from PyQt6.QtCore import QDate, Qt
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import QApplication, QFileDialog, QAbstractButton, QLabel, QMessageBox

from Modules.config import config
from Modules.dbconn import connect as db_connect
from Modules.globals import CollectionFor, CONTINENTS
from Modules.logger import logger
from Modules.thumbnails import resize_image  # noqa: F401  (re-exported)
from Modules.repository import (
    get_albums as _repo_get_albums,
)
from Modules.repository import (
    get_continent as _repo_get_continent,
)
from Modules.repository import (
    get_continents as _repo_get_continents,
)
from Modules.repository import (
    get_continents_master as _repo_get_continents_master,
)
from Modules.repository import (
    get_countries as _repo_get_countries,
)
from Modules.repository import (
    get_graders as _repo_get_graders,
)
from Modules.repository import (
    get_grades as _repo_get_grades,
)
from Modules.repository import (
    get_grades_master as _repo_get_grades_master,
)
from Modules.repository import (
    get_grades_master_for_collection as _repo_get_grades_master_for_collection,
)
from Modules.repository import (
    get_grades_for_collection as _repo_get_grades_for_collection,
)
from Modules.repository import (
    get_images as _repo_get_images,
)
from Modules.repository import (
    get_materials as _repo_get_materials,
)
from Modules.repository import (
    get_materials_master as _repo_get_materials_master,
)
from Modules.repository import (
    get_materials_master_for_collection as _repo_get_materials_master_for_collection,
)
from Modules.repository import (
    get_materials_for_collection as _repo_get_materials_for_collection,
)
from Modules.repository import (
    get_missing_countries as _repo_get_missing_countries,
)
from Modules.repository import (
    add_continent as _repo_add_continent,
)
from Modules.repository import (
    add_grade as _repo_add_grade,
)
from Modules.repository import (
    add_material as _repo_add_material,
)
from Modules.repository import (
    delete_continent as _repo_delete_continent,
)
from Modules.repository import (
    delete_grade as _repo_delete_grade,
)
from Modules.repository import (
    delete_material as _repo_delete_material,
)
from Modules.repository import (
    is_continent_in_use as _repo_is_continent_in_use,
)
from Modules.repository import (
    is_grade_in_use as _repo_is_grade_in_use,
)
from Modules.repository import (
    is_material_in_use as _repo_is_material_in_use,
)
from Modules.repository import (
    update_continent as _repo_update_continent,
)
from Modules.repository import (
    update_grade as _repo_update_grade,
)
from Modules.repository import (
    update_material as _repo_update_material,
)
from Modules.repository import (
    get_repository,
)
from Modules.repository import (
    get_themes as _repo_get_themes,
)


def db_exists() -> bool:
    return os.path.exists(os.path.join(config.DB_PATH, config.DB_NAME))


def get_icon(icon: str) -> str:
    """Return the path to an icon SVG matched to the system theme.

    Uses the black SVG variant on light systems and the white variant on
    dark systems, so icons stay visible regardless of the OS theme.
    """
    variant = "black"
    app = QApplication.instance()
    if app is not None:
        scheme = app.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            variant = "white"
    return os.path.join(config.ICON_PATH, f"{icon}_{variant}.svg")


def set_icon(widget: QAbstractButton, icon_name: str) -> None:
    """Set an icon on ``widget``.

    The icon variant (black/white) follows the current system theme.
    """
    widget.setIcon(QIcon(get_icon(icon_name)))


def get_flag(country: str, small: bool = True) -> str:
    if small:
        country = country.replace(" ", "_")
        return os.path.join(config.SMALL_FLAG_PATH, country + ".jpg")
    return os.path.join(config.FLAG_IMAGE_PATH, country + ".svg")


def get_table(collectionFor: CollectionFor) -> str:
    if collectionFor == CollectionFor.Currency:
        return "Currencies"
    elif collectionFor == CollectionFor.Coin:
        return "Coins"
    elif collectionFor == CollectionFor.Postage:
        return "Postages"
    return ""


def execute_query(sqlStr: str, commit: bool = False, params: tuple | None = None) -> list:
    if not sqlStr:
        return list()
    with db_connect() as con:
        cur = con.execute(sqlStr, params or ())
        return [] if commit else cur.fetchall()


def get_continents(
    collectionFor: CollectionFor,
    where: str = "",
    params: tuple | None = None,
) -> list:
    return _repo_get_continents(collectionFor, where=where, params=params or ())


def get_continent(collectionFor: CollectionFor, country: str) -> str:
    return _repo_get_continent(collectionFor, country)


def get_countries(
    collectionFor: CollectionFor,
    continent: str = "",
    where: str = "",
    orderBy: str = "country",
    params: tuple | None = None,
) -> list:
    return _repo_get_countries(
        collectionFor,
        continent=continent,
        where=where,
        order_by=orderBy,
        params=params or (),
    )


def get_missing_countries(collectionFor: CollectionFor) -> list:
    return _repo_get_missing_countries(collectionFor)


def get_items(
    collectionFor: CollectionFor,
    country: str,
    filter: str = "",
    sortOrder: int = 0,
    continent: str = "",
    params: tuple | None = None,
) -> tuple[list[dict], int]:
    repo = get_repository(collectionFor)
    rows = repo.list_by_country(
        country,
        continent=continent,
        filter=filter,
        sort_order=sortOrder,
        filter_params=params or (),
    )
    total = repo.count_by_country(
        country,
        continent=continent,
        filter=filter,
        filter_params=params or (),
    )
    return rows, total


def get_item(collectionFor: CollectionFor, id: int) -> dict | None:
    """Return one item as a dict keyed by column name (never by position)."""
    return get_repository(collectionFor).get_by_id(id)


def get_grades() -> list:
    return _repo_get_grades()


def get_graders() -> list:
    return _repo_get_graders()


def get_themes(collectionFor: CollectionFor, continent: str = "", country: str = "") -> list:
    return _repo_get_themes(collectionFor, continent=continent, country=country)


def get_materials(collectionFor: CollectionFor, continent: str = "", country: str = "") -> list:
    return _repo_get_materials(collectionFor, continent=continent, country=country)


def get_albums(collectionFor: CollectionFor, continent: str = "", country: str = "") -> list:
    return _repo_get_albums(collectionFor, continent=continent, country=country)


def get_images(collectionFor: CollectionFor, id: int) -> tuple:
    return _repo_get_images(collectionFor, id)


# ---------------------------------------------------------------------------
# Master data wrappers (Continents, Grades, Materials)
# ---------------------------------------------------------------------------

def get_continents_master() -> list[str]:
    return _repo_get_continents_master()


def add_continent(continent: str) -> bool:
    return _repo_add_continent(continent)


def update_continent(old_name: str, new_name: str) -> bool:
    return _repo_update_continent(old_name, new_name)


def delete_continent(continent: str) -> bool:
    return _repo_delete_continent(continent)


def get_grades_master(collection_for: CollectionFor | None = None) -> list[dict]:
    return _repo_get_grades_master(collection_for)


def get_grades_master_for_collection(collection_for: CollectionFor) -> list[str]:
    return _repo_get_grades_master_for_collection(collection_for)


def get_grades_for_collection(
    collection_for: CollectionFor, country: str = ""
) -> list[str]:
    return _repo_get_grades_for_collection(collection_for, country=country)


def add_grade(
    grade: str, desc: str = "", collection: str = ""
) -> bool:
    return _repo_add_grade(grade, desc, collection)


def update_grade(
    old_grade: str, grade: str, desc: str,
    collection: str = "", collection_for: CollectionFor | None = None
) -> bool:
    return _repo_update_grade(
        old_grade, grade, desc, collection, collection_for
    )


def delete_grade(
    grade: str, collection: str = "",
    collection_for: CollectionFor | None = None
) -> bool:
    return _repo_delete_grade(grade, collection, collection_for)


def get_materials_master(collection_for: CollectionFor | None = None) -> list[str]:
    return _repo_get_materials_master(collection_for)


def get_materials_master_for_collection(collection_for: CollectionFor) -> list[str]:
    return _repo_get_materials_master_for_collection(collection_for)


def get_materials_for_collection(
    collection_for: CollectionFor, country: str = ""
) -> list[str]:
    return _repo_get_materials_for_collection(collection_for, country=country)


def add_material(material: str, collection: str = "") -> bool:
    return _repo_add_material(material, collection)


def update_material(
    old_name: str, new_name: str, collection: str = "",
    collection_for: CollectionFor | None = None
) -> bool:
    return _repo_update_material(
        old_name, new_name, collection, collection_for
    )


def delete_material(
    material: str, collection: str = "",
    collection_for: CollectionFor | None = None
) -> bool:
    return _repo_delete_material(material, collection, collection_for)


def is_continent_in_use(continent: str) -> bool:
    return _repo_is_continent_in_use(continent)


def is_grade_in_use(
    grade: str, collection_for: CollectionFor, country: str = ""
) -> bool:
    return _repo_is_grade_in_use(grade, collection_for, country=country)


def is_material_in_use(
    material: str, collection_for: CollectionFor, country: str = ""
) -> bool:
    return _repo_is_material_in_use(material, collection_for, country=country)


def set_image_label(
    label: QLabel,
    imageDir: str,
    imageName: str,
    placeholder: str = "No image available",
) -> None:
    """Set a QLabel's pixmap from <imageDir>/<imageName>.

    If the image is missing or invalid, show a clear placeholder text instead of
    a blank/broken label, and never crash on a missing file.
    """
    if not imageName:
        label.setPixmap(QPixmap())
        label.setText(placeholder)
        return
    pic = QPixmap(os.path.join(imageDir, imageName))
    if pic.isNull():
        # Missing or invalid image: clear any old image, then show placeholder text.
        label.setPixmap(QPixmap())
        label.setText(placeholder)
        return
    label.setText("")
    label.setPixmap(pic)


def show_message_question(messageTitle: str, messageText: str) -> bool:
    msg = QMessageBox()
    msg.setWindowTitle(messageTitle)
    msg.setIcon(QMessageBox.Icon.Critical)
    msg.setText(messageText)
    msg.setStandardButtons(
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    )
    ret = msg.exec()
    return ret == QMessageBox.StandardButton.Yes


def show_message_info(
    messageTitle: str, messageText: str, showYN: bool = False
) -> bool:
    if showYN:
        msg = QMessageBox()
        msg.setWindowTitle(messageTitle)
        msg.setIcon(QMessageBox.Icon.Question)
        msg.setText(messageText)
        msg.setStandardButtons(
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        ret = msg.exec()
        return ret == QMessageBox.StandardButton.Yes
    return False


def date_to_storage(qdate: QDate) -> str:
    """Convert a QDate to the ISO text stored in purchase_date ('YYYY-MM-DD').

    Invalid or ``None`` dates are stored as '' (no date).
    """
    if qdate is None or not qdate.isValid():
        return ""
    return f"{qdate.year():04d}-{qdate.month():02d}-{qdate.day():02d}"


def parse_storage_date(value: str | int | None) -> tuple[int, int, int] | None:
    """(year, month, day) from 'YYYY-MM-DD' or the legacy YYYYMMDD; None if empty."""
    dt = str(value).strip() if value is not None else ""
    digits = dt.replace("-", "")
    if len(digits) != 8 or not digits.isdigit() or digits == "00000000":
        return None
    if "-" in dt and len(dt) != 10:
        return None
    return int(digits[0:4]), int(digits[4:6]), int(digits[6:8])


def storage_to_date(value: str | int | None) -> QDate:
    """Convert a stored purchase_date back to a QDate.

    Missing or invalid values return the current date so the date editor
    never shows a broken value.
    """
    parts = parse_storage_date(value)
    if parts is None:
        return QDate.currentDate()  # type: ignore[no-any-return]
    try:
        d = QDate(*parts)
        return d if d.isValid() else QDate.currentDate()
    except (ValueError, TypeError):
        return QDate.currentDate()  # type: ignore[no-any-return]


def exportToCsv(collectionFor: CollectionFor, csvPath: str = "") -> None:
    table = get_table(collectionFor)
    if not csvPath:
        csvPath = os.path.join(os.path.expanduser("~"), f"{table}.csv")

    with db_connect() as con:
        df: pd.DataFrame = pd.read_sql_query(f'SELECT * FROM "{table}"', con)
    with open(csvPath, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=",")
        keys = df.head().keys()
        w.writerows([keys])
        data = df.values
        for rec in data:
            w.writerows([rec])
    show_message_info("EXPORTED", f"{table} has been exported successfully")


def build_items_dict(
    collectionFor: CollectionFor,
    filter: str = "",
    show_missing: bool = False,
    params: tuple | None = None,
) -> tuple:
    items = dict()
    count: int = 0
    co1 = get_continents(collectionFor, where=filter, params=params)
    for co in co1:
        cu1 = get_countries(collectionFor, continent=co, where=filter, params=params)
        if co in CONTINENTS:
            count += len(cu1)
        cu_lst = list()
        for cu in cu1:
            img = get_flag(cu)
            cu_lst.append([cu, img])
        items[co] = cu_lst

    return (items, count)


def check_sys_modules() -> bool:
    missing: bool = False
    modules = ["pandas", "fpdf", "pillow", "PyQt6"]
    for mod in modules:
        if mod not in sys.modules:
            msg = f"{mod} is missing. use pip to install.\ncheck pypi.org for information."
            logger.warning(msg)
            missing = True
    return missing


# Show Select File Dialog
def selectAFile(caption: str, filter: str) -> str:
    home_dir = os.path.expanduser("~")
    fileName = QFileDialog.getOpenFileName(
        caption=caption, filter=f"({filter})", directory=home_dir
    )[0]
    return fileName


def import_countries_csv() -> None:
    csv_file = selectAFile("Select CSV file", "*.csv")
    if not csv_file:
        return

    if not os.path.exists(csv_file):
        return

    with db_connect() as con:
        curs = con.cursor()

        # Existing Ciountries in Countries table
        dbf = pd.read_sql("Select country from Countries", con)
        dbf_list = list(dbf.country)

        # Read Countries from CSV
        df: pd.DataFrame = pd.read_csv(
            csv_file,
            header=0,
            names=["country"],
            keep_default_na=False,
        )
        df_list = list(df.country)

        # List Countries missing from Countries table
        missing = [x for x in df_list if x not in dbf_list]

        # Insert into Countries table
        for country in missing:
            curs.execute(
                'INSERT INTO "Countries" (country, continent) VALUES (?, ?)',
                (country, ""),
            )
        con.commit()

        msg: str = f"Imported {len(missing)} Countries"
        show_message_info("Imported Countrie", msg)
