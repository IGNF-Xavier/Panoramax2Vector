#! python3  # noqa: E265

"""The route of a fix drawn on the map canvas, without adding any layer to the
project: its stretches by colour, its milestones, its landmarks and, when asked,
where the recompute would put the objects.
"""

from __future__ import annotations

from qgis.core import QgsGeometry, QgsPointXY, QgsWkbTypes
from qgis.gui import QgsMapCanvasItem
from qgis.PyQt.QtCore import QPointF, QRectF, Qt
from qgis.PyQt.QtGui import QColor, QPainter, QPen, QPolygonF

from panoramax2vector.gui.wdg_route import COLOURS
from panoramax2vector.logic import route

LINE_STYLES = {
    route.FRAMED: Qt.PenStyle.SolidLine,
    route.RTK: Qt.PenStyle.SolidLine,
    route.EXTENDED: Qt.PenStyle.DashLine,
    route.NOT_FIXED: Qt.PenStyle.DotLine,
}
DONE, TO_DO = "#1f5f99", "#5b6770"
LANDMARK, SUSPECT, INACTIVE = "#ffd43b", "#c0392b", "#c3cad1"
BEFORE, AFTER = "#8a949e", "#b0279b"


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
        #: [(QgsPointXY, number, done)]
        self.milestones: list = []
        #: [(QgsPointXY, name, suspect, active)]
        self.marks: list = []
        #: [(geometry now, geometry after the recompute)]
        self.preview: list = []
        self.setZValue(20)

    def show_content(self, runs=(), milestones=(), marks=(), preview=()) -> None:
        self.runs, self.milestones = list(runs), list(milestones)
        self.marks, self.preview = list(marks), list(preview)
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

    # -- drawing -------------------------------------------------------------

    def _at(self, point: QgsPointXY) -> QPointF:
        return self.toCanvasCoordinates(point)

    def _paint_route(self, painter) -> None:
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for state, points in self.runs:
            line = QPolygonF([self._at(point) for point in points])
            painter.setPen(_pen(COLOURS[state], 4, LINE_STYLES[state]))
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
        for point, number, done in self.milestones:
            at = self._at(point)
            painter.setPen(_pen("#ffffff", 2))
            painter.setBrush(QColor(DONE if done else TO_DO))
            painter.drawEllipse(at, 9, 9)
            painter.setPen(QColor("#ffffff"))
            box = QRectF(at.x() - 9, at.y() - 9, 18, 18)
            painter.drawText(box, int(Qt.AlignmentFlag.AlignCenter), str(number))

    def _paint_marks(self, painter) -> None:
        for point, name, suspect, active in self.marks:
            at = self._at(point)
            painter.setPen(_pen(SUSPECT if suspect else "#3d3d3d", 3 if suspect else 1))
            painter.setBrush(QColor(LANDMARK if active else INACTIVE))
            painter.drawPolygon(
                QPolygonF(
                    [
                        QPointF(at.x(), at.y() - 9),
                        QPointF(at.x() + 8, at.y() + 6),
                        QPointF(at.x() - 8, at.y() + 6),
                    ]
                )
            )
            painter.setPen(QColor("#ffffff"))
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):  # a halo
                painter.drawText(QPointF(at.x() + 10 + dx, at.y() + 4 + dy), name)
            painter.setPen(QColor("#111111"))
            painter.drawText(QPointF(at.x() + 10, at.y() + 4), name)
