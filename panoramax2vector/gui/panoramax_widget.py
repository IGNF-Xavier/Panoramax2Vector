import math

from qgis.PyQt.QtCore import (
    QEvent,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    QSizeF,
    Qt,
    pyqtSignal,
)
from qgis.PyQt.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
)
from qgis.PyQt.QtWidgets import QApplication, QWidget

from panoramax2vector.logic.aimed_pixel import AimedPixel
from panoramax2vector.logic.image_viewer import compute_center_x_for_heading
from panoramax2vector.logic.photogrammetry import (
    pixel_to_angles,
    project,
)
from panoramax2vector.logic.tilt import camera_to_level, level_to_camera

#: Floor for the click/drag threshold, in pixels. The real threshold follows
#: the Qt setting, which is what every other application uses, so a click that
#: drifts a little - trackpad, high DPI screen, hand-held mouse - stays a click.
MIN_DRAG_THRESHOLD_PX = 10
#: pieces a traced edge is drawn with, so that it follows the lens
SEGMENT_STEPS = 24

#: Elevations sampled to draw the epipolar guide: on a tilted picture a
#: vertical line of the scene shows up as a curve.
GUIDE_ELEVATIONS = tuple(range(-60, 61, 5))

#: Horizontal field a view opens on, when its size allows it, and zoom limit.
DEFAULT_VIEW_FIELD_DEG = 70.0
MAX_ZOOM = 3.0
ZOOM_STEP = 1.25

#: Keys a picture answers to, once it has been clicked.
KEY_COMMANDS = {
    Qt.Key.Key_Left: "previous",
    Qt.Key.Key_Right: "next",
    Qt.Key.Key_Escape: "cancel",
    Qt.Key.Key_Return: "finish",
    Qt.Key.Key_Enter: "finish",
    Qt.Key.Key_Backspace: "delete",
}

#: Colors used to draw the aims already performed.
MARKER_COLORS = {
    "first": QColor(245, 124, 0),
    "second": QColor(56, 142, 60),
    "apex": QColor(156, 39, 176),
    "vertex": QColor(30, 136, 229),
    "expected": QColor(255, 214, 0),
}

#: The frame around an object looked at: its colour, the room left around the
#: object and its smallest side, in pixels.
FRAME_COLOUR = QColor(255, 214, 0)
#: a recorded landmark and the aim in progress, as StreetCam2Panoramax draws them
SIGHT_COLOUR = "#d500f9"
AIM_CROSS_COLOUR = "#ffd400"
LOUPE_FACTOR = 3.0
FRAME_MARGIN_PX = 6.0
FRAME_MIN_PX = 34.0


