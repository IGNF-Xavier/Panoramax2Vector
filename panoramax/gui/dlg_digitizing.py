#! python3  # noqa: E265

"""Dock panel driving the digitizing of objects from Panoramax pictures."""

from __future__ import annotations

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFieldProxyModel,
    QgsMapLayerProxyModel,
    QgsProject,
    QgsWkbTypes,
)
from qgis.gui import QgsCollapsibleGroupBox, QgsFieldComboBox, QgsMapLayerComboBox
from qgis.PyQt.QtCore import QCoreApplication, Qt, pyqtSignal
from qgis.PyQt.QtGui import QBrush, QColor
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from panoramax.logic.digitizing import DigitizingSession, SessionState

WGS84 = "EPSG:4326"

BANNER_STYLE_INFO = (
    "QLabel {background-color: #e3f2fd; color: #0d47a1; border: 1px solid "
    "#90caf9; border-radius: 3px; padding: 6px;}"
)
BANNER_STYLE_ERROR = (
    "QLabel {background-color: #ffebee; color: #b71c1c; border: 1px solid "
    "#ef9a9a; border-radius: 3px; padding: 6px;}"
)
BANNER_STYLE_WARNING = (
    "QLabel {background-color: #fff8e1; color: #e65100; border: 1px solid "
    "#ffcc80; border-radius: 3px; padding: 6px;}"
)


