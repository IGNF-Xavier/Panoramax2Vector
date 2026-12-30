#! python3  # noqa: E265

"""Review of the objects boxed in the pictures of the area of the map.

It sits in the capture tab, in the annotations mode: one object at a time, close-ups
of it cut out of its pictures, everything it will be recorded with, and the answers
under the pictures. The list of all of them stays one button away.
"""

from qgis.PyQt.QtCore import QEvent, QRect, QSize, Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor, QPainter, QPen
from qgis.PyQt.QtWidgets import (
    QAbstractButton,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.gui import ui
from panoramax2vector.gui.help import HelpBox
from panoramax2vector.gui.style import PRIMARY, SECONDARY, dress, localised
from panoramax2vector.gui.wdg_fields import ObjectFields

#: close-ups shown side by side, the closest shots first
CROPS = 4
CAPTION_PX = 18
CURRENT_COLOUR = QColor("#1e88e5")
BADGE_STYLE = "QLabel {{background: {}; color: {}; border-radius: 3px; padding: 1px 6px;}}"
GOOD_STYLE = BADGE_STYLE.format("#e8f5e9", "#1b5e20")
CHECK_STYLE = BADGE_STYLE.format("#fff3e0", "#8a4b00")
ANSWERS = {
    Qt.Key.Key_Return: "validate",
    Qt.Key.Key_Enter: "validate",
    Qt.Key.Key_X: "dismiss",
    Qt.Key.Key_Left: "previous",
    Qt.Key.Key_Right: "next",
}


class CropTile(QAbstractButton):
    """The object as one picture shows it, as large as the dock allows."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.picture_id = ""
        self.crop = None
        self.caption = ""
        self.shown_large = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setMinimumSize(64, 64 + CAPTION_PX)
        self.setMaximumHeight(160 + CAPTION_PX)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(110, 110 + CAPTION_PX)

    def side(self) -> int:
        return max(0, min(self.width(), self.height() - CAPTION_PX))

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        side = self.side()
        square = QRect((self.width() - side) // 2, 0, side, side)
        painter.fillRect(square, QColor("#3a3a3a"))
        if self.crop is None:
            painter.setPen(QColor("white"))
            painter.drawText(square, Qt.AlignmentFlag.AlignCenter, "\u2026")
        else:
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawPixmap(square, self.crop)
        if self.shown_large or self.hasFocus():
            painter.setPen(QPen(CURRENT_COLOUR, 4))
            painter.drawRect(square.adjusted(2, 2, -2, -2))
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.drawText(
            QRect(0, side, self.width(), CAPTION_PX),
            Qt.AlignmentFlag.AlignCenter,
            self.caption,
        )


class ObjectsPage(QWidget):
    """Load the objects the pictures show, then answer about each one."""

    searchRequested = pyqtSignal()
    shown = pyqtSignal(int)  # number of the proposal
    validateRequested = pyqtSignal(int)
    dismissRequested = pyqtSignal(int, str)  # and why, empty when not said
    stepRequested = pyqtSignal(int)  # -1 or 1
    undoRequested = pyqtSignal()
    typeChosen = pyqtSignal(str)  # a group of objects, empty for all of them
    pictureChosen = pyqtSignal(str)
    edited = pyqtSignal(str, str)  # code and plate of the sign shown
    kindChosen = pyqtSignal(str)  # key of the kind of the object shown
    fieldEdited = pyqtSignal(str, object)  # an attribute filled before adding
    restoreRequested = pyqtSignal()  # bring back what was set aside
    backRequested = pyqtSignal()  # to the pictures of the object
    barChanged = pyqtSignal()  # the buttons to show under the pictures changed

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.number = -1
        #: waiting for the reason an object is set aside for
        self.asking = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.addWidget(HelpBox("annotations"))

        self.btn_search = QPushButton()
        self.btn_search.setToolTip(
            self.tr(
                "Road signs detected by Panoramax and objects boxed by hand in the "
                "pictures of the area shown on the map, to check one after the other."
            )
        )
        self.btn_search.clicked.connect(lambda _=False: self.searchRequested.emit())
        layout.addWidget(self.btn_search)
        self.set_loaded(False)
        self.lbl_status = ui.Label()
        self.lbl_status.setVisible(False)
        layout.addWidget(self.lbl_status)

        self.review = QFrame()
        outer = QVBoxLayout(self.review)
        outer.setContentsMargins(0, 0, 0, 0)
        walk = QHBoxLayout()
        self.btn_previous = self._answer_button(
            "", self.tr("Previous object (left arrow)"), lambda: self.stepRequested.emit(-1)
        )
        dress(self.btn_previous, SECONDARY, "mActionArrowLeft")
        walk.addWidget(self.btn_previous)
        self.lbl_progress = QLabel()
        self.lbl_progress.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ui.heading(self.lbl_progress)
        walk.addWidget(self.lbl_progress, 1)
        self.btn_next = self._answer_button(
            "", self.tr("Next object (right arrow)"), lambda: self.stepRequested.emit(1)
        )
        dress(self.btn_next, SECONDARY, "mActionArrowRight")
        walk.addWidget(self.btn_next)
        outer.addLayout(walk)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setMaximumHeight(4)
        outer.addWidget(self.progress)
        top = QHBoxLayout()
        self.cmb_type = QComboBox()
        self.cmb_type.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.cmb_type.setMinimumContentsLength(14)
        self.cmb_type.activated.connect(
            lambda _: self.typeChosen.emit(self.cmb_type.currentData() or "")
        )
        top.addWidget(self.cmb_type, 1)
        self.btn_list = QPushButton(self.tr("List"))
        ui.secondary(self.btn_list, "list")
        self.btn_list.setCheckable(True)
        top.addWidget(self.btn_list)
        outer.addLayout(top)

        # one object, or the list of them: the dock is not tall enough for both
        self.card = QWidget()
        card = QVBoxLayout(self.card)
        card.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.tiles = [CropTile() for _ in range(CROPS)]
        for tile in self.tiles:
            tile.clicked.connect(
                lambda _=False, one=tile: self.pictureChosen.emit(one.picture_id)
            )
            tile.setVisible(False)
            row.addWidget(tile, 1)
        card.addLayout(row)

        name = QHBoxLayout()
        self.lbl_name = ui.Label()
        ui.heading(self.lbl_name)
        name.addWidget(self.lbl_name, 1)
        self.lbl_quality = QLabel()
        name.addWidget(self.lbl_quality)
        card.addLayout(name)
        self.lbl_source = QLabel()
        self.lbl_source.setStyleSheet("QLabel {color: #757575;}")
        card.addWidget(self.lbl_source)
        self.lbl_tags = ui.Label()
        self.lbl_tags.setStyleSheet("QLabel {color: #757575;}")
        card.addWidget(self.lbl_tags)
        self.lbl_address = ui.Label()
        card.addWidget(self.lbl_address)
        self.lbl_hint = ui.Label()
        self.lbl_hint.setStyleSheet("QLabel {color: #8a4b00;}")
        card.addWidget(self.lbl_hint)

        self.kind_row = QWidget()
        fields = QHBoxLayout(self.kind_row)
        fields.setContentsMargins(0, 0, 0, 0)
        fields.setSpacing(6)
        self.lbl_kind = QLabel(self.tr("Type"))
        fields.addWidget(self.lbl_kind)
        self.cmb_kind = QComboBox()
        self.cmb_kind.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.cmb_kind.setMinimumContentsLength(16)
        self.cmb_kind.setPlaceholderText(self.tr("Choose the type"))
        self.cmb_kind.activated.connect(
            lambda _: self.kindChosen.emit(self.cmb_kind.currentData() or "")
        )
        fields.addWidget(self.cmb_kind, 1)
        card.addWidget(self.kind_row)

        self.sign_row = QWidget()
        fields = QFormLayout(self.sign_row)
        fields.setContentsMargins(0, 0, 0, 0)
        fields.setHorizontalSpacing(6)
        self.cmb_code = QComboBox()
        self.cmb_code.setEditable(True)
        self.cmb_code.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.cmb_code.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.cmb_code.setMinimumContentsLength(12)
        self.cmb_code.lineEdit().setPlaceholderText(self.tr("Choose the code"))
        fields.addRow(self.tr("Code"), self.cmb_code)
        self.cmb_plate = QComboBox()
        self.cmb_plate.setEditable(True)
        self.cmb_plate.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.cmb_plate.setToolTip(
            self.tr("The detection does not always see the plate under a sign.")
        )
        self.cmb_plate.addItems(
            [
                "",
                self.tr("Speed hump"),
                self.tr("Distance"),
                self.tr("Reminder"),
                self.tr("Except residents"),
            ]
        )
        fields.addRow(self.tr("Plate"), self.cmb_plate)
        self.cmb_code.editTextChanged.connect(lambda _: self._edited())
        self.cmb_plate.editTextChanged.connect(lambda _: self._edited())
        card.addWidget(self.sign_row)

        #: the other attributes of the layer, filled before the object is added
        self.fields = ObjectFields()
        self.fields.edited.connect(self.fieldEdited)
        card.addWidget(self.fields)

        row = QHBoxLayout()
        row.addStretch(1)
        self.btn_back = self._answer_button(
            self.tr("Back to the object"),
            self.tr("The picture on screen does not show it: show its pictures."),
            self.backRequested.emit,
        )
        ui.secondary(self.btn_back, "left")
        self.btn_back.setVisible(False)
        row.addWidget(self.btn_back)
        card.addLayout(row)
        outer.addWidget(self.card)

        self.tree = QTreeWidget()
        self.tree.setRootIsDecorated(False)
        self.tree.setMinimumHeight(240)
        self.tree.setHeaderLabels(
            [self.tr("Object"), self.tr("Pictures"), self.tr("Taken")]
        )
        # the name takes what the count and the date leave it
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in (1, 2):
            header.setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )
        self.tree.currentItemChanged.connect(self._picked)
        self.tree.itemClicked.connect(self._chosen)
        self.tree.setVisible(False)
        outer.addWidget(self.tree)
        self.btn_list.toggled.connect(self._show_list)
        self.review.setVisible(False)
        layout.addWidget(self.review)

        bottom = QHBoxLayout()
        self.btn_restore = self._answer_button("", "", self.restoreRequested.emit)
        ui.secondary(self.btn_restore, "undo")
        self.btn_restore.setFlat(True)
        self.btn_restore.setVisible(False)
        bottom.addWidget(self.btn_restore)
        bottom.addStretch(1)
        self.lbl_undo = QLabel()
        bottom.addWidget(self.lbl_undo)
        self.btn_undo = self._answer_button(
            self.tr("Undo \u00b7 Ctrl+Z"), "", self.undoRequested.emit
        )
        ui.secondary(self.btn_undo, "undo")
        bottom.addWidget(self.btn_undo)
        layout.addLayout(bottom)
        self.set_undo("")
        self._make_answers()

    def _make_answers(self) -> None:
        """The answers, placed under the pictures by the panel."""
        self.btn_dismiss = self._answer_button(
            self.tr("Dismiss \u00b7 X"),
            self.tr("Nothing to record there"),
            lambda: self.ask_reason(True),
        )
        dress(self.btn_dismiss, SECONDARY, "mTaskCancel")
        self.btn_skip = self._answer_button(
            self.tr("Pass \u00b7 \u2192"),
            self.tr("Decide later, the left arrow comes back"),
            lambda: self.stepRequested.emit(1),
        )
        dress(self.btn_skip, SECONDARY, "mActionArrowRight")
        self.btn_validate = self._answer_button(
            "",
            self.tr(
                "Then click it in the pictures: it is recorded where you click, with "
                "the attributes of the panel."
            ),
            lambda: self.validateRequested.emit(self.number),
        )
        dress(self.btn_validate, PRIMARY, "mIconSuccess")
        #: reasons an object is set aside for: what is recorded, what is read
        self.reasons = []
        for reason, text in (
            ("gone", self.tr("No longer there")),
            ("false", self.tr("False detection")),
            ("known", self.tr("Already recorded")),
        ):
            button = self._answer_button(
                text, "", lambda reason=reason: self._dismiss(reason)
            )
            dress(button, SECONDARY)
            self.reasons.append(button)
        self.btn_keep = self._answer_button(
            self.tr("Cancel"), "", lambda: self.ask_reason(False)
        )
        dress(self.btn_keep, SECONDARY, "mActionUndo")
        self.answer_buttons = [
            self.btn_dismiss,
            self.btn_skip,
            self.btn_validate,
        ]
        self.reason_buttons = [self.btn_keep, *self.reasons]

    def ask_reason(self, asking: bool) -> None:
        """Ask why the object shown is set aside, or give up setting it aside."""
        asking = asking and self.number >= 0
        if asking != self.asking:
            self.asking = asking
            self.barChanged.emit()

    def _dismiss(self, reason: str) -> None:
        number = self.number
        self.ask_reason(False)
        self.dismissRequested.emit(number, reason)

    def _answer_button(self, text: str, tip: str, action) -> QPushButton:
        """A button which leaves the keyboard on the page."""
        button = QPushButton(text)
        button.setToolTip(tip)
        button.setFocusPolicy(Qt.FocusPolicy.TabFocus)

        def clicked() -> None:
            self.setFocus()
            action()

        button.clicked.connect(clicked)
        return button

    def _show_list(self, shown: bool) -> None:
        self.tree.setVisible(shown)
        self.card.setVisible(not shown)

    def _chosen(self, item, _column) -> None:
        """A click in the list: back to the card of that object."""
        self.btn_list.setChecked(False)
        self._picked(item)

    # -- what the page shows --------------------------------------------------

    def current(self) -> int:
        """Number of the proposal under review, -1 when none is."""
        return self.number

    def set_loaded(self, loaded: bool) -> None:
        """Before anything is loaded, loading is the one thing to do."""
        self.btn_search.setText(
            self.tr("Reload the annotations")
            if loaded
            else self.tr("Load the annotations")
        )
        dress(
            self.btn_search,
            SECONDARY if loaded else PRIMARY,
            "mActionRefresh" if loaded else "mIconZoom",
        )

    def set_busy(self, busy: bool) -> None:
        self.btn_search.setEnabled(not busy)
        if busy:
            self.set_status(self.tr("Searching..."))

    def set_status(self, text: str) -> None:
        self.lbl_status.setText(localised(text))
        self.lbl_status.setVisible(bool(text))

    def set_rows(self, rows: list) -> None:
        """Show (number, label, pictures, day) rows."""
        self.tree.blockSignals(True)
        self.tree.clear()
        for number, label, views, day in rows:
            item = QTreeWidgetItem([label, str(views), day])
            item.setData(0, Qt.ItemDataRole.UserRole, number)
            item.setToolTip(0, label)
            self.tree.addTopLevelItem(item)
        self.tree.blockSignals(False)

    def select(self, number: int) -> None:
        """Mark a proposal in the list, without asking to show it."""
        self.tree.blockSignals(True)
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            if item.data(0, Qt.ItemDataRole.UserRole) == number:
                self.tree.setCurrentItem(item)
        self.tree.blockSignals(False)

    def set_types(self, types: list, chosen: str) -> None:
        """Offer (group, label, count) to review one type after the other."""
        self.cmb_type.clear()
        total = sum(count for _, _, count in types)
        self.cmb_type.addItem(self.tr("All types ({})").format(total), "")
        for group, label, count in types:
            self.cmb_type.addItem(f"{label} ({count})", group)
        self.cmb_type.setCurrentIndex(max(0, self.cmb_type.findData(chosen)))

    def set_progress(self, position: int, left: int, done: int) -> None:
        self.lbl_progress.setText(self.tr("Object {0} of {1}").format(position, left))
        self.progress.setRange(0, max(1, left + done))
        self.progress.setValue(done)

    def set_codes(self, codes: list) -> None:
        """Offer (code, label) for a sign."""
        self.cmb_code.blockSignals(True)
        self.cmb_code.clear()
        for code, label in codes:
            self.cmb_code.addItem(label, code)
        self.cmb_code.blockSignals(False)

    def set_kinds(self, kinds: list, chosen: str) -> None:
        """Offer (key, label) of the types the object may be."""
        self.cmb_kind.blockSignals(True)
        self.cmb_kind.clear()
        for key, label in kinds:
            self.cmb_kind.addItem(label, key)
        self.cmb_kind.setCurrentIndex(self.cmb_kind.findData(chosen))
        self.cmb_kind.blockSignals(False)

    def set_card(self, card: dict | None) -> None:
        """Show a proposal, None when there is none left."""
        number = -1 if card is None else card["number"]
        if number != self.number:
            self.asking = False
        self.number = number
        self.review.setVisible(card is not None)
        if card is None:
            self.btn_back.setVisible(False)
            self.fields.clear()
            self.barChanged.emit()
            return
        self.lbl_name.setText(card["title"])
        self.lbl_name.setToolTip(card["tags"])
        self.lbl_source.setText(
            self.tr("Detected by Panoramax")
            if card.get("detected")
            else self.tr("Annotated by hand in the pictures")
        )
        self.lbl_tags.setText(card["tags"])
        self.lbl_tags.setVisible(bool(card["tags"]) and not card["sign"])
        self.lbl_hint.setText(card["hint"])
        self.lbl_hint.setVisible(bool(card["hint"]))
        self.sign_row.setVisible(card["sign"])
        if card["mode"] == "trace":
            text = self.tr("Trace \u00b7 Enter")
        elif card.get("top"):
            text = self.tr("Click foot and top \u00b7 Enter")
        else:
            text = self.tr("Click it on the ground \u00b7 Enter")
        self.btn_validate.setText(text)
        self.set_ready(card["ready"])
        self.barChanged.emit()
        if not card["sign"]:
            return
        for box, text in (
            (self.cmb_code, card["code"]),
            (self.cmb_plate, card["plate"]),
        ):
            box.blockSignals(True)
            index = box.findData(text) if box is self.cmb_code else box.findText(text)
            box.setCurrentIndex(index)
            if index < 0:
                box.setEditText(text)
            box.blockSignals(False)

    def set_ready(self, ready: bool) -> None:
        self.btn_validate.setEnabled(ready)

    def set_away(self, away: bool) -> None:
        """The picture on screen does not show the object."""
        self.btn_back.setVisible(away)

    def set_quality(self, text: str, good: bool, details: str = "") -> None:
        self.lbl_quality.setText(text)
        self.lbl_quality.setStyleSheet(GOOD_STYLE if good else CHECK_STYLE)
        self.lbl_quality.setToolTip(details)

    def set_address(self, text: str) -> None:
        self.lbl_address.setText(text)
        self.lbl_address.setVisible(bool(text))

    def set_crops(self, crops: list) -> None:
        """Show (picture id, pixmap or None, caption, shown large) close-ups."""
        for index, tile in enumerate(self.tiles):
            tile.setVisible(index < len(crops))
            if index >= len(crops):
                continue
            tile.picture_id, tile.crop, tile.caption, tile.shown_large = crops[index]
            tile.setToolTip(self.tr("See this picture in large"))
            tile.setAccessibleName(tile.caption)
            tile.update()

    def mark(self, picture_id: str) -> None:
        """Outline the close-up whose picture is in the main view."""
        for tile in self.tiles:
            tile.shown_large = tile.picture_id == picture_id
            tile.update()

    def set_undo(self, text: str) -> None:
        self.lbl_undo.setText(text)
        self.lbl_undo.setVisible(bool(text))
        self.btn_undo.setVisible(bool(text))

    def align_labels(self) -> None:
        """One column for the names: the type, the sign and the attributes."""
        labels = [self.lbl_kind]
        for form in (self.sign_row.layout(), self.fields.layout()):
            for row in range(form.rowCount()):
                item = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
                if item is not None and item.widget() is not None:
                    labels.append(item.widget())
        for label in labels:
            label.setMinimumWidth(0)
        width = max(label.sizeHint().width() for label in labels)
        for label in labels:
            label.setMinimumWidth(width)

    def set_aside(self, count: int) -> None:
        """How many objects were set aside and will not come back by themselves."""
        self.btn_restore.setText(
            self.tr("Set aside ({}): bring them back").format(count)
        )
        self.btn_restore.setVisible(count > 0)

    # -- what the operator does -----------------------------------------------

    def _picked(self, item, _previous=None) -> None:
        if item is not None:
            self.shown.emit(item.data(0, Qt.ItemDataRole.UserRole))

    def _edited(self) -> None:
        text = self.cmb_code.currentText().strip()
        index = self.cmb_code.findText(text)
        code = self.cmb_code.itemData(index) if index >= 0 else text
        self.edited.emit(code, self.cmb_plate.currentText().strip())

    def _answer_of(self, event) -> str:
        if (
            event.key() == Qt.Key.Key_Z
            and event.modifiers() == Qt.KeyboardModifier.ControlModifier
        ):
            return "undo"
        if event.modifiers() not in (
            Qt.KeyboardModifier.NoModifier,
            Qt.KeyboardModifier.KeypadModifier,
        ):
            return ""
        if self.asking and event.key() == Qt.Key.Key_Escape:
            return "keep"
        return ANSWERS.get(event.key(), "")

    def event(self, event) -> bool:
        # these keys answer here: QGIS has shortcuts of its own on some
        if event.type() == QEvent.Type.ShortcutOverride and self._answer_of(event):
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        answer = self._answer_of(event)
        if answer == "undo":
            self.undoRequested.emit()
        elif answer and self.number >= 0 and not self.isHidden():
            if answer == "keep":
                self.ask_reason(False)
            elif answer == "validate":
                if self.btn_validate.isEnabled() and not self.asking:
                    self.validateRequested.emit(self.number)
            elif answer == "dismiss":
                # X asks why, X again sets aside without saying
                if self.asking:
                    self._dismiss("")
                else:
                    self.ask_reason(True)
            else:
                self.stepRequested.emit(-1 if answer == "previous" else 1)
        else:
            super().keyPressEvent(event)
