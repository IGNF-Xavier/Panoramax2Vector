#! python3  # noqa: E265

"""The route of a fix drawn on the map canvas, without adding any layer to the
project: its stretches by colour, its numbered milestones, its landmarks (where
they were pointed, where the pictures put them, the gap between the two), the
ring around what is chosen and, when asked, where the recompute would put the
objects.
"""

from __future__ import annotations

from qgis.core import QgsGeometry, QgsPointXY, QgsWkbTypes
from qgis.gui import QgsMapCanvasItem
from qgis.PyQt.QtCore import QPointF, QRectF, Qt
from qgis.PyQt.QtGui import QColor, QPainter, QPen, QPolygonF

from panoramax2vector.gui.wdg_route import COLOURS, SEEN, STOP_COLOURS

BEFORE, AFTER = "#8a949e", "#b0279b"
#: half size of the ring around what is chosen
RING = 17


def _pen(colour: str, width: float, style=Qt.PenStyle.SolidLine) -> QPen:
    pen = QPen(QColor(colour))
    pen.setWidthF(width)
    pen.setStyle(style)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    return pen


class RouteItem(QgsMapCanvasItem):
    """Everything is kept in the coordinates of the canvas and drawn anew at
    each change of the view."""

    def __init__(self, canvas) -> None:
        super().__init__(canvas)
        self.canvas = canvas
        #: [(state, [QgsPointXY])]
        self.runs: list = []
        #: [(QgsPointXY, number, state)]
        self.milestones: list = []
        #: [(pointed, where the picture put it or None, name)]
        self.marks: list = []
        #: what is chosen, None when nothing
        self.ring = None
        #: [(geometry now, geometry after the recompute)]
        self.preview: list = []
        self.setZValue(20)

    def show_content(
        self, runs=(), milestones=(), marks=(), ring=None, preview=()
    ) -> None:
        self.runs, self.milestones = list(runs), list(milestones)
        self.marks, self.ring = list(marks), ring
        self.preview = list(preview)
        self.update()

    # -- QgsMapCanvasItem ---------------------------------------------------

    def updatePosition(self) -> None:  # noqa: N802 - Qt name
        self.prepareGeometryChange()
        self.update()

    def boundingRect(self) -> QRectF:  # noqa: N802 - Qt name
        return QRectF(0, 0, self.canvas.width(), self.canvas.height())

    def paint(self, painter: QPainter, *_args) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._paint_route(painter)
        self._paint_preview(painter)
        self._paint_milestones(painter)
        self._paint_marks(painter)
        self._paint_ring(painter)

    # -- drawing -------------------------------------------------------------

    def _at(self, point: QgsPointXY) -> QPointF:
        return self.toCanvasCoordinates(point)

    def _paint_route(self, painter) -> None:
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for state, points in self.runs:
            line = QPolygonF([self._at(point) for point in points])
            painter.setPen(_pen(COLOURS[state], 4))
            painter.drawPolyline(line)

    def _paint_shape(self, painter, geometry: QgsGeometry, pen: QPen) -> None:
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        points = [self._at(QgsPointXY(v.x(), v.y())) for v in geometry.vertices()]
        if geometry.type() == QgsWkbTypes.GeometryType.PointGeometry:
            for point in points:
                painter.drawEllipse(point, 5, 5)
        else:
            painter.drawPolyline(QPolygonF(points))

    def _paint_preview(self, painter) -> None:
        for before, after in self.preview:
            self._paint_shape(painter, before, _pen(BEFORE, 1.5))
            self._paint_shape(painter, after, _pen(AFTER, 2, Qt.PenStyle.DashLine))

    def _paint_milestones(self, painter) -> None:
        for point, number, state in self.milestones:
            at = self._at(point)
            painter.setPen(_pen("#ffffff", 2))
            painter.setBrush(QColor(STOP_COLOURS[state]))
            painter.drawEllipse(at, 9, 9)
            painter.setPen(QColor("#ffffff"))
            box = QRectF(at.x() - 9, at.y() - 9, 18, 18)
            painter.drawText(box, int(Qt.AlignmentFlag.AlignCenter), str(number))

    def _paint_marks(self, painter) -> None:
        for true, computed, name in self.marks:
            at = self._at(true)
            if computed is not None:
                seen = self._at(computed)
                painter.setPen(_pen(SEEN, 2, Qt.PenStyle.DashLine))
                painter.drawLine(seen, at)
                painter.setPen(_pen(SEEN, 2))
                painter.setBrush(QColor("#ffffff"))
                painter.drawEllipse(seen, 4, 4)
            for colour, width in (("#ffffff", 6), (SEEN, 3)):
                painter.setPen(_pen(colour, width))
                painter.drawLine(at + QPointF(-6, -6), at + QPointF(6, 6))
                painter.drawLine(at + QPointF(-6, 6), at + QPointF(6, -6))
            painter.setPen(QColor("#ffffff"))
            beside = at + QPointF(RING + 4, 4)  # clear of the ring
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):  # a halo
                painter.drawText(beside + QPointF(dx, dy), name)
            painter.setPen(QColor("#111111"))
            painter.drawText(beside, name)

    def _paint_ring(self, painter) -> None:
        if self.ring is not None:
            painter.setPen(_pen(SEEN, 4))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(self._at(self.ring), RING, RING)
