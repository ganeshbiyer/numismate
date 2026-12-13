import os

from typing import Any

from PyQt6 import uic
from PyQt6.QtCore import QSize, Qt, QUrl
from PyQt6.QtGui import QDesktopServices, QPixmap, QTransform
from PyQt6.QtWidgets import QDialog, QLabel, QPushButton

from modules.common import set_icon
from modules.config import config
from modules.globals import CollectionFor


class BigImage(QDialog):
    def __init__(self, collectionFor: CollectionFor, images: list, country: str):
        super().__init__()
        self.CollectionFor: CollectionFor = collectionFor
        self.country: str = country
        self.imgNo: int = 0
        self.imgCount: int = len(images) - 1
        self.images: list = images
        self.imagePath: str = ""

        if (
            self.CollectionFor == CollectionFor.Currency
            or self.CollectionFor == CollectionFor.Flag
        ):
            self.imageW, self.imageH = 970, 500
        elif self.CollectionFor == CollectionFor.Coin:
            self.imageW, self.imageH = 500, 500
        elif self.CollectionFor == CollectionFor.Postage:
            self.imageW, self.imageH = 700, 450

        self.setup()
        self.show_image()

    def setup(self) -> None:
        size = QSize(20, 20)

        if self.CollectionFor == CollectionFor.Flag:
            uic.loadUi("ui/flag.ui", self)
            self.btnInfo = self.findChild(QPushButton, "btnInfo")
            assert self.btnInfo is not None
            self.btnInfo.clicked.connect(self.btnInfo_clicked)
            self.lblImage = self.findChild(QLabel, "lblImage")
            assert self.lblImage is not None
            self.imagePath = config.FLAG_IMAGE_PATH
        else:
            if self.CollectionFor == CollectionFor.Currency:
                uic.loadUi("ui/currency_image.ui", self)
                self.imagePath = config.CURRENCY_IMAGE_PATH
            elif self.CollectionFor == CollectionFor.Coin:
                uic.loadUi("ui/coin_image.ui", self)
                self.imagePath = config.COIN_IMAGE_PATH
            elif self.CollectionFor == CollectionFor.Postage:
                uic.loadUi("ui/postage_image.ui", self)
                self.imagePath = config.POSTAGE_IMAGE_PATH

            # self.imgForm = self.findChild(QtWidgets.QWidget, "imgForm")
            self.setWindowModality(Qt.WindowModality.ApplicationModal)
            self.btnRotateLeft = self.findChild(QPushButton, "btnRotateLeft")
            assert self.btnRotateLeft is not None
            self.btnRotateLeft.clicked.connect(self.btnRotateLeft_clicked)
            self.btnRotateLeft.setIconSize(size)
            set_icon(self.btnRotateLeft, "rotate_left")
            self.btnRotateRight = self.findChild(QPushButton, "btnRotateRight")
            assert self.btnRotateRight is not None
            self.btnRotateRight.clicked.connect(self.btnRotateRight_clicked)
            self.btnRotateRight.setIconSize(size)
            set_icon(self.btnRotateRight, "rotate_right")
            self.lblImage = self.findChild(QLabel, "lblImage")
            assert self.lblImage is not None
            if (
                self.CollectionFor == CollectionFor.Coin
                or self.CollectionFor == CollectionFor.Currency
            ):
                self.lblImage.mouseReleaseEvent = self.show_images  # type: ignore[method-assign]

    def show_image(self) -> None:
        assert self.lblImage is not None
        imgName = self.images[self.imgNo] or ""
        imgWithPath: str = os.path.join(self.imagePath, imgName)
        pic: QPixmap = QPixmap(imgWithPath)
        if pic.isNull():
            # Missing or invalid image: show a clear placeholder instead of a
            # blank/collapsed label, and never crash on a missing file.
            self.lblImage.setText("No image available")
            self.lblImage.setPixmap(QPixmap())
            self.lblImage.setFixedWidth(260)
            self.lblImage.setFixedHeight(140)
            self.lblImage.setAlignment(
                Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter
            )
            return

        self.lblImage.setText("")
        self.lblImage.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pic = pic.scaled(
            self.imageW,
            self.imageH,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.lblImage.setFixedWidth(pic.width())
        self.lblImage.setFixedHeight(pic.height())
        self.lblImage.setPixmap(pic)

    def show_images(self, event: Any) -> None:
        if self.imgNo >= 0 and self.imgNo <= self.imgCount:
            self.imgNo += 1
        if self.imgNo > self.imgCount:
            self.imgNo = 0

        self.show_image()

    def btnInfo_clicked(self) -> None:
        wiki = f"https://en.wikipedia.org/wiki/{self.country}"
        url = QUrl(wiki)
        QDesktopServices.openUrl(url)

    def btnRotateLeft_clicked(self) -> None:
        assert self.lblImage is not None
        pic = self.lblImage.pixmap()
        assert pic is not None
        transform = QTransform().rotate(90)
        pic = pic.transformed(transform)
        self.lblImage.setPixmap(pic)
        self.lblImage.setFixedWidth(pic.width())
        self.lblImage.setFixedHeight(pic.height())

    def btnRotateRight_clicked(self) -> None:
        assert self.lblImage is not None
        pic = self.lblImage.pixmap()
        assert pic is not None
        transform = QTransform().rotate(-90)
        pic = pic.transformed(transform)
        self.lblImage.setPixmap(pic)
        self.lblImage.setFixedWidth(pic.width())
        self.lblImage.setFixedHeight(pic.height())
