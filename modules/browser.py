from PyQt6 import uic
from PyQt6.QtCore import QSize, Qt, QUrl
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QDialog, QPushButton, QVBoxLayout


class Browser(QDialog):
    url: str = ""

    def __init__(self, url: str = ""):
        super().__init__()
        self.url = url
        self.setup()

    def setup(self) -> None:
        uic.loadUi("ui/browser.ui", self)

        size = QSize(20, 20)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setWindowTitle("Browser")

        self.vlBrowser = self.findChild(QVBoxLayout, 'vlBrowser')
        assert self.vlBrowser is not None

        self.btnBack = self.findChild(QPushButton, 'btnBack')
        assert self.btnBack is not None
        # self.btnBack.setIcon(QIcon(get_icon("arrow_back")))
        self.btnBack.clicked.connect(self.btnBack_clicked)
        self.btnBack.setIconSize(size)
        self.btnForward = self.findChild(QPushButton, 'btnForward')
        assert self.btnForward is not None
        # self.btnForward.setIcon(QIcon(get_icon("arrow_forward")))
        self.btnForward.clicked.connect(self.btnForward_clicked)
        self.btnForward.setIconSize(size)

        self.browser = QWebEngineView()
        self.browser.setUrl(QUrl(self.url))
        self.vlBrowser.addWidget(self.browser)

    def btnBack_clicked(self) -> None:
        self.browser.back()

    def btnForward_clicked(self) -> None:
        self.browser.forward()

