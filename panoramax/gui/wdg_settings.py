#! python3  # noqa: E265

"""The settings tab: how it works, what is needed and the options."""

from __future__ import annotations

import urllib.parse

import qgis.utils
from qgis.core import QgsProject, QgsRasterLayer
from qgis.PyQt.QtCore import QCoreApplication, Qt, QUrl, pyqtSignal
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QApplication,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from panoramax.__about__ import __uri_homepage__
from panoramax.service import health
from panoramax.toolbelt import PlgOptionsManager

ORTHO_LAYER = "ORTHOIMAGERY.ORTHOPHOTOS"
ORTHO_TILES = (
    "https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0"
    f"&LAYER={ORTHO_LAYER}&STYLE=normal&TILEMATRIXSET=PM&TILEMATRIX={{z}}"
    "&TILEROW={y}&TILECOL={x}&FORMAT=image/jpeg"
)

OK_STYLE = "QLabel {color: #2e7d32; font-weight: bold;}"
TODO_STYLE = "QLabel {color: #e65100; font-weight: bold;}"
IDLE_STYLE = "QLabel {color: #757575;}"


def has_ortho(project: QgsProject) -> bool:
    return any(
        ORTHO_LAYER in urllib.parse.unquote(layer.source())
        for layer in project.mapLayers().values()
    )


def add_ortho(project: QgsProject) -> bool:
    """Add the IGN orthophotography under the other layers."""
    uri = "type=xyz&zmin=0&zmax=19&url=" + urllib.parse.quote(
        ORTHO_TILES, safe=":/{}?"
    )
    layer = QgsRasterLayer(uri, "BD ORTHO (IGN)", "wms")
    if not layer.isValid():
        return False
    project.addMapLayer(layer, False)
    project.layerTreeRoot().addLayer(layer)  # last, so below the captures
    return True


class SettingsPage(QWidget):
    """How it works, what is in place, and the options of the capture."""

    instancesRequested = pyqtSignal()
    tabRequested = pyqtSignal(str)  # a link to another tab was followed

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)

        intro = QLabel(
            self.tr(
                "<b>Capture the objects seen in street-level pictures</b>"
                "<ol>"
                "<li><b>Click on the map</b>: the latest picture there opens.</li>"
                "<li><b>Aim at an object</b> in two pictures.</li>"
                "<li><b>Say what it is</b>, check its form, save.</li>"
                "</ol>"
                "Accuracy follows the GNSS of the pictures, often 3 to 5 m."
            )
        )
        intro.setWordWrap(True)
        outer.addWidget(intro)

        self.status = {}
        grid = QGridLayout()
        grid.setColumnStretch(1, 1)

        def row(key: str, title: str, button=None) -> None:
            line = grid.rowCount()
            name = QLabel(title)
            name.setWordWrap(True)
            grid.addWidget(name, line, 0)
            state = QLabel()
            state.setWordWrap(True)
            self.status[key] = state
            grid.addWidget(state, line, 1)
            if button is not None:
                grid.addWidget(button, line, 2)

        self.btn_instance = QPushButton(self.tr("Choose..."))
        row("instance", self.tr("Panoramax instance"), self.btn_instance)
        self.btn_ortho = QPushButton(self.tr("Add to the project"))
        row("ortho", self.tr("IGN orthophoto background"), self.btn_ortho)
        self.btn_check = QPushButton(self.tr("Check"))
        row("services", self.tr("Pictures, terrain and address services"),
            self.btn_check)
        row("processing", self.tr("QGIS Processing"))
        outer.addLayout(grid)

        #: the options of the capture, given by the panel
        self.options_layout = QVBoxLayout()
        outer.addLayout(self.options_layout)

        height = QLabel(
            self.tr(
                "<b>Camera height and lens</b> are asked for each campaign, on the "
                "<a href='capture'>capture tab</a>, when its pictures come on "
                "screen. The height can be calibrated on a pedestrian crossing or "
                "a measured object."
            )
        )
        height.setWordWrap(True)
        height.linkActivated.connect(self.tabRequested)
        outer.addWidget(height)
        links = QHBoxLayout()
        self.btn_docs = QPushButton(self.tr("Documentation"))
        links.addWidget(self.btn_docs)
        links.addStretch(1)
        outer.addLayout(links)
        outer.addStretch(1)

        self.btn_docs.clicked.connect(
            lambda _=False: QDesktopServices.openUrl(QUrl(__uri_homepage__))
        )
        self.btn_instance.clicked.connect(
            lambda _=False: self.instancesRequested.emit()
        )
        self.btn_ortho.clicked.connect(lambda _=False: self._add_ortho())
        self.btn_check.clicked.connect(lambda _=False: self.check_services())

    # ------------------------------------------------------------------

    def showEvent(self, event) -> None:
        self.refresh()
        super().showEvent(event)

    def _set(self, key: str, done: bool, text: str) -> None:
        self.status[key].setStyleSheet(OK_STYLE if done else TODO_STYLE)
        self.status[key].setText(("\u2714 " if done else "\u25cb ") + text)

    def refresh(self) -> None:
        """Say what is in place and what is missing."""
        settings = PlgOptionsManager().get_plg_settings()
        self.status["instance"].setStyleSheet(IDLE_STYLE)
        self.status["instance"].setText(
            settings.instance_name or settings.instance_url
        )
        ortho = has_ortho(QgsProject.instance())
        self._set(
            "ortho", ortho, self.tr("in the project") if ortho else self.tr("optional")
        )
        self.btn_ortho.setEnabled(not ortho)
        processing = "processing" in qgis.utils.plugins
        self._set(
            "processing",
            processing,
            (
                self.tr("enabled")
                if processing
                else self.tr("enable 'Processing' in the plugin manager")
            ),
        )
        if not self.status["services"].text():
            self.status["services"].setStyleSheet(IDLE_STYLE)
            self.status["services"].setText(self.tr("not checked"))

    def check_services(self) -> None:
        instance = PlgOptionsManager().get_plg_settings().instance_url.rstrip("/")
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            missing = [
                name
                for name, url in (
                    ("Panoramax", f"{instance}/api"),
                    (self.tr("IGN altimetry"), health.ALTIMETRY_URL),
                    (self.tr("IGN geocoding"), health.GEOCODING_URL),
                )
                if not health.answers(url)
            ]
        finally:
            QApplication.restoreOverrideCursor()
        self._set(
            "services",
            not missing,
            (
                self.tr("all answer")
                if not missing
                else self.tr("no answer: {}").format(", ".join(missing))
            ),
        )

    def _add_ortho(self) -> None:
        if not add_ortho(QgsProject.instance()):
            self._set("ortho", False, self.tr("the service did not answer"))
            return
        self.refresh()

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)
