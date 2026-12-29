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
from qgis.PyQt.QtGui import QBrush, QColor, QIcon
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from panoramax.gui.model_dots import dot_icon
from panoramax.gui.wdg_kinds import KindChooser
from panoramax.gui.wdg_models import ModelsPage
from panoramax.gui.wdg_settings import SettingsPage
from panoramax.gui.wdg_survey import SurveyPage
from panoramax.logic.digitizing import DigitizingSession, SessionState
from panoramax.logic.photogrammetry import is_camera_height_plausible

WGS84 = "EPSG:4326"

#: The tabs of the panel, in order.
TABS = ("capture", "survey", "models", "settings")

#: The one action that moves the capture forward stands out.
PRIMARY_STYLE = (
    "QPushButton:enabled {background-color: #1f4e8c; color: white; border: none; "
    "border-radius: 4px; padding: 3px; font-weight: bold;}"
    "QPushButton:enabled:hover {background-color: #2a62ab;}"
)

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


class Paragraph(QLabel):
    """A wrapped text kept whole: a scrolling page does not ask for its height."""

    def __init__(self) -> None:
        super().__init__()
        self.setWordWrap(True)

    def setText(self, text: str) -> None:  # noqa: N802 - Qt name
        super().setText(text)
        self._fit()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt name
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        # a minimum already set would be given back as the height wanted
        self.setMinimumHeight(0)
        self.setMinimumHeight(max(self.heightForWidth(self.width()), 0))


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
    useHeightRequested = pyqtSignal()
    restoreHeightRequested = pyqtSignal()
    referenceChanged = pyqtSignal()
    objectMeasureRequested = pyqtSignal()
    calibrateRequested = pyqtSignal()
    calibrationApplied = pyqtSignal()
    calibrationCancelled = pyqtSignal()
    calibrationPostponed = pyqtSignal()
    fixRequested = pyqtSignal()
    fixClosed = pyqtSignal()
    fixRemoveRequested = pyqtSignal()
    fixApplyRequested = pyqtSignal()
    fixReferenceChanged = pyqtSignal(str)
    tabChanged = pyqtSignal(str)  # picked by the user: see TABS
    settingsChanged = pyqtSignal()
    lensChosen = pyqtSignal(str)  # key of the model, empty for none
    lensImportRequested = pyqtSignal()
    surveyRequested = pyqtSignal()
    rechooseRequested = pyqtSignal()
    lensConfirmed = pyqtSignal(str)  # answer about new pictures, empty for none
    suggestedViewRequested = pyqtSignal()
    saveFormRequested = pyqtSignal()
    topRequested = pyqtSignal()
    checkRequested = pyqtSignal()
    uncheckRequested = pyqtSignal()
    closeFormRequested = pyqtSignal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("PanoramaxDigitizingPanel")
        self._height_asked = False
        self._asked = ""  # the questions waiting on the capture tab
        self._capturing = self._active = self._by_sight = False
        self._summary = ""
        self._build_ui()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        whole = QVBoxLayout(self)
        whole.setContentsMargins(0, 0, 0, 0)

        # shown on the other tabs while a question waits on the capture one
        self.lbl_waiting = QLabel(
            self.tr(
                "A question about these pictures is waiting: "
                "<a href='capture'>answer it</a>."
            )
        )
        self.lbl_waiting.setWordWrap(True)
        self.lbl_waiting.setStyleSheet(BANNER_STYLE_WARNING)
        self.lbl_waiting.setVisible(False)
        self.lbl_waiting.linkActivated.connect(self.go_to)
        whole.addWidget(self.lbl_waiting)

        # everything is a tab of the panel: never a window over QGIS
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        whole.addWidget(self.tabs)
        capture_page = QWidget()
        outer = QVBoxLayout(capture_page)
        outer.setContentsMargins(0, 0, 0, 0)
        self.survey = SurveyPage(PRIMARY_STYLE)
        self.models = ModelsPage()
        self.settings = SettingsPage()
        for page, title in zip(
            (capture_page, self.survey, self.models, self.settings),
            (self.tr("Capture"), self.tr("Survey"), self.tr("Models"),
             self.tr("Settings")),
        ):  # fmt: skip
            # each tab scrolls by itself, so that the tabs stay in sight
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setWidget(page)
            self.tabs.addTab(scroll, title)
        self.tabs.currentChanged.connect(lambda _: self._tab_picked())
        self.capture_box = QWidget()
        outer.addWidget(self.capture_box)
        layout = QVBoxLayout(self.capture_box)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        # -- what the object aimed at is, chosen among everything
        self.chooser = KindChooser()
        self.chooser.setVisible(False)
        layout.addWidget(self.chooser)
        self.btn_rechoose = QPushButton()
        self.btn_rechoose.setVisible(False)
        self.btn_rechoose.clicked.connect(
            lambda _=False: self.rechooseRequested.emit()
        )
        layout.addWidget(self.btn_rechoose)

        # -- asked when the pictures of a new campaign come on screen
        self.campaign_box = QWidget()
        self.campaign_box.setObjectName("campaign")
        self.campaign_box.setStyleSheet(
            "QWidget#campaign {background: #fff3e0; border: 1px solid #fb8c00;"
            " border-radius: 4px;}"
        )
        self.campaign_box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        question = QVBoxLayout(self.campaign_box)
        self.lbl_campaign = QLabel()
        self.lbl_campaign.setWordWrap(True)
        self.lbl_campaign.setStyleSheet("QLabel {color: #6d3200;}")
        question.addWidget(self.lbl_campaign)
        answers = QHBoxLayout()
        self.btn_campaign_calibrate = QPushButton(self.tr("Calibrate now"))
        self.btn_campaign_calibrate.clicked.connect(self.calibrateRequested)
        self.btn_campaign_later = QPushButton(self.tr("Later"))
        self.btn_campaign_later.clicked.connect(self.calibrationPostponed)
        answers.addWidget(self.btn_campaign_calibrate, 1)
        answers.addWidget(self.btn_campaign_later)
        question.addLayout(answers)
        self.campaign_box.setVisible(False)
        layout.addWidget(self.campaign_box)

        # -- asked when flat pictures of a new campaign carry no lens model
        self.lens_box = QWidget()
        self.lens_box.setObjectName("lens")
        self.lens_box.setStyleSheet(
            "QWidget#lens {background: #fff3e0; border: 1px solid #fb8c00;"
            " border-radius: 4px;}"
        )
        self.lens_box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        question = QVBoxLayout(self.lens_box)
        self.lbl_lens_question = QLabel()
        self.lbl_lens_question.setWordWrap(True)
        self.lbl_lens_question.setStyleSheet("QLabel {color: #6d3200;}")
        question.addWidget(self.lbl_lens_question)
        answers = QHBoxLayout()
        self._proposed_lens = ""
        self.btn_lens_use = QPushButton(self.tr("Use this model"))
        self.btn_lens_use.clicked.connect(
            lambda _=False: self.lensConfirmed.emit(self._proposed_lens)
        )
        self.btn_lens_import = QPushButton(self.tr("Import..."))
        self.btn_lens_import.clicked.connect(
            lambda _=False: self.lensImportRequested.emit()
        )
        self.btn_lens_none = QPushButton(self.tr("No correction"))
        self.btn_lens_none.clicked.connect(
            lambda _=False: self.lensConfirmed.emit("")
        )
        answers.addWidget(self.btn_lens_use, 1)
        answers.addWidget(self.btn_lens_import)
        answers.addWidget(self.btn_lens_none)
        question.addLayout(answers)
        self.lens_box.setVisible(False)
        layout.addWidget(self.lens_box)

        # -- target layer
        form = QFormLayout()
        self.form_layers = form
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
        # -- what is surveyed, and the way to change it
        self.survey_row = QWidget()
        survey = QHBoxLayout(self.survey_row)
        survey.setContentsMargins(0, 0, 0, 0)
        self.lbl_survey = QLabel()
        self.lbl_survey.setTextFormat(Qt.TextFormat.RichText)
        self.lbl_survey.setWordWrap(True)
        survey.addWidget(self.lbl_survey, 1)
        self.btn_change_survey = QPushButton(self.tr("Change..."))
        self.btn_change_survey.setFlat(True)
        self.btn_change_survey.clicked.connect(
            lambda _=False: self.surveyRequested.emit()
        )
        survey.addWidget(self.btn_change_survey)
        self.survey_row.setVisible(False)
        form.addRow(self.survey_row)
        self.btn_survey = QPushButton(self.tr("Choose what I survey..."))
        self.btn_survey.setStyleSheet(PRIMARY_STYLE)
        self.btn_survey.setMinimumHeight(30)
        self.btn_survey.clicked.connect(lambda _=False: self.surveyRequested.emit())
        form.addRow(self.btn_survey)

        form.addRow(self.tr("Target layer"), self.cbo_layer)

        self.lbl_layer_info = QLabel()
        self.lbl_layer_info.setWordWrap(True)
        form.addRow("", self.lbl_layer_info)

        layout.addLayout(form)

        # -- how objects are aimed at, set in the settings tab
        self.btn_options = QPushButton()
        self.btn_options.setFlat(True)
        self.btn_options.setStyleSheet(
            "QPushButton {color: #1f4e8c; text-align: left;}"
        )
        self.btn_options.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_options.clicked.connect(lambda _=False: self.go_to("settings"))
        layout.addWidget(self.btn_options)

        # -- state, vertices and buttons: filled below, shown above the settings
        actions = QVBoxLayout()
        layout.addLayout(actions)

        # -- the campaign of the picture on screen: what depends on it
        self.context_box = QWidget()
        self.context_box.setVisible(False)
        context = QVBoxLayout(self.context_box)
        context.setContentsMargins(0, 0, 0, 0)
        self.lbl_context = QLabel()
        self.lbl_context.setWordWrap(True)
        self.lbl_context.setStyleSheet("font-weight: bold;")
        context.addWidget(self.lbl_context)

        # -- the campaign itself: its height, lens and position
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        # the height is a proposal: always in sight, and free to be replaced
        height_row = QHBoxLayout()
        self.spin_camera_height = QDoubleSpinBox()
        self.spin_camera_height.setRange(0.5, 5.0)
        self.spin_camera_height.setDecimals(2)
        self.spin_camera_height.setSingleStep(0.05)
        self.spin_camera_height.setValue(2.0)
        self.spin_camera_height.setSuffix(" m")
        self.spin_camera_height.setKeyboardTracking(False)  # not at every digit
        self.spin_camera_height.setToolTip(
            self.tr(
                "Height of the camera above the ground, used by single aims. Type "
                "your own value to replace the calibrated or proposed one. "
                "Remembered for each camera, author and day."
            )
        )
        self.btn_calibrate = QPushButton(self.tr("Calibrate..."))
        self.btn_calibrate.setToolTip(
            self.tr(
                "Deduce the camera height from the width of crossing stripes, "
                "painted 0.50 m wide, or from the height of an object you measured."
            )
        )
        height_row.addWidget(self.spin_camera_height, 1)
        height_row.addWidget(self.btn_calibrate)
        form.addRow(self.tr("Camera height"), height_row)
        self.lbl_height = QLabel()
        self.lbl_height.setWordWrap(True)
        form.addRow("", self.lbl_height)
        self.btn_use_height = QPushButton(self.tr("Take it from the last vertex"))
        self.btn_use_height.setToolTip(
            self.tr(
                "Take the height deduced from the last vertex located with two "
                "aims. Only if both aims were on the object foot."
            )
        )
        self.btn_use_height.setVisible(False)
        form.addRow("", self.btn_use_height)

        # -- flat pictures only: a wide lens has to be modelled
        self.lens_row = QWidget()
        lens_row = QHBoxLayout(self.lens_row)
        lens_row.setContentsMargins(0, 0, 0, 0)
        self.cbo_lens = QComboBox()
        self.cbo_lens.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.cbo_lens.setMinimumContentsLength(18)
        self.cbo_lens.setToolTip(
            self.tr(
                "Flat picture: a wide lens does not draw like a pinhole. Without the "
                "right model, aims away from the centre are wrong by several degrees."
            )
        )
        self.cbo_lens.activated.connect(
            self._on_lens_activated
        )
        lens_row.addWidget(self.cbo_lens, 1)
        self.btn_import_lens = QPushButton(self.tr("Import..."))
        self.btn_import_lens.setToolTip(
            self.tr("Add the lens model of your camera, a JSON file.")
        )
        self.btn_import_lens.clicked.connect(self.lensImportRequested)
        lens_row.addWidget(self.btn_import_lens)
        self.lbl_lens = QLabel(self.tr("Lens"))
        form.addRow(self.lbl_lens, self.lens_row)
        self.set_lenses(None)

        self.lbl_position = QLabel()
        self.lbl_position.setWordWrap(True)
        form.addRow(self.tr("Shot position"), self.lbl_position)
        self.btn_fix = QPushButton(self.tr("Fix the position (optional)..."))
        self.btn_fix.setToolTip(
            self.tr(
                "Aim at a mark of the ground and point where it really is on the "
                "orthophoto: the shooting positions of the campaign move by the gap."
            )
        )
        self.btn_fix.setVisible(False)
        self.btn_fix.clicked.connect(lambda _=False: self.fixRequested.emit())
        form.addRow("", self.btn_fix)
        self.btn_restore_height = QPushButton()
        self.btn_restore_height.setVisible(False)
        self.btn_restore_height.clicked.connect(self.restoreHeightRequested)
        form.addRow("", self.btn_restore_height)
        context.addLayout(form)
        layout.addWidget(self.context_box)

        # -- everything below is optional: it lives in the settings tab
        self.grp_options = QgsCollapsibleGroupBox(self.tr("Options"))
        self.grp_options.setSaveCollapsedState(False)
        self.grp_options.setCollapsed(False)
        form = QFormLayout(self.grp_options)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.chk_single = QCheckBox(self.tr("Single aim (object foot on the ground)"))
        self.chk_single.setToolTip(
            self.tr(
                "Locate a point from one aim at the foot of the object, using "
                "the camera height and the terrain model. Reliable for close "
                "objects only."
            )
        )
        form.addRow(self.chk_single)
        self.chk_pair = QCheckBox(self.tr("Next picture alongside"))
        self.chk_pair.setChecked(True)
        self.chk_pair.setToolTip(
            self.tr(
                "Show two consecutive pictures of the sequence. The arrows move "
                "both by one, and each keeps the aims taken in it."
            )
        )
        form.addRow(self.chk_pair)
        self.chk_height = QCheckBox(self.tr("Measure height (extra aim at the top)"))
        self.chk_height.setToolTip(
            self.tr(
                "After the two aims locating the base, aim at the top of the "
                "object to deduce its height and its Z."
            )
        )
        form.addRow(self.chk_height)

        self.chk_third = QCheckBox(self.tr("Three aims per point (check)"))
        self.chk_third.setToolTip(
            self.tr(
                "Two aims always cross somewhere: only a third one shows that one of "
                "them is wrong. After the second aim, a third one is asked for."
            )
        )
        form.addRow(self.chk_third)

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

        self.chk_terrain = QCheckBox(
            self.tr("IGN terrain altitude (LiDAR HD, RGE ALTI)")
        )
        self.chk_terrain.setChecked(True)
        self.chk_terrain.setToolTip(
            self.tr(
                "When no elevation raster is selected above, ask the French "
                "Géoplateforme for the ground altitude. The positions of the "
                "objects and shots are sent to data.geopf.fr."
            )
        )
        form.addRow(self.chk_terrain)

        self.chk_tilt = QCheckBox(self.tr("Correct camera tilt"))
        self.chk_tilt.setChecked(True)
        self.chk_tilt.setToolTip(
            self.tr(
                "Use the pitch and roll declared by the picture. Untick if a "
                "camera declares a tilt its pictures no longer have."
            )
        )
        form.addRow(self.chk_tilt)

        self.chk_autosave = QCheckBox(
            self.tr("Open the form as soon as a point is reliable")
        )
        self.chk_autosave.setChecked(True)
        self.chk_autosave.setToolTip(
            self.tr(
                "On a point layer, go straight to the form of the object. An "
                "unreliable point always waits for you."
            )
        )
        form.addRow(self.chk_autosave)

        self.chk_geocode = QCheckBox(self.tr("Address and municipality"))
        self.chk_geocode.setChecked(True)
        self.chk_geocode.setToolTip(
            self.tr(
                "Fill the address, postcode, INSEE code and municipality fields of "
                "the layer: the address of the cadastral parcel from the "
                "Géoplateforme, OpenStreetMap outside France. The position of the "
                "object is sent to data.geopf.fr, and outside France to "
                "nominatim.openstreetmap.org."
            )
        )
        form.addRow(self.chk_geocode)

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
            self.tr(
                "Planimetric accuracy assumed for the shooting positions, when a "
                "picture does not publish its own."
            )
        )
        advanced_layout.addRow(
            self.tr("Shooting position accuracy"), self.spin_position
        )
        self.settings.options_layout.addWidget(self.grp_options)

        # -- state banner
        self.lbl_state = QLabel()
        self.lbl_state.setWordWrap(True)
        self.lbl_state.setStyleSheet(BANNER_STYLE_INFO)
        self.lbl_state.setVisible(False)  # until there is something to say
        actions.addWidget(self.lbl_state)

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
        actions.addWidget(self.tbl_vertices)

        # -- buttons
        buttons = QGridLayout()
        self.btn_start = QPushButton(self.tr("New object"))
        self.btn_undo = QPushButton(self.tr("Cancel aim"))
        self.btn_remove = QPushButton(self.tr("Delete vertex"))
        self.btn_finish = QPushButton(self.tr("Finish and fill the form"))
        self.btn_cancel = QPushButton(self.tr("Abort"))
        self.btn_pin = QPushButton(self.tr("Pin this picture"))
        self.btn_refine = QPushButton(self.tr("Aim again at the last point"))
        self.btn_refine.setToolTip(
            self.tr(
                "Aim at the same vertex from one more picture. Three or more "
                "aims average out the pointing noise and reveal an aim that "
                "does not agree with the others."
            )
        )
        self.btn_unpin = QPushButton(self.tr("Unpin"))
        self.btn_unpin.setToolTip(self.tr("Forget the pinned picture."))
        self.btn_pin.setToolTip(
            self.tr(
                "Freeze the picture on screen in a separate panel. The main "
                "viewer stays free, so both sightings can be taken in pictures "
                "that are far apart or in different sequences."
            )
        )
        # only the buttons that apply are shown, the main one first
        self.btn_start.setStyleSheet(PRIMARY_STYLE)
        self.btn_finish.setStyleSheet(PRIMARY_STYLE)
        self.btn_start.setMinimumHeight(30)
        self.btn_finish.setMinimumHeight(30)
        self.btn_suggested = QPushButton()
        self.btn_suggested.setStyleSheet(PRIMARY_STYLE)
        self.btn_suggested.setMinimumHeight(30)
        self.btn_suggested.setToolTip(
            self.tr(
                "Show, beside the picture of the first aim, a shot well placed for "
                "the second one. The green squares on the map locate them."
            )
        )
        self.btn_suggested.setVisible(False)
        buttons.addWidget(self.btn_suggested, 6, 0, 1, 2)
        buttons.addWidget(self.btn_start, 0, 0, 1, 2)
        buttons.addWidget(self.btn_finish, 1, 0, 1, 2)
        buttons.addWidget(self.btn_undo, 2, 0, 1, 2)
        buttons.addWidget(self.btn_refine, 3, 0, 1, 2)
        # side by side, or the whole width for whichever is shown alone
        row = QHBoxLayout()
        row.addWidget(self.btn_remove)
        row.addWidget(self.btn_cancel)
        buttons.addLayout(row, 4, 0, 1, 2)
        buttons.addWidget(self.btn_pin, 5, 0, 1, 2)
        buttons.addWidget(self.btn_unpin, 5, 0, 1, 2)
        self.btn_unpin.setVisible(False)
        actions.addLayout(buttons)

        self.lbl_keys = QLabel(
            self.tr(
                "In a picture: wheel to zoom, \u2190 \u2192 to move along, Esc "
                "cancels the aim, Enter finishes, Backspace deletes a vertex."
            )
        )
        self.lbl_keys.setWordWrap(True)
        self.lbl_keys.setStyleSheet("QLabel {color: #757575;}")
        layout.addWidget(self.lbl_keys)
        layout.addStretch(1)

        # -- form of the captured object, in place of the controls
        self.form_box = QWidget()
        self.form_box.setVisible(False)
        outer.addWidget(self.form_box)
        form_layout = QVBoxLayout(self.form_box)
        form_layout.setContentsMargins(6, 6, 6, 6)
        self.lbl_form = QLabel()
        self.lbl_form.setStyleSheet("QLabel {font-weight: bold;}")
        form_layout.addWidget(self.lbl_form)
        self.lbl_form_error = QLabel()
        self.lbl_form_error.setWordWrap(True)
        self.lbl_form_error.setStyleSheet(BANNER_STYLE_ERROR)
        self.lbl_form_error.setVisible(False)
        form_layout.addWidget(self.lbl_form_error)
        row = QHBoxLayout()
        self.btn_save = QPushButton(self.tr("Save the object"))
        self.btn_save.setStyleSheet(PRIMARY_STYLE)
        self.btn_save.setMinimumHeight(30)
        self.btn_back = QPushButton(self.tr("Back to the capture"))
        row.addWidget(self.btn_save, 2)
        row.addWidget(self.btn_back, 1)
        form_layout.addLayout(row)
        self.btn_top = QPushButton(self.tr("Measure the height (aim at the top)"))
        self.btn_top.setToolTip(
            self.tr(
                "Then aim at the top of the object, in the picture where you aimed "
                "at its foot: the height is written in the form."
            )
        )
        self.btn_top.setVisible(False)
        form_layout.addWidget(self.btn_top)
        checks = QHBoxLayout()
        self.btn_check = QPushButton(self.tr("Aim again at the same object"))
        self.btn_check.setToolTip(
            self.tr(
                "Aim once more from another picture, as many times as wanted: the "
                "position is adjusted on every aim, and a wrong one shows."
            )
        )
        self.btn_uncheck = QPushButton(self.tr("Remove the last aim"))
        checks.addWidget(self.btn_check, 1)
        checks.addWidget(self.btn_uncheck)
        form_layout.addLayout(checks)
        self.lbl_aims = QLabel()
        self.lbl_aims.setWordWrap(True)
        form_layout.addWidget(self.lbl_aims)
        self.form_holder = QVBoxLayout()
        form_layout.addLayout(self.form_holder, 1)
        self._form = None

        # -- camera height calibration, in place of the controls while it runs
        self.calibration_box = QWidget()
        self.calibration_box.setVisible(False)
        box = QVBoxLayout(self.calibration_box)
        box.setContentsMargins(6, 6, 6, 6)
        self.lbl_steps = QLabel()
        self.lbl_steps.setWordWrap(True)
        self.lbl_steps.setStyleSheet(BANNER_STYLE_WARNING)
        box.addWidget(self.lbl_steps)
        self.cbo_reference = QComboBox()
        self.cbo_reference.addItem(self.tr("Pedestrian crossing stripe (width)"))
        self.cbo_reference.addItem(self.tr("Object of known height"))
        box.addWidget(self.cbo_reference)
        self.width_box = QWidget()
        width_row = QHBoxLayout(self.width_box)
        width_row.setContentsMargins(0, 0, 0, 0)
        width_row.addWidget(QLabel(self.tr("Real width")))
        self.spin_width = QDoubleSpinBox()
        self.spin_width.setRange(0.05, 50.0)
        self.spin_width.setSingleStep(0.05)
        self.spin_width.setValue(0.5)
        self.spin_width.setSuffix(" m")
        width_row.addWidget(self.spin_width, 1)
        box.addWidget(self.width_box)
        self.object_box = QWidget()
        object_row = QHBoxLayout(self.object_box)
        object_row.setContentsMargins(0, 0, 0, 0)
        object_row.addWidget(QLabel(self.tr("Real height")))
        self.spin_object_height = QDoubleSpinBox()
        self.spin_object_height.setRange(0.1, 15.0)
        self.spin_object_height.setDecimals(2)
        self.spin_object_height.setSingleStep(0.05)
        self.spin_object_height.setValue(1.0)
        self.spin_object_height.setSuffix(" m")
        object_row.addWidget(self.spin_object_height, 1)
        self.btn_add_object = QPushButton(self.tr("Add the measure"))
        object_row.addWidget(self.btn_add_object)
        self.object_box.setVisible(False)
        box.addWidget(self.object_box)
        self.lbl_advice = QLabel()
        self.lbl_advice.setWordWrap(True)
        self.lbl_advice.setStyleSheet("QLabel {color: #757575;}")
        box.addWidget(self.lbl_advice)
        self._show_reference()
        self.cbo_reference.currentIndexChanged.connect(self._show_reference)
        self.cbo_reference.currentIndexChanged.connect(
            lambda _: self.referenceChanged.emit()
        )
        self.btn_add_object.clicked.connect(self.objectMeasureRequested)
        self.lbl_measures = QLabel()
        self.lbl_measures.setWordWrap(True)
        box.addWidget(self.lbl_measures)
        row = QHBoxLayout()
        self.btn_apply_height = QPushButton(self.tr("Use this height"))
        self.btn_apply_height.setStyleSheet(PRIMARY_STYLE)
        self.btn_apply_height.setMinimumHeight(30)
        self.btn_stop_calibration = QPushButton(self.tr("Cancel"))
        row.addWidget(self.btn_apply_height, 2)
        row.addWidget(self.btn_stop_calibration, 1)
        box.addLayout(row)
        box.addStretch(1)
        outer.addWidget(self.calibration_box)

        # -- position of the campaign, fixed on landmarks
        self.fix_box = QWidget()
        self.fix_box.setVisible(False)
        box = QVBoxLayout(self.fix_box)
        box.setContentsMargins(6, 6, 6, 6)
        title = QLabel(self.tr("Fix the position of this campaign"))
        title.setStyleSheet("font-weight: bold; font-size: 14px;")
        title.setWordWrap(True)
        box.addWidget(title)
        self.lbl_fix_step = QLabel()
        self.lbl_fix_step.setWordWrap(True)
        self.lbl_fix_step.setStyleSheet(BANNER_STYLE_INFO)
        box.addWidget(self.lbl_fix_step)
        row = QHBoxLayout()
        row.addWidget(QLabel(self.tr("Point on")))
        self.cbo_fix_reference = QComboBox()
        self.cbo_fix_reference.setToolTip(
            self.tr(
                "Any layer of the project: your own PCRS or orthophotograph, "
                "added through QGIS with your own access rights. A click on a "
                "vector layer snaps to its vertices."
            )
        )
        self.cbo_fix_reference.activated.connect(
            lambda _: self.fixReferenceChanged.emit(
                self.cbo_fix_reference.currentData() or ""
            )
        )
        row.addWidget(self.cbo_fix_reference, 1)
        box.addLayout(row)
        self.lbl_fix_result = Paragraph()
        box.addWidget(self.lbl_fix_result)
        self.btn_fix_calibrate = QPushButton(self.tr("Calibrate the camera height"))
        self.btn_fix_calibrate.clicked.connect(
            lambda _=False: self.calibrateRequested.emit()
        )
        box.addWidget(self.btn_fix_calibrate)
        self.btn_fix_apply = QPushButton()
        self.btn_fix_apply.clicked.connect(lambda _=False: self.fixApplyRequested.emit())
        box.addWidget(self.btn_fix_apply)
        row = QHBoxLayout()
        self.btn_fix_done = QPushButton(self.tr("Done"))
        self.btn_fix_done.setStyleSheet(PRIMARY_STYLE)
        self.btn_fix_done.clicked.connect(lambda _=False: self.fixClosed.emit())
        self.btn_fix_remove = QPushButton(self.tr("Remove the fix"))
        self.btn_fix_remove.clicked.connect(
            lambda _=False: self.fixRemoveRequested.emit()
        )
        row.addWidget(self.btn_fix_done, 2)
        row.addWidget(self.btn_fix_remove, 1)
        box.addLayout(row)
        box.addStretch(1)
        outer.addWidget(self.fix_box)

        # -- wiring
        self.btn_save.clicked.connect(self.saveFormRequested)
        self.btn_back.clicked.connect(self.closeFormRequested)
        self.btn_top.clicked.connect(self.topRequested)
        self.btn_check.clicked.connect(self.checkRequested)
        self.btn_uncheck.clicked.connect(self.uncheckRequested)
        self.chk_third.toggled.connect(self.settingsChanged)
        self.chk_autosave.toggled.connect(self.settingsChanged)
        self.chk_geocode.toggled.connect(self.settingsChanged)
        self.btn_start.clicked.connect(self.startRequested)
        self.btn_undo.clicked.connect(self.undoRequested)
        self.btn_remove.clicked.connect(self.removeVertexRequested)
        self.btn_finish.clicked.connect(self.finishRequested)
        self.btn_cancel.clicked.connect(self.cancelRequested)
        self.btn_pin.clicked.connect(self.pinRequested)
        self.btn_unpin.clicked.connect(self.unpinRequested)
        self.btn_suggested.clicked.connect(self.suggestedViewRequested)
        self.btn_refine.clicked.connect(self.refineRequested)
        self.chk_single.toggled.connect(self.settingsChanged)
        self.chk_pair.toggled.connect(self.settingsChanged)
        self.chk_terrain.toggled.connect(self.settingsChanged)
        self.chk_tilt.toggled.connect(self.settingsChanged)
        self.spin_camera_height.valueChanged.connect(self.settingsChanged)
        self.btn_use_height.clicked.connect(self.useHeightRequested)
        self.btn_calibrate.clicked.connect(self.calibrateRequested)
        self.lbl_state.linkActivated.connect(self.go_to)
        self.settings.tabRequested.connect(self.go_to)
        for box in (self.chk_single, self.chk_third, self.chk_height):
            box.toggled.connect(lambda _: self._show_options())
        self.btn_apply_height.clicked.connect(self.calibrationApplied)
        self.btn_stop_calibration.clicked.connect(self.calibrationCancelled)
        self.chk_height.toggled.connect(self.cbo_height_field.setEnabled)
        self.chk_height.toggled.connect(self.settingsChanged)
        self.spin_angular.valueChanged.connect(self.settingsChanged)
        self.spin_heading.valueChanged.connect(self.settingsChanged)
        self.spin_position.valueChanged.connect(self.settingsChanged)
        self.cbo_layer.layerChanged.connect(self._on_layer_changed)
        self._on_layer_changed(self.cbo_layer.currentLayer())
        self._show_options()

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

    def single_aim(self) -> bool:
        return self.chk_single.isChecked()

    def pair_view(self) -> bool:
        return self.chk_pair.isChecked()

    def use_terrain(self) -> bool:
        return self.chk_terrain.isChecked()

    def correct_tilt(self) -> bool:
        return self.chk_tilt.isChecked()

    def camera_height(self) -> float:
        return self.spin_camera_height.value()

    def _on_lens_activated(self, index: int) -> None:
        key = self.cbo_lens.itemData(index)
        if key is not None:  # not the line saying the model is to be confirmed
            self.lensChosen.emit(key)

    def show_campaign(self, text: str) -> None:
        """Name the campaign on screen, empty hides what depends on it."""
        self.lbl_context.setText(text)
        self.context_box.setVisible(bool(text) and self.chooser.isHidden())

    def show_kinds(self, kinds: list, recent: list, count: int, models=()) -> None:
        """Ask what the object is; a count of 0 puts the question away."""
        if count:
            self.show_tab("capture")
            self.chooser.offer(kinds, recent, count, models)
        elif not self.chooser.isHidden():
            self.chooser.reset()
        self.chooser.setVisible(bool(count))
        # the list needs the room: the campaign comes back with the capture
        self.context_box.setVisible(not count and bool(self.lbl_context.text()))
        if count:
            self.tbl_vertices.setVisible(False)

    def by_sight(self, active: bool, chosen: str) -> None:
        """Aiming is the way in: no layer to pick, nor a button to press.

        :param chosen: kind of the object in progress, empty before it is said
        """
        self._by_sight = active
        self._arrange_layers()
        self.btn_rechoose.setVisible(bool(chosen))
        self.btn_rechoose.setText(self.tr("{0}: change").format(chosen))

    def show_summary(self, text: str) -> None:
        """Say what is surveyed, empty when nothing receives objects."""
        self._summary = text
        self.lbl_survey.setText(text)
        self._arrange_layers()

    def _arrange_layers(self) -> None:
        """Show what is surveyed, and a layer to pick when that is needed."""
        empty = self.target_layer() is None
        busy = self._capturing
        self.survey_row.setVisible(bool(self._summary) and not busy)
        self.btn_survey.setVisible(not self._summary and not busy)
        for widget in (self.cbo_layer, self.lbl_layer_info):
            shown = not empty and not self._by_sight
            widget.setVisible(shown)
            label = self.form_layers.labelForField(widget)
            if label is not None:
                label.setVisible(shown)
        self.btn_start.setVisible(not (self._active or empty or self._by_sight))
        self.btn_options.setVisible(not busy)
        self._show_options()

    def _show_options(self) -> None:
        """Say how objects are aimed at, the settings being on another tab."""
        if self.single_aim():
            parts = [self.tr("Single aim")]
        elif self.chk_third.isChecked():
            parts = [self.tr("Three aims")]
        else:
            parts = [self.tr("Two aims")]
        if self.measure_height():
            parts.append(self.tr("height measured"))
        self.btn_options.setText(
            self.tr("{0} \u00b7 Change in the settings...").format(", ".join(parts))
        )

    def offer_vertex_height(self, offered: bool) -> None:
        """Offer the camera height deduced from the last vertex."""
        self.btn_use_height.setEnabled(offered)
        self.btn_use_height.setVisible(offered)

    def tab(self) -> str:
        """Name of the tab on screen, one of TABS."""
        return TABS[self.tabs.currentIndex()]

    def show_tab(self, name: str) -> None:
        """Bring a tab to the front, without reporting it as a choice made."""
        self.tabs.blockSignals(True)
        self.tabs.setCurrentIndex(TABS.index(name))
        self.tabs.blockSignals(False)
        self._show_waiting()

    def go_to(self, name: str) -> None:
        """Follow a link to another tab, as if the user had picked it."""
        self.tabs.setCurrentIndex(TABS.index(name))

    def _tab_picked(self) -> None:
        self._show_waiting()
        self.tabChanged.emit(self.tab())

    def _show_waiting(self) -> None:
        self.lbl_waiting.setVisible(bool(self._asked) and self.tab() != "capture")

    def survey_open(self) -> bool:
        return self.tab() == "survey"

    def open_survey(self, shown: bool) -> None:
        """Go to the choice of what is surveyed, or leave it for the capture."""
        if shown:
            self.show_tab("survey")
        elif self.survey_open():
            self.show_tab("capture")

    def ask_lens(self, question: str, proposed: str | None = None) -> None:
        """Ask which lens took new pictures; an empty question hides the box.

        :param proposed: key of the recognised model, None when there is none
        """
        self._proposed_lens = proposed or ""
        self.lbl_lens_question.setText(question)
        self.btn_lens_use.setVisible(proposed is not None)
        # nothing to decide when no model is known: only to acknowledge
        self.btn_lens_none.setText(
            self.tr("No correction") if proposed is not None else self.tr("OK")
        )
        self.lens_box.setVisible(bool(question))
        self._arrange_questions()

    def set_lenses(
        self, items: list | None, current: str = "", pending: bool = False
    ) -> None:
        """Offer lens models for the flat picture on screen.

        :param items: (key, name) of the models, None for a 360° picture
        :param current: key of the model in use, empty for none
        """
        flat = items is not None
        self.lbl_lens.setVisible(flat)
        self.lens_row.setVisible(flat)
        self.cbo_lens.clear()
        if not flat:
            return
        self.cbo_lens.addItem(self.tr("No correction (ideal lens)"), "")
        for key, name in items:
            self.cbo_lens.addItem(name, key)
            self.cbo_lens.setItemData(
                self.cbo_lens.count() - 1, name, Qt.ItemDataRole.ToolTipRole
            )
        self.cbo_lens.setCurrentIndex(max(0, self.cbo_lens.findData(current)))
        if pending:
            self.cbo_lens.insertItem(0, self.tr("To be confirmed"), None)
            self.cbo_lens.setCurrentIndex(0)

    def set_position_status(self, text: str) -> None:
        """How well the shot on screen is positioned."""
        self.lbl_position.setText(text)

    def set_camera_height(self, value: float) -> None:
        """Restore a remembered camera height without firing a refresh."""
        self.spin_camera_height.blockSignals(True)
        self.spin_camera_height.setValue(float(value))
        self.spin_camera_height.blockSignals(False)

    def ask_calibration(self, question: str) -> None:
        """Ask to calibrate for new pictures; an empty question hides the box."""
        self.lbl_campaign.setText(question)
        self._height_asked = bool(question)
        self._arrange_questions()

    def _arrange_questions(self) -> None:
        """A model to confirm comes first: every aim depends on it."""
        lens_first = not (self.lens_box.isHidden() or self.btn_lens_use.isHidden())
        shown = self._height_asked and not lens_first
        self.campaign_box.setVisible(shown)
        # the question says it already
        self.lbl_height.setVisible(not shown)
        self._signal_question()

    def _signal_question(self) -> None:
        """A question waits on the capture tab: mark it, bring it up when new.

        Only settings and the list of models give way: an edit of a model and
        the choice of what is surveyed keep their tab, under the mark.
        """
        asked = "".join(
            label.text()
            for box, label in (
                (self.lens_box, self.lbl_lens_question),
                (self.campaign_box, self.lbl_campaign),
            )
            if not box.isHidden()
        )
        self.tabs.setTabIcon(0, dot_icon(["#fb8c00"]) if asked else QIcon())
        new, self._asked = asked and asked != self._asked, asked
        if new and (
            self.tab() == "settings"
            or (self.tab() == "models" and self.models.editor() is None)
        ):
            self.show_tab("capture")
        self._show_waiting()

    def set_height_status(self, text: str, level: str = "info") -> None:
        """Say where the camera height comes from."""
        self.lbl_height.setStyleSheet(self._status_style(level))
        self.lbl_height.setText(text)

    def offer_calibrated_height(self, value: float | None) -> None:
        """Offer to go back to the calibrated height, when it was replaced."""
        self.btn_restore_height.setVisible(value is not None)
        if value is not None:
            self.btn_restore_height.setText(
                self.tr("Back to the calibrated {0:.2f} m").format(value)
            )

    def on_object(self) -> bool:
        """Whether the calibration is made on an object of known height."""
        return self.cbo_reference.currentIndex() == 1

    def _show_reference(self, *_) -> None:
        on_object = self.on_object()
        self.width_box.setVisible(not on_object)
        self.object_box.setVisible(on_object)
        self.lbl_advice.setText(
            self.tr(
                "Take an upright object you measured with a tape: a standard only "
                "gives a range, models differ. Its foot must be visible."
            )
            if on_object
            else self.tr(
                "Zoom in with the wheel and take stripes close to the vehicle. "
                "Three stripes or more make the value trustworthy."
            )
        )

    def show_calibration(
        self, steps: str, measures: str, can_apply: bool, can_add: bool = False
    ) -> None:
        self.show_tab("capture")
        self.capture_box.setVisible(False)
        self.calibration_box.setVisible(True)
        self.lbl_steps.setText(steps)
        self.lbl_measures.setText(measures)
        self.btn_apply_height.setEnabled(can_apply)
        self.btn_add_object.setEnabled(can_add)

    def offer_fix(self, offered: bool) -> None:
        self.btn_fix.setVisible(offered)

    def show_fix(
        self,
        step: str,
        result: str,
        movable: int,
        removable: bool,
        calibrate: bool = False,
        references: tuple = (),
        reference: str = "",
    ) -> None:
        """The step of a position fix, in place of the capture."""
        self.show_tab("capture")
        self.capture_box.setVisible(False)
        self.fix_box.setVisible(True)
        self.lbl_fix_step.setText(step)
        self.lbl_fix_result.setText(result)
        self.lbl_fix_result.setVisible(bool(result))
        self.btn_fix_apply.setVisible(movable > 0)
        self.btn_fix_apply.setText(
            (
                self.tr("Move the objects already captured ({0})")
                if removable
                # no landmark left: they go back where the pictures put them
                else self.tr("Put the objects back where they were ({0})")
            ).format(movable)
        )
        self.btn_fix_remove.setVisible(removable)
        self.btn_fix_calibrate.setVisible(calibrate)
        self.cbo_fix_reference.clear()
        for name, key in references:
            self.cbo_fix_reference.addItem(name, key)
        self.cbo_fix_reference.setCurrentIndex(
            self.cbo_fix_reference.findData(reference)
        )

    def hide_fix(self) -> None:
        self.fix_box.setVisible(False)
        self.capture_box.setVisible(
            self.form_box.isHidden() and self.calibration_box.isHidden()
        )

    def hide_calibration(self) -> None:
        self.calibration_box.setVisible(False)
        self.capture_box.setVisible(self.form_box.isHidden())

    def calibration_width(self) -> float:
        return self.spin_width.value()

    @staticmethod
    def _status_style(level: str) -> str:
        colors = {"info": "#2e7d32", "warning": "#e65100", "muted": "#757575"}
        weight = "bold" if level == "warning" else "normal"
        return (
            f"QLabel {{color: {colors.get(level, '#757575')}; font-weight: {weight};}}"
        )

    def set_calibration_status(self, text: str, level: str = "info") -> None:
        """Show how far the current heading calibration can be trusted.

        :param text: message to display under the correction spin box
        :param level: ``info``, ``warning`` or ``muted``
        """
        self.lbl_calibration.setStyleSheet(self._status_style(level))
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

    def show_form(self, form: QWidget, title: str, height: bool = False) -> None:
        """Replace the capture controls with the form of the object."""
        self.close_form()
        self._form = form
        self.lbl_form.setText(title)
        self.btn_top.setVisible(height)
        self.lbl_form_error.setVisible(False)
        self.form_holder.addWidget(form)
        self.show_tab("capture")
        self.capture_box.setVisible(False)
        self.form_box.setVisible(True)

    def show_aims(self, text: str, level: str, removable: bool) -> None:
        """How many aims locate the object in the form, and how well."""
        self.lbl_aims.setStyleSheet(self._status_style(level))
        self.lbl_aims.setText(text)
        self.btn_uncheck.setVisible(removable)

    def show_form_error(self, text: str) -> None:
        self.lbl_form_error.setText(text)
        self.lbl_form_error.setVisible(True)

    def close_form(self) -> None:
        """Back to the capture controls."""
        if self._form is not None:
            self.form_holder.removeWidget(self._form)
            self._form.setParent(None)
            self._form.deleteLater()
            self._form = None
        self.form_box.setVisible(False)
        self.capture_box.setVisible(True)

    # ------------------------------------------------------------------
    # Refresh
    # ------------------------------------------------------------------

    def set_suggestions(self, count: int, shown: int = -1) -> None:
        """Offer the suggested shots.

        :param count: how many there are
        :param shown: index of the one on screen, -1 when none is
        """
        # nothing left to offer once the only one is on screen
        self.btn_suggested.setVisible(count > 1 or (count == 1 and shown < 0))
        if count <= 0:
            return
        if shown < 0:
            text = self.tr("Show a suggested view ({})").format(count)
        else:
            text = self.tr("Next suggested view ({}/{})").format(shown + 1, count)
        self.btn_suggested.setText(text)

    def select_layer(self, layer) -> None:
        """Make a layer the target."""
        self.cbo_layer.setLayer(layer)
        # the combo stays silent when it had picked the layer by itself
        self._on_layer_changed(layer)

    def _on_layer_changed(self, layer) -> None:
        self._arrange_layers()
        self.cbo_height_field.setLayer(layer)
        self.cbo_source_field.setLayer(layer)
        # a layer made by the plugin knows where the measures go
        if layer is not None and layer.fields().lookupField("url_photo") >= 0:
            self.cbo_height_field.setField("hauteur")
            self.cbo_source_field.setField("source")
        self._describe_layer(layer)

    def _describe_layer(self, layer) -> None:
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
        """Display an instruction or an error in the banner, hidden when empty.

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
        self.lbl_state.setVisible(bool(text))

    def refresh(self, session: DigitizingSession) -> None:
        """Synchronise buttons and table with the session state."""
        active = session.is_active
        layer = self.target_layer()
        self._describe_layer(layer)
        self.btn_start.setEnabled(not active and layer is not None)
        self.btn_start.setText(
            self.tr("Capture in '{0}'").format(layer.name())
            if layer is not None
            else self.tr("New object")
        )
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
        # between two objects the target can still be changed
        busy = bool(session.vertices) or session.pending is not None
        self.cbo_layer.setEnabled(not busy)
        self.chk_height.setEnabled(not busy)
        self.chk_third.setEnabled(not busy)
        self._capturing = busy
        self._active = active
        self.btn_cancel.setText(
            self.tr("Abort") if busy else self.tr("Stop capturing")
        )
        last = session.last_vertex
        self.offer_vertex_height(
            last is not None
            and len(last.sightings) > 1
            and last.camera_height is not None
            and is_camera_height_plausible(last.camera_height)
        )

        required = self._required_vertices(layer)
        self.btn_finish.setEnabled(
            active
            and len(session.vertices) >= required
            and session.state is not SessionState.AWAIT_SECOND
        )
        self._fill_table(session, layer)

        self.btn_start.setVisible(not active)
        for button in (self.btn_finish, self.btn_cancel):
            button.setVisible(active)
        for button in (self.btn_undo, self.btn_refine, self.btn_remove):
            button.setVisible(button.isEnabled())
        self.tbl_vertices.setVisible(bool(session.vertices))
        self.lbl_keys.setVisible(active)
        self._arrange_layers()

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
                (
                    "-"
                    if vertex.height is None and vertex.ground_elevation is None
                    else f"{vertex.z:.2f}"
                ),
                (
                    self.tr("ground")
                    if vertex.result.intersection_angle is None
                    else f"{vertex.result.intersection_angle:.0f}°"
                ),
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

    def _vertex_tooltip(self, vertex) -> str:
        """Detail of the two sightings, to tell which one is off."""
        lines = []
        for index, sighting in enumerate(vertex.sightings, start=1):
            distance = vertex.result.distances[index - 1]
            detail = self.tr("Aim {}: azimuth {:.1f}°, elevation {:+.1f}°, {:.1f} m")
            lines.append(
                detail.format(index, sighting.azimuth, sighting.elevation, distance)
                + f"  [{sighting.picture_id[:8]}]"
            )
        if vertex.camera_height is not None:
            lines.append(
                self.tr("Camera height: {:.1f} m").format(vertex.camera_height)
            )
        if vertex.ground_elevation is not None:
            lines.append(
                self.tr("Ground: {:.2f} m ({})").format(
                    vertex.ground_elevation, vertex.ground_source
                )
            )
        lines.extend(vertex.notes)
        return "\n".join(lines)

    def tr(self, message: str) -> str:
        """Get the translation for a string using Qt translation API."""
        return QCoreApplication.translate(self.__class__.__name__, message)
