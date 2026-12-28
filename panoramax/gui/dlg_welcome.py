#! python3  # noqa: E265

"""First screen: what the plugin does, what it needs and its main settings."""

from __future__ import annotations

import urllib.parse

import qgis.utils
from qgis.core import QgsProject, QgsRasterLayer, QgsVectorLayer
from qgis.gui import QgsCollapsibleGroupBox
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
    QLayout,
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
        self.layout().setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)

        intro = QLabel(
            self.tr(
                "<h3>Capture the objects seen in street-level pictures</h3>"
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

        def row(grid, key: str, title: str, *buttons) -> None:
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

        where = QGroupBox(self.tr("Where do your objects go?"))
        box = QVBoxLayout(where)
        grid = QGridLayout()
        self.btn_folder = QPushButton(self.tr("Choose my capture folder..."))
        self.btn_folder.setDefault(True)
        row(grid, "layers", self.tr("Capture folder"), self.btn_folder)
        grid.setColumnStretch(1, 1)
        box.addLayout(grid)
        self.create_row = QWidget()
        create = QHBoxLayout(self.create_row)
        create.setContentsMargins(0, 0, 0, 0)
        create.addWidget(QLabel(self.tr("Create layers:")))
        self.btn_furniture = QPushButton(self.tr("Street furniture"))
        self.btn_furniture.setToolTip(self.tr("The default model."))
        self.btn_pcrs = QPushButton("PCRS 2.0")
        self.btn_models = QPushButton(self.tr("Other models..."))
        for button in (self.btn_furniture, self.btn_pcrs, self.btn_models):
            create.addWidget(button)
        create.addStretch(1)
        box.addWidget(self.create_row)
        outer.addWidget(where)

        options = QgsCollapsibleGroupBox(self.tr("Background, services and settings"))
        options.setCollapsed(True)
        more = QVBoxLayout(options)
        grid = QGridLayout()
        self.btn_ortho = QPushButton(self.tr("Add to the project"))
        row(grid, "ortho", self.tr("IGN orthophoto background"), self.btn_ortho)
        self.btn_check = QPushButton(self.tr("Check"))
        row(
            grid,
            "services",
            self.tr("Pictures, terrain and address services"),
            self.btn_check,
        )
        row(grid, "processing", self.tr("QGIS Processing"))
        grid.setColumnStretch(1, 1)
        more.addLayout(grid)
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
                self.tr(
                    "filled in the form; positions are sent to data.geopf.fr, outside "
                    "France to OpenStreetMap"
                ),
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
            more.addWidget(check)
        height = QLabel(
            self.tr(
                "<b>Camera height and lens</b> are asked for each campaign, when "
                "its pictures come on screen. The height can be calibrated on a "
                "pedestrian crossing or a measured object."
            )
        )
        height.setWordWrap(True)
        more.addWidget(height)
        outer.addWidget(options)
        outer.addStretch(1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.btn_docs = buttons.addButton(
            self.tr("Documentation"), QDialogButtonBox.ButtonRole.HelpRole
        )
        buttons.rejected.connect(self.close)
        outer.addWidget(buttons)

        self.btn_docs.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(__uri_homepage__))
        )
        self.btn_folder.clicked.connect(self._folder)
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
        folder = self.controller.capture_folder()
        layers = self.controller.capture_layers()
        if layers:
            text = self.tr("{0} layer(s) ready").format(len(layers))
            if folder is not None:
                text = f"{folder.name}: {text}"
        elif folder is not None:
            text = self.tr("{0}: empty, create layers below").format(folder.name)
        else:
            text = self.tr("to choose")
        self._set("layers", bool(layers), text)
        self.create_row.setVisible(folder is not None and not layers)
        self.adjustSize()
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

    def _folder(self) -> None:
        before = self.controller.capture_folder()
        self.controller.ask_folder()
        self.refresh()
        if self.controller.capture_folder() != before:
            self.close()  # the panel takes it from here

    def _models(self) -> None:
        self.close()  # one window at a time
        self.controller.show_models()

    def _add_ortho(self) -> None:
        if not add_ortho(QgsProject.instance()):
            self._set("ortho", False, self.tr("the service did not answer"))
            return
        self.refresh()

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)
