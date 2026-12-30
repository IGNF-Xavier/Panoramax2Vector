#! python3  # noqa: E265

"""The guided part of a position fix: the route and what is covered of it, its
landmarks, the milestones which want one, and the objects which would follow.

It only shows and asks. ``position_fix_flow.py`` decides.
"""

from __future__ import annotations

from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.gui import ui
from panoramax2vector.gui.style import localised
from panoramax2vector.logic import route

#: state of a picture -> colour of the route, on the map and in the legend
COLOURS = {
    route.FRAMED: "#1f9d55",
    route.RTK: "#1f9d55",
    route.EXTENDED: "#f08c00",
    route.NOT_FIXED: "#d63a2f",
}
SUSPECT_COLOUR = "#9a4d00"
#: rows a list shows before it scrolls
ROWS = 5


def _heading(text: str) -> QLabel:
    label = ui.Label(text)
    ui.heading(label)
    return label


def _list() -> QListWidget:
    found = QListWidget()
    found.setFont(ui.font(extra=ui.TEXT))
    found.setWordWrap(True)
    found.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    found.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    return found


def _fit(shown: QListWidget) -> None:
    """A list as high as its rows, up to ROWS of them."""
    rows = sum(shown.sizeHintForRow(i) for i in range(min(shown.count(), ROWS)))
    shown.setFixedHeight(rows + 2 * shown.frameWidth() + 2)


