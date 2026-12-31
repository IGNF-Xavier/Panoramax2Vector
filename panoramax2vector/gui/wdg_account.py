#! python3  # noqa: E265

"""The Panoramax account of the user, in the settings: sign in, sign out."""

from __future__ import annotations

from qgis.PyQt.QtCore import pyqtSignal
from qgis.PyQt.QtWidgets import QComboBox, QPushButton, QVBoxLayout, QWidget

from panoramax2vector.gui import ui

#: the instances where most accounts are; another address can be typed
INSTANCES = ("https://panoramax.ign.fr", "https://panoramax.openstreetmap.fr")


class AccountBox(QWidget):
    signInRequested = pyqtSignal(str)  # the instance
    cancelRequested = pyqtSignal()
    signOutRequested = pyqtSignal()
    pageRequested = pyqtSignal()  # open the sign-in page again

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        title = ui.Label(self.tr("My Panoramax account"))
        ui.heading(title)
        layout.addWidget(title)
        self.lbl_state = ui.Label()
        layout.addWidget(self.lbl_state)

        self.cbo_instance = QComboBox()
        self.cbo_instance.setEditable(True)
        self.cbo_instance.addItems(INSTANCES)
        layout.addWidget(self.cbo_instance)
        self.btn_sign_in = QPushButton(self.tr("Sign in"))
        ui.main(self.btn_sign_in, "check")
        self.btn_sign_in.clicked.connect(
            lambda _=False: self.signInRequested.emit(self.cbo_instance.currentText())
        )
        layout.addWidget(self.btn_sign_in)
        self.btn_page = QPushButton(self.tr("Open the sign-in page again"))
        ui.secondary(self.btn_page, "eye")
        self.btn_page.clicked.connect(lambda _=False: self.pageRequested.emit())
        layout.addWidget(self.btn_page)
        self.btn_cancel = QPushButton(self.tr("Cancel"))
        ui.secondary(self.btn_cancel, "cross")
        self.btn_cancel.clicked.connect(lambda _=False: self.cancelRequested.emit())
        layout.addWidget(self.btn_cancel)
        self.btn_sign_out = QPushButton(self.tr("Sign out"))
        ui.secondary(self.btn_sign_out, "cross")
        self.btn_sign_out.clicked.connect(lambda _=False: self.signOutRequested.emit())
        layout.addWidget(self.btn_sign_out)
        self.show_signed_out()

    def _show(self, state: str, text: str) -> None:
        self.state = state  # "out", "waiting" or "in"
        self.lbl_state.setText(text)
        self.cbo_instance.setVisible(state == "out")
        self.btn_sign_in.setVisible(state == "out")
        self.btn_page.setVisible(state == "waiting")
        self.btn_cancel.setVisible(state == "waiting")
        self.btn_sign_out.setVisible(state == "in")

    def show_signed_out(self, problem: str = "") -> None:
        self._show(
            "out",
            problem
            or self.tr(
                "Sign in to see your own campaigns in blue on the map. Your "
                "password is typed in your web browser, never in QGIS."
            ),
        )

    def show_waiting(self) -> None:
        self._show(
            "waiting",
            self.tr(
                "Sign in on the page opened in your web browser, then come back: "
                "it is noticed by itself."
            ),
        )

    def show_signed_in(self, name: str, instance: str) -> None:
        host = instance.split("//")[-1]
        self._show("in", self.tr("Signed in: {0} ({1})").format(name, host))
