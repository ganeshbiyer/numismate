from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QGraphicsDropShadowEffect,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from Modules.common import get_images, get_item
from Modules.config import config
from Modules.globals import CollectionFor
from Modules.grid_layout import existing_thumbnail, item_caption
from Modules.item_coin import CoinItem
from Modules.item_currency import CurrencyItem
from Modules.item_postage import PostageItem
from Modules.view_image import BigImage


def prepare_item(collectionFor: CollectionFor, row: dict) -> QWidget:
    if collectionFor == CollectionFor.Currency:
        return prepare_currency_widget(row)
    if collectionFor == CollectionFor.Coin:
        return prepare_coin_widget(row)
    if collectionFor == CollectionFor.Postage:
        return prepare_postage_widget(row)
    raise ValueError(f"Unknown collection: {collectionFor}")


def prepare_currency_widget(row: dict) -> QWidget:
    id: int = row["id"]
    year: int = row["year"]
    curr: str = row["currency"]
    deno: float = row["denomination"]
    count: int = row["count"]
    catlg: str = row["catalog_no"]
    thumb_img: str = existing_thumbnail(config.CURRENCY_IMAGE_PATH, row["front_image"] or "")

    wid = QWidget()
    vbox = QVBoxLayout()
    img = QLabel()
    img.setObjectName("item_image")
    # img.leaveEvent = lambda x :leave_event(wid,id)
    # img.enterEvent = lambda x :enter_event(wid,id)

    img.setStyleSheet(
        "border-style: solid; border-width: 1px;  border-radius: 2px; border-color:grey;"
    )
    img.setAlignment(Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter)
    img.setMargin(1)

    # Info Button
    lblStr = item_caption(deno, curr, year, count, catlg or "")

    info = QPushButton(lblStr)
    info.clicked.connect(lambda: itemBtn_clicked(CollectionFor.Currency, id))
    pic: QPixmap | None = None
    if thumb_img:
        pic = QPixmap(thumb_img).scaled(
            320,
            175,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        img.setPixmap(pic)
        img.mouseDoubleClickEvent = lambda x: image_double_clicked(  # type: ignore[method-assign]
            CollectionFor.Currency, id
        )
        img.setMinimumWidth(pic.width())
        img.adjustSize()
        info.setMinimumWidth(img.width())

    wid.setMinimumHeight(0)
    wid.setMinimumWidth(0)
    vbox.addWidget(img)
    vbox.addWidget(info)
    wid.setLayout(vbox)

    shadow = QGraphicsDropShadowEffect()
    shadow.setBlurRadius(8)
    shadow.setOffset(2)
    wid.setGraphicsEffect(shadow)

    return wid


def prepare_coin_widget(row: dict) -> QWidget:
    id: int = row["id"]
    year: int = row["year"]
    curr: str = row["currency"]
    deno: float = row["denomination"]
    count: int = row["count"]
    thumb_img: str = existing_thumbnail(config.COIN_IMAGE_PATH, row["front_image"] or "")

    wid = QWidget()
    vbox = QVBoxLayout()
    img = QLabel()
    img.setStyleSheet(
        "border-style: solid; border-width: 1px; border-radius: 3px; border-color:grey;"
    )
    img.setAlignment(Qt.AlignmentFlag.AlignBottom)
    img.setMargin(1)

    # Info Button
    lblStr = item_caption(deno, curr, year, count)

    info = QPushButton(lblStr)
    info.clicked.connect(lambda: itemBtn_clicked(CollectionFor.Coin, id))

    pic: QPixmap | None = None
    if thumb_img:
        pic = QPixmap(thumb_img).scaled(
            225,
            225,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        img.setPixmap(pic)
        img.mouseDoubleClickEvent = lambda x: image_double_clicked(  # type: ignore[method-assign]
            CollectionFor.Coin, id
        )
        img.setMinimumWidth(pic.width())
        img.adjustSize()
        info.setMinimumWidth(img.width())

    wid.setMinimumHeight(0)
    wid.setMinimumWidth(0)
    vbox.addWidget(img)
    vbox.addWidget(info)
    wid.setLayout(vbox)
    return wid


def prepare_postage_widget(row: dict) -> QWidget:
    id: int = row["id"]
    year = row["year"]
    curr = row["currency"]
    deno = row["denomination"]
    count = row["count"]
    thumb_img: str = existing_thumbnail(config.POSTAGE_IMAGE_PATH, row["front_image"] or "")

    wid = QWidget()
    vbox = QVBoxLayout()
    img = QLabel()
    img.setStyleSheet(
        "border-style: solid; border-width: 1px;  border-radius: 2px; border-color:grey;"
    )
    img.setAlignment(Qt.AlignmentFlag.AlignBottom)
    img.setMargin(1)

    # Info Button
    lblStr = item_caption(deno, curr, year, count)
    info = QPushButton(lblStr)
    info.clicked.connect(lambda: itemBtn_clicked(CollectionFor.Postage, id))

    pic: QPixmap | None = None
    if thumb_img:
        pic = QPixmap(thumb_img).scaled(
            300,
            300,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        img.setPixmap(pic)
        img.mouseDoubleClickEvent = lambda x: image_double_clicked(  # type: ignore[method-assign]
            CollectionFor.Postage, id
        )
        img.setMinimumWidth(pic.width())
        img.adjustSize()
        info.setMinimumWidth(img.width())

    wid.setMinimumHeight(0)
    wid.setMinimumWidth(0)
    vbox.addWidget(img)
    vbox.addWidget(info)
    wid.setLayout(vbox)
    return wid


def itemBtn_clicked(collectionFor: CollectionFor, id: int) -> None:
    row = get_item(collectionFor, id)
    if row is None:
        return

    if collectionFor == CollectionFor.Currency:
        CurrencyItem(row).exec()
    if collectionFor == CollectionFor.Coin:
        CoinItem(row).exec()
    if collectionFor == CollectionFor.Postage:
        PostageItem(row).exec()


def image_double_clicked(collectionFor: CollectionFor, id: int) -> None:
    row = get_item(collectionFor, id)
    if row is None:
        return
    country = row["country"]
    BigImage(
        collectionFor,
        list(get_images(collectionFor, id)),
        country,
    ).exec()


def new_item(
    collectionFor: CollectionFor, country: str = "", continent: str = ""
) -> None:
    if collectionFor == CollectionFor.Currency:
        CurrencyItem(None, country, continent).exec()
    if collectionFor == CollectionFor.Coin:
        CoinItem(None, country, continent).exec()
    if collectionFor == CollectionFor.Postage:
        PostageItem(None, country, continent).exec()


# def enter_event(wid, id):
#     print(id)

# def leave_event(wid, id):
#     print(id)
