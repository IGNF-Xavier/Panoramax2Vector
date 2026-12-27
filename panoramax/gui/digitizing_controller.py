#! python3  # noqa: E265

"""Glue between the picture viewer, the digitizing panel and the target layer.

The controller owns a :class:`DigitizingSession`, turns the aims performed in
the picture into sightings, mirrors the state on the map canvas and finally
creates the feature using the attribute form configured on the layer itself.
"""

from __future__ import annotations

import typing
from functools import partial

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsEditFormConfig,
    QgsGeometry,
    QgsLineString,
    QgsPoint,
    QgsPointXY,
    QgsPolygon,
    QgsProject,
    QgsSettings,
    QgsVectorLayerUtils,
    QgsWkbTypes,
)
from qgis.gui import QgsRubberBand
from qgis.PyQt.QtCore import QCoreApplication, QObject, Qt
from qgis.PyQt.QtGui import QColor

from panoramax.logic.calibration import CalibrationLibrary, context_from_picture
from panoramax.logic.digitizing import DigitizingSession, SessionState
from panoramax.logic.photogrammetry import (
    LocalFrame,
    Sighting,
    epipolar_samples,
    plausible_offset_range,
    spread_suggestions,
    suggest_second_shots,
)
from panoramax.toolbelt import PlgLogger, PlgOptionsManager

if typing.TYPE_CHECKING:
    from qgis.core import QgisInterface

WGS84 = "EPSG:4326"

#: Length of the dashed ray drawn on the map while waiting for a second aim.
PENDING_RAY_LENGTH_M = 120.0

#: How far past the vertex a used sighting is drawn.
RAY_OVERSHOOT = 1.6

#: How many suggested shots are drawn on the map, best first.
MAX_SUGGESTIONS_SHOWN = 8

#: Half side of the square searched around the pending shot. A reliable
#: counterpart sees the whole plausible segment from less than 60 m and that
#: segment starts less than 30 m away, so nothing useful lies further. The
#: area does not depend on the aim: one request serves every re-ranking.
SUGGESTION_SEARCH_RADIUS_M = 90.0

#: High enough not to truncate a dense area.
SUGGESTION_SEARCH_LIMIT = 1000

COLOR_RAY = QColor(245, 124, 0)
COLOR_GEOMETRY = QColor(30, 136, 229)
COLOR_VERTEX = QColor(26, 35, 126)
COLOR_SUGGESTION = QColor(0, 150, 136)


