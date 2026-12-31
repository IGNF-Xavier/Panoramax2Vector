#! python3  # noqa: E265

"""The position fix of a campaign, as StreetCam2Panoramax shows it: the route as
a bar with its numbered milestones, the table of the milestones and of their
landmarks, what to do next, and the objects which would follow.

It only shows and asks. ``position_fix_flow.py`` decides. Labels and colours are
those of ``contrat/ecrans/ecrans.json``.
"""

from __future__ import annotations

from dataclasses import dataclass

from qgis.PyQt.QtCore import QPointF, QRectF, Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QToolTip,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.gui import ui
from panoramax2vector.gui.style import localised
from panoramax2vector.logic import route

#: state of a picture -> colour of the route, on the map and in the bar
COLOURS = {
    route.FRAMED: "#1f9d55",
    route.RTK: "#1f9d55",
    route.EXTENDED: "#f08c00",
    route.NOT_FIXED: "#d63a2f",
}
#: state of a milestone
SET, TO_DO, PASSED = "cale", "a_faire", "passe"
STOP_COLOURS = {SET: "#1f9d55", TO_DO: "#f08c00", PASSED: "#8a8a8a"}
#: aims and selection: a colour which is that of no state
SEEN = "#d500f9"
#: the aim in progress
AIM = "#ffd400"
SUSPECT_COLOUR = "#9a4d00"


@dataclass(frozen=True)
class Stop:
    """A milestone, as the bar shows it."""

    along: float  # meters along the route
    state: str  # SET, TO_DO or PASSED
    marked: bool  # it has a landmark of its own
    text: str  # said on hovering it


@dataclass(frozen=True)
class Row:
    """A line of the table: a milestone, or one of its landmarks."""

    stop: int  # position of the milestone, -1 for a landmark of none
    mark: str  # name of the landmark, empty without one
    number: str
    picture: str
    text: str
    state: str
    suspect: bool = False


class TrackBar(QWidget):
    """The route as a bar, each stretch in the colour of its fix, its milestones
    numbered; a click leads to one."""

    stopClicked = pyqtSignal(int)

    THICK, RADIUS = 12, 11

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.margin = self.RADIUS + 2
        #: [(meters along the route, state of the picture there)]
        self.track: list = []
        self.stops: list = []
        self.current = -1
        self.setMinimumHeight(2 * self.RADIUS + 10)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_content(self, track: list, stops: list, current: int) -> None:
        self.track, self.stops, self.current = list(track), list(stops), current
        self.update()

    def x_of(self, meters: float) -> float:
        total = self.track[-1][0] if self.track else 0
        share = meters / total if total else 0
        return self.margin + (self.width() - 2 * self.margin) * share

    def _radius(self) -> float:
        """Discs shrink when two milestones are close, and stay readable."""
        places = [self.x_of(stop.along) for stop in self.stops]
        gap = min((b - a for a, b in zip(places, places[1:])), default=2 * self.RADIUS)
        return max(8.0, min(float(self.RADIUS), gap / 2))

    def stop_at(self, x: float) -> int:
        if not self.stops or not self.track:
            return -1
        return min(
            range(len(self.stops)),
            key=lambda i: abs(self.x_of(self.stops[i].along) - x),
        )

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt name
        if not self.track:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        top = (self.height() - self.THICK) / 2
        whole = QRectF(self.margin, top, self.width() - 2 * self.margin, self.THICK)
        painter.fillRect(whole, QColor("#d0d0d0"))
        for (start, _state), (end, state) in zip(self.track, self.track[1:]):
            left = self.x_of(start)
            painter.fillRect(
                QRectF(left, top, self.x_of(end) - left + 0.5, self.THICK),
                QColor(COLOURS[state]),
            )
        radius, middle = self._radius(), self.height() / 2
        font = painter.font()
        font.setPixelSize(max(9, int(radius * 1.1)))
        font.setBold(True)
        painter.setFont(font)
        white = QColor("#ffffff")
        for index, stop in enumerate(self.stops):
            centre = QPointF(self.x_of(stop.along), middle)
            if index == self.current:
                painter.setPen(QPen(QColor("#1a1a1a"), 2))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(centre, radius + 3, radius + 3)
            colour = QColor(STOP_COLOURS[stop.state])
            # white ringed with green: set by the neighbouring landmarks
            full = stop.state != SET or stop.marked
            painter.setPen(QPen(white if full else colour, 1.5 if full else 2.5))
            painter.setBrush(colour if full else white)
            painter.drawEllipse(centre, radius, radius)
            painter.setPen(white if full else colour)
            box = QRectF(
                centre.x() - radius, centre.y() - radius, 2 * radius, 2 * radius
            )
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, str(index + 1))

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt name
        index = self.stop_at(event.pos().x())
        if index >= 0:
            QToolTip.showText(
                self.mapToGlobal(event.pos()), self.stops[index].text, self
            )

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt name
        index = self.stop_at(event.pos().x())
        if index >= 0 and event.button() == Qt.MouseButton.LeftButton:
            self.stopClicked.emit(index)


