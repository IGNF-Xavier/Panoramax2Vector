#! python3  # noqa: E265

"""The campaign tab: what is known of the pictures on screen, and from where,
then what the operator can give: lens, tilt and camera height.

It only shows and asks. ``campaign_flow.py`` decides.
"""

from __future__ import annotations

from qgis.gui import QgsCollapsibleGroupBox
from qgis.PyQt.QtCore import QCoreApplication, Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.gui.style import PRIMARY, SECONDARY, Message, dress
from panoramax2vector.logic.lens_entry import fields_of
from panoramax2vector.logic.lens_math import PROJECTIONS
from panoramax2vector.logic.tilt import MAX_TILT_DEG

#: the parts of the page
KNOWN, CAMERA, FIX = "known", "camera", "fix"
PARTS = (KNOWN, CAMERA, FIX)
#: the lines of what is known, in the order shown
ITEMS = ("lens", "tilt", "height", "position")
#: fields of stretched pictures offered, "" for pictures which are not
STRETCHES = ("", "superview", "hyperview")
#: level of a line -> colour of its badge
COLOURS = {"ok": "#1c6b3c", "warn": "#9a4d00", "missing": "#a3261d"}


def _heading(text: str) -> QLabel:
    label = QLabel(text)
    label.setStyleSheet("font-weight: bold; margin-top: 6px;")
    label.setWordWrap(True)
    return label


def _wrapped(text: str = "") -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    return label


def _muted(text: str = "") -> QLabel:
    label = _wrapped(text)
    label.setStyleSheet("color: #55626d;")
    return label


