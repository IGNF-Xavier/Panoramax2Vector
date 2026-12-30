#! python3  # noqa: E265

"""The settings tab: how it works, what is needed and the options."""

from __future__ import annotations

import urllib.parse
from functools import partial

import qgis.utils
from qgis.core import QgsProject, QgsRasterLayer
from qgis.PyQt.QtCore import QCoreApplication, QUrl, pyqtSignal
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.__about__ import __uri_homepage__
from panoramax2vector.service import health
from panoramax2vector.toolbelt import PlgOptionsManager

ORTHO_LAYER = "ORTHOIMAGERY.ORTHOPHOTOS"
#: down to 5 cm, where it was flown; nothing elsewhere, so it goes above
FINE_LAYER = "THR.ORTHOIMAGERY.ORTHOPHOTOS"
#: layer, name in the project, deepest zoom
ORTHOS = (
    (FINE_LAYER, "Orthophoto très haute résolution (IGN)", 21),
    (ORTHO_LAYER, "BD ORTHO (IGN)", 19),
)


def _ortho_tiles(layer: str) -> str:
    return (
        "https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0"
        f"&LAYER={layer}&STYLE=normal&TILEMATRIXSET=PM&TILEMATRIX={{z}}"
        "&TILEROW={y}&TILECOL={x}&FORMAT=image/jpeg"
    )


OK_STYLE = "QLabel {color: #2e7d32; font-weight: bold;}"
TODO_STYLE = "QLabel {color: #e65100; font-weight: bold;}"
IDLE_STYLE = "QLabel {color: #757575;}"


def _ortho_in(project: QgsProject, name: str):
    """The layer of the project showing this Géoplateforme layer, or None."""
    for layer in project.mapLayers().values():
        if f"LAYER={name}&" in urllib.parse.unquote(layer.source()):
            return layer
    return None


def has_ortho(project: QgsProject) -> bool:
    """Whether both orthophotographs are in the project."""
    return all(_ortho_in(project, name) is not None for name, _title, _z in ORTHOS)


#: the PCRS published openly on the Géoplateforme, where there is one
PCRS_LAYER = "PCRS.LAMB93"
PCRS_TITLE = "PCRS (Géoplateforme)"


def add_public_pcrs(project: QgsProject):
    """The open PCRS orthophotograph, blank where none is published.

    :return: the layer of the project, None when the service does not answer
    """
    for layer in project.mapLayers().values():
        if f"layers={PCRS_LAYER}&" in urllib.parse.unquote(layer.source()):
            return layer
    uri = (
        "contextualWMSLegend=0&crs=EPSG:2154&format=image/png"
        f"&layers={PCRS_LAYER}&styles=&url=https://data.geopf.fr/wms-r/wms"
    )
    layer = QgsRasterLayer(uri, PCRS_TITLE, "wms")
    if not layer.isValid():
        return None
    project.addMapLayer(layer, False)
    project.layerTreeRoot().insertLayer(0, layer)
    return layer


def add_ortho(project: QgsProject) -> bool:
    """Add the missing IGN orthophotographs under the other layers."""
    root = project.layerTreeRoot()
    for name, title, zoom in ORTHOS:
        if _ortho_in(project, name) is not None:
            continue
        uri = f"type=xyz&zmin=0&zmax={zoom}&url=" + urllib.parse.quote(
            _ortho_tiles(name), safe=":/{}?"
        )
        layer = QgsRasterLayer(uri, title, "wms")
        if not layer.isValid():
            return False
        project.addMapLayer(layer, False)
        under = _ortho_in(project, ORTHO_LAYER)
        node = root.findLayer(under.id()) if under and name == FINE_LAYER else None
        if node is not None:  # the fine one goes right above the other
            parent = node.parent()
            parent.insertLayer(parent.children().index(node), layer)
        else:
            root.addLayer(layer)  # last, so below the captures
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
        """Ask each service, without holding QGIS while they answer."""
        instance = PlgOptionsManager().get_plg_settings().instance_url.rstrip("/")
        services = (
            ("Panoramax", f"{instance}/api"),
            (self.tr("IGN altimetry"), health.ALTIMETRY_URL),
            (self.tr("IGN geocoding"), health.GEOCODING_URL),
        )
        answers: dict = {}
        self.btn_check.setEnabled(False)
        self.status["services"].setStyleSheet(IDLE_STYLE)
        self.status["services"].setText(self.tr("checking..."))

        def told(name: str, answered: bool) -> None:
            answers[name] = answered
            if len(answers) < len(services):
                return
            self.btn_check.setEnabled(True)
            missing = [name for name, _ in services if not answers[name]]
            self._set(
                "services",
                not missing,
                (
                    self.tr("all answer")
                    if not missing
                    else self.tr("no answer: {}").format(", ".join(missing))
                ),
            )

        for name, url in services:
            health.ask(url, partial(told, name))

    def _add_ortho(self) -> None:
        if not add_ortho(QgsProject.instance()):
            self._set("ortho", False, self.tr("the service did not answer"))
            return
        self.refresh()

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)