class PanoramaxWidget(QWidget):
    """Widget to display a selected geolocated panoramic picture"""

    # signal to emit axis orientation on 360 picture
    orientationChanged = pyqtSignal(float)

    # signal emitted when the user aims at a point: (azimuth, elevation)
    aimed = pyqtSignal(float, float)

    #: a key of ``KEY_COMMANDS`` was pressed on the picture
    command = pyqtSignal(str)

    #: the frame of another object was clicked: its number
    frameClicked = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        # two of these sit side by side in a panel docked under the map
        self.setMinimumHeight(180)
        self.setMinimumWidth(260)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        #: horizontal field chosen with the wheel, ``None`` until then
        self.view_field = None
        #: what the picture is, written in its corner
        self.title = ""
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
        #: lens model of a flat picture, None for an ideal one
        self.lens = None
        #: the pixel of the last aim, read by whoever takes ``aimed``
        self.aimed_pixel = None
        #: (pitch, roll) of the camera, in degrees
        self.tilt = (0.0, 0.0)

        # digitizing overlay
        self.aiming_enabled = False
        self._press_pos = None
        self._is_panning = False
        self._aim_markers = []
        self._segments = []
        self._epipolar_samples = []
        self._plumb_lines = []
        #: boxes of the objects: ((left, top, right, bottom), label, number),
        #: a number below 0 for a frame which cannot be clicked
        self._frames = []
        #: what to say while there is no picture
        self.placeholder = ""
        #: recorded landmarks of this picture, (x, y, name), and the aim in
        #: progress, (x, y): fractions of the picture from its top left corner
        self.sights: list = []
        self.sight = None
        #: whether a magnifier follows the mouse, to aim finely
        self.loupe = False
        self._hover = None

    def setPixmap(self, pixmap, field_of_view: int):
        if pixmap is None:
            return
        self._frames = []  # they belong to the picture replaced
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
        self.sourceRect = QRect()
        self._apply_zoom()
        self.update()

    def set_lens(self, lens) -> None:
        """Read a flat picture through a lens model, None to stop."""
        self.lens = lens
        self.update()

    def _project(self, azimuth: float, elevation: float):
        """(pano_x, pano_y) of a direction as the picture shows it, or None."""
        return project(
            azimuth,
            elevation,
            self.source.width(),
            self.source.height(),
            self.field_of_view,
            self.aiming_heading,
            None if self.is_360 else self.lens,
        )

    def set_title(self, title: str) -> None:
        """Say which picture this is, in the corner of the view."""
        self.title = title or ""
        self.update()

    # ------------------------------------------------------------------
    # Zoom
    # ------------------------------------------------------------------

    @property
    def zoom(self) -> float:
        """Widget pixels per picture pixel."""
        if self.source is None:
            return 1.0
        width = self.source.width()
        height = self.source.height()
        field = self.view_field or DEFAULT_VIEW_FIELD_DEG
        zoom = self.width() / (width * field / self.field_of_view)
        if self.view_field is None:
            zoom = min(zoom, 1.0)  # never enlarge a small picture on opening
        # the view never shows more than one picture, in either direction
        lowest = max(self.width() / width, self.height() / height)
        return max(lowest, min(zoom, max(MAX_ZOOM, lowest)))

    def _apply_zoom(self) -> None:
        """Size the part of the picture on screen, and keep it inside."""
        if self.center is None:
            return
        zoom = self.zoom
        self.sourceRect.setSize(
            QSize(round(self.width() / zoom), round(self.height() / zoom))
        )
        self._place_view()
        self.update()

    def _inside(self, x: float) -> float:
        """The centre nearest to x which keeps a flat picture filling the view."""
        width, half = self.source.width(), self.sourceRect.width() / 2
        # the picture is the middle third of the tripled pixmap
        low, high = width + half, 2 * width - half
        return width * 1.5 if low > high else min(max(x, low), high)

    def _place_view(self) -> None:
        """Put the part on screen around the centre, within a flat picture."""
        if self.is_360:
            self.sourceRect.moveCenter(self.center.toPoint())
            return
        width, height = self.source.width(), self.source.height()
        shown, tall = self.sourceRect.width(), self.sourceRect.height()
        left = round(self._inside(self.center.x()) - shown / 2)
        top = round(self.center.y() - tall / 2)
        self.sourceRect.moveTopLeft(
            QPoint(
                min(max(left, width), 2 * width - shown),
                min(max(top, 0), max(0, height - tall)),
            )
        )

    def zoom_by(self, factor: float, anchor: QPointF | None = None) -> None:
        """Zoom in (factor > 1) or out, keeping the anchored point in place."""
        if self.source is None or self.center is None:
            return
        anchor = anchor or QPointF(self.width() / 2, self.height() / 2)
        before = self.widget_to_pano(anchor)
        field = self.sourceRect.width() / self.source.width() * self.field_of_view
        self.view_field = field / factor
        self._apply_zoom()
        # remember what is really shown: the limits may have stopped the zoom
        self.view_field = (
            self.sourceRect.width() / self.source.width() * self.field_of_view
        )
        after = self.widget_to_pano(anchor)
        if before is not None and after is not None:
            self.moveCenter(before.x() - after.x(), before.y() - after.y())

    def wheelEvent(self, event) -> None:
        steps = event.angleDelta().y() / 120.0
        if steps and self.source is not None:
            self.zoom_by(ZOOM_STEP**steps, event.position())
            event.accept()

    # ------------------------------------------------------------------
    # Keyboard
    # ------------------------------------------------------------------

    def event(self, event) -> bool:
        # claim the keys before the shortcuts of the main window take them
        if event.type() == QEvent.Type.ShortcutOverride and event.key() in KEY_COMMANDS:
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event) -> None:
        command = KEY_COMMANDS.get(event.key())
        if command:
            self.command.emit(command)
            return
        if event.text() in ("+", "-"):
            self.zoom_by(ZOOM_STEP if event.text() == "+" else 1 / ZOOM_STEP)
            return
        super().keyPressEvent(event)

    def clear_picture(self) -> None:
        """Show nothing until the next picture is set."""
        self.source = None
        self.pano = None
        self.center = None
        self.clear_overlay()

    def center_on_point(self, x: float, y: float) -> None:
        """Turn the view to a point given as parts of the picture."""
        if self.source is None or self.center is None:
            return
        pano_x = (1 + x) * self.source.width()
        pano_y = y * self.source.height()
        self.moveCenter(pano_x - self.center.x(), pano_y - self.center.y())

    def places_of(self, x: float, y: float) -> list:
        """Where a point of the picture shows in the view, once per copy."""
        if self.source is None:
            return []
        width, height = self.source.width(), self.source.height()
        found = []
        for turn in (0, 1, 2) if self.is_360 else (1,):
            place = self.pano_to_widget((turn + x) * width, y * height)
            if place is not None and -20 <= place.x() <= self.width() + 20:
                found.append(place)
        return found

    def centre_azimuth(self) -> float | None:
        """Azimuth at the centre of the view, as ``center_on_heading`` takes it."""
        if self.source is None or self.center is None:
            return None
        width = self.source.width()
        if self.lens is not None and not self.is_360:
            azimuth, _ = pixel_to_angles(
                self._inside(self.center.x()),
                self.center.y(),
                width,
                self.source.height(),
                self.field_of_view,
                self.initial_heading,
                self.lens,
            )
            return azimuth
        x = self.center.x() if self.is_360 else self._inside(self.center.x())
        angle = (x - width * 1.5) / width * self.field_of_view
        return (self.initial_heading + angle) % 360.0

    def center_on_direction(self, azimuth: float, elevation: float | None) -> None:
        """Turn the view towards a direction of the world.

        :param elevation: ``None`` keeps the current height of the view
        """
        if self.source is None or self.center is None:
            return
        seen_azimuth, seen_elevation = self._as_seen(azimuth, elevation or 0.0)
        position = self._project(seen_azimuth, seen_elevation)
        if position is None:  # behind a flat picture
            return
        pano_x = position[0]
        pano_y = self.center.y() if elevation is None else position[1]
        self.moveCenter(pano_x - self.center.x(), pano_y - self.center.y())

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
        if not self.is_360:  # from what is shown, so that a drag answers at once
            self.center.setX(self._inside(self.center.x()))
        self.center += QPointF(dx, dy)

        min_y = self.sourceRect.height() * 0.5
        max_y = self.source.height() - self.sourceRect.height() * 0.5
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
        else:  # a flat picture stops where its edge reaches the view's
            self.center.setX(self._inside(self.center.x()))
        self._place_view()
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

    def set_tilt(self, pitch: float, roll: float) -> None:
        """Set the attitude of the camera that took the picture."""
        if (pitch, roll) != self.tilt:
            self.tilt = (pitch, roll)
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

    def set_segments(self, segments) -> None:
        """Lines traced between two directions of the world, as of an edge.

        :param segments: ((azimuth, elevation), (azimuth, elevation)) of each
        """
        self._segments = list(segments or [])
        self.update()

    def set_plumb_lines(self, lines) -> None:
        """Show the vertical above the foot of objects, to aim at their top.

        :param lines: (azimuth, elevation, distance) of each foot, the distance
            being ``None`` when unknown: there are no height marks then
        """
        self._plumb_lines = list(lines or [])
        self.update()

    def set_epipolar_samples(self, samples) -> None:
        """Define the graduated guide showing where the aimed object must be.

        :param samples: iterable of (distance in meters, azimuth in degrees)
        :type samples: list
        """
        self._epipolar_samples = list(samples or [])
        self.update()

    def set_sights(self, sights, current=None) -> None:
        """The landmarks seen in this picture and the one being aimed.

        :param sights: (x, y, name) of each, as parts of the picture
        :param current: (x, y) of the aim in progress
        """
        self.sights, self.sight = list(sights or []), current
        self.update()

    def set_loupe(self, shown: bool) -> None:
        self.loupe = bool(shown)
        if not shown:
            self._hover = None
        self.update()

    def set_frames(self, frames) -> None:
        """Frame objects in the picture.

        :param frames: ((left, top, right, bottom), label) of each, the sides
            as parts of the picture: where a box was drawn, whatever the heading
            or the lens. A third value numbers a frame which can be clicked.
        """
        self._frames = list(frames or [])
        self.update()

    def frame_rects(self) -> list:
        """(rectangle on screen, label) of each framed object, per copy shown."""
        return [(rect, label) for rect, label, _number in self._placed_frames()]

    def frame_at(self, position) -> int:
        """Number of the clickable frame at a position, -1 when there is none.

        Only its name answers: a click inside a frame stays an aim, something
        else may stand there.
        """
        metrics = self.fontMetrics()
        for rect, label, number in self._placed_frames():
            if number >= 0 and label:
                if self._tag_rect(rect, label, metrics).contains(QPointF(position)):
                    return number
        return -1

    @staticmethod
    def _tag_rect(rect: QRectF, label: str, metrics) -> QRectF:
        """Where the name of a frame is written."""
        size = QSizeF(
            max(FRAME_MIN_PX, metrics.horizontalAdvance(label) + 10),
            metrics.height() + 2,
        )
        above = rect.top() - size.height() - 2
        return QRectF(
            QPointF(rect.left(), above if above >= 0 else rect.bottom() + 2), size
        )

    def _placed_frames(self) -> list:
        if self.source is None or not self._frames:
            return []
        width, height = self.source.width(), self.source.height()
        found = []
        for frame in self._frames:
            (left, top, right, bottom), label = frame[:2]
            number = frame[2] if len(frame) > 2 else -1
            # a panorama is painted three times side by side, a flat one once
            for turn in (0, 1, 2) if self.is_360 else (1,):
                first = self.pano_to_widget((turn + left) * width, top * height)
                last = self.pano_to_widget((turn + right) * width, bottom * height)
                if first is None or last is None:
                    continue
                rect = QRectF(first, last)
                # around the object, and large enough to catch the eye
                wider = max(FRAME_MARGIN_PX, (FRAME_MIN_PX - rect.width()) / 2)
                taller = max(FRAME_MARGIN_PX, (FRAME_MIN_PX - rect.height()) / 2)
                rect.adjust(-wider, -taller, wider, taller)
                if rect.intersects(QRectF(self.rect())):
                    found.append((rect, label, number))
        return found

    def clear_overlay(self) -> None:
        """Remove every digitizing decoration from the picture."""
        self._frames = []
        self._aim_markers = []
        self._segments = []
        self._epipolar_samples = []
        self._plumb_lines = []
        self.sights, self.sight = [], None
        self.loupe, self._hover = False, None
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

    def pixel_at(self, pos) -> AimedPixel | None:
        """The pixel of the picture shown at a given widget position.

        :param pos: position inside the widget
        """
        pano_pos = self.widget_to_pano(pos)
        if pano_pos is None or self.source is None:
            return None
        width, height = self.source.width(), self.source.height()
        x = (pano_pos.x() - width) / width
        return AimedPixel(
            x % 1.0 if self.is_360 else x,
            pano_pos.y() / height,
            width,
            height,
            self.field_of_view,
            self.initial_heading,
            *self.tilt,
        )

    def angles_at(self, pos):
        """Absolute angles aimed at a given widget position.

        :param pos: position inside the widget
        :return: (azimuth, elevation) in degrees, or None
        """
        pano_pos = self.widget_to_pano(pos)
        if pano_pos is None or self.source is None:
            return None
        azimuth, elevation = pixel_to_angles(
            pano_pos.x(),
            pano_pos.y(),
            self.source.width(),
            self.source.height(),
            self.field_of_view,
            self.aiming_heading,
            None if self.is_360 else self.lens,
        )
        offset, elevation = camera_to_level(
            azimuth - self.aiming_heading, elevation, *self.tilt
        )
        return (self.aiming_heading + offset) % 360.0, elevation

    def _as_seen(self, azimuth: float, elevation: float) -> tuple[float, float]:
        """Where a direction of the world shows up in the picture."""
        offset, elevation = level_to_camera(
            azimuth - self.aiming_heading, elevation, *self.tilt
        )
        return (self.aiming_heading + offset) % 360.0, elevation

    def _pano_candidates(self, azimuth: float, elevation: float):
        """Every position matching a direction in the tripled pixmap."""
        if self.source is None:
            return []
        position = self._project(azimuth, elevation)
        if position is None:
            return []
        if not self.is_360:
            return [position]
        width = self.source.width()
        return [(position[0] + turn, position[1]) for turn in (-width, 0, width)]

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
        self.setFocus()
        if event.button() == Qt.MouseButton.LeftButton:
            self.mousePos = event.pos()
            self._press_pos = event.pos()
            self._is_panning = False

    def mouseMoveEvent(self, event):
        if self.loupe:
            self._hover = QPointF(event.pos())
            self.update()
        if not event.buttons() and self._frames:
            if self.frame_at(event.pos()) >= 0:
                self.setCursor(Qt.CursorShape.PointingHandCursor)
            else:
                self.unsetCursor()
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

        ratio = self.sourceRect.width() / max(1, self.width())
        self.moveCenter(-delta.x() * ratio, -delta.y() * ratio)
        self.mousePos = event.pos()

    def mouseReleaseEvent(self, event):
        press_pos = self._press_pos
        was_panning = self._is_panning
        self.mousePos = None
        self._press_pos = None
        self._is_panning = False
        if (
            press_pos is not None
            and not was_panning
            and event.button() == Qt.MouseButton.LeftButton
        ):
            number = self.frame_at(press_pos)
            if number >= 0:  # another object: show it, this is not an aim
                self.frameClicked.emit(number)
                return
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
            self.aimed_pixel = self.pixel_at(press_pos)
            self.aimed.emit(angles[0], angles[1])

    # ------------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------------

    def paintEvent(self, event):
        if self.pano is None:
            if self.placeholder:
                qp = QPainter(self)
                qp.setPen(self.palette().color(self.foregroundRole()))
                qp.drawText(
                    self.rect().adjusted(16, 16, -16, -16),
                    Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                    self.placeholder,
                )
            return
        qp = QPainter(self)
        qp.drawPixmap(self.rect(), self.pano, self.sourceRect)
        if self._epipolar_samples:
            self._paint_epipolar_guide(qp)
        if self._plumb_lines:
            self._paint_plumb_lines(qp)
        if self._frames:
            self._paint_frames(qp)
        if self._segments:
            self._paint_segments(qp)
        if self._aim_markers:
            self._paint_markers(qp)
        if self.sights or self.sight:
            self._paint_sights(qp)
        if self.loupe and self._hover is not None:
            self._paint_loupe(qp)
        if self.title:
            self._paint_title(qp)

    def segment_path(self, segment) -> list:
        """Widget positions along a segment, following what a straight line of
        the scene looks like through the lens."""
        vectors = []
        for azimuth, elevation in segment:
            az, el = math.radians(azimuth), math.radians(elevation)
            vectors.append(
                (math.cos(el) * math.sin(az), math.cos(el) * math.cos(az), math.sin(el))
            )
        path = []
        for step in range(SEGMENT_STEPS + 1):
            share = step / SEGMENT_STEPS
            x, y, z = (
                (1.0 - share) * first + share * last for first, last in zip(*vectors)
            )
            length = math.sqrt(x * x + y * y + z * z) or 1.0
            direction = (
                math.degrees(math.atan2(x, y)) % 360.0,
                math.degrees(math.asin(max(-1.0, min(1.0, z / length)))),
            )
            for pano_x, pano_y in self._pano_candidates(*self._as_seen(*direction)):
                position = self.pano_to_widget(pano_x, pano_y)
                if position is not None and -40 < position.x() < self.width() + 40:
                    path.append(position)
                    break
        return path

    def _paint_segments(self, qp: QPainter) -> None:
        qp.save()
        qp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for segment in self._segments:
            path = self.segment_path(segment)
            for thickness, colour in ((5, QColor(0, 0, 0, 170)), (3, FRAME_COLOUR)):
                qp.setPen(QPen(colour, thickness))
                for first, last in zip(path, path[1:]):
                    qp.drawLine(first, last)
        qp.restore()

    def _paint_frames(self, qp: QPainter) -> None:
        """Surround the framed objects, their name above."""
        qp.save()
        qp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        font = QFont(qp.font())
        font.setBold(True)
        qp.setFont(font)
        metrics = qp.fontMetrics()
        for rect, label in self.frame_rects():
            qp.setBrush(Qt.BrushStyle.NoBrush)
            for thickness, colour in ((6, QColor(0, 0, 0, 190)), (3, FRAME_COLOUR)):
                qp.setPen(QPen(colour, thickness))
                qp.drawRect(rect)
            if not label:
                continue
            tag = self._tag_rect(rect, label, metrics)
            qp.setPen(Qt.PenStyle.NoPen)
            qp.setBrush(QBrush(FRAME_COLOUR))
            qp.drawRect(tag)
            qp.setPen(QColor(0, 0, 0))
            qp.drawText(tag, Qt.AlignmentFlag.AlignCenter, label)
        qp.restore()

    def _paint_sights(self, qp: QPainter) -> None:
        """Violet sights with their names, and the yellow cross "A"."""
        qp.save()
        qp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for x, y, name in self.sights:
            for place in self.places_of(x, y):
                for colour, width in (("#ffffff", 5), (SIGHT_COLOUR, 3)):
                    qp.setPen(QPen(QColor(colour), width))
                    qp.setBrush(Qt.BrushStyle.NoBrush)
                    qp.drawEllipse(place, 12, 12)
                    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        qp.drawLine(
                            place + QPointF(5 * dx, 5 * dy),
                            place + QPointF(20 * dx, 20 * dy),
                        )
                box = QRectF(place.x() + 16, place.y() - 34, 36, 20)
                qp.fillRect(box, QColor(SIGHT_COLOUR))
                qp.setPen(QColor("#ffffff"))
                qp.drawText(box, Qt.AlignmentFlag.AlignCenter, name)
        if self.sight:
            qp.setPen(QPen(QColor(AIM_CROSS_COLOUR), 2))
            qp.setBrush(Qt.BrushStyle.NoBrush)
            for place in self.places_of(*self.sight):
                qp.drawEllipse(place, 9, 9)
                qp.drawLine(place - QPointF(15, 0), place + QPointF(15, 0))
                qp.drawLine(place - QPointF(0, 15), place + QPointF(0, 15))
                qp.drawText(place + QPointF(12, -12), "A")
        qp.restore()

    def _paint_loupe(self, qp: QPainter) -> None:
        """The surroundings of the mouse, magnified, in the other corner."""
        at = self.widget_to_pano(self._hover)
        if at is None or self.pano is None:
            return
        size = max(120, self.height() // 3)
        # three times what the view shows, whatever its zoom
        shown = self.sourceRect.width() / max(1, self.width())
        side = max(8, round(size * shown / LOUPE_FACTOR))
        left = 6 if self._hover.x() > self.width() / 2 else self.width() - size - 6
        place = QRect(int(left), 6, size, size)
        qp.drawPixmap(
            place,
            self.pano,
            QRect(int(at.x() - side / 2), int(at.y() - side / 2), side, side),
        )
        qp.setPen(QPen(QColor(AIM_CROSS_COLOUR), 1))
        qp.drawRect(place)
        centre = QPointF(place.center())
        qp.drawLine(centre - QPointF(12, 0), centre + QPointF(12, 0))
        qp.drawLine(centre - QPointF(0, 12), centre + QPointF(0, 12))

    def leaveEvent(self, event):  # noqa: N802 - Qt name
        if self._hover is not None:
            self._hover = None
            self.update()
        super().leaveEvent(event)

    def _paint_title(self, qp: QPainter) -> None:
        """Label of the picture, bottom left, out of the way of the guide."""
        metrics = qp.fontMetrics()
        box = QRectF(
            6,
            self.height() - metrics.height() - 12,
            metrics.horizontalAdvance(self.title) + 14,
            metrics.height() + 6,
        )
        qp.setPen(Qt.PenStyle.NoPen)
        qp.setBrush(QBrush(QColor(20, 32, 46, 200)))
        qp.drawRoundedRect(box, 4, 4)
        qp.setPen(QColor(255, 255, 255))
        qp.drawText(box, Qt.AlignmentFlag.AlignCenter, self.title)

    def _guide_line(self, azimuth: float, shift: float, reference: float) -> list:
        """Widget positions of a vertical line of the scene, bottom to top.

        :param azimuth: azimuth of the line, in degrees
        :param shift: which copy of the tripled picture to draw on
        :param reference: horizontal position the line is unwrapped against
        """
        width = self.source.width()
        line = []
        for elevation in GUIDE_ELEVATIONS:
            projected = self._project(*self._as_seen(azimuth, elevation))
            if projected is None:
                return []
            pano_x, pano_y = projected
            if self.is_360:
                pano_x += round((reference - pano_x) / width) * width
            position = self.pano_to_widget(pano_x + shift, pano_y)
            if position is None:
                return []
            line.append(position)
        return line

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
        first = self._project(*self._as_seen(self._epipolar_samples[0][1], 0.0))
        if first is None:
            return
        reference = first[0]

        qp.save()
        qp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        font = QFont(qp.font())
        font.setPointSizeF(max(7.0, font.pointSizeF() - 1))
        qp.setFont(font)
        shifts = [-width, 0, width] if self.is_360 else [0]
        #: width of a full turn, in widget pixels
        turn = width * self.width() / max(1, self.sourceRect.width())
        for shift in shifts:
            lines = [
                (distance, self._guide_line(azimuth, shift, reference))
                for distance, azimuth in self._epipolar_samples
            ]
            if any(not line for _, line in lines):
                continue
            middle = len(GUIDE_ELEVATIONS) // 2
            left = min((line for _, line in lines), key=lambda line: line[middle].x())
            right = max((line for _, line in lines), key=lambda line: line[middle].x())
            if right[middle].x() - left[middle].x() > turn:
                continue
            if right[middle].x() < -40 or left[middle].x() > self.width() + 40:
                continue
            qp.setPen(QPen(QColor(245, 124, 0, 170), 1, Qt.PenStyle.DashLine))
            qp.setBrush(QBrush(QColor(245, 124, 0, 35)))
            qp.drawPolygon(QPolygonF(left + right[::-1]))

            # distance graduations, nearest first: a far one whose label would
            # cover another keeps its line and loses its figure
            labelled: list = []
            for distance, line in lines:
                qp.setPen(QPen(QColor(245, 124, 0, 110), 1))
                qp.drawPolyline(QPolygonF(line))
                point = line[middle]
                if not -20 < point.x() < self.width() + 20:
                    continue
                label = f"{distance:g}m"
                left_px = point.x() + 2
                right_px = left_px + qp.fontMetrics().horizontalAdvance(label) + 4
                if any(left_px < end and start < right_px for start, end in labelled):
                    continue
                labelled.append((left_px, right_px))
                qp.setPen(QPen(QColor(255, 255, 255), 3))
                qp.drawText(QPointF(point.x() + 2, 22), label)
                qp.setPen(QPen(QColor(230, 81, 0), 1))
                qp.drawText(QPointF(point.x() + 2, 22), label)
        qp.restore()

    def _plumb_point(self, azimuth: float, elevation: float) -> list:
        """Widget positions showing a direction, one per copy of the picture."""
        found = []
        for pano_x, pano_y in self._pano_candidates(*self._as_seen(azimuth, elevation)):
            position = self.pano_to_widget(pano_x, pano_y)
            if position is not None:
                found.append(position)
        return found

    def _paint_plumb_lines(self, qp: QPainter) -> None:
        """Draw what stands exactly above each foot, graduated in meters."""
        if self.source is None:
            return
        qp.save()
        qp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for azimuth, foot, distance in self._plumb_lines:
            steps = [foot + (85.0 - foot) * i / 60.0 for i in range(61)]
            columns = [self._plumb_point(azimuth, elevation) for elevation in steps]
            for below, above in zip(columns, columns[1:]):
                for start, end in zip(below, above):
                    # copies of a panorama never join across the screen
                    if abs(start.x() - end.x()) > self.width() / 2:
                        continue
                    qp.setPen(QPen(QColor(0, 0, 0, 170), 4))
                    qp.drawLine(start, end)
                    qp.setPen(QPen(QColor(255, 120, 255), 2, Qt.PenStyle.DashLine))
                    qp.drawLine(start, end)
            if not distance:
                continue
            ground = distance * math.tan(math.radians(foot))
            for meters in range(1, 6):
                elevation = math.degrees(math.atan2(ground + meters, distance))
                for point in self._plumb_point(azimuth, elevation):
                    if not (-20 < point.x() < self.width() + 20):
                        continue
                    for width, colour in (
                        (5, QColor(0, 0, 0)),
                        (3, QColor(255, 120, 255)),
                    ):
                        qp.setPen(QPen(colour, width))
                        qp.drawLine(
                            QPointF(point.x() - 7, point.y()),
                            QPointF(point.x() + 7, point.y()),
                        )
                    for shift, colour in (
                        (1, QColor(0, 0, 0)),
                        (0, QColor(255, 255, 255)),
                    ):
                        qp.setPen(colour)
                        qp.drawText(
                            QPointF(point.x() + 11 + shift, point.y() + 5 + shift),
                            f"{meters} m",
                        )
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
        framed = [rect for rect, _label in self.frame_rects()]

        for marker in self._aim_markers:
            role = marker[2]
            azimuth, elevation = self._as_seen(marker[0], marker[1])
            label = marker[3] if len(marker) > 3 else ""
            color = MARKER_COLORS.get(role, MARKER_COLORS["vertex"])
            for pano_x, pano_y in self._pano_candidates(azimuth, elevation):
                position = self.pano_to_widget(pano_x, pano_y)
                if position is None:
                    continue
                if not (-40 < position.x() < self.width() + 40):
                    continue
                # on a framed object the reticle of its point would hide it
                if (
                    role == "vertex"
                    and label.isdigit()
                    and any(rect.contains(position) for rect in framed)
                ):
                    continue
                self._draw_crosshair(qp, position, color, label, role == "expected")
        qp.restore()

    @staticmethod
    def _draw_crosshair(
        qp: QPainter,
        position: QPointF,
        color: QColor,
        label: str,
        proposal: bool = False,
    ):
        """Draw a single aim marker, or a wider dashed one for a proposal."""
        if proposal:
            radius = 15.0
            qp.setPen(QPen(QColor(0, 0, 0, 170), 4))
            qp.drawEllipse(position, radius, radius)
            qp.setPen(QPen(color, 2, Qt.PenStyle.DashLine))
            qp.drawEllipse(position, radius, radius)
            qp.drawPoint(position)
            qp.setPen(QPen(QColor(0, 0, 0), 3))
            qp.drawText(QPointF(position.x() + radius + 4, position.y() + 4), label)
            qp.setPen(QPen(color, 1))
            qp.drawText(QPointF(position.x() + radius + 4, position.y() + 4), label)
            return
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
        self._apply_zoom()

    def center_on_heading(self, heading):
        """Center the panoramic image on a given heading."""
        if self.source is None:
            return
        # Calculate the horizontal position corresponding to the heading
        width = self.source.width()
        if self.is_360:
            center_x = compute_center_x_for_heading(
                width, self.initial_heading, heading
            )
        else:
            # a flat picture only spans its field of view, either side of its
            # heading: just left of it is not a whole turn to the right
            offset = (heading - self.initial_heading + 180) % 360 - 180
            center_x = width * (1.5 + offset / self.field_of_view)
            center_x = min(max(center_x, width), 2 * width)
        self.center.setX(int(center_x))
        self._place_view()
        self.update()