class CampaignPage(QWidget):
    """What is known of a campaign, and the camera of its pictures."""

    captureRequested = pyqtSignal()
    fixRequested = pyqtSignal()
    fixStartRequested = pyqtSignal()
    partChanged = pyqtSignal(str)  # see PARTS
    measureToggled = pyqtSignal(bool)
    tiltTyped = pyqtSignal(float, float)  # pitch, roll
    tiltReset = pyqtSignal()
    stretchPicked = pyqtSignal(str)  # see STRETCHES
    lensTyped = pyqtSignal()  # read typed_lens()
    knownMenuRequested = pyqtSignal(object)  # the QMenu to fill

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        self.lbl_campaign = _wrapped()
        self.lbl_campaign.setStyleSheet("font-weight: bold;")
        layout.addWidget(self.lbl_campaign)
        self.lbl_none = _muted(
            self.tr("Open a picture to see what is known of its campaign.")
        )
        layout.addWidget(self.lbl_none)
        self.parts = QTabWidget()
        self.parts.setDocumentMode(True)
        layout.addWidget(self.parts)
        self.parts.addTab(self._known_page(), self.tr("What is known"))
        self.parts.addTab(self._camera_page(), self.tr("Camera and height"))
        self.parts.addTab(self._fix_page(), self.tr("Position fix"))
        self.parts.currentChanged.connect(
            lambda index: self.partChanged.emit(PARTS[index])
        )
        layout.addStretch(1)
        self.show_campaign("")

    # -- what is known -----------------------------------------------------

    def _known_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 6, 0, 0)
        layout.addWidget(_heading(self.tr("What is known, and from where")))
        titles = {
            "lens": self.tr("Lens"),
            "tilt": self.tr("Pitch and roll"),
            "height": self.tr("Camera height"),
            "position": self.tr("Shot position"),
        }
        #: key -> (title and detail, badge)
        self.lines: dict = {}
        for key in ITEMS:
            row = QHBoxLayout()
            text = _wrapped()
            text.setTextFormat(Qt.TextFormat.RichText)
            badge = QPushButton()
            badge.setFlat(True)
            badge.setCursor(Qt.CursorShape.PointingHandCursor)
            badge.setToolTip(self.tr("Complete or change"))
            badge.clicked.connect(lambda _=False, key=key: self._complete(key))
            row.addWidget(text, 1)
            row.addWidget(badge)
            layout.addLayout(row)
            self.lines[key] = (text, badge, titles[key])
        self.lbl_published = _muted(
            self.tr(
                "Pictures published with their calibration by StreetCam2Panoramax "
                "arrive with these lines filled."
            )
        )
        layout.addWidget(self.lbl_published)
        self.btn_complete = QPushButton(self.tr("Complete the camera and height"))
        dress(self.btn_complete, PRIMARY, "mActionMeasure")
        self.btn_complete.clicked.connect(lambda _=False: self.show_part(CAMERA))
        layout.addWidget(self.btn_complete)
        #: the position status and its button, put here by the panel
        self.position_layout = QVBoxLayout()
        layout.addLayout(self.position_layout)
        layout.addWidget(_heading(self.tr("Kept with your data")))
        self.lbl_kept = _muted()
        layout.addWidget(self.lbl_kept)
        self.btn_capture = QPushButton(self.tr("Start capturing"))
        dress(self.btn_capture, SECONDARY, "symbologyAdd")
        self.btn_capture.clicked.connect(lambda _=False: self.captureRequested.emit())
        layout.addWidget(self.btn_capture)
        layout.addStretch(1)
        return page

    def _complete(self, key: str) -> None:
        if key == "position":
            self.fixRequested.emit()
        else:
            self.show_part(CAMERA)

    # -- position fix ------------------------------------------------------

    def _fix_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 6, 0, 0)
        #: shown while the steps are not running
        self.fix_idle = QWidget()
        idle = QVBoxLayout(self.fix_idle)
        idle.setContentsMargins(0, 0, 0, 0)
        idle.addWidget(
            _muted(
                self.tr(
                    "Landmarks set here replace the fix the tags of the pictures "
                    "carry, for the whole campaign."
                )
            )
        )
        button = QPushButton(self.tr("Set landmarks"))
        dress(button, PRIMARY, "mIconGps")
        button.clicked.connect(lambda _=False: self.fixStartRequested.emit())
        idle.addWidget(button)
        layout.addWidget(self.fix_idle)
        #: the steps of the fix, put here by the panel
        self.fix_layout = QVBoxLayout()
        layout.addLayout(self.fix_layout)
        layout.addStretch(1)
        return page

    # -- camera and height -------------------------------------------------

    def _camera_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 6, 0, 0)
        layout.addWidget(_heading(self.tr("Lens")))
        self.stretch_row = QWidget()
        row = QHBoxLayout(self.stretch_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(_muted(self.tr("Stretched picture?")), 1)
        self.stretch_buttons = {}
        for field, name in zip(
            STRETCHES, (self.tr("No"), "SuperView", "HyperView")
        ):  # fmt: skip
            button = QPushButton(name)
            button.setCheckable(True)
            button.clicked.connect(
                lambda _=False, field=field: self.stretchPicked.emit(field)
            )
            row.addWidget(button)
            self.stretch_buttons[field] = button
        layout.addWidget(self.stretch_row)
        self.lbl_stretch = _muted()
        layout.addWidget(self.lbl_stretch)
        #: the lens list, put here by the panel
        self.lens_form = QFormLayout()
        layout.addLayout(self.lens_form)
        layout.addWidget(self._entry_box())

        self.tilt_box = QWidget()
        tilt = QVBoxLayout(self.tilt_box)
        tilt.setContentsMargins(0, 0, 0, 0)
        tilt.addWidget(_heading(self.tr("Pitch and roll of this picture")))
        self.lbl_tilt = _muted()
        tilt.addWidget(self.lbl_tilt)
        form = QFormLayout()
        self.spin_pitch, self.spin_roll = QDoubleSpinBox(), QDoubleSpinBox()
        for spin, name in (
            (self.spin_pitch, self.tr("Pitch")),
            (self.spin_roll, self.tr("Roll")),
        ):
            spin.setRange(-MAX_TILT_DEG, MAX_TILT_DEG)
            spin.setDecimals(1)
            spin.setSingleStep(0.5)
            spin.setSuffix(" °")
            spin.setKeyboardTracking(False)  # not at every digit
            spin.valueChanged.connect(self._tilt_typed)
            form.addRow(name, spin)
        self.spin_pitch.setToolTip(self.tr("Positive when the camera looks up."))
        self.spin_roll.setToolTip(
            self.tr("Positive when the right side of the camera goes down.")
        )
        tilt.addLayout(form)
        self.btn_measure = QPushButton(self.tr("Measure on the verticals"))
        self.btn_measure.setCheckable(True)
        self.btn_measure.setToolTip(
            self.tr(
                "Trace two real vertical edges, of walls or posts, in the picture: "
                "click the bottom then the top of each."
            )
        )
        dress(self.btn_measure, SECONDARY, "mActionMeasureAngle")
        self.btn_measure.toggled.connect(self.measureToggled)
        tilt.addWidget(self.btn_measure)
        self.lbl_measure = Message("info")
        self.lbl_measure.setVisible(False)
        tilt.addWidget(self.lbl_measure)
        self.btn_reset_tilt = QPushButton(self.tr("Back to the picture's values"))
        self.btn_reset_tilt.clicked.connect(lambda _=False: self.tiltReset.emit())
        self.btn_reset_tilt.setVisible(False)
        tilt.addWidget(self.btn_reset_tilt)
        layout.addWidget(self.tilt_box)

        layout.addWidget(_heading(self.tr("Camera height")))
        #: the height and its calibration, put here by the panel
        self.height_form = QFormLayout()
        layout.addLayout(self.height_form)
        layout.addStretch(1)
        return page

    def _entry_box(self) -> QWidget:
        self.entry_box = QgsCollapsibleGroupBox(self.tr("Type the values of a lens"))
        self.entry_box.setSaveCollapsedState(False)
        self.entry_box.setCollapsed(True)
        layout = QVBoxLayout(self.entry_box)
        self.lbl_entry = _muted()
        layout.addWidget(self.lbl_entry)
        form = QFormLayout()
        self.cbo_projection = QComboBox()
        for name in PROJECTIONS:
            self.cbo_projection.addItem(name, name)
        self.cbo_projection.currentIndexChanged.connect(
            lambda _: self._arrange_values()
        )
        form.addRow(self.tr("Projection"), self.cbo_projection)
        size = QHBoxLayout()
        self.spin_width, self.spin_height = QSpinBox(), QSpinBox()
        for spin in (self.spin_width, self.spin_height):
            spin.setRange(1, 100000)
        size.addWidget(self.spin_width)
        size.addWidget(QLabel("×"))
        size.addWidget(self.spin_height)
        form.addRow(self.tr("Image (px)"), size)
        layout.addLayout(form)
        grid = QGridLayout()
        layout.addLayout(grid)
        self._values_grid = grid
        #: name of a value -> (its label, its field)
        self.values: dict = {}
        labels = {
            "focal": self.tr("Focal length"),
            "focal_x": self.tr("Focal x"),
            "focal_y": self.tr("Focal y"),
        }
        for name in dict.fromkeys(
            name for projection in PROJECTIONS for name in fields_of(projection)
        ):
            label, field = QLabel(labels.get(name, name)), QLineEdit()
            self.values[name] = (label, field)
        self.btn_known = QPushButton(self.tr("Start from a known model"))
        self.menu_known = QMenu(self.btn_known)
        self.menu_known.aboutToShow.connect(
            lambda: self.knownMenuRequested.emit(self.menu_known)
        )
        self.btn_known.setMenu(self.menu_known)
        layout.addWidget(self.btn_known)
        self.btn_use_typed = QPushButton(self.tr("Use these values"))
        dress(self.btn_use_typed, SECONDARY, "mIconSuccess")
        self.btn_use_typed.clicked.connect(lambda _=False: self.lensTyped.emit())
        layout.addWidget(self.btn_use_typed)
        self.lbl_entry_error = Message("error")
        self.lbl_entry_error.setVisible(False)
        layout.addWidget(self.lbl_entry_error)
        self._arrange_values()
        return self.entry_box

    def _arrange_values(self) -> None:
        """Show the values the chosen projection takes, two on a line."""
        shown = fields_of(self.cbo_projection.currentData())
        for label, field in self.values.values():
            self._values_grid.removeWidget(label)
            self._values_grid.removeWidget(field)
            label.setVisible(False)
            field.setVisible(False)
        for index, name in enumerate(shown):
            label, field = self.values[name]
            row, column = divmod(index, 2)
            self._values_grid.addWidget(label, row, 2 * column)
            self._values_grid.addWidget(field, row, 2 * column + 1)
            label.setVisible(True)
            field.setVisible(True)

    def _tilt_typed(self, _value) -> None:
        self.tiltTyped.emit(self.spin_pitch.value(), self.spin_roll.value())

    # -- what the flow reads and writes ------------------------------------

    def part(self) -> str:
        return PARTS[self.parts.currentIndex()]

    def show_part(self, name: str) -> None:
        self.parts.setCurrentIndex(PARTS.index(name))

    def set_part(self, name: str) -> None:
        """Bring a part to the front, without reporting it as a choice made."""
        self.parts.blockSignals(True)
        self.show_part(name)
        self.parts.blockSignals(False)

    def show_campaign(self, text: str) -> None:
        """The campaign of the picture on screen, empty when there is none."""
        self.lbl_campaign.setText(text)
        self.lbl_campaign.setVisible(bool(text))
        self.lbl_none.setVisible(not text)
        self.parts.setVisible(bool(text))

    def show_line(
        self, key: str, detail: str, badge: str, level: str, tooltip: str = ""
    ) -> None:
        """One line of what is known."""
        text, button, title = self.lines[key]
        text.setText(f"<b>{title}</b><br><span style='color:#55626d'>{detail}</span>")
        text.setToolTip(tooltip)
        button.setText(badge)
        colour = COLOURS[level]
        button.setStyleSheet(
            f"QPushButton {{color: {colour}; border: 1px solid {colour};"
            " border-radius: 9px; padding: 1px 8px; font-weight: bold;}"
        )

    def set_tilt(self, pitch: float, roll: float) -> None:
        """Show values without reporting them as typed."""
        for spin, value in ((self.spin_pitch, pitch), (self.spin_roll, roll)):
            spin.blockSignals(True)
            spin.setValue(value)
            spin.blockSignals(False)

    def set_measuring(self, active: bool) -> None:
        self.btn_measure.blockSignals(True)
        self.btn_measure.setChecked(active)
        self.btn_measure.blockSignals(False)

    def say_measure(self, text: str, tone: str = "info") -> None:
        self.lbl_measure.set_tone(tone)
        self.lbl_measure.setText(text)
        self.lbl_measure.setVisible(bool(text))

    def show_stretch(self, field: str | None) -> None:
        """Check the button of a field, none when the field is another."""
        for name, button in self.stretch_buttons.items():
            button.setChecked(name == field)

    def typed_lens(self) -> tuple:
        """(projection, width, height, {name: text}) as typed."""
        projection = self.cbo_projection.currentData()
        return (
            projection,
            self.spin_width.value(),
            self.spin_height.value(),
            {name: self.values[name][1].text() for name in fields_of(projection)},
        )

    def fill_lens(self, camera: dict) -> None:
        """Write the values of a camera of ``cameras.json`` in the fields."""
        projection = camera.get("projection_type", "perspective")
        self.cbo_projection.setCurrentIndex(
            max(0, self.cbo_projection.findData(projection))
        )
        self.spin_width.setValue(int(camera.get("width") or 1))
        self.spin_height.setValue(int(camera.get("height") or 1))
        for name, (_label, field) in self.values.items():
            value = camera.get(name)
            field.setText("" if value is None else f"{value:.8g}")

    def say_entry_error(self, text: str) -> None:
        self.lbl_entry_error.setText(text)
        self.lbl_entry_error.setVisible(bool(text))

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)