class DigitizingController(QObject):
    """Drives a digitizing session from the Panoramax picture viewer."""

    def __init__(
        self, iface: QgisInterface, viewer, panel, map_tool, second_view, parent=None
    ) -> None:
        """
        :param iface: QGIS interface
        :param viewer: the picture viewer dock (:class:`DlgImageViewer`)
        :param panel: the digitizing dock (:class:`DlgDigitizing`)
        :param map_tool: the Panoramax map tool, source of the current picture
        :param second_view: the pinned picture dock (:class:`DlgSecondView`)
        """
        super().__init__(parent)
        self.iface = iface
        self.viewer = viewer
        self.panel = panel
        self.map_tool = map_tool
        self.second_view = second_view
        self.log = PlgLogger().log

        self.session = DigitizingSession(self)
        self.enabled = False
        self.heading_offset = 0.0
        self.calibration_library = CalibrationLibrary()
        self.calibration_key = None
        # heading of the capture trajectory at the pending sighting, used to
        # suggest good counterparts before the second aim is taken
        self._pending_trajectory_bearing: float | None = None
        # nearby shots, fetched once per pending picture
        self._candidates: list = []
        self._candidates_key = None
        self._search_key = None
        self._search_reply = None

        canvas = self.iface.mapCanvas()
        self.band_rays = QgsRubberBand(canvas, QgsWkbTypes.GeometryType.LineGeometry)
        self.band_rays.setColor(COLOR_RAY)
        self.band_rays.setWidth(2)
        self.band_rays.setLineStyle(Qt.PenStyle.DashLine)

        self.band_geometry = QgsRubberBand(
            canvas, QgsWkbTypes.GeometryType.LineGeometry
        )
        self.band_geometry.setColor(COLOR_GEOMETRY)
        self.band_geometry.setWidth(3)

        self.band_vertices = QgsRubberBand(
            canvas, QgsWkbTypes.GeometryType.PointGeometry
        )
        self.band_vertices.setColor(COLOR_VERTEX)
        self.band_vertices.setIcon(QgsRubberBand.IconType.ICON_CIRCLE)
        self.band_vertices.setIconSize(9)
        self.band_vertices.setWidth(2)

        self.band_suggestions = QgsRubberBand(
            canvas, QgsWkbTypes.GeometryType.PointGeometry
        )
        self.band_suggestions.setColor(COLOR_SUGGESTION)
        self.band_suggestions.setIcon(QgsRubberBand.IconType.ICON_BOX)
        self.band_suggestions.setIconSize(12)
        self.band_suggestions.setWidth(2)

        # -- wiring
        self.viewer.pano_widget.aimed.connect(self.on_aimed_main)
        self.second_view.pano_widget.aimed.connect(self.on_aimed_pinned)
        self.panel.pinRequested.connect(self.pin_current_picture)
        self.panel.unpinRequested.connect(self.unpin)
        self.panel.refineRequested.connect(self.session.start_refinement)
        self.session.changed.connect(self.refresh)
        self.session.message.connect(self.on_session_message)
        self.session.vertexAdded.connect(self.on_vertex_added)
        self.panel.startRequested.connect(self.start_feature)
        self.panel.undoRequested.connect(self.session.cancel_pending)
        self.panel.removeVertexRequested.connect(self.session.remove_last_vertex)
        self.panel.finishRequested.connect(self.finish_feature)
        self.panel.cancelRequested.connect(self.abort_feature)
        self.panel.settingsChanged.connect(self.apply_settings)
        self.panel.cbo_layer.layerChanged.connect(lambda _: self.refresh())

        settings = PlgOptionsManager().get_plg_settings()
        self.panel.set_heading_offset(settings.heading_offset)
        self.calibration_library = CalibrationLibrary.from_json(
            settings.heading_calibration
        )
        self.apply_settings()
        self.refresh()

    # ------------------------------------------------------------------
    # Activation
    # ------------------------------------------------------------------

    def set_enabled(self, enabled: bool) -> None:
        """Show or hide the digitizing workflow."""
        self.enabled = bool(enabled)
        self.viewer.pano_widget.set_aiming_enabled(self.enabled)
        self.second_view.pano_widget.set_aiming_enabled(self.enabled)
        self.viewer.set_digitizing_hint("" if self.enabled else None)
        if not self.enabled:
            self.abort_feature()
            self.viewer.pano_widget.clear_overlay()
            self.second_view.clear()
            self.viewer.set_second_view_visible(False)
        self.refresh()

    def apply_settings(self) -> None:
        """Push the panel options into the session and the views."""
        self.session.measure_height = self.panel.measure_height()
        self.session.angular_accuracy = self.panel.angular_accuracy()
        self.session.position_accuracy = self.panel.position_accuracy()

        offset = self.panel.heading_offset()
        previous = self.heading_offset
        if offset != previous:
            self.heading_offset = offset
            PlgOptionsManager.set_value_from_key("heading_offset", offset)
            # rotate the aims already taken so the rays on the map follow the
            # correction live: that is how the user calibrates it
            delta = offset - previous
            if self.session.pending is not None:
                self.session.pending.azimuth = (
                    self.session.pending.azimuth + delta
                ) % 360.0
            # the correction belongs to the rig that took the picture on screen
            context = context_from_picture(self.current_picture, offset)
            self.calibration_library.record(context)
            self.calibration_key = context.key if context.is_defined else None
            PlgOptionsManager.set_value_from_key(
                "heading_calibration", self.calibration_library.to_json()
            )
        self.viewer.pano_widget.set_heading_offset(offset)
        self.second_view.pano_widget.set_heading_offset(offset)
        self.refresh_calibration_status()
        if offset != previous:
            self.refresh()

    # ------------------------------------------------------------------
    # Picture lifecycle
    # ------------------------------------------------------------------

    @property
    def current_picture(self):
        """Picture currently shown in the main viewer.

        Read straight from the map tool rather than cached here: the aiming
        must never depend on a signal having been received earlier.
        """
        return getattr(self.map_tool, "current_picture", None)

    def on_picture_displayed(self, picture=None) -> None:
        """Called by the map tool every time a new picture is shown."""
        self.refresh_calibration_status()
        self.refresh_overlay()

    def set_heading_offset(self, offset: float) -> None:
        """Apply a correction without treating it as a new calibration."""
        self.heading_offset = offset
        self.panel.set_heading_offset(offset)
        self.viewer.pano_widget.set_heading_offset(offset)
        self.second_view.pano_widget.set_heading_offset(offset)
        PlgOptionsManager.set_value_from_key("heading_offset", offset)

    def refresh_calibration_status(self) -> None:
        """Apply the calibration of the session the picture on screen belongs to.

        A correction measures how one camera was mounted, by one operator, on
        one day. A rig is dismounted between outings, so a value measured
        another day is a plausible starting point, never a verified one: it is
        applied and flagged, so a single aim is enough to confirm or correct it.
        """
        current = context_from_picture(self.current_picture)
        recorded = self.calibration_library.get(current)
        inherited = (
            self.calibration_library.latest_for_rig(current)
            if recorded is None
            else None
        )

        if current.is_defined and current.key != self.calibration_key:
            # another session: adopt its own value, the latest of that rig, or none
            self.calibration_key = current.key
            source = recorded or inherited
            self.set_heading_offset(source.offset if source else 0.0)

        offset = self.heading_offset

        if recorded is not None:
            self.panel.set_calibration_status(
                self.tr(
                    "Correction of {0:+.1f}° measured on this very session "
                    "({1}, {2}): verified."
                ).format(offset, recorded.rig_label, recorded.day),
                "info",
            )
            return

        if inherited is not None:
            self.panel.set_calibration_status(
                self.tr(
                    "Starting point: {0:+.1f}°, measured on {1} with the same "
                    "camera and operator. The rig may have been remounted "
                    "since. Take one aim and check the ray on the map before "
                    "capturing."
                ).format(offset, inherited.day),
                "warning",
            )
            return

        self.panel.set_calibration_status(
            self.tr(
                "No calibration for {0} on {1}. If the ray drawn on the map "
                "misses the object, adjust the correction above."
            ).format(current.rig_label, current.day or self.tr("this session")),
            "muted",
        )

    def pin_current_picture(self) -> None:
        """Freeze the picture on screen into the second view."""
        picture = self.current_picture
        pixmap = getattr(self.map_tool, "current_pixmap", None)
        if picture is None or pixmap is None:
            self.panel.set_message(
                self.tr("Display a picture first, then pin it."), "warning"
            )
            return
        # derive the reference azimuth from the picture itself. Copying it
        # from the main widget only works while both show the same picture,
        # and a wrong reference here sends every aim of the pinned view in the
        # wrong direction - up to the opposite one.
        heading = getattr(picture, "heading", None)
        if heading is None:
            heading = self.viewer.pano_widget.initial_heading
            self.log(
                message=(
                    f"Picture {picture.get_id()} publishes no azimuth: the "
                    "pinned view falls back on the current reference, aiming "
                    "in it may be unreliable."
                ),
                log_level=Qgis.MessageLevel.Warning,
            )
        self.second_view.pin(
            picture,
            pixmap,
            picture.get_field_of_view(),
            float(heading),
        )
        self.second_view.pano_widget.set_aiming_enabled(self.enabled)
        self.viewer.set_second_view_visible(True)
        self.panel.set_message(
            self.tr(
                "Picture pinned. You can now browse freely in the main viewer "
                "and aim in either view."
            ),
            "info",
        )
        self.refresh_overlay()

    # ------------------------------------------------------------------
    # Session
    # ------------------------------------------------------------------

    def start_feature(self) -> None:
        """Begin the capture of a new object."""
        layer = self.panel.target_layer()
        if layer is None:
            self.panel.set_message(self.tr("Select a target layer first."), "error")
            return
        if not layer.isEditable() and not layer.startEditing():
            self.panel.set_message(
                self.tr("The target layer could not be switched to edit mode."),
                "error",
            )
            return
        self.apply_settings()
        self.session.start()
        self.panel.set_message(
            self.tr(
                "Aim at the object in the picture, then navigate to another "
                "shot and aim at the same point."
            ),
            "info",
        )

    def unpin(self) -> None:
        """Close the pinned view and forget its picture."""
        self.second_view.clear()
        self.viewer.set_second_view_visible(False)
        self.refresh_overlay()

    def abort_feature(self) -> None:
        """Drop the object being captured."""
        self.session.abort()
        self.unpin()
        self.panel.set_message(
            self.tr("Click on 'New object' to start a capture."), "info"
        )

    def on_session_message(self, text: str, is_error: bool) -> None:
        self.panel.set_message(text, "error" if is_error else "info")

    def on_vertex_added(self, vertex) -> None:
        """Sample the elevation model, when one is configured."""
        elevation = self.sample_elevation(vertex.point)
        if elevation is not None:
            vertex.ground_elevation = elevation

    def on_aimed_main(self, azimuth: float, elevation: float) -> None:
        """A click in the main viewer."""
        self.handle_aim(azimuth, elevation, self.current_picture)

    def on_aimed_pinned(self, azimuth: float, elevation: float) -> None:
        """A click in the pinned view."""
        self.handle_aim(azimuth, elevation, self.second_view.picture)

    def handle_aim(self, azimuth: float, elevation: float, picture) -> None:
        """Turn a click into a sighting, or explain why it cannot be one."""
        if not self.enabled:
            return
        # never fail silently: a click that does nothing is impossible to debug
        if picture is None:
            self.panel.set_message(
                self.tr(
                    "No picture is displayed yet. Click on the map to open one, "
                    "then aim at the object."
                ),
                "warning",
            )
            return
        if not self.session.is_active:
            self.panel.set_message(
                self.tr("Click on 'New object' before aiming at the picture."),
                "warning",
            )
            return
        self.log(
            message=(
                f"Aim in {picture.get_id()[:8]}: azimuth {azimuth:.1f} deg, "
                f"elevation {elevation:.1f} deg, picture heading "
                f"{getattr(picture, 'heading', None)}, "
                f"correction {self.heading_offset:+.1f}"
            ),
            log_level=Qgis.MessageLevel.Info,
        )
        sighting = Sighting(
            picture_id=picture.get_id(),
            origin=QgsPointXY(picture.get_geom()),
            azimuth=azimuth,
            elevation=elevation,
            picture_date=self.picture_date(picture),
        )
        if self.session.state is SessionState.AWAIT_FIRST:
            # the trajectory belongs to this picture, not to whichever one ends
            # up on screen next. Set it before adding the sighting: the session
            # refreshes the suggestions as soon as it accepts it
            self._pending_trajectory_bearing = self.trajectory_bearing(picture)
        self.session.add_sighting(sighting)

    def trajectory_bearing(self, picture) -> float | None:
        """Local heading of the capture trajectory at a picture, in degrees.

        Mirrors the fallback used to orient the viewer itself (see
        ``PanoramaxMapTool.display_image``): the forward segment, or the
        backward one on the last shot of a sequence.
        """
        bearing = self.map_tool.compute_bearing(
            picture.get_geom(), picture.get_next_geom()
        )
        if bearing is None:
            bearing = self.map_tool.compute_bearing(
                picture.get_previous_geom(), picture.get_geom()
            )
        return bearing

    # ------------------------------------------------------------------
    # Feature creation
    # ------------------------------------------------------------------

    @staticmethod
    def picture_date(picture) -> str:
        """Shooting date of a picture, never raising."""
        try:
            return str(picture.get_date() or "")
        except Exception:  # noqa: BLE001 - traceability must not break a capture
            return ""

    def source_reference(self) -> str:
        """Instance and pictures used for the capture, as a single text line.

        Written into the optional source field so the object keeps a trace of
        where it comes from and can be checked against the original shots.
        """
        instance = self.instance_label()
        seen = []
        for vertex in self.session.vertices:
            for sighting in vertex.sightings:
                entry = (sighting.picture_id, sighting.picture_date)
                if entry not in seen:
                    seen.append(entry)
        parts = [
            f"{picture_id} ({date})" if date else str(picture_id)
            for picture_id, date in seen[:6]
        ]
        if len(seen) > 6:
            parts.append(f"+{len(seen) - 6}")
        reference = " + ".join(parts)
        return f"{instance} - {reference}" if instance else reference

    def instance_label(self) -> str:
        """Name of the Panoramax instance the pictures come from.

        The picture only advertises an origin instance when it is served
        through the federated meta catalogue, so fall back on the instance the
        user selected in the toolbar.
        """
        picture = self.current_picture
        origin = getattr(picture, "instance_name", None) if picture else None
        if origin:
            return str(origin)
        settings = PlgOptionsManager().get_plg_settings()
        return settings.instance_name or ""

    def finish_feature(self) -> None:
        """Build the geometry, open the layer form and store the feature."""
        layer = self.panel.target_layer()
        if layer is None or not self.session.vertices:
            return

        try:
            geometry = self.build_geometry(layer)
        except ValueError as error:
            self.panel.set_message(str(error), "error")
            return

        if not layer.isEditable() and not layer.startEditing():
            self.panel.set_message(
                self.tr("The target layer is not editable."), "error"
            )
            return

        feature = QgsVectorLayerUtils.createFeature(layer, geometry)

        height_field = self.panel.height_field()
        first_height = next(
            (v.height for v in self.session.vertices if v.height is not None), None
        )
        if height_field and first_height is not None:
            index = layer.fields().lookupField(height_field)
            if index >= 0:
                feature.setAttribute(index, round(first_height, 2))

        source_field = self.panel.source_field()
        if source_field:
            index = layer.fields().lookupField(source_field)
            if index >= 0:
                feature.setAttribute(index, self.source_reference())

        if self.should_show_form(layer):
            if not self.iface.openFeatureForm(layer, feature, False):
                self.panel.set_message(
                    self.tr("Capture cancelled: the form was closed."), "warning"
                )
                return

        if not layer.addFeature(feature):
            self.panel.set_message(
                self.tr("The feature could not be added to the layer."), "error"
            )
            return

        layer.triggerRepaint()
        self.log(
            message=f"Panoramax digitizing: feature added to {layer.name()}",
            log_level=Qgis.MessageLevel.Success,
        )
        count = len(self.session.vertices)
        self.session.abort()
        self.panel.set_message(
            self.tr(
                "Object captured ({} vertices). Remember to save your " "edits."
            ).format(count),
            "info",
        )

    @staticmethod
    def should_show_form(layer) -> bool:
        """Respect the 'suppress attribute form' configuration of the layer."""
        suppress = layer.editFormConfig().suppress()
        if suppress == QgsEditFormConfig.FeatureFormSuppress.SuppressOn:
            return False
        if suppress == QgsEditFormConfig.FeatureFormSuppress.SuppressOff:
            return True
        return not QgsSettings().value(
            "qgis/digitizing/disable_enter_attribute_values_dialog",
            False,
            type=bool,
        )

    def build_geometry(self, layer) -> QgsGeometry:
        """Assemble the captured vertices into the layer geometry type."""
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(WGS84),
            layer.crs(),
            QgsProject.instance(),
        )
        has_z = QgsWkbTypes.hasZ(layer.wkbType())
        points = []
        for vertex in self.session.vertices:
            projected = transform.transform(vertex.point)
            if has_z:
                points.append(QgsPoint(projected.x(), projected.y(), vertex.z))
            else:
                points.append(QgsPoint(projected.x(), projected.y()))

        geometry_type = layer.geometryType()
        if geometry_type == QgsWkbTypes.GeometryType.PointGeometry:
            geometry = QgsGeometry(points[0])
        elif geometry_type == QgsWkbTypes.GeometryType.LineGeometry:
            if len(points) < 2:
                raise ValueError(self.tr("A line needs at least two vertices."))
            geometry = QgsGeometry(QgsLineString(points))
        else:
            if len(points) < 3:
                raise ValueError(self.tr("A polygon needs at least three vertices."))
            ring = QgsLineString(points)
            ring.close()
            polygon = QgsPolygon()
            polygon.setExteriorRing(ring)
            geometry = QgsGeometry(polygon)

        if QgsWkbTypes.isMultiType(layer.wkbType()):
            geometry.convertToMultiType()
        return geometry

    def sample_elevation(self, point: QgsPointXY):
        """Sample the optional elevation raster at a WGS84 position."""
        dem = self.panel.dem_layer()
        if dem is None:
            return None
        try:
            transform = QgsCoordinateTransform(
                QgsCoordinateReferenceSystem(WGS84),
                dem.crs(),
                QgsProject.instance(),
            )
            sample_point = transform.transform(point)
            value, ok = dem.dataProvider().sample(sample_point, 1)
        except Exception as error:  # noqa: BLE001 - never break the capture
            self.log(
                message=f"Elevation sampling failed: {error}",
                log_level=Qgis.MessageLevel.Warning,
            )
            return None
        return value if ok else None

    # ------------------------------------------------------------------
    # Feedback
    # ------------------------------------------------------------------

    def refresh(self) -> None:
        """Refresh the panel, the picture overlay and the map decorations."""
        self.panel.refresh(self.session)
        self.refresh_overlay()
        self.refresh_rubber_bands()
        self.refresh_suggestions()

    def refresh_overlay(self) -> None:
        """Draw the aims and the epipolar guide on both views."""
        self.decorate(
            self.viewer.pano_widget,
            self.current_picture,
            self.viewer.set_digitizing_hint,
        )
        self.decorate(
            self.second_view.pano_widget,
            self.second_view.picture,
            self.second_view.set_hint,
        )

    def decorate(self, widget, picture, set_hint) -> None:
        """Draw the digitizing decorations of one view.

        :param widget: the :class:`PanoramaxWidget` to decorate
        :param picture: the picture it currently shows, may be ``None``
        :param set_hint: callable displaying the instruction above the picture
        """
        if not self.enabled or picture is None:
            widget.clear_overlay()
            set_hint(None)
            return

        picture_id = picture.get_id()
        markers = []
        for index, vertex in enumerate(self.session.vertices, start=1):
            for sighting in vertex.sightings:
                if sighting.picture_id == picture_id:
                    markers.append(
                        (sighting.azimuth, sighting.elevation, "vertex", str(index))
                    )

        pending = self.session.pending
        if pending is not None and pending.picture_id == picture_id:
            markers.append(
                (pending.azimuth, pending.elevation, "first", self.tr("aim 1"))
            )

        widget.set_aim_markers(markers)

        samples = []
        if (
            self.session.state is SessionState.AWAIT_SECOND
            and pending is not None
            and pending.picture_id != picture_id
        ):
            samples = epipolar_samples(pending, picture.get_geom())
        widget.set_epipolar_samples(samples)

        set_hint(self.current_hint(picture_id))

    def current_hint(self, picture_id: str = "") -> str:
        """Instruction displayed above a picture.

        :param picture_id: identifier of the picture the hint is shown on
        """
        if not self.session.is_active:
            return self.tr("Digitizing mode: click on 'New object' to start.")
        if self.session.state is SessionState.AWAIT_FIRST:
            if self.session.vertices:
                return self.tr(
                    "Vertex {} captured. Aim at the next vertex, or finish the "
                    "object from the panel."
                ).format(len(self.session.vertices))
            return self.tr("Aim at the object to capture (first sighting).")
        if self.session.state is SessionState.AWAIT_SECOND:
            pending = self.session.pending
            if pending is not None and picture_id:
                if pending.picture_id == picture_id:
                    return self.tr(
                        "First aim recorded here. Navigate to another shot, "
                        "or pin this picture and browse freely, then aim at "
                        "the same point in the other view."
                    )
                return self.tr(
                    "Second sighting: aim at the same point, inside the "
                    "highlighted band."
                )
        if self.session.state is SessionState.AWAIT_APEX:
            return self.tr(
                "Aim at the top of the object, in one of the two pictures "
                "used for this vertex."
            )
        if self.session.state is SessionState.AWAIT_REFINE:
            return self.tr(
                "Aim at the same vertex again, from another shot, to adjust it."
            )
        return ""

    def refresh_rubber_bands(self) -> None:
        """Mirror the session on the map canvas."""
        self.band_rays.reset(QgsWkbTypes.GeometryType.LineGeometry)
        self.band_geometry.reset(QgsWkbTypes.GeometryType.LineGeometry)
        self.band_vertices.reset(QgsWkbTypes.GeometryType.PointGeometry)
        if not self.enabled or not self.session.is_active:
            return

        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(WGS84),
            self.iface.mapCanvas().mapSettings().destinationCrs(),
            QgsProject.instance(),
        )

        def to_canvas(point: QgsPointXY) -> QgsPointXY:
            return transform.transform(point)

        # sightings already used, drawn from the camera to the vertex
        for vertex in self.session.vertices:
            for index, sighting in enumerate(vertex.sightings):
                # draw past the vertex, so a ray that misses the object is
                # obvious instead of stopping politely at the wrong answer
                distance = vertex.result.distances[index] * RAY_OVERSHOOT
                frame = LocalFrame(sighting.origin)
                direction = sighting.direction
                far_end = frame.to_wgs84(
                    distance * direction[0], distance * direction[1]
                )
                self.band_rays.addGeometry(
                    QgsGeometry.fromPolylineXY(
                        [to_canvas(sighting.origin), to_canvas(far_end)]
                    ),
                    None,
                )
            self.band_vertices.addPoint(to_canvas(vertex.point))

        # pending sighting, drawn as an open ray
        pending = self.session.pending
        if pending is not None:
            frame = LocalFrame(pending.origin)
            direction = pending.direction
            far_end = frame.to_wgs84(
                PENDING_RAY_LENGTH_M * direction[0],
                PENDING_RAY_LENGTH_M * direction[1],
            )
            self.band_rays.addGeometry(
                QgsGeometry.fromPolylineXY(
                    [to_canvas(pending.origin), to_canvas(far_end)]
                ),
                None,
            )

        # geometry preview
        if len(self.session.vertices) > 1:
            points = [to_canvas(vertex.point) for vertex in self.session.vertices]
            layer = self.panel.target_layer()
            if (
                layer is not None
                and layer.geometryType() == QgsWkbTypes.GeometryType.PolygonGeometry
                and len(points) > 2
            ):
                points = points + [points[0]]
            self.band_geometry.addGeometry(QgsGeometry.fromPolylineXY(points), None)

    def refresh_suggestions(self) -> None:
        """Highlight nearby shots that would make a good counterpart aim.

        Runs right after the first aim of a vertex: the pending ray already
        bounds a plausible segment for the object (see
        ``plausible_offset_range``), which is enough to search and rank
        candidate shots before the operator has even looked for one.
        """
        self.band_suggestions.reset(QgsWkbTypes.GeometryType.PointGeometry)
        pending = self.session.pending
        if pending is None:
            self._pending_trajectory_bearing = None
            self._cancel_search()
            return
        if (
            not self.enabled
            or self.session.state is not SessionState.AWAIT_SECOND
            or self._pending_trajectory_bearing is None
        ):
            return
        if plausible_offset_range(pending, self._pending_trajectory_bearing) is None:
            # the aim lies in the axis of the trajectory: nothing to rank
            return

        key = (self.map_tool.api_client.base_url, pending.picture_id)
        if key == self._candidates_key:
            self._draw_suggestions(pending)
        elif key != self._search_key:
            self._start_search(key, pending.origin)

    def _start_search(self, key, origin: QgsPointXY) -> None:
        """Fetch the shots around ``origin`` in the background."""
        self._cancel_search()
        self._search_key = key
        self._search_reply = self.map_tool.api_client.request_candidates(
            self._suggestion_search_bbox(origin),
            SUGGESTION_SEARCH_LIMIT,
            partial(self._on_candidates, key),
        )

    def _on_candidates(self, key, candidates) -> None:
        """The search answered: rank and draw, unless it is out of date."""
        if key != self._search_key:
            return
        self._search_key = self._search_reply = None
        if candidates is None:
            # not cached: the next refresh tries again
            self.log(
                message="Second-shot suggestion search failed.",
                log_level=Qgis.MessageLevel.Info,
            )
            return
        self._candidates_key, self._candidates = key, candidates
        self.refresh_suggestions()

    def _cancel_search(self) -> None:
        reply, self._search_reply, self._search_key = self._search_reply, None, None
        if reply is not None:
            reply.abort()

    def _draw_suggestions(self, pending: Sighting) -> None:
        """Mark the best reliable shots on the map."""
        suggestions = suggest_second_shots(
            pending, self._pending_trajectory_bearing, self._candidates
        )
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(WGS84),
            self.iface.mapCanvas().mapSettings().destinationCrs(),
            QgsProject.instance(),
        )
        reliable = [item for item in suggestions if item.is_reliable]
        for suggestion in spread_suggestions(reliable, MAX_SUGGESTIONS_SHOWN):
            self.band_suggestions.addPoint(transform.transform(suggestion.origin))

    @staticmethod
    def _suggestion_search_bbox(origin: QgsPointXY) -> str:
        """Square searched around a shot, as 'minx,miny,maxx,maxy' in WGS84."""
        frame = LocalFrame(origin)
        radius = SUGGESTION_SEARCH_RADIUS_M
        south_west = frame.to_wgs84(-radius, -radius)
        north_east = frame.to_wgs84(radius, radius)
        return f"{south_west.x()},{south_west.y()},{north_east.x()},{north_east.y()}"

    # ------------------------------------------------------------------
    # Housekeeping
    # ------------------------------------------------------------------

    def cleanup(self) -> None:
        """Release the canvas decorations."""
        self._cancel_search()
        canvas = self.iface.mapCanvas()
        bands = (
            self.band_rays,
            self.band_geometry,
            self.band_vertices,
            self.band_suggestions,
        )
        for band in bands:
            try:
                canvas.scene().removeItem(band)
            except Exception:  # noqa: BLE001 - QGIS is shutting down
                pass

    def tr(self, message: str) -> str:
        """Get the translation for a string using Qt translation API."""
        return QCoreApplication.translate(self.__class__.__name__, message)