class RoutePanel(QWidget):
    """Route, landmarks, milestones and objects of the campaign being fixed."""

    retryRequested = pyqtSignal()
    repointRequested = pyqtSignal(str)  # name of a landmark
    toggleRequested = pyqtSignal(str)
    deleteRequested = pyqtSignal(str)
    milestoneRequested = pyqtSignal(int)
    previewToggled = pyqtSignal(bool)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        layout.addWidget(_heading(self.tr("Route of this sequence")))
        self.lbl_route = ui.Label()
        layout.addWidget(self.lbl_route)
        self.btn_retry = QPushButton(self.tr("Try again"))
        ui.secondary(self.btn_retry, "refresh")
        self.btn_retry.clicked.connect(lambda _=False: self.retryRequested.emit())
        layout.addWidget(self.btn_retry)
        self.lbl_legend = ui.Label(
            " &nbsp; ".join(
                f"<span style='color:{COLOURS[state]}; font-weight:bold'>■</span>"
                + "&nbsp;"
                + name.replace(" ", "&nbsp;")  # a square never leaves its name
                for state, name in (
                    (route.FRAMED, self.tr("between two landmarks")),
                    (route.EXTENDED, self.tr("from one side only")),
                    (route.NOT_FIXED, self.tr("not fixed")),
                )
            )
        )
        layout.addWidget(self.lbl_legend)

        self.marks_box = QWidget()
        box = QVBoxLayout(self.marks_box)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(_heading(self.tr("Landmarks")))
        self.list_marks = _list()
        self.list_marks.currentItemChanged.connect(lambda *_: self._arrange())
        box.addWidget(self.list_marks)
        row = QHBoxLayout()
        self.btn_repoint = ui.tile(self.tr("Point again"), "pin", "secondary")
        self.btn_toggle = ui.tile(self.tr("Disable"), "cross", "secondary")
        self.btn_delete = ui.tile(self.tr("Delete"), "trash", "danger")
        for button, signal in (
            (self.btn_repoint, self.repointRequested),
            (self.btn_toggle, self.toggleRequested),
            (self.btn_delete, self.deleteRequested),
        ):
            button.clicked.connect(
                lambda _=False, signal=signal: signal.emit(self.selected())
            )
            row.addWidget(button)
        box.addLayout(row)
        layout.addWidget(self.marks_box)

        self.milestones_box = QWidget()
        box = QVBoxLayout(self.milestones_box)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(_heading(self.tr("Milestones without a landmark")))
        self.list_milestones = _list()
        self.list_milestones.itemDoubleClicked.connect(lambda _: self._go())
        self.list_milestones.currentItemChanged.connect(lambda *_: self._arrange())
        box.addWidget(self.list_milestones)
        self.btn_go = QPushButton()
        ui.main(self.btn_go, "target")
        self.btn_go.clicked.connect(lambda _=False: self._go())
        box.addWidget(self.btn_go)
        layout.addWidget(self.milestones_box)

        self.objects_box = QWidget()
        box = QVBoxLayout(self.objects_box)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(_heading(self.tr("Objects already captured")))
        self.lbl_objects = ui.Label()
        box.addWidget(self.lbl_objects)
        self.btn_preview = QPushButton(self.tr("Preview the recompute"))
        self.btn_preview.setCheckable(True)
        ui.secondary(self.btn_preview, "eye")
        self.btn_preview.toggled.connect(self.previewToggled)
        box.addWidget(self.btn_preview)
        layout.addWidget(self.objects_box)

        self._active: dict = {}  # name of a landmark: whether it counts
        self.show_route("")
        self.show_marks([])
        self.show_milestones([])
        self.show_objects("", False)

    # -- what the flow writes ----------------------------------------------

    def show_route(self, text: str, failed: bool = False) -> None:
        self.lbl_route.setText(localised(text))
        self.btn_retry.setVisible(failed)

    def show_marks(self, rows: list) -> None:
        """:param rows: (name, text, suspect, active), in the order shown"""
        chosen = self.selected()
        self.list_marks.blockSignals(True)
        self.list_marks.clear()
        self._active = {}
        for name, text, suspect, active in rows:
            item = QListWidgetItem(localised(text))
            item.setData(Qt.ItemDataRole.UserRole, name)
            if suspect:
                item.setForeground(QColor(SUSPECT_COLOUR))
            elif not active:
                item.setForeground(QColor("#7a858f"))
            self.list_marks.addItem(item)
            self._active[name] = active
        # the same one as before, else the first suspect
        wanted = chosen if chosen in self._active else ""
        wanted = wanted or next((row[0] for row in rows if row[2]), "")
        self.select(wanted)
        self.list_marks.blockSignals(False)
        _fit(self.list_marks)
        self.marks_box.setVisible(bool(rows))
        self._arrange()

    def show_milestones(self, rows: list) -> None:
        """:param rows: (number, text), in the order of the route"""
        chosen = self.milestone()
        self.list_milestones.blockSignals(True)
        self.list_milestones.clear()
        for number, text in rows:
            item = QListWidgetItem(localised(text))
            item.setData(Qt.ItemDataRole.UserRole, number)
            self.list_milestones.addItem(item)
            if number == chosen:
                self.list_milestones.setCurrentItem(item)
        if rows and self.list_milestones.currentItem() is None:
            self.list_milestones.setCurrentRow(0)
        self.list_milestones.blockSignals(False)
        _fit(self.list_milestones)
        self.milestones_box.setVisible(bool(rows))
        self._arrange()

    def show_objects(self, text: str, preview: bool) -> None:
        self.lbl_objects.setText(localised(text))
        self.btn_preview.setVisible(preview)
        if not preview:
            self.btn_preview.setChecked(False)
        self.objects_box.setVisible(bool(text))

    # -- what is chosen ----------------------------------------------------

    def selected(self) -> str:
        """Name of the landmark chosen, empty when none is."""
        item = self.list_marks.currentItem()
        return "" if item is None else item.data(Qt.ItemDataRole.UserRole)

    def select(self, name: str) -> None:
        for row in range(self.list_marks.count()):
            item = self.list_marks.item(row)
            if item.data(Qt.ItemDataRole.UserRole) == name:
                self.list_marks.setCurrentItem(item)
                return
        self.list_marks.setCurrentItem(None)

    def milestone(self) -> int:
        """Number of the milestone chosen, 0 when none is."""
        item = self.list_milestones.currentItem()
        return 0 if item is None else item.data(Qt.ItemDataRole.UserRole)

    def _go(self) -> None:
        if self.milestone():
            self.milestoneRequested.emit(self.milestone())

    def _arrange(self) -> None:
        name = self.selected()
        for button in (self.btn_repoint, self.btn_toggle, self.btn_delete):
            button.setEnabled(bool(name))
        self.btn_toggle.setText(
            self.tr("Disable") if self._active.get(name, True) else self.tr("Enable")
        )
        number = self.milestone()
        self.btn_go.setEnabled(bool(number))
        self.btn_go.setText(self.tr("Go to milestone {0}").format(number or ""))