class RoutePanel(QWidget):
    """Route, milestones, landmarks and objects of the campaign being fixed."""

    retryRequested = pyqtSignal()
    #: milestone (-1 for a landmark of none) and landmark ("" without one)
    stopRequested = pyqtSignal(int, str)
    nextRequested = pyqtSignal()
    skipRequested = pyqtSignal()
    removeRequested = pyqtSignal(str)  # name of a landmark
    pointRequested = pyqtSignal()
    previewToggled = pyqtSignal(bool)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        head = QHBoxLayout()
        title = ui.Label(self.tr("Fixed route"))
        ui.heading(title)
        head.addWidget(title, 1)
        self.lbl_covered = QLabel()
        head.addWidget(self.lbl_covered)
        layout.addLayout(head)
        self.lbl_route = ui.Label()
        layout.addWidget(self.lbl_route)
        self.btn_retry = QPushButton(self.tr("Try again"))
        ui.secondary(self.btn_retry, "refresh")
        self.btn_retry.clicked.connect(lambda _=False: self.retryRequested.emit())
        layout.addWidget(self.btn_retry)
        self.bar = TrackBar()
        self.bar.stopClicked.connect(self._bar_clicked)
        layout.addWidget(self.bar)
        self.lbl_legend = ui.Label(
            self.tr("Green: set. Orange: to do. Grey: accepted without a landmark.")
        )
        layout.addWidget(self.lbl_legend)

        self.table = QTreeWidget()
        self.table.setHeaderLabels(
            [self.tr("Milestone"), self.tr("Picture"), self.tr("State")]
        )
        self.table.setRootIsDecorated(False)
        self.table.setUniformRowHeights(True)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setFont(ui.font(extra=ui.TEXT))
        self.table.setMinimumHeight(150)
        header = self.table.header()
        for column in (0, 1):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemClicked.connect(lambda item, _: self._row_clicked(item))
        layout.addWidget(self.table)

        self.btn_point = QPushButton(self.tr("Point on the map"))
        ui.secondary(self.btn_point, "pin")
        self.btn_point.clicked.connect(lambda _=False: self.pointRequested.emit())
        layout.addWidget(self.btn_point)

        grid = QGridLayout()
        self.btn_next = QPushButton(self.tr("Next to do"))
        ui.main(self.btn_next, "target")
        self.btn_next.clicked.connect(lambda _=False: self.nextRequested.emit())
        grid.addWidget(self.btn_next, 0, 0, 1, 2)
        self.btn_skip = QPushButton(self.tr("Skip this milestone"))
        ui.secondary(self.btn_skip, "cross")
        self.btn_skip.clicked.connect(lambda _=False: self.skipRequested.emit())
        grid.addWidget(self.btn_skip, 1, 0)
        self.btn_remove = QPushButton(self.tr("Remove the landmark"))
        ui.secondary(self.btn_remove, "trash")
        self.btn_remove.clicked.connect(
            lambda _=False: self.removeRequested.emit(self.selected())
        )
        grid.addWidget(self.btn_remove, 1, 1)
        layout.addLayout(grid)

        self.objects_box = QWidget()
        box = QVBoxLayout(self.objects_box)
        box.setContentsMargins(0, 0, 0, 0)
        heading = ui.Label(self.tr("Objects already captured"))
        ui.heading(heading)
        box.addWidget(heading)
        self.lbl_objects = ui.Label()
        box.addWidget(self.lbl_objects)
        self.btn_preview = QPushButton(self.tr("Preview before applying"))
        self.btn_preview.setCheckable(True)
        ui.secondary(self.btn_preview, "eye")
        self.btn_preview.toggled.connect(self.previewToggled)
        box.addWidget(self.btn_preview)
        layout.addWidget(self.objects_box)

        #: (milestone, landmark) of each line of the table
        self.keys: list = []
        self.show_route("")
        self.show_covered("", True, "")
        self.show_content([], [], [], (-1, ""))
        self.set_actions(0, False, False)
        self.set_pointing(False)
        self.show_objects("", False)

    # -- what the flow writes ----------------------------------------------

    def show_route(self, text: str, failed: bool = False) -> None:
        """What is said while the route is read, or when it cannot be."""
        self.lbl_route.setText(localised(text))
        self.lbl_route.setVisible(bool(text))
        self.btn_retry.setVisible(failed)

    def show_covered(self, text: str, whole: bool, detail: str) -> None:
        colour = STOP_COLOURS[SET] if whole else SUSPECT_COLOUR
        self.lbl_covered.setText(
            f"<b style='color:{colour}'>{localised(text)}</b>" if text else ""
        )
        self.lbl_covered.setToolTip(detail)

    def show_content(
        self, track: list, stops: list, rows: list, current: tuple
    ) -> None:
        """:param rows: list of :class:`Row`, in the order shown
        :param current: (milestone, landmark) chosen
        """
        self.bar.set_content(track, stops, current[0])
        self.bar.setVisible(bool(track))
        self.lbl_legend.setVisible(bool(stops))
        self.table.clear()
        self.keys = []
        for row in rows:
            item = QTreeWidgetItem([row.number, row.picture, localised(row.text)])
            dot = QPixmap(12, 12)
            dot.fill(QColor(STOP_COLOURS[row.state]))
            item.setIcon(0, QIcon(dot))
            if row.suspect or row.state == TO_DO:
                item.setForeground(2, QColor(SUSPECT_COLOUR))
            item.setToolTip(2, localised(row.text))
            self.table.addTopLevelItem(item)
            self.keys.append((row.stop, row.mark))
        if current in self.keys:
            self.table.setCurrentItem(self.table.topLevelItem(self.keys.index(current)))
        self.table.setVisible(bool(rows))

    def set_actions(self, following: int, skipped: bool, can_skip: bool) -> None:
        """:param following: number of the next milestone to do, 0 when none"""
        self.btn_next.setEnabled(bool(following))
        if following:
            text = self.tr("Next to do: {0}").format(following)
        else:
            text = self.tr("Nothing left to do") if self.keys else self.tr("Next to do")
        self.btn_next.setText(text)
        self.btn_skip.setText(
            self.tr("Take this milestone back")
            if skipped
            else self.tr("Skip this milestone")
        )
        self.btn_skip.setEnabled(can_skip)
        self.btn_remove.setEnabled(bool(self.selected()))

    def set_pointing(self, pointing: bool) -> None:
        """Offer the map again while a mark waits for its real place."""
        self.btn_point.setVisible(pointing)

    def show_objects(self, text: str, preview: bool) -> None:
        self.lbl_objects.setText(localised(text))
        self.btn_preview.setVisible(preview)
        if not preview:
            self.btn_preview.setChecked(False)
        self.objects_box.setVisible(bool(text))

    # -- what is chosen ----------------------------------------------------

    def selected(self) -> str:
        """Name of the landmark chosen, empty when none is."""
        item = self.table.currentItem()
        if item is None:
            return ""
        return self.keys[self.table.indexOfTopLevelItem(item)][1]

    def _row_clicked(self, item) -> None:
        self.stopRequested.emit(*self.keys[self.table.indexOfTopLevelItem(item)])

    def _bar_clicked(self, index: int) -> None:
        self.stopRequested.emit(index, "")