class DlgDigitizing(QWidget):
    """Panel used to capture objects by triangulating two sightings.

    Embedded in the lower pane of the picture viewer rather than living in its
    own dock: the whole workflow then fits in a single panel.
    """

    startRequested = pyqtSignal()
    undoRequested = pyqtSignal()
    removeVertexRequested = pyqtSignal()
    finishRequested = pyqtSignal()
    pinRequested = pyqtSignal()
    unpinRequested = pyqtSignal()
    refineRequested = pyqtSignal()
    cancelRequested = pyqtSignal()
    settingsChanged = pyqtSignal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("PanoramaxDigitizingPanel")
        self._build_ui()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        # -- target layer
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        self.cbo_layer = QgsMapLayerComboBox()
        if hasattr(Qgis, "LayerFilter"):
            # Qgis.LayerFilter replaces QgsMapLayerProxyModel.Filter since QGIS 3.34,
            # the latter being deprecated. Keep the old one for 3.28-3.32 support.
            # the explicit LayerFilters() matters: before QGIS 4, or-ing the
            # flags yields an int, which selects the deprecated overload
            self.cbo_layer.setFilters(
                Qgis.LayerFilters(
                    Qgis.LayerFilter.PointLayer
                    | Qgis.LayerFilter.LineLayer
                    | Qgis.LayerFilter.PolygonLayer
                )
            )
        else:
            self.cbo_layer.setFilters(
                QgsMapLayerProxyModel.Filter.PointLayer
                | QgsMapLayerProxyModel.Filter.LineLayer
                | QgsMapLayerProxyModel.Filter.PolygonLayer
            )
        self.cbo_layer.setToolTip(
            self.tr(
                "Layer receiving the captured objects. Its own attribute form "
                "will be opened once the geometry is complete."
            )
        )
        form.addRow(self.tr("Target layer"), self.cbo_layer)

        self.lbl_layer_info = QLabel()
        self.lbl_layer_info.setWordWrap(True)
        form.addRow("", self.lbl_layer_info)
        layout.addLayout(form)

        # -- everything below is optional: keep it folded away by default
        self.grp_options = QgsCollapsibleGroupBox(self.tr("Options"))
        self.grp_options.setCollapsed(True)
        form = QFormLayout(self.grp_options)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.chk_height = QCheckBox(self.tr("Measure height (extra aim at the top)"))
        self.chk_height.setToolTip(
            self.tr(
                "After the two aims locating the base, aim at the top of the "
                "object to deduce its height and its Z."
            )
        )
        form.addRow(self.chk_height)

        self.cbo_height_field = QgsFieldComboBox()
        self.cbo_height_field.setFilters(QgsFieldProxyModel.Filter.Numeric)
        self.cbo_height_field.setAllowEmptyFieldName(True)
        self.cbo_height_field.setEnabled(False)
        form.addRow(self.tr("Height field"), self.cbo_height_field)

        self.cbo_source_field = QgsFieldComboBox()
        self.cbo_source_field.setFilters(QgsFieldProxyModel.Filter.String)
        self.cbo_source_field.setAllowEmptyFieldName(True)
        self.cbo_source_field.setToolTip(
            self.tr(
                "Optional. Text field where the instance and the pictures used "
                "for the capture, with their shooting dates, are written "
                "automatically."
            )
        )
        form.addRow(self.tr("Source field"), self.cbo_source_field)

        self.cbo_dem = QgsMapLayerComboBox()
        if hasattr(Qgis, "LayerFilter"):
            self.cbo_dem.setFilters(Qgis.LayerFilter.RasterLayer)
        else:
            self.cbo_dem.setFilters(QgsMapLayerProxyModel.Filter.RasterLayer)
        self.cbo_dem.setAllowEmptyLayer(True, self.tr("None (relative Z)"))
        self.cbo_dem.setLayer(None)
        self.cbo_dem.setToolTip(
            self.tr(
                "Optional elevation raster used to turn the relative height "
                "into an absolute Z."
            )
        )
        form.addRow(self.tr("Elevation model"), self.cbo_dem)

        self.spin_heading = QDoubleSpinBox()
        self.spin_heading.setRange(-180.0, 180.0)
        self.spin_heading.setSingleStep(0.5)
        self.spin_heading.setValue(0.0)
        self.spin_heading.setSuffix(" °")
        self.spin_heading.setToolTip(
            self.tr(
                "Rotates every aim by a fixed angle. Use it when the orange ray "
                "drawn on the map is consistently off to one side: adjust until "
                "it points at the object. The value is remembered."
            )
        )
        form.addRow(self.tr("Heading correction"), self.spin_heading)

        self.lbl_calibration = QLabel()
        self.lbl_calibration.setWordWrap(True)
        form.addRow("", self.lbl_calibration)

        advanced_layout = form
        self.spin_angular = QDoubleSpinBox()
        self.spin_angular.setRange(0.1, 10.0)
        self.spin_angular.setSingleStep(0.1)
        self.spin_angular.setValue(1.5)
        self.spin_angular.setSuffix(" °")
        self.spin_angular.setToolTip(
            self.tr("Pointing accuracy, including the picture heading uncertainty.")
        )
        advanced_layout.addRow(self.tr("Aim accuracy"), self.spin_angular)

        self.spin_position = QDoubleSpinBox()
        self.spin_position.setRange(0.0, 25.0)
        self.spin_position.setSingleStep(0.5)
        self.spin_position.setValue(4.0)
        self.spin_position.setSuffix(" m")
        self.spin_position.setToolTip(
            self.tr("Planimetric accuracy of the shooting positions (GNSS).")
        )
        advanced_layout.addRow(
            self.tr("Shooting position accuracy"), self.spin_position
        )
        layout.addWidget(self.grp_options)

        # -- state banner
        self.lbl_state = QLabel()
        self.lbl_state.setWordWrap(True)
        self.lbl_state.setStyleSheet(BANNER_STYLE_INFO)
        layout.addWidget(self.lbl_state)

        # -- vertices table
        self.tbl_vertices = QTableWidget(0, 6)
        self.tbl_vertices.setHorizontalHeaderLabels(
            [
                self.tr("#"),
                self.tr("X"),
                self.tr("Y"),
                self.tr("Z"),
                self.tr("Angle"),
                self.tr("Accuracy"),
            ]
        )
        self.tbl_vertices.verticalHeader().setVisible(False)
        self.tbl_vertices.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.tbl_vertices.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_vertices.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        self.tbl_vertices.setMaximumHeight(90)
        layout.addWidget(self.tbl_vertices, 1)

        # -- buttons
        buttons = QGridLayout()
        self.btn_start = QPushButton(self.tr("New object"))
        self.btn_undo = QPushButton(self.tr("Cancel aim"))
        self.btn_remove = QPushButton(self.tr("Delete vertex"))
        self.btn_finish = QPushButton(self.tr("Finish and fill the form"))
        self.btn_cancel = QPushButton(self.tr("Abort"))
        self.btn_pin = QPushButton(self.tr("Pin 2nd view"))
        self.btn_refine = QPushButton(self.tr("Add an aim to last vertex"))
        self.btn_refine.setToolTip(
            self.tr(
                "Aim at the same vertex from one more picture. Three or more "
                "aims average out the pointing noise and reveal an aim that "
                "does not agree with the others."
            )
        )
        self.btn_unpin = QPushButton(self.tr("Close 2nd view"))
        self.btn_unpin.setToolTip(self.tr("Hide the pinned picture."))
        self.btn_pin.setToolTip(
            self.tr(
                "Freeze the picture on screen in a separate panel. The main "
                "viewer stays free, so both sightings can be taken in pictures "
                "that are far apart or in different sequences."
            )
        )
        buttons.addWidget(self.btn_start, 0, 0)
        buttons.addWidget(self.btn_undo, 0, 1)
        buttons.addWidget(self.btn_remove, 1, 0)
        buttons.addWidget(self.btn_cancel, 1, 1)
        buttons.addWidget(self.btn_refine, 2, 0, 1, 2)
        buttons.addWidget(self.btn_pin, 3, 0)
        buttons.addWidget(self.btn_unpin, 3, 1)
        buttons.addWidget(self.btn_finish, 4, 0, 1, 2)
        layout.addLayout(buttons)

        # -- wiring
        self.btn_start.clicked.connect(self.startRequested)
        self.btn_undo.clicked.connect(self.undoRequested)
        self.btn_remove.clicked.connect(self.removeVertexRequested)
        self.btn_finish.clicked.connect(self.finishRequested)
        self.btn_cancel.clicked.connect(self.cancelRequested)
        self.btn_pin.clicked.connect(self.pinRequested)
        self.btn_unpin.clicked.connect(self.unpinRequested)
        self.btn_refine.clicked.connect(self.refineRequested)
        self.chk_height.toggled.connect(self.cbo_height_field.setEnabled)
        self.chk_height.toggled.connect(self.settingsChanged)
        self.spin_angular.valueChanged.connect(self.settingsChanged)
        self.spin_heading.valueChanged.connect(self.settingsChanged)
        self.spin_position.valueChanged.connect(self.settingsChanged)
        self.cbo_layer.layerChanged.connect(self._on_layer_changed)
        self._on_layer_changed(self.cbo_layer.currentLayer())

    # ------------------------------------------------------------------
    # Accessors
    # ------------------------------------------------------------------

    def target_layer(self):
        """Vector layer currently selected as the capture target."""
        return self.cbo_layer.currentLayer()

    def dem_layer(self):
        """Optional elevation raster."""
        return self.cbo_dem.currentLayer()

    def source_field(self) -> str:
        """Name of the field receiving the picture references, may be empty."""
        return self.cbo_source_field.currentField() or ""

    def height_field(self) -> str:
        """Name of the field receiving the measured height, may be empty."""
        return self.cbo_height_field.currentField() or ""

    def measure_height(self) -> bool:
        return self.chk_height.isChecked()

    def set_calibration_status(self, text: str, level: str = "info") -> None:
        """Show how far the current heading calibration can be trusted.

        :param text: message to display under the correction spin box
        :param level: ``info``, ``warning`` or ``muted``
        """
        colors = {
            "info": "#2e7d32",
            "warning": "#e65100",
            "muted": "#757575",
        }
        weight = "bold" if level == "warning" else "normal"
        self.lbl_calibration.setStyleSheet(
            f"QLabel {{color: {colors.get(level, '#757575')}; "
            f"font-weight: {weight};}}"
        )
        self.lbl_calibration.setText(text)

    def heading_offset(self) -> float:
        """Correction applied to every aim, in degrees."""
        return self.spin_heading.value()

    def set_heading_offset(self, value: float) -> None:
        """Restore a previously saved correction without firing a refresh."""
        self.spin_heading.blockSignals(True)
        self.spin_heading.setValue(float(value or 0.0))
        self.spin_heading.blockSignals(False)

    def angular_accuracy(self) -> float:
        return self.spin_angular.value()

    def position_accuracy(self) -> float:
        return self.spin_position.value()

    # ------------------------------------------------------------------
    # Refresh
    # ------------------------------------------------------------------

    def _on_layer_changed(self, layer) -> None:
        self.cbo_height_field.setLayer(layer)
        self.cbo_source_field.setLayer(layer)
        if layer is None:
            self.lbl_layer_info.setText(
                self.tr("Select the layer that will receive the objects.")
            )
            return
        geometry_label = QgsWkbTypes.displayString(layer.wkbType())
        editable = (
            self.tr("editing enabled")
            if layer.isEditable()
            else self.tr("editing disabled - it will be started for you")
        )
        self.lbl_layer_info.setText(f"{geometry_label} - {editable}")

    def set_message(self, text: str, level: str = "info") -> None:
        """Display an instruction or an error in the banner.

        :param text: message to display
        :param level: ``info``, ``warning`` or ``error``
        """
        styles = {
            "info": BANNER_STYLE_INFO,
            "warning": BANNER_STYLE_WARNING,
            "error": BANNER_STYLE_ERROR,
        }
        self.lbl_state.setStyleSheet(styles.get(level, BANNER_STYLE_INFO))
        self.lbl_state.setText(text)

    def refresh(self, session: DigitizingSession) -> None:
        """Synchronise buttons and table with the session state."""
        active = session.is_active
        layer = self.target_layer()
        self.btn_start.setEnabled(not active and layer is not None)
        self.btn_undo.setEnabled(
            active
            and (
                session.pending is not None or session.state is SessionState.AWAIT_APEX
            )
        )
        self.btn_remove.setEnabled(active and bool(session.vertices))
        self.btn_refine.setEnabled(
            active
            and bool(session.vertices)
            and session.state is not SessionState.AWAIT_SECOND
        )
        self.btn_cancel.setEnabled(active)
        self.cbo_layer.setEnabled(not active)
        self.chk_height.setEnabled(not active)

        required = self._required_vertices(layer)
        self.btn_finish.setEnabled(
            active
            and len(session.vertices) >= required
            and session.state is not SessionState.AWAIT_SECOND
        )
        self._fill_table(session, layer)

    @staticmethod
    def _required_vertices(layer) -> int:
        """Minimum number of vertices for the geometry type of a layer."""
        if layer is None:
            return 1
        geometry_type = layer.geometryType()
        if geometry_type == QgsWkbTypes.GeometryType.LineGeometry:
            return 2
        if geometry_type == QgsWkbTypes.GeometryType.PolygonGeometry:
            return 3
        return 1

    def _fill_table(self, session: DigitizingSession, layer) -> None:
        transform = None
        if layer is not None and layer.crs().isValid():
            transform = QgsCoordinateTransform(
                QgsCoordinateReferenceSystem(WGS84),
                layer.crs(),
                QgsProject.instance(),
            )
        self.tbl_vertices.setRowCount(len(session.vertices))
        for row, vertex in enumerate(session.vertices):
            point = vertex.point
            if transform is not None:
                try:
                    point = transform.transform(point)
                except Exception:  # noqa: BLE001 - keep the panel alive
                    point = vertex.point
            precision = 3 if abs(point.x()) > 180 else 7
            values = [
                str(row + 1),
                f"{point.x():.{precision}f}",
                f"{point.y():.{precision}f}",
                "-" if vertex.height is None else f"{vertex.z:.2f}",
                f"{vertex.result.intersection_angle:.0f}°",
                f"± {vertex.result.horizontal_accuracy:.1f} m",
            ]
            tooltip = self._vertex_tooltip(vertex)
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(tooltip)
                if vertex.notes:
                    item.setForeground(QBrush(QColor(183, 28, 28)))
                self.tbl_vertices.setItem(row, column, item)
        self.tbl_vertices.scrollToBottom()

    @staticmethod
    def _vertex_tooltip(vertex) -> str:
        """Detail of the two sightings, to tell which one is off."""
        lines = []
        for index, sighting in enumerate(vertex.sightings, start=1):
            distance = vertex.result.distances[index - 1]
            lines.append(
                f"Aim {index}: azimuth {sighting.azimuth:.1f}°, "
                f"elevation {sighting.elevation:+.1f}°, "
                f"{distance:.1f} m  [{sighting.picture_id[:8]}]"
            )
        if vertex.camera_height is not None:
            lines.append(f"Deduced camera height: {vertex.camera_height:.1f} m")
        lines.extend(vertex.notes)
        return "\n".join(lines)

    def tr(self, message: str) -> str:
        """Get the translation for a string using Qt translation API."""
        return QCoreApplication.translate(self.__class__.__name__, message)
