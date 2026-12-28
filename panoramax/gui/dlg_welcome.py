#! python3  # noqa: E265

"""First screen: what the plugin does, what it needs and its main settings."""

from __future__ import annotations

import urllib.parse

import qgis.utils
from qgis.core import QgsProject, QgsRasterLayer, QgsVectorLayer
from qgis.PyQt.QtCore import QCoreApplication, Qt, QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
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


def has_capture_layers(project: QgsProject) -> bool:
    """Whether the project holds layers created from a model."""
    return any(
        isinstance(layer, QgsVectorLayer)
        and layer.fields().lookupField("url_photo") >= 0
        for layer in project.mapLayers().values()
    )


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


class DlgWelcome(QDialog):
    """Getting started. Not modal: QGIS stays usable beside it."""

    def __init__(self, controller, parent=None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.setWindowTitle(self.tr("Panoramax: getting started"))
        self.setMinimumWidth(620)
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)

        intro = QLabel(
            self.tr(
                "<h3>Capture the objects seen in street-level pictures</h3>"
                "<ol>"
                "<li><b>Click on the map</b>: the nearest picture opens below it.</li>"
                "<li><b>Aim at the object</b> in two pictures, or once at its foot.</li>"
                "<li><b>Fill in its form</b>: position, altitude, height and address "
                "are computed for you.</li>"
                "</ol>"
                "Accuracy follows the GNSS of the pictures, often 3 to 5 m."
            )
        )
        intro.setWordWrap(True)
        outer.addWidget(intro)

        setup = QGroupBox(self.tr("Your setup"))
        grid = QGridLayout(setup)
        self.status = {}

        def row(key: str, title: str, *buttons) -> None:
            line = grid.rowCount()
            name = QLabel(title)
            name.setWordWrap(True)
            grid.addWidget(name, line, 0)
            state = QLabel()
            state.setWordWrap(True)
            self.status[key] = state
            grid.addWidget(state, line, 1)
            box = QHBoxLayout()
            box.addStretch(1)
            for button in buttons:
                box.addWidget(button)
            grid.addLayout(box, line, 2)

        self.btn_furniture = QPushButton(self.tr("Street furniture"))
        self.btn_furniture.setToolTip(self.tr("The default model."))
        self.btn_pcrs = QPushButton("PCRS 2.0")
        self.btn_models = QPushButton(self.tr("Other models..."))
        row(
            "layers",
            self.tr("Capture layers"),
            self.btn_furniture,
            self.btn_pcrs,
            self.btn_models,
        )
        self.btn_ortho = QPushButton(self.tr("Add to the project"))
        row("ortho", self.tr("IGN orthophoto background"), self.btn_ortho)
        self.btn_check = QPushButton(self.tr("Check"))
        row("services", self.tr("Pictures, terrain and address services"), self.btn_check)
        row("processing", self.tr("QGIS Processing"))
        grid.setColumnStretch(1, 1)
        nothing = QLabel(
            self.tr("Nothing else to install: no Python library, no external software.")
        )
        nothing.setStyleSheet(IDLE_STYLE)
        grid.addWidget(nothing, grid.rowCount(), 0, 1, 3)
        outer.addWidget(setup)

        settings = QGroupBox(self.tr("Main settings"))
        box = QVBoxLayout(settings)
        panel = self.controller.panel
        self.mirrors = []
        for target, label, help_text in (
            (
                panel.chk_single,
                self.tr("Single aim"),
                self.tr("one click at the foot of a close object is enough"),
            ),
            (
                panel.chk_terrain,
                self.tr("IGN terrain altitude"),
                self.tr("gives the Z of the objects"),
            ),
            (
                panel.chk_geocode,
                self.tr("Address and municipality"),
                self.tr("filled in the form; positions are sent to data.geopf.fr"),
            ),
            (
                panel.chk_tilt,
                self.tr("Camera tilt correction"),
                self.tr("leave ticked"),
            ),
        ):
            check = QCheckBox(f"{label} \u2014 {help_text}")
            check.toggled.connect(target.setChecked)
            target.toggled.connect(check.setChecked)
            self.mirrors.append((check, target))
            box.addWidget(check)
        height = QLabel(
            self.tr(
                "<b>Camera height</b>: single aims depend on it. Enter it if you "
                "know it, or calibrate it on a pedestrian crossing or a measured "
                "object ('Calibrate...' button of the panel)."
            )
        )
        height.setWordWrap(True)
        box.addWidget(height)
        outer.addWidget(settings)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.btn_docs = buttons.addButton(
            self.tr("Documentation"), QDialogButtonBox.ButtonRole.HelpRole
        )
        buttons.rejected.connect(self.close)
        outer.addWidget(buttons)

        self.btn_docs.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(__uri_homepage__))
        )
        self.btn_furniture.clicked.connect(lambda: self._create("mobilier"))
        self.btn_pcrs.clicked.connect(lambda: self._create("pcrs"))
        self.btn_models.clicked.connect(self._models)
        self.btn_ortho.clicked.connect(self._add_ortho)
        self.btn_check.clicked.connect(self.check_services)

    # ------------------------------------------------------------------

    def showEvent(self, event) -> None:
        self.refresh()
        super().showEvent(event)

    def _set(self, key: str, done: bool, text: str) -> None:
        self.status[key].setStyleSheet(OK_STYLE if done else TODO_STYLE)
        self.status[key].setText(("\u2714 " if done else "\u25cb ") + text)

    def refresh(self) -> None:
        """Say what is in place and what is missing."""
        project = QgsProject.instance()
        layers = has_capture_layers(project)
        self._set(
            "layers",
            layers,
            self.tr("in the project") if layers else self.tr("to create"),
        )
        ortho = has_ortho(project)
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
        for check, target in self.mirrors:
            check.setChecked(target.isChecked())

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

    def _create(self, key: str) -> None:
        self.controller.ask_model_path(key)
        self.refresh()

    def _models(self) -> None:
        self.controller.show_models()
        self.refresh()

    def _add_ortho(self) -> None:
        if not add_ortho(QgsProject.instance()):
            self._set("ortho", False, self.tr("the service did not answer"))
            return
        self.refresh()

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)
