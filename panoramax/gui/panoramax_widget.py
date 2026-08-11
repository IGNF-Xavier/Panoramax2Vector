from qgis.PyQt.QtCore import QPointF, QRect, QRectF, Qt, pyqtSignal
from qgis.PyQt.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPixmap
from qgis.PyQt.QtWidgets import QApplication, QWidget

from panoramax.logic.image_viewer import compute_center_x_for_heading
from panoramax.logic.photogrammetry import (
    azimuth_to_pano_x,
    elevation_to_pano_y,
    pixel_to_angles,
)

#: Floor for the click/drag threshold, in pixels. The real threshold follows
#: the Qt setting, which is what every other application uses, so a click that
#: drifts a little - trackpad, high DPI screen, hand-held mouse - stays a click.
MIN_DRAG_THRESHOLD_PX = 10

#: Colors used to draw the aims already performed.
MARKER_COLORS = {
    "first": QColor(245, 124, 0),
    "second": QColor(56, 142, 60),
    "apex": QColor(156, 39, 176),
    "vertex": QColor(30, 136, 229),
}


class PanoramaxWidget(QWidget):
    """Widget to display a selected geolocated panoramic picture"""

    # signal to emit axis orientation on 360 picture
    orientationChanged = pyqtSignal(float)

    # signal emitted when the user aims at a point: (azimuth, elevation)
    aimed = pyqtSignal(float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(250)
        self.setMinimumWidth(400)
        self.setMouseTracking(True)
        self.source = None
        self.pano = None
        self.center = None
        self.sourceRect = QRect()
        self.mousePos = None
        self.initial_heading = 0
        #: Correction applied to the picture azimuth, in degrees. Some cameras
        #: are mounted at an angle from the direction stored in the metadata,
        #: which offsets every aim by a constant amount over a whole sequence.
        self.heading_offset = 0.0
        self.field_of_view = None
        self.is_360 = True

        # digitizing overlay
        self.aiming_enabled = False
        self._press_pos = None
        self._is_panning = False
        self._aim_markers = []
        self._epipolar_samples = []

    def setPixmap(self, pixmap, field_of_view: int):
        if pixmap is None:
            return
        self.source = pixmap
        self.field_of_view = field_of_view if field_of_view else 80
        self.is_360 = self.field_of_view == 360

        w, h = self.source.width(), self.source.height()
        self.pano = QPixmap(w * 3, h)
        qp = QPainter(self.pano)
        if self.is_360:
            qp.drawPixmap(0, 0, self.source)
            qp.drawPixmap(w, 0, self.source)
            qp.drawPixmap(2 * w, 0, self.source)
        else:
            qp.drawPixmap(w, 0, self.source)
        qp.end()
        self.center = QPointF(self.pano.rect().center())
        self.sourceRect = QRect(0, 0, self.width(), self.height())
        self.sourceRect.moveCenter(self.center.toPoint())
        self.update()

    def moveCenter(self, dx, dy):
        """
        Moves the center of the panoramic image by the given dx and dy offsets.
        :param dx: Horizontal offset.
        :param dy: Vertical offset.
        :type dx: float
        :type dy: float
        :return: None
        :rtype: None
        """
        if self.source is None:
            return
        self.center += QPointF(dx, dy)

        min_y = self.sourceRect.height() * 0.5
        max_y = self.source.height() - self.height() * 0.5
        if self.center.y() < min_y:
            self.center.setY(int(min_y))
        elif self.center.y() > max_y:
            self.center.setY(int(max_y))

        w = self.source.width()
        if self.is_360:
            min_x = w * 0.5
            max_x = w * 2.5
            if self.center.x() < min_x:
                self.center.setX(max_x)
            elif self.center.x() > max_x:
                self.center.setX(min_x)
        else:
            # Limit horizontal scrolling when not 360 picture
            min_x = w
            max_x = w * 2
            if self.center.x() < min_x:
                self.center.setX(min_x)
            elif self.center.x() > max_x:
                self.center.setX(max_x)
        self.sourceRect.moveCenter(self.center.toPoint())
        self.update()
        # compute angle between initial center (w*1.5) and actual center (center.x)
        if self.is_360:
            angle = ((self.center.x() - w * 1.5) / w) * 360
        else:
            angle = ((self.center.x() - w * 1.5) / w) * self.field_of_view
        angle = (self.initial_heading + angle) % 360
        self.orientationChanged.emit(angle)

    # ------------------------------------------------------------------
    # Digitizing support
    # ------------------------------------------------------------------

    @property
    def aiming_heading(self) -> float:
        """Azimuth of the centre of the picture, corrected by the offset."""
        return (self.initial_heading + self.heading_offset) % 360.0

    def set_heading_offset(self, offset: float) -> None:
        """Set the correction applied to the picture azimuth."""
        self.heading_offset = float(offset or 0.0)
        self.update()

    def set_aiming_enabled(self, enabled: bool) -> None:
        """Turn the aiming mode on or off.

        :param enabled: whether a left click should be interpreted as an aim
        :type enabled: bool
        """
        self.aiming_enabled = bool(enabled)
        if self.aiming_enabled:
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.unsetCursor()
        self.update()

    def set_aim_markers(self, markers) -> None:
        """Define the aims to draw over the picture.

        :param markers: iterable of (azimuth, elevation, role[, label]) tuples,
            where ``role`` is ``first``, ``second``, ``apex`` or ``vertex``
        :type markers: list
        """
        self._aim_markers = list(markers or [])
        self.update()

    def set_epipolar_samples(self, samples) -> None:
        """Define the graduated guide showing where the aimed object must be.

        :param samples: iterable of (distance in meters, azimuth in degrees)
        :type samples: list
        """
        self._epipolar_samples = list(samples or [])
        self.update()

    def clear_overlay(self) -> None:
        """Remove every digitizing decoration from the picture."""
        self._aim_markers = []
        self._epipolar_samples = []
        self.update()

    def widget_to_pano(self, pos):
        """Convert a widget position into a position in the tripled pixmap."""
        if self.pano is None or self.sourceRect.isEmpty():
            return None
        scale_x = self.sourceRect.width() / max(1, self.width())
        scale_y = self.sourceRect.height() / max(1, self.height())
        return QPointF(
            self.sourceRect.x() + pos.x() * scale_x,
            self.sourceRect.y() + pos.y() * scale_y,
        )

    def pano_to_widget(self, pano_x: float, pano_y: float):
        """Convert a position in the tripled pixmap into a widget position."""
        if self.pano is None or self.sourceRect.isEmpty():
            return None
        scale_x = self.width() / max(1, self.sourceRect.width())
        scale_y = self.height() / max(1, self.sourceRect.height())
        return QPointF(
            (pano_x - self.sourceRect.x()) * scale_x,
            (pano_y - self.sourceRect.y()) * scale_y,
        )

    def angles_at(self, pos):
        """Absolute angles aimed at a given widget position.

        :param pos: position inside the widget
        :return: (azimuth, elevation) in degrees, or None
        """
        pano_pos = self.widget_to_pano(pos)
        if pano_pos is None or self.source is None:
            return None
        return pixel_to_angles(
            pano_pos.x(),
            pano_pos.y(),
            self.source.width(),
            self.source.height(),
            self.field_of_view,
            self.aiming_heading,
        )

    def _pano_x_candidates(self, azimuth: float):
        """Every horizontal position matching an azimuth in the tripled pixmap."""
        if self.source is None:
            return []
        width = self.source.width()
        base = azimuth_to_pano_x(
            azimuth, width, self.field_of_view, self.aiming_heading
        )
        if not self.is_360:
            return [base]
        return [base - width, base, base + width]

    # ------------------------------------------------------------------
    # Mouse handling
    # ------------------------------------------------------------------

    @staticmethod
    def drag_threshold() -> int:
        """Travel, in pixels, above which a press becomes a pan.

        Follows the Qt system setting so the widget behaves like every other
        application the user knows.
        """
        return max(QApplication.startDragDistance(), MIN_DRAG_THRESHOLD_PX)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.mousePos = event.pos()
            self._press_pos = event.pos()
            self._is_panning = False

    def mouseMoveEvent(self, event):
        if (
            self.mousePos is None
            or event.buttons() != Qt.MouseButton.LeftButton
            or self.source is None
        ):
            return

        # hold the picture still until the drag threshold is passed, so a click
        # that drifts by a few pixels neither pans the view nor moves the aim
        if not self._is_panning:
            if self._press_pos is None:
                return
            if (
                event.pos() - self._press_pos
            ).manhattanLength() < self.drag_threshold():
                return
            self._is_panning = True
            self.mousePos = self._press_pos

        delta = event.pos() - self.mousePos

        self.moveCenter(-delta.x(), -delta.y())
        self.mousePos = event.pos()

    def mouseReleaseEvent(self, event):
        press_pos = self._press_pos
        was_panning = self._is_panning
        self.mousePos = None
        self._press_pos = None
        self._is_panning = False
        if (
            not self.aiming_enabled
            or press_pos is None
            or was_panning
            or event.button() != Qt.MouseButton.LeftButton
            or self.source is None
        ):
            return
        # aim at the press position: it is the point the user was looking at,
        # and it is unaffected by any drift during the click
        angles = self.angles_at(press_pos)
        if angles is not None:
            self.aimed.emit(angles[0], angles[1])

    # ------------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------------

    def paintEvent(self, event):
        if self.pano is None:
            return
        qp = QPainter(self)
        qp.drawPixmap(self.rect(), self.pano, self.sourceRect)
        if self._epipolar_samples:
            self._paint_epipolar_guide(qp)
        if self._aim_markers:
            self._paint_markers(qp)

    def _paint_epipolar_guide(self, qp: QPainter) -> None:
        """Shade the area where the aimed object must lie, graduated by distance.

        Without knowing the distance to the object, the first sighting only
        constrains it to an arc when seen from another shot. Graduating that
        arc turns a wide, vague band into an actually usable guide: the
        operator reads off which part of the picture matches which distance.
        """
        if self.source is None or len(self._epipolar_samples) < 2:
            return
        width = self.source.width()
        scale = self.field_of_view / float(width)
        reference = self._epipolar_samples[0][1]
        base = azimuth_to_pano_x(
            reference, width, self.field_of_view, self.aiming_heading
        )
        positions = []
        for distance, azimuth in self._epipolar_samples:
            offset = (azimuth - reference + 180.0) % 360.0 - 180.0
            positions.append((distance, base + offset / scale))

        left = min(position for _, position in positions)
        right = max(position for _, position in positions)
        if right - left > width:
            return

        qp.save()
        font = QFont(qp.font())
        font.setPointSizeF(max(7.0, font.pointSizeF() - 1))
        qp.setFont(font)
        shifts = [-width, 0, width] if self.is_360 else [0]
        for shift in shifts:
            top_left = self.pano_to_widget(left + shift, self.sourceRect.top())
            bottom_right = self.pano_to_widget(right + shift, self.sourceRect.bottom())
            if top_left is None or bottom_right is None:
                continue
            rect = QRectF(
                top_left.x(),
                0.0,
                max(2.0, bottom_right.x() - top_left.x()),
                float(self.height()),
            )
            if rect.right() < 0 or rect.left() > self.width():
                continue
            qp.setPen(QPen(QColor(245, 124, 0, 170), 1, Qt.PenStyle.DashLine))
            qp.setBrush(QBrush(QColor(245, 124, 0, 35)))
            qp.drawRect(rect)

            # distance graduations
            for distance, position in positions:
                point = self.pano_to_widget(position + shift, 0)
                if point is None or not (-20 < point.x() < self.width() + 20):
                    continue
                qp.setPen(QPen(QColor(245, 124, 0, 200), 1))
                qp.drawLine(QPointF(point.x(), 0.0), QPointF(point.x(), 10.0))
                qp.drawLine(
                    QPointF(point.x(), self.height() - 10.0),
                    QPointF(point.x(), float(self.height())),
                )
                label = f"{distance:g}m"
                qp.setPen(QPen(QColor(255, 255, 255), 3))
                qp.drawText(QPointF(point.x() + 2, 22), label)
                qp.setPen(QPen(QColor(230, 81, 0), 1))
                qp.drawText(QPointF(point.x() + 2, 22), label)
        qp.restore()

    def _paint_markers(self, qp: QPainter) -> None:
        """Draw the aims already performed on the displayed picture."""
        if self.source is None:
            return
        qp.save()
        qp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        font = QFont(qp.font())
        font.setBold(True)
        qp.setFont(font)

        for marker in self._aim_markers:
            azimuth, elevation, role = marker[0], marker[1], marker[2]
            label = marker[3] if len(marker) > 3 else ""
            color = MARKER_COLORS.get(role, MARKER_COLORS["vertex"])
            for pano_x in self._pano_x_candidates(azimuth):
                pano_y = elevation_to_pano_y(
                    elevation,
                    self.source.width(),
                    self.source.height(),
                    self.field_of_view,
                    pano_x,
                )
                position = self.pano_to_widget(pano_x, pano_y)
                if position is None:
                    continue
                if not (-40 < position.x() < self.width() + 40):
                    continue
                self._draw_crosshair(qp, position, color, label)
        qp.restore()

    @staticmethod
    def _draw_crosshair(qp: QPainter, position: QPointF, color: QColor, label: str):
        """Draw a single aim marker."""
        radius = 9.0
        qp.setPen(QPen(QColor(255, 255, 255, 200), 3))
        qp.drawEllipse(position, radius, radius)
        qp.setPen(QPen(color, 2))
        qp.drawEllipse(position, radius, radius)
        qp.drawLine(
            QPointF(position.x() - radius - 5, position.y()),
            QPointF(position.x() - 3, position.y()),
        )
        qp.drawLine(
            QPointF(position.x() + 3, position.y()),
            QPointF(position.x() + radius + 5, position.y()),
        )
        qp.drawLine(
            QPointF(position.x(), position.y() - radius - 5),
            QPointF(position.x(), position.y() - 3),
        )
        qp.drawLine(
            QPointF(position.x(), position.y() + 3),
            QPointF(position.x(), position.y() + radius + 5),
        )
        if label:
            qp.setPen(QPen(QColor(255, 255, 255), 3))
            qp.drawText(QPointF(position.x() + radius + 8, position.y() - 8), label)
            qp.setPen(QPen(color, 1))
            qp.drawText(QPointF(position.x() + radius + 8, position.y() - 8), label)

    def resizeEvent(self, event):
        if self.center is None or self.pano is None:
            return
        self.sourceRect.setSize(self.size())
        self.sourceRect.moveCenter(self.center.toPoint())

    def center_on_heading(self, heading):
        """Center the panoramic image on a given heading."""
        if self.source is None:
            return
        # Calculate the horizontal position corresponding to the heading
        center_x = compute_center_x_for_heading(
            self.source.width(), self.initial_heading, heading
        )
        self.center.setX(int(center_x))
        self.sourceRect.moveCenter(self.center.toPoint())
        self.update()
