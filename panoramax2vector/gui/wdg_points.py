"""The points of the object being captured, one line each."""

from __future__ import annotations

from qgis.PyQt.QtCore import QCoreApplication, Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.gui import ui
from panoramax2vector.gui.style import SECONDARY, dress, localised


class PointsList(QWidget):
    """What each point rests on, and the way to aim at it once more."""

    #: index of the point to be clicked on one more picture
    refineRequested = pyqtSignal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self._frame = QFrame()
        self._grid = QGridLayout(self._frame)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setColumnStretch(0, 1)
        layout.addWidget(self._frame)
        #: the buttons, one per point located
        self.buttons: list = []
        self.lines: list = []

    def tr(self, message: str) -> str:
        return QCoreApplication.translate("PointsList", message)

    def next_picture(self, views: int) -> str:
        """What the button says: the next picture by its rank."""
        rank = {2: self.tr("{}nd"), 3: self.tr("{}rd")}.get(views + 1, self.tr("{}th"))
        return self.tr("Click on a {} picture").format(rank.format(views + 1))

    def show_points(self, points: list, started: int = -1, refining: int = -1) -> None:
        """List the points.

        :param points: (pictures used, accuracy in meters, reasons to doubt it)
        :param started: clicks already made on the point being placed, -1 when
            none is being placed
        :param refining: index of the point waiting for one more picture
        """
        while self._grid.count():
            widget = self._grid.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self.buttons, self.lines = [], []
        for row, (views, accuracy, notes) in enumerate(points):
            one = self.tr("seen on 1 picture") if views == 1 else (
                self.tr("seen on {} pictures").format(views)
            )  # fmt: skip
            text = self.tr("Point {0} \u00b7 {1}, \u00b1 {2:.1f} m").format(
                row + 1, one, accuracy
            )
            label = self._line(row, localised(text))
            if notes:
                label.setStyleSheet("QLabel {color: #8a4b00;}")
                label.setToolTip("\n".join(notes))
            button = QPushButton(self.next_picture(views))
            dress(button, SECONDARY, "cursors/mCrossHair")
            button.setEnabled(row != refining)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            button.clicked.connect(
                lambda _=False, index=row: self.refineRequested.emit(index)
            )
            self._grid.addWidget(button, 2 * row + 1, 0, Qt.AlignmentFlag.AlignRight)
            self.buttons.append(button)
        if started >= 0:
            label = self._line(
                len(points),
                self.tr("Point {0} \u00b7 {1} click out of 2").format(
                    len(points) + 1, started
                ),
            )
            label.setStyleSheet("QLabel {font-weight: bold;}")
        self.setVisible(bool(self.lines))

    def _line(self, row: int, text: str) -> QLabel:
        label = ui.Label(text)
        self._grid.addWidget(label, 2 * row, 0)
        self.lines.append(label)
        return label
