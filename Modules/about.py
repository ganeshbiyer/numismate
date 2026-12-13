from PyQt6 import uic
from PyQt6.QtWidgets import QDialog


class About(QDialog):
    def __init__(self) -> None:
        super().__init__()
        uic.loadUi("UI/about.ui", self)
