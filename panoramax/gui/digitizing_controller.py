#! python3  # noqa: E265

"""Glue between the picture viewer, the digitizing panel and the target layer.

The controller owns a :class:`DigitizingSession`, turns the aims performed in
the picture into sightings, mirrors the state on the map canvas and finally
creates the feature using the attribute form configured on the layer itself.
"""

from __future__ import annotations

import math
import typing
from functools import partial
from pathlib import Path

from qgis.core import (
    NULL,
    QgsVectorLayer,
    QgsProcessingException,
    QgsFeature,
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsEditFormConfig,
    QgsGeometry,
    QgsLineString,
    QgsMultiPoint,
    QgsPoint,
    QgsPointXY,
    QgsPolygon,
    QgsProject,
    QgsSettings,
    QgsVectorLayerUtils,
    QgsWkbTypes,
)
from qgis.gui import QgsAttributeEditorContext, QgsAttributeForm, QgsRubberBand
from qgis.PyQt.QtCore import QCoreApplication, QDate, QDir, QObject, Qt
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import QFileDialog

from panoramax.gui.dlg_models import DlgModels
from panoramax.gui.dlg_welcome import DlgWelcome
from panoramax.logic.calibration import (
    CalibrationContext,
    CalibrationLibrary,
    context_from_picture,
)
from panoramax.logic.campaigns import (
    CALIBRATED,
    CHECKED,
    ORIGINS,
    TITLE,
    campaign_code,
    geopackage_of,
    has_table,
    read_campaign,
    table_source,
)
from panoramax.logic.digitizing import (
    DEFAULT_CAMERA_HEIGHT_M,
    DigitizingSession,
    SessionState,
)
from panoramax.logic.photogrammetry import (
    LocalFrame,
    Sighting,
    TriangulationResult,
    epipolar_samples,
    expected_direction,
    is_camera_height_plausible,
    plausible_offset_range,
    spread_suggestions,
    suggest_second_shots,
)
from panoramax.logic.tilt import normalize_tilt
from panoramax.logic.ground import ground_point
from panoramax.logic.height_calibration import (
    CalibrationError,
    combine,
    object_distance,
)
from panoramax.logic.data_model import (
    BUNDLED_MODELS,
    ModelError,
    load_model,
    precision_category,
)
from panoramax.logic.locate import Located
from panoramax.logic.model_layers import open_layers
from panoramax.logic.terrain import elevations
from panoramax.service.altimetry import AltimetryClient
from panoramax.processing.runner import run_algorithm
from panoramax.toolbelt import PlgLogger, PlgOptionsManager

if typing.TYPE_CHECKING:
    from qgis.core import QgisInterface

WGS84 = "EPSG:4326"

#: Spread of the calibration measures above which they are not to be trusted.
CALIBRATION_TOLERANCE = 0.08

#: Fields whose value is never carried over from the previous object.
OBSERVED_FIELDS = ("etat", "statut", "gene")

#: Length of the dashed ray drawn on the map while waiting for a second aim.
PENDING_RAY_LENGTH_M = 120.0

#: How far past the vertex a used sighting is drawn.
RAY_OVERSHOOT = 1.6

#: How many suggested shots are drawn on the map, best first.
MAX_SUGGESTIONS_SHOWN = 8

#: A shot further than this from a ground object hardly shows it.
SUGGESTION_REACH_M = 20.0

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
        self.session.solver = self.solve
        self.enabled = False
        self.heading_offset = 0.0
        self.calibration_library = CalibrationLibrary()
        self.calibration_key = None
        # camera heights, kept per session like the heading corrections
        self.height_library = CalibrationLibrary()
        self.height_key = None
        self.altimetry = AltimetryClient()
        self.suggested: list = []
        self._suggested_index = -1
        self._suggested_for = None
        self._suggestion_shown = None
        #: (pending aim, ground point) and ((picture, aim), altitude)
        self._expected = (None, None)
        self._viewpoint = (None, None)
        #: form of the object being described, and the layer it goes to
        self.measuring_top = False
        self.form = None
        self.form_layer = None
        self._form_saved = False
        #: aims of the running calibration, None when none runs
        self.calibrating: list | None = None
        self.measures_heights: list = []
        #: beside each height: None for a stripe, the height of the object if one
        self.measures_references: list = []
        self.height_source = "default"
        #: campaign of the picture on screen, and what was asked or said of each
        self.campaign = ""
        self._postponed: set = set()
        self._reminded: set = set()
        #: campaign of the stripes being measured
        self.calibration_context: CalibrationContext | None = None
        #: pictures aimed at, to know the campaign of each object
        self._aimed: dict = {}
        #: the form waits for one more aim, and whether the object moved since
        self.checking = False
        self.moved = False
        #: lists and check boxes of the last object saved, per layer
        self._last_values: dict = {}
        #: camera height measured on the last object saved
        self._known_height: float | None = None
        #: whether the second view holds a picture the user froze
        self.pinned = False
        #: picture the second view is showing or waiting for
        self._neighbour_id = None
        self._pair_view = True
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
        for view in (self.viewer.pano_widget, self.second_view.pano_widget):
            view.command.connect(self.on_command)
        self.panel.pinRequested.connect(self.pin_current_picture)
        self.panel.unpinRequested.connect(self.unpin)
        self.panel.refineRequested.connect(self.session.start_refinement)
        self.panel.useHeightRequested.connect(self.use_vertex_height)
        self.panel.restoreHeightRequested.connect(self.restore_calibrated_height)
        self.panel.referenceChanged.connect(self.change_reference)
        self.panel.objectMeasureRequested.connect(self.add_object_measure)
        self.panel.calibrateRequested.connect(self.start_calibration)
        self.panel.calibrationApplied.connect(self.apply_calibration)
        self.panel.calibrationCancelled.connect(self.stop_calibration)
        self.panel.calibrationPostponed.connect(self.postpone_calibration)
        self.session.changed.connect(self.refresh)
        self.session.message.connect(self.on_session_message)
        self.panel.startRequested.connect(self.start_feature)
        self.panel.undoRequested.connect(self.session.cancel_pending)
        self.panel.removeVertexRequested.connect(self.session.remove_last_vertex)
        self.panel.finishRequested.connect(self.finish_feature)
        self.panel.cancelRequested.connect(self.abort_feature)
        self.panel.settingsChanged.connect(self.apply_settings)
        self.panel.cbo_layer.layerChanged.connect(lambda _: self.refresh())
        # the GeoPackage of the layer may already know the campaign on screen
        self.panel.cbo_layer.layerChanged.connect(
            lambda _: self.refresh_camera_height()
        )
        self.panel.modelRequested.connect(self.ask_model_path)
        self.panel.helpRequested.connect(self.show_welcome)
        self.panel.modelsRequested.connect(self.show_models)
        self.welcome = None
        self.panel.topRequested.connect(self.aim_at_top)
        self.panel.checkRequested.connect(self.aim_again)
        self.panel.uncheckRequested.connect(self.remove_last_aim)
        self.panel.suggestedViewRequested.connect(self.show_suggested_view)
        self.panel.saveFormRequested.connect(self.save_form)
        self.panel.closeFormRequested.connect(self.close_form)
        QgsProject.instance().layersWillBeRemoved.connect(self.on_layers_removed)

        self.session.terrain = self.ground_elevations

        settings = PlgOptionsManager().get_plg_settings()
        self._pair_view = settings.pair_view
        self.panel.chk_pair.setChecked(settings.pair_view)
        self.panel.chk_terrain.setChecked(settings.terrain_altitude)
        self.panel.chk_tilt.setChecked(settings.tilt_correction)
        self.panel.chk_autosave.setChecked(settings.point_autosave)
        self.panel.chk_geocode.setChecked(settings.geocoding)
        self.panel.chk_third.setChecked(settings.third_aim)
        self.height_library = CalibrationLibrary.from_json(
            settings.camera_height_calibration
        )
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
            self.pinned = False
            self._neighbour_id = None
            self.second_view.clear()
            self.viewer.set_second_view_visible(False)
        self.refresh()

    def apply_settings(self) -> None:
        """Push the panel options into the session and the views."""
        self.session.measure_height = self.panel.measure_height()
        self.session.angular_accuracy = self.panel.angular_accuracy()
        self.session.position_accuracy = self.panel.position_accuracy()
        self.apply_modes()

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

    def apply_modes(self) -> None:
        """Push the single aim, terrain and tilt options."""
        single = self.panel.single_aim()
        if single != self.session.single_aim:
            self.session.single_aim = single
            if single and self.session.pending is not None:
                self.session.cancel_pending()

        for key, value in (
            ("terrain_altitude", self.panel.use_terrain()),
            ("tilt_correction", self.panel.correct_tilt()),
            ("point_autosave", self.panel.chk_autosave.isChecked()),
            ("geocoding", self.panel.chk_geocode.isChecked()),
            ("third_aim", self.panel.chk_third.isChecked()),
        ):
            PlgOptionsManager.set_value_from_key(key, value)
        self.apply_tilt()

        pair = self.panel.pair_view()
        if pair != self._pair_view:
            self._pair_view = pair
            PlgOptionsManager.set_value_from_key("pair_view", pair)
            self.update_pair()
            self.refresh_overlay()

        height = self.panel.camera_height()
        if height != self.session.camera_height:
            self.session.camera_height = height
            self.record_height(height)
            if self.current_picture is not None:
                context = context_from_picture(self.current_picture)
                self.write_campaign(self.panel.target_layer(), context, {})

    def record_height(
        self, height: float, context: CalibrationContext | None = None, **origin
    ) -> None:
        """Remember the camera height of a campaign, the one on screen by default."""
        context = context or context_from_picture(self.current_picture)
        context.offset = height
        for name, value in origin.items():
            setattr(context, name, value)
        if context.method == "calibrated":
            context.measured = height
        else:  # typed: the calibration stays on record, beside the chosen value
            known = self.known_height(context)
            if known is not None and known.measured:
                context.measured = known.measured
                context.measures, context.spread = known.measures, known.spread
                context.reference = known.reference
                if abs(height - known.measured) < 0.005:
                    context.method = "calibrated"
        self.height_library.record(context)
        PlgOptionsManager.set_value_from_key(
            "camera_height_calibration", self.height_library.to_json()
        )
        if campaign_code(context) != campaign_code(
            context_from_picture(self.current_picture)
        ):
            return
        self.height_key = context.key if context.is_defined else None
        self.show_height_status(context, context, "recorded")

    def known_height(self, context: CalibrationContext) -> CalibrationContext | None:
        """The height somebody entered or calibrated for a campaign, if any.

        Here first, then in the GeoPackage of the target layer, which another
        computer or another operator may have filled.
        """
        recorded = self.height_library.get(context)
        if recorded is not None:
            return recorded
        path = geopackage_of(self.panel.target_layer())
        row = read_campaign(path, campaign_code(context)) if path else None
        if not row or row.get("hauteur_origine") not in CHECKED:
            return None
        if row.get("hauteur_camera_m") is None:
            return None
        return CalibrationContext(
            author=context.author,
            day=context.day,
            camera_model=context.camera_model,
            offset=float(row["hauteur_camera_m"]),
            method="calibrated" if row["hauteur_origine"] == CALIBRATED else "",
            measured=float(row.get("hauteur_etalonnee_m") or 0.0),
            reference=str(row.get("hauteur_reference") or ""),
            measures=int(row.get("hauteur_mesures") or 0),
            spread=float(row.get("hauteur_ecart_m") or 0.0),
        )

    def refresh_camera_height(self) -> None:
        """Camera height of the picture on screen, and where it comes from.

        What the operator typed or calibrated for this session wins, then what
        the acquisition recorded, then the value of another day with the same
        rig, and only then the default.
        """
        current = context_from_picture(self.current_picture)
        recorded = self.known_height(current)
        self.campaign = campaign_code(current)
        metadata = getattr(self.current_picture, "camera_height", None)
        inherited = self.height_library.latest_for_rig(current)
        if recorded is not None:
            origin, found, height = "recorded", recorded, recorded.offset
        elif metadata is not None:
            origin, found, height = "metadata", None, metadata
        elif inherited is not None:
            origin, found, height = "inherited", inherited, inherited.offset
        else:
            origin, found, height = "default", None, DEFAULT_CAMERA_HEIGHT_M
        self.show_height_status(current, found, origin)
        # within a session, a value just adopted or typed is left alone
        if current.is_defined and (
            current.key != self.height_key or origin in ("recorded", "metadata")
        ):
            self.height_key = current.key
            self.panel.set_camera_height(height)
            self.session.camera_height = self.panel.camera_height()

    def restore_calibrated_height(self) -> None:
        """Drop the typed height and go back to the measured one."""
        known = self.known_height(context_from_picture(self.current_picture))
        if known is not None and known.measured:
            self.panel.spin_camera_height.setValue(known.measured)

    def ask_about_campaign(self) -> None:
        """Ask to calibrate when the pictures on screen have no checked height."""
        unchecked = self.height_source in ("default", "inherited")
        if (
            not unchecked
            or not self.campaign
            or self.campaign in self._postponed
            or self.calibrating is not None
        ):
            self.panel.ask_calibration("")
            return
        current = context_from_picture(self.current_picture)
        self.panel.ask_calibration(
            self.tr(
                "<b>New picture campaign</b> ({0}, {1}).<br>Its camera height is "
                "not checked. Calibrate it on a pedestrian crossing or an object "
                "of known height, or type it below if you know it."
            ).format(current.day or campaign_code(current), current.author)
        )

    def postpone_calibration(self) -> None:
        self._postponed.add(self.campaign)
        self.ask_about_campaign()

    def show_height_status(self, current, found, origin: str) -> None:
        self.height_source = origin
        self.ask_about_campaign()
        replaced = (
            origin == "recorded" and found.method != "calibrated" and found.measured
        )
        self.panel.offer_calibrated_height(found.measured if replaced else None)
        if replaced:
            self.panel.set_height_status(
                self.tr(
                    "Your value for this campaign. The calibration had measured "
                    "{0:.2f} m."
                ).format(found.measured),
                "info",
            )
        elif origin == "recorded" and found.method == "calibrated":
            text = self.tr("Calibrated for this campaign: {0} measure(s), ± {1:.2f} m.")
            self.panel.set_height_status(
                text.format(found.measures, found.spread), "info"
            )
        elif origin == "recorded":
            self.panel.set_height_status(self.tr("Entered for this campaign."), "info")
        elif origin == "metadata":
            self.panel.set_height_status(
                self.tr("Read from the picture metadata."), "info"
            )
        elif origin == "inherited":
            self.panel.set_height_status(
                self.tr(
                    "Taken from {0}, same camera and operator: check it, or "
                    "calibrate."
                ).format(found.day),
                "warning",
            )
        else:
            self.panel.set_height_status(
                self.tr(
                    "Default value, not checked: distances and heights from one "
                    "aim depend on it. Calibrate, or enter the real height."
                ),
                "warning",
            )

    # -- camera height calibration ----------------------------------------

    def start_calibration(self) -> None:
        if self.current_picture is None:
            self.panel.set_message(
                self.tr(
                    "Display a picture showing a pedestrian crossing, or an object "
                    "of known height, first."
                ),
                "warning",
            )
            return
        self.close_form()
        if self.session.pending is not None:
            self.session.cancel_pending()
        self.calibrating = []
        self.measures_heights, self.measures_references = [], []
        self.calibration_context = None
        self.ask_about_campaign()
        self.show_calibration()
        self.refresh_overlay()

    def stop_calibration(self) -> None:
        if self.calibrating is None:
            return
        self.calibrating = None
        self.panel.hide_calibration()
        self.ask_about_campaign()
        self.refresh()

    def change_reference(self) -> None:
        """Another kind of reference: the clicks of the previous one are void."""
        if self.calibrating is None:
            return
        self.calibrating = []
        self.show_calibration()
        self.refresh_overlay()

    def calibration_step(self) -> str:
        step = len(self.calibrating) % 3
        if self.panel.on_object():
            return (
                self.tr("1/3: click the foot of the object, where it meets the ground."),
                self.tr("2/3: click its top, in the same picture."),
                self.tr("3/3: type its real height, then add the measure."),
            )[step]
        return (
            self.tr("1/3: click a point on one edge of a crossing stripe."),
            self.tr("2/3: click another point, further along the same edge."),
            self.tr("3/3: click a point on the other edge of this stripe."),
        )[step]

    def show_calibration(self, problem: str = "") -> None:
        lines = [
            (
                self.tr("Stripe {0}: {1:.2f} m").format(index, height)
                if known is None
                else self.tr("Object {0}, {1:.2f} m high: {2:.2f} m").format(
                    index, known, height
                )
            )
            for index, (height, known) in enumerate(
                zip(self.measures_heights, self.measures_references), start=1
            )
        ]
        if self.measures_heights:
            height, spread = combine(self.measures_heights)
            lines.append(
                self.tr("Height kept: {0:.2f} m (± {1:.2f} m)").format(height, spread)
            )
            if spread > CALIBRATION_TOLERANCE * height:
                lines.append(
                    self.tr(
                        "The measures disagree: check the real sizes, zoom in and "
                        "take closer references before using this value."
                    )
                )
            elif len(self.measures_heights) < 3:
                lines.append(self.tr("Take other references to check it."))
        if problem:
            lines.append(problem)
        self.panel.show_calibration(
            self.calibration_step(),
            "\n".join(lines),
            bool(self.measures_heights),
            self.panel.on_object() and len(self.calibrating) == 2,
        )

    def calibration_aim(self, sighting: Sighting) -> None:
        """One of the three clicks of a measure."""
        context = self._aimed[sighting.picture_id]["context"]
        problem = ""
        previous = self.calibration_context
        if previous is not None and campaign_code(previous) != campaign_code(context):
            # another camera or day: its stripes are another measure
            if self.measures_heights:
                problem = self.tr(
                    "Another campaign: the previous measures are dropped."
                )
            self.calibrating = []
            self.measures_heights, self.measures_references = [], []
        self.calibration_context = context
        if self.calibrating and self.calibrating[0].picture_id != sighting.picture_id:
            self.calibrating = []  # the clicks of a measure belong to one picture
        if self.panel.on_object() and len(self.calibrating) == 2:
            self.calibrating = []  # a third click starts another object
        self.calibrating.append(sighting)
        if not self.panel.on_object() and len(self.calibrating) == 3:
            try:
                self.measures_heights.append(self.solve_height(self.calibrating))
                self.measures_references.append(None)
            except QgsProcessingException as error:
                problem = str(error)
            self.calibrating = []
        self.show_calibration(problem)
        self.refresh_overlay()

    def add_object_measure(self) -> None:
        """Foot and top are aimed at: the operator gives the real height."""
        if self.calibrating is None or len(self.calibrating) != 2:
            return
        known = self.panel.spin_object_height.value()
        problem = ""
        try:
            self.measures_heights.append(self.solve_height(self.calibrating, known))
            self.measures_references.append(known)
        except QgsProcessingException as error:
            problem = str(error)
        self.calibrating = []
        self.show_calibration(problem)
        self.refresh_overlay()

    def ground_offset(self, foot: Sighting, top: Sighting, known: float) -> float:
        """Terrain at the foot of an object, minus under the camera (a kerb, a
        slope); 0 when the terrain is unknown."""
        try:
            distance = object_distance(
                (foot.azimuth, foot.elevation), (top.azimuth, top.elevation), known
            )
        except CalibrationError:
            return 0.0  # the algorithm says why
        east, north = foot.direction
        point = LocalFrame(foot.origin).to_wgs84(distance * east, distance * north)
        (under, at_foot), _source = self.ground_elevations([foot.origin, point])
        if under is None or at_foot is None:
            return 0.0
        return at_foot - under

    def solve_height(self, sightings: list, known: float | None = None) -> float:
        """Run the calibration algorithm on one measure.

        :param known: height of the object aimed at; None for a stripe
        """
        aims = QgsVectorLayer(
            "Point?crs=EPSG:4326&field=measure_id:string&field=azimuth:double"
            "&field=elevation:double&field=height:double&field=ground:double",
            "references",
            "memory",
        )
        ground = None if known is None else self.ground_offset(*sightings, known)
        features = []
        for sighting in sightings:
            feature = QgsFeature(aims.fields())
            feature.setGeometry(QgsGeometry.fromPointXY(sighting.origin))
            feature.setAttributes(
                [
                    "measure",
                    float(sighting.azimuth),
                    float(sighting.elevation),
                    known,
                    ground,
                ]
            )
            features.append(feature)
        aims.dataProvider().addFeatures(features)
        results, _context = run_algorithm(
            "calibrate_camera_height",
            {"INPUT": aims, "WIDTH": self.panel.calibration_width()},
        )
        return results["CAMERA_HEIGHT"]

    def apply_calibration(self) -> None:
        if not self.measures_heights:
            return
        height, spread = combine(self.measures_heights)
        height = round(height, 2)
        context = self.calibration_context
        if campaign_code(context) == self.campaign:
            self.panel.set_camera_height(height)
            self.session.camera_height = self.panel.camera_height()
        self.record_height(
            height,
            context,
            method="calibrated",
            measures=len(self.measures_heights),
            spread=round(spread, 4),
            reference=self.reference_text(),
        )
        self.write_campaign(self.panel.target_layer(), context, {})
        self.stop_calibration()
        self.panel.set_message(
            self.tr("Camera height set to {0:.2f} m.").format(height)
        )

    def reference_text(self) -> str:
        """What the measures were taken on, for the record of the campaign."""
        parts = []
        stripes = self.measures_references.count(None)
        if stripes:
            parts.append(
                self.tr("{0} stripe(s) of {1:.2f} m").format(
                    stripes, self.panel.calibration_width()
                )
            )
        objects = [known for known in self.measures_references if known is not None]
        if objects:
            parts.append(
                self.tr("{0} object(s) of {1} m").format(
                    len(objects), " / ".join(f"{known:.2f}" for known in objects)
                )
            )
        return ", ".join(parts)

    def use_vertex_height(self) -> None:
        """Adopt the camera height deduced from the last two-aim vertex."""
        vertex = self.session.last_vertex
        height = vertex.camera_height if vertex is not None else self._known_height
        if height is not None:
            self.panel.spin_camera_height.setValue(height)

    def tilt_of(self, picture) -> tuple[float, float]:
        """(pitch, roll) to correct on a picture."""
        if picture is None or not self.panel.correct_tilt():
            return 0.0, 0.0
        return normalize_tilt(
            getattr(picture, "pitch", None), getattr(picture, "roll", None)
        )

    def apply_tilt(self) -> None:
        """Give each view the attitude of the camera of its picture."""
        self.viewer.pano_widget.set_tilt(*self.tilt_of(self.current_picture))
        self.second_view.pano_widget.set_tilt(*self.tilt_of(self.second_view.picture))

    def ground_elevations(self, points: list) -> tuple[list, str]:
        """Terrain altitude of WGS84 points.

        The raster selected in the panel wins; the IGN models answer when there
        is none, or when it has no value there (a web map layer, for instance).

        :return: (altitudes, source name), ``None`` where unknown
        """
        client = self.altimetry if self.panel.use_terrain() else None
        try:
            return elevations(points, self.panel.dem_layer(), client)
        except Exception as error:  # noqa: BLE001 - never break the capture
            self.log(
                message=f"Terrain altitude request failed: {error}",
                log_level=Qgis.MessageLevel.Warning,
            )
            return [None] * len(points), ""

    def solve(self, sightings: list, **settings) -> Located:
        """Compute a position with the Processing algorithm of the plugin."""
        aims = QgsVectorLayer(
            "Point?crs=EPSG:4326&field=object_id:string&field=picture_id:string"
            "&field=azimuth:double&field=elevation:double&field=tilt_known:boolean",
            "aims",
            "memory",
        )
        features = []
        for sighting in sightings:
            feature = QgsFeature(aims.fields())
            feature.setGeometry(QgsGeometry.fromPointXY(sighting.origin))
            feature.setAttributes(
                [
                    "object",
                    sighting.picture_id,
                    float(sighting.azimuth),
                    float(sighting.elevation),
                    bool(sighting.tilt_known),
                ]
            )
            features.append(feature)
        aims.dataProvider().addFeatures(features)
        results, context = run_algorithm(
            "locate_from_aims",
            {
                "INPUT": aims,
                "CAMERA_HEIGHT": settings["camera_height"],
                "ANGULAR_ACCURACY": settings["angular_accuracy"],
                "POSITION_ACCURACY": settings["position_accuracy"],
                "USE_IGN": self.panel.use_terrain(),
                "DEM": self.panel.dem_layer(),
                "OUTPUT": "TEMPORARY_OUTPUT",
            },
        )
        found = next(context.getMapLayer(results["OUTPUT"]).getFeatures())
        return located_from(found)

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
        self.drop_suggested_view()
        self.apply_tilt()
        self.refresh_camera_height()
        self.refresh_calibration_status()
        self.update_pair()
        self.refresh_overlay()
        self.turn_to_work(self.viewer.pano_widget, self.current_picture)
        self.turn_to_work(self.second_view.pano_widget, self.second_view.picture)

    # ------------------------------------------------------------------
    # The two views
    # ------------------------------------------------------------------

    def update_pair(self) -> None:
        """Make the second view show the picture that follows the main one."""
        if self.pinned:
            return
        current = self.current_picture
        if not (self.enabled and current is not None and self.panel.pair_view()):
            self._neighbour_id = None
            self.second_view.clear()
            self.viewer.set_second_view_visible(False)
            return

        next_id = getattr(current, "get_next", lambda: None)()
        shown = self.second_view.picture
        if next_id and next_id == self._neighbour_id:
            if shown is None or shown.get_id() == next_id:
                return  # already there, or on its way
        self.second_view.clear()
        self.viewer.set_second_view_visible(True)
        self._neighbour_id = next_id
        if not next_id:
            self.second_view.set_title(self.tr("Last picture of the sequence."))
            return
        self.second_view.set_title(self.tr("Loading the next picture..."))
        self.map_tool.request_neighbour(
            next_id,
            current.get_sequence_id(),
            partial(self.on_neighbour_loaded, next_id),
        )

    def on_neighbour_loaded(self, picture_id: str, picture, pixmap) -> None:
        """Show the next picture, unless the user has moved on meanwhile."""
        if picture_id != self._neighbour_id or self.pinned or not self.enabled:
            return
        if picture is None:
            self._neighbour_id = None
            self.second_view.set_title(self.tr("The next picture could not be loaded."))
            return
        self.second_view.show_neighbour(
            picture,
            pixmap,
            picture.get_field_of_view(),
            self.map_tool.heading_of(picture),
        )
        self.second_view.pano_widget.set_aiming_enabled(self.enabled)
        self.apply_tilt()
        # look the same way as the main view
        main = self.viewer.pano_widget
        azimuth = main.centre_azimuth()
        if azimuth is not None:
            widget = self.second_view.pano_widget
            widget.center_on_heading(azimuth)
            widget.moveCenter(0, main.center.y() - widget.center.y())
        self.refresh_overlay()
        self.turn_to_work(self.second_view.pano_widget, picture)

    def turn_to_work(self, widget, picture, own_aims: bool = True) -> None:
        """Turn a view towards what has been captured, so it stays in sight.

        :param own_aims: also turn to the aims taken in this very picture; left
            out right after a click, so the view does not move under the cursor
        """
        if picture is None or not hasattr(widget, "center_on_direction"):
            return
        picture_id = picture.get_id()
        height = self.session.camera_height
        pending = self.session.pending
        if pending is not None:
            if picture_id != pending.picture_id:
                widget.center_on_direction(
                    *(
                        self.expected_aim(picture)
                        or expected_direction(pending, picture.get_geom(), height)
                    )
                )
            elif own_aims:
                widget.center_on_direction(pending.azimuth, pending.elevation)
            return
        if not own_aims or not self.session.vertices:
            return

        mine = [
            sighting
            for vertex in self.session.vertices
            for sighting in vertex.sightings
            if sighting.picture_id == picture_id
        ]
        if mine:
            widget.center_on_direction(mine[-1].azimuth, mine[-1].elevation)
            return
        # never aimed from here: look where the latest vertex stands
        east, north = LocalFrame(picture.get_geom()).to_enu(
            self.session.last_vertex.point
        )
        distance = max(math.hypot(east, north), 0.5)
        widget.center_on_direction(
            math.degrees(math.atan2(east, north)) % 360.0,
            -math.degrees(math.atan2(height, distance)),
        )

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
        self.pinned = True
        self.apply_tilt()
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
        self.drop_suggested_view()
        self.session.single_point = self.is_single_point(layer)
        self.session.start()
        # the instruction is above the pictures: repeat it only without any
        self.panel.set_message(
            ""
            if self.current_picture is not None
            else self.tr("Click on the map to display a picture, then aim."),
            "info",
        )

    def unpin(self) -> None:
        """Forget the pinned picture: the second view follows the sequence again."""
        if not self.pinned:
            return
        self.pinned = False
        self._neighbour_id = None
        self.second_view.clear()
        self.update_pair()
        self.refresh_overlay()

    def abort_feature(self) -> None:
        """Drop the object being captured."""
        self.stop_calibration()
        self.close_form()
        self.session.abort()
        self.unpin()
        self.panel.set_message(
            (
                ""
                if self.enabled and self.current_picture is not None
                else self.tr("Click on 'New object' to start a capture.")
            ),
            "info",
        )

    def on_command(self, name: str) -> None:
        """A key pressed on a picture does what the matching button does."""
        if self.form is not None:
            if name == "finish":
                self.save_form()
                return
            if name == "cancel":
                self.close_form()
                return
            if name == "delete":
                return
        button = {
            "previous": lambda: self.viewer.btn_previous,
            "next": lambda: self.viewer.btn_next,
            "cancel": lambda: self.panel.btn_undo,
            "finish": lambda: self.panel.btn_finish,
            "delete": lambda: self.panel.btn_remove,
        }.get(name)
        if button is None or (not self.enabled and name not in ("previous", "next")):
            return
        button().click()  # a disabled button ignores it

    def on_session_message(self, text: str, is_error: bool) -> None:
        if not is_error and self.session.state is SessionState.AWAIT_SECOND:
            text = ""  # said above the pictures already
        self.panel.set_message(text, "error" if is_error else "info")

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
        if self.calibrating is None and self.form is not None:
            if not self.measuring_top and not self.checking:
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
        if not self.session.is_active and self.calibrating is None:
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
            tilt_known=bool(getattr(picture, "has_tilt", lambda: False)()),
        )
        self._aimed[sighting.picture_id] = {
            "context": context_from_picture(picture),
            "instance": str(getattr(picture, "instance_name", "") or ""),
            "license": str(getattr(picture, "license_name", "") or ""),
            "height": round(self.session.camera_height, 2),
            "origin": self.height_source,
        }
        if self.calibrating is not None:
            self.calibration_aim(sighting)
            return
        if self.form is not None:
            if self.checking:
                self.check_aim(sighting)
            else:
                self.measure_top(sighting)
            return
        if self.session.single_aim:
            self.remind_height()
        if self.session.state is SessionState.AWAIT_FIRST:
            # the trajectory belongs to this picture, not to whichever one ends
            # up on screen next. Set it before adding the sighting: the session
            # refreshes the suggestions as soon as it accepts it
            self._pending_trajectory_bearing = self.trajectory_bearing(picture)
        accepted = self.session.add_sighting(sighting)
        if accepted and self.wants_third_aim():
            self.session.start_refinement()
        if accepted and self.ready_to_describe():
            self.finish_feature()
        if self.session.pending is sighting:
            for view, shown in (
                (self.viewer.pano_widget, self.current_picture),
                (self.second_view.pano_widget, self.second_view.picture),
            ):
                self.turn_to_work(view, shown, own_aims=False)

    def remind_height(self) -> None:
        """Once per campaign, when a single aim relies on an unchecked height."""
        if self.campaign in self._reminded:
            return
        if self.height_source not in ("default", "inherited"):
            return
        self._reminded.add(self.campaign)
        self.panel.set_message(
            self.tr(
                "Camera height not checked: the distance depends on it. "
                "The 'Calibrate...' button next to it takes a few clicks."
            ),
            "warning",
        )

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

    @staticmethod
    def is_single_point(layer) -> bool:
        """Whether an object of this layer is exactly one point."""
        return (
            layer is not None
            and layer.geometryType() == QgsWkbTypes.GeometryType.PointGeometry
            and not QgsWkbTypes.isMultiType(layer.wkbType())
        )

    def wants_third_aim(self) -> bool:
        """Whether the point just located by two aims is to be checked."""
        vertex = self.session.last_vertex
        return (
            self.panel.chk_third.isChecked()
            and not self.session.single_aim
            and self.session.state is SessionState.AWAIT_FIRST
            and vertex is not None
            and len(vertex.sightings) == 2
            and not vertex.checks
        )

    def ready_to_describe(self) -> bool:
        """Whether a point is complete and trustworthy enough to open its form."""
        return (
            self.form is None
            and self.panel.chk_autosave.isChecked()
            and self.is_single_point(self.panel.target_layer())
            and self.session.state is SessionState.AWAIT_FIRST
            and bool(self.session.vertices)
            and not self.session.last_vertex.notes
        )

    def finish_feature(self) -> None:
        """Build the geometry and open the form of the object."""
        layer = self.panel.target_layer()
        if layer is None or not self.session.vertices or self.form is not None:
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
        self.fill_feature(layer, feature)

        if self.should_show_form(layer):
            self.open_form(layer, feature)
            return

        if not layer.addFeature(feature):
            self.panel.set_message(
                self.tr("The feature could not be added to the layer."), "error"
            )
            return
        self.after_saved(layer, feature)

    def measures(self) -> dict:
        """What the capture itself tells about the object."""
        vertices = self.session.vertices
        aims = max(len(vertex.sightings) for vertex in vertices)
        first = vertices[0].sightings[0]
        aimed = self._aimed.get(first.picture_id)
        return {
            "campagne": campaign_code(aimed["context"]) if aimed else "",
            "hauteur_camera_m": round(self.session.camera_height, 2),
            "precision_m": round(
                max(vertex.result.horizontal_accuracy for vertex in vertices), 1
            ),
            "methode": (
                self.tr("single aim") if aims == 1 else self.tr("{} aims").format(aims)
            ),
            "date_photo": first.picture_date,
            "url_photo": f"https://explore.panoramax.fr?pic={first.picture_id}",
        }

    def fill_feature(self, layer, feature) -> None:
        """Values proposed in the form before the operator sees it."""
        fields = layer.fields()

        def put(name, value) -> None:
            index = fields.lookupField(name) if name else -1
            if index >= 0:
                feature.setAttribute(index, value)

        # the lists and check boxes of the previous object: a row of identical
        # posts is described once
        for name, value in self._last_values.get(layer.id(), {}).items():
            put(name, value)

        measures = self.measures()
        heights = [v.height for v in self.session.vertices if v.height is not None]
        if heights:
            put(self.panel.height_field(), round(heights[0], 2))
            put("hauteurObsPoseSol", round(heights[0], 2))  # CNIG accessibility
        put(self.panel.source_field(), self.source_reference())
        put("urlMedia", measures["url_photo"])
        for name, value in measures.items():
            put(name, value)
        # the PCRS says accuracy and survey date its own way
        put("precisionPlanimetrique", precision_category(measures["precision_m"]))
        put("dateLeve", QDate.fromString(measures["date_photo"][:10], "dd/MM/yyyy"))
        for name, value in self.location(fields).items():
            put(name, value)

    def location(self, fields) -> dict:
        """Address and municipality of the object, when the layer has room."""
        wanted = ("adresse", "code_postal", "code_insee", "commune")
        if not self.panel.chk_geocode.isChecked() or all(
            fields.lookupField(name) < 0 for name in wanted
        ):
            return {}
        vertices = self.session.vertices
        middle = QgsPointXY(
            sum(vertex.point.x() for vertex in vertices) / len(vertices),
            sum(vertex.point.y() for vertex in vertices) / len(vertices),
        )
        place = QgsVectorLayer("Point?crs=EPSG:4326", "place", "memory")
        feature = QgsFeature()
        feature.setGeometry(QgsGeometry.fromPointXY(middle))
        place.dataProvider().addFeatures([feature])
        try:
            results, context = run_algorithm(
                "geocode", {"INPUT": place, "OUTPUT": "TEMPORARY_OUTPUT"}
            )
            found = next(context.getMapLayer(results["OUTPUT"]).getFeatures())
        except Exception as error:  # noqa: BLE001 - a capture survives this
            self.log(
                message=f"Reverse geocoding failed: {error}",
                log_level=Qgis.MessageLevel.Warning,
            )
            return {}
        return {name: found[name] for name in wanted if found[name]}

    def remember_values(self, layer, feature) -> None:
        kept = {}
        for index, field in enumerate(layer.fields()):
            # a condition is observed on each object: carrying it over would
            # state it of objects nobody looked at
            if field.name().lower().startswith(OBSERVED_FIELDS):
                continue
            setup = layer.editorWidgetSetup(index).type()
            if setup in ("ValueMap", "ValueRelation", "CheckBox") or (
                field.typeName().lower().startswith("bool")
            ):
                kept[field.name()] = feature.attribute(field.name())
        self._last_values[layer.id()] = kept

    # -- form ------------------------------------------------------------

    def open_form(self, layer, feature) -> None:
        """Show the form of the object beside the pictures, which stay usable."""
        form = QgsAttributeForm(layer, feature, QgsAttributeEditorContext())
        form.setMode(QgsAttributeEditorContext.Mode.AddFeatureMode)
        form.hideButtonBox()
        form.featureSaved.connect(self._on_form_saved)
        self.form, self.form_layer = form, layer
        self.moved = False
        self.panel.show_form(form, layer.name(), bool(self.height_fields(layer)))
        self.set_aiming(False)
        self.show_aims()
        self.refresh_overlay()

    def show_aims(self) -> None:
        vertex = self.session.last_vertex
        if vertex is None:
            return
        count = len(vertex.sightings)
        if self.checking:
            text, level = (
                self.tr(
                    "Aim at the same object in another picture: move with the arrows."
                ),
                "warning",
            )
        elif vertex.notes:
            text = " ".join(vertex.notes)
            level = "warning"
        else:
            accuracy = vertex.result.horizontal_accuracy
            text = self.tr("{0} aim(s), ± {1:.1f} m.").format(count, accuracy)
            if count == 2:
                text += " " + self.tr("A third aim would check them.")
            level = "info"
        self.panel.show_aims(text, level, bool(vertex.checks))

    def aim_again(self) -> None:
        """Wait for one more aim at the object being described."""
        if self.form is None or not self.session.start_refinement():
            return
        self.measuring_top = False
        self.checking = True
        self.set_aiming(True)
        self.show_aims()
        self.refresh_overlay()

    def check_aim(self, sighting: Sighting) -> None:
        if not self.session.add_sighting(sighting):
            return  # the reason is on screen, the next click tries again
        self.checking = False
        self.set_aiming(False)
        self.update_form_position()

    def remove_last_aim(self) -> None:
        if self.form is not None and self.session.remove_last_aim():
            self.checking = False
            self.set_aiming(False)
            self.update_form_position()

    def update_form_position(self) -> None:
        """The object moved: bring what the form says about it up to date."""
        self.moved = True
        measures = self.measures()
        fields = self.form_layer.fields()
        values = {
            name: measures[name]
            for name in ("precision_m", "methode")
            if fields.lookupField(name) >= 0
        }
        if fields.lookupField("precisionPlanimetrique") >= 0:
            values["precisionPlanimetrique"] = precision_category(
                measures["precision_m"]
            )
        source = self.panel.source_field()
        if source and fields.lookupField(source) >= 0:
            values[source] = self.source_reference()
        vertex = self.session.last_vertex
        if vertex.height is not None:
            for name in self.height_fields(self.form_layer):
                values[name] = round(vertex.height, 2)
        for name, value in values.items():
            self.form.changeAttribute(name, value)
        self.show_aims()
        self.refresh_overlay()
        self.refresh_rubber_bands()

    def height_fields(self, layer) -> list:
        """Fields of a layer that take the height of the object."""
        names = (self.panel.height_field(), "hauteur", "hauteurObsPoseSol")
        fields = layer.fields()
        return sorted({n for n in names if n and fields.lookupField(n) >= 0})

    def aim_at_top(self) -> None:
        """Wait for one aim at the top of the object being described."""
        if self.form is None:
            return
        if self.checking:  # one thing at a time
            self.session.cancel_pending()
            self.checking = False
            self.show_aims()
        self.measuring_top = True
        self.set_aiming(True)
        self.refresh_overlay()
        self.panel.set_message(
            self.tr(
                "Aim at the top of the object, in the picture where you aimed at its "
                "foot."
            )
        )

    def measure_top(self, sighting: Sighting) -> None:
        height = self.session.measure_top(sighting)
        if height is None:
            return  # the reason is on screen, the next click tries again
        for name in self.height_fields(self.form_layer):
            self.form.changeAttribute(name, round(height, 2))
        self.measuring_top = False
        self.set_aiming(False)
        self.refresh_overlay()

    def _on_form_saved(self, feature) -> None:
        self._form_saved = True
        self.remember_values(self.form_layer, feature)
        # a copy: the one of the signal is gone once it returns (QGIS 3.44)
        self._saved_feature = QgsFeature(feature)

    def save_form(self) -> None:
        """Add the object described in the form to its layer."""
        if self.form is None:
            return
        self._form_saved = False
        layer = self.form_layer
        if not layer.isEditable() and not layer.startEditing():
            self.panel.show_form_error(self.tr("The target layer is not editable."))
            return
        self.form.save()
        if not self._form_saved:  # a required value is missing
            self.panel.show_form_error(
                self.tr("Fill in the required values.")
            )
            return
        feature = self._saved_feature
        if self.moved:  # the form kept the geometry it was opened with
            layer.changeGeometry(feature.id(), self.build_geometry(layer))
        self._drop_form()
        self.after_saved(layer, feature)

    def _drop_form(self) -> None:
        self.form = self.form_layer = None
        self.measuring_top = False
        if self.checking:
            self.session.cancel_pending()
            self.checking = False
        self.panel.close_form()
        self.set_aiming(self.enabled)

    def close_form(self) -> None:
        """Back to the capture, keeping the vertices."""
        if self.form is None:
            return
        self._drop_form()
        self.refresh()

    def set_aiming(self, enabled: bool) -> None:
        self.viewer.pano_widget.set_aiming_enabled(enabled)
        self.second_view.pano_widget.set_aiming_enabled(enabled)

    def campaign_row(self, context: CalibrationContext, aimed: dict) -> dict:
        """Parameters of the record of a campaign.

        :param context: the campaign
        :param aimed: what was known when one of its pictures was aimed at
        """
        known = self.known_height(context)
        if known is not None:
            origin = "calibrated" if known.method == "calibrated" else "recorded"
        else:
            origin = aimed.get("origin", "default")
        heading = self.calibration_library.get(context)
        row = {
            "CAMPAIGN": campaign_code(context),
            "DATE": context.day,
            "AUTHOR": context.author,
            "CAMERA": context.camera_model,
            "HEIGHT": known.offset if known is not None else aimed.get("height"),
            "HEIGHT_ORIGIN": ORIGINS[origin],
            "MEASURES": known.measures if known is not None else 0,
            "SPREAD": known.spread if known is not None else 0.0,
            "MEASURED": (known.measured or None) if known is not None else None,
            "REFERENCE": (known.reference or None) if known is not None else None,
            "HEADING": heading.offset if heading is not None else None,
            "INSTANCE": aimed.get("instance"),
            "LICENSE": aimed.get("license"),
        }
        return {key: value for key, value in row.items() if value is not None}

    def write_campaign(
        self, layer, context: CalibrationContext, aimed: dict
    ) -> None:
        """Keep the campaign beside the objects which refer to it."""
        path = geopackage_of(layer)
        code = campaign_code(context)
        if not path or not code or layer.fields().lookupField("campagne") < 0:
            return
        parameters = {"DATABASE": str(path), **self.campaign_row(context, aimed)}
        try:
            run_algorithm("register_campaign", parameters)
        except QgsProcessingException as error:
            self.log(
                message=f"Campaign {code} not recorded: {error}",
                log_level=Qgis.MessageLevel.Warning,
            )
            return
        self.show_campaigns(path)

    def show_campaigns(self, path) -> None:
        """Have the table of campaigns in the project, up to date."""
        if not has_table(path):
            return
        source = table_source(path)
        project = QgsProject.instance()
        for layer in project.mapLayers().values():
            if layer.source() == source:
                layer.dataProvider().reloadData()
                return
        project.addMapLayer(QgsVectorLayer(source, TITLE, "ogr"))

    def after_saved(self, layer, feature) -> None:
        """Count the object and get ready for the next one."""
        layer.triggerRepaint()
        for vertex in self.session.vertices[:1]:
            aimed = self._aimed.get(vertex.sightings[0].picture_id)
            if aimed:
                self.write_campaign(layer, aimed["context"], aimed)
        self.log(
            message=f"Panoramax digitizing: feature added to {layer.name()}",
            log_level=Qgis.MessageLevel.Success,
        )
        heights = [
            vertex.camera_height
            for vertex in self.session.vertices
            if len(vertex.sightings) > 1
            and vertex.camera_height is not None
            and is_camera_height_plausible(vertex.camera_height)
        ]
        if heights:
            self._known_height = heights[-1]
        count = len(self.session.vertices)
        self.session.start()
        self.panel.set_message(
            self.tr(
                "Object captured ({} vertices). Remember to save your " "edits."
            ).format(count),
            "info",
        )

    def on_layers_removed(self, layer_ids) -> None:
        """A form must not outlive its layer."""
        if self.form is not None and self.form_layer.id() in layer_ids:
            self._drop_form()
            self.session.start()

    # -- ready-made layers -------------------------------------------------

    def ask_model_path(self, key: str = "mobilier") -> None:
        """Ask where to create the layers of a bundled model, or of a file."""
        model_file = str(BUNDLED_MODELS.get(key, key))
        if not model_file:
            model_file, _ = QFileDialog.getOpenFileName(
                self.panel,
                self.tr("Model file"),
                QDir.homePath(),
                "JSON (*.json)",
            )
            if not model_file:
                return
        folder = QgsProject.instance().absolutePath() or QDir.homePath()
        name = Path(model_file).stem.replace(".", "_")
        path, _ = QFileDialog.getSaveFileName(
            self.panel,
            self.tr("Create capture layers"),
            f"{folder}/{name}.gpkg",
            "GeoPackage (*.gpkg)",
            options=QFileDialog.Option.DontConfirmOverwrite,  # nothing is overwritten
        )
        if path:
            self.create_model(
                path if path.lower().endswith(".gpkg") else path + ".gpkg", model_file
            )

    def show_welcome(self) -> None:
        """The getting started screen."""
        if self.welcome is None:
            self.welcome = DlgWelcome(self, self.iface.mainWindow())
        self.welcome.show()
        self.welcome.raise_()

    def show_models(self) -> None:
        """Import, edit and use data models."""
        DlgModels(self, self.iface.mainWindow()).exec()

    def create_model(self, path: str, model_file: str = "") -> list:
        """Add the layers of a model to the project and select the first."""
        project = QgsProject.instance()
        model_file = model_file or str(BUNDLED_MODELS["mobilier"])
        try:
            model = load_model(model_file)
            results, _context = run_algorithm(
                "create_layers",
                {
                    "MODEL_FILE": model_file,
                    "CRS": (
                        project.crs()
                        if project.crs().isValid()
                        else QgsCoordinateReferenceSystem(WGS84)
                    ),
                    "OUTPUT": path,
                },
            )
        except (ModelError, QgsProcessingException) as error:
            self.panel.set_message(str(error), "error")
            return []
        layers = open_layers(results["OUTPUT"], model)

        loaded = {layer.source(): layer for layer in project.mapLayers().values()}
        group = None
        added = []
        for layer in layers:
            if layer.source() in loaded:
                # a newer model may have added fields to a layer already there
                known = loaded[layer.source()]
                known.dataProvider().reloadData()
                known.updateFields()
                known.loadDefaultStyle()
                added.append(known)
                continue
            if group is None:
                group = project.layerTreeRoot().insertGroup(0, model.name)
            project.addMapLayer(layer, False)
            group.addLayer(layer)
            added.append(layer)
        self.panel.select_layer(added[0])
        self.panel.set_message(
            self.tr("Capture layers ready: choose one, then 'New object'."),
            "info",
        )
        return added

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
            if QgsWkbTypes.isMultiType(layer.wkbType()):
                cloud = QgsMultiPoint()
                for point in points:
                    cloud.addGeometry(point)
                return QgsGeometry(cloud)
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

    # ------------------------------------------------------------------
    # Feedback
    # ------------------------------------------------------------------

    def refresh(self) -> None:
        """Refresh the panel, the picture overlay and the map decorations."""
        self.session.single_point = self.is_single_point(self.panel.target_layer())
        self.panel.refresh(self.session)
        if self.session.last_vertex is None and self._known_height is not None:
            self.panel.btn_use_height.setEnabled(True)
        self.refresh_overlay()
        self.refresh_rubber_bands()
        self.refresh_suggestions()

    def refresh_overlay(self) -> None:
        """Draw the aims and the epipolar guide on both views."""
        unpin = getattr(self.panel, "btn_unpin", None)
        if unpin is not None:
            unpin.setEnabled(self.pinned)
            unpin.setVisible(self.pinned)
            self.panel.btn_pin.setVisible(not self.pinned)
        self.decorate(
            self.viewer.pano_widget,
            self.current_picture,
            self.viewer.set_digitizing_hint,
        )
        self.decorate(
            self.second_view.pano_widget,
            self.second_view.picture,
            (
                self.second_view.set_hint
                if self.pinned
                else lambda _: self.second_view.set_hint(None)
            ),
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

        for vertex in self.session.vertices:
            top = vertex.top
            if top is not None and top.picture_id == picture_id:
                label = self.tr("top {:.2f} m").format(vertex.height)
                markers.append((top.azimuth, top.elevation, "vertex", label))

        pending = self.session.pending
        if pending is not None and pending.picture_id == picture_id:
            markers.append(
                (pending.azimuth, pending.elevation, "first", self.tr("aim 1"))
            )

        for index, sighting in enumerate(self.calibrating or []):
            if sighting.picture_id == picture_id:
                if self.panel.on_object():
                    label = self.tr("foot") if index == 0 else self.tr("top")
                else:
                    label = self.tr("other edge") if index == 2 else self.tr("edge")
                markers.append((sighting.azimuth, sighting.elevation, "first", label))

        widget.set_aim_markers(markers)

        samples = []
        if (
            self.session.state is SessionState.AWAIT_SECOND
            and pending is not None
            and pending.picture_id != picture_id
        ):
            samples = epipolar_samples(pending, picture.get_geom())
            expected = self.expected_aim(picture)
            if expected is not None:
                markers.append((*expected, "expected", self.tr("expected here")))
                widget.set_aim_markers(markers)
        vertex = self.session.last_vertex
        if self.session.state is SessionState.AWAIT_REFINE and not any(
            sighting.picture_id == picture_id for sighting in vertex.sightings
        ):
            expected = self.direction_to(
                picture, vertex.point, vertex.ground_elevation
            )
            markers.append((*expected, "expected", self.tr("expected here")))
            widget.set_aim_markers(markers)
        widget.set_epipolar_samples(samples)

        set_hint(self.current_hint(picture_id))

    def form_hint(self) -> str:
        """Instruction displayed while calibrating, or while a form is open."""
        if self.calibrating is not None:
            return self.calibration_step()
        if self.measuring_top:
            return self.tr("Aim at the top of the object.")
        if self.checking:
            return self.tr(
                "Aim at the same object in another picture: move with the arrows."
            )
        return self.tr(
            "Describe the object in the panel: the pictures can still be "
            "turned and zoomed."
        )

    def current_hint(self, picture_id: str = "") -> str:
        """Instruction displayed above a picture.

        :param picture_id: identifier of the picture the hint is shown on
        """
        if self.calibrating is not None or self.form is not None:
            return self.form_hint()
        if not self.session.is_active:
            return self.tr("Digitizing mode: click on 'New object' to start.")
        if self.session.state is SessionState.AWAIT_FIRST:
            if self.session.vertices and self.session.single_point:
                return self.tr(
                    "Point located. Press Enter to fill in its form, or add an aim "
                    "to check it."
                )
            if self.session.vertices and self.session.single_aim:
                return self.tr(
                    "Vertex {} captured. Aim at the foot of the next one, or finish "
                    "the object from the panel."
                ).format(len(self.session.vertices))
            if self.session.vertices:
                return self.tr(
                    "Vertex {} captured. Aim at the next vertex, or finish the "
                    "object from the panel."
                ).format(len(self.session.vertices))
            if self.session.single_aim:
                return self.tr(
                    "Aim at the foot of the object, where it meets the ground."
                )
            return self.tr("Aim at the object to capture (first sighting).")
        if self.session.state is SessionState.AWAIT_SECOND:
            pending = self.session.pending
            if pending is not None and picture_id:
                if pending.picture_id == picture_id:
                    if self._suggestion_shown is not None:
                        return self.tr(
                            "First aim recorded. Aim at the same point in the "
                            "suggested view, on the right."
                        )
                    if not self.pinned and self.second_view.picture is not None:
                        return self.tr(
                            "First aim recorded. Aim at the same point in the "
                            "other picture, inside the highlighted band, or move "
                            "on with the arrows."
                        )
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
                "Aim at the same point again, from another picture: move with the "
                "arrows."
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

    # -- suggested shots and expected position -----------------------------

    def show_suggested_view(self) -> None:
        """Put the next suggested shot beside the picture of the first aim."""
        if not self.suggested:
            return
        self._suggested_index = (self._suggested_index + 1) % len(self.suggested)
        wanted = self.suggested[self._suggested_index].picture_id
        self._suggestion_shown = wanted
        self.pinned = True  # the pair must not take the view back
        self.second_view.clear()
        self.viewer.set_second_view_visible(True)
        self.second_view.set_title(self.tr("Loading the suggested view..."))
        self.panel.set_suggestions(len(self.suggested), self._suggested_index)
        self.map_tool.request_picture_by_id(
            wanted, partial(self.on_suggested_loaded, wanted)
        )

    def on_suggested_loaded(self, picture_id: str, picture, pixmap) -> None:
        if picture_id != self._suggestion_shown or not self.enabled:
            return
        if picture is None:
            self.second_view.set_title(
                self.tr("The suggested view could not be loaded.")
            )
            return
        self.second_view.pin(
            picture,
            pixmap,
            picture.get_field_of_view(),
            float(self.map_tool.heading_of(picture)),
            title=self.tr("Suggested: photo {}"),
        )
        self.second_view.pano_widget.set_aiming_enabled(self.enabled)
        self.apply_tilt()
        self.refresh_overlay()
        self.turn_to_work(self.second_view.pano_widget, picture)

    def drop_suggested_view(self) -> None:
        """Give the second view back to the sequence."""
        if self._suggestion_shown is not None:
            self._suggestion_shown = None
            self.unpin()

    def expected_position(self):
        """(point, altitude) where the pending aim meets the ground, or None."""
        pending = self.session.pending
        if pending is None:
            self._expected = (None, None)
            return None
        if self._expected[0] is not pending:
            self._expected = (
                pending,
                ground_point(
                    pending, self.session.camera_height, self.ground_elevations
                ),
            )
        return self._expected[1]

    def expected_aim(self, picture):
        """(azimuth, elevation) at which ``picture`` should see the object."""
        found = self.expected_position()
        if found is None or picture is None:
            return None
        return self.direction_to(picture, *found)

    def direction_to(self, picture, point, altitude) -> tuple[float, float]:
        """(azimuth, elevation) of a point of the ground seen from a picture."""
        key = (picture.get_id(), self.session.pending)
        if self._viewpoint[0] != key:
            below = None
            if altitude is not None:
                (below,), _ = self.ground_elevations([picture.get_geom()])
            self._viewpoint = (key, below)
        below = self._viewpoint[1]
        rise = 0.0 if below is None or altitude is None else altitude - below
        east, north = LocalFrame(picture.get_geom()).to_enu(point)
        distance = max(math.hypot(east, north), 0.5)
        return (
            math.degrees(math.atan2(east, north)) % 360.0,
            math.degrees(math.atan2(rise - self.session.camera_height, distance)),
        )

    def refresh_suggestions(self) -> None:
        """Highlight nearby shots that would make a good counterpart aim.

        Runs right after the first aim of a vertex: the pending ray already
        bounds a plausible segment for the object (see
        ``plausible_offset_range``), which is enough to search and rank
        candidate shots before the operator has even looked for one.
        """
        self.band_suggestions.reset(QgsWkbTypes.GeometryType.PointGeometry)
        pending = self.session.pending
        if pending is None or pending is not self._suggested_for:
            self.suggested, self._suggested_index = [], -1
            self._suggested_for = pending
            self.panel.set_suggestions(0)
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
        if (
            self.expected_position() is None
            and plausible_offset_range(pending, self._pending_trajectory_bearing)
            is None
        ):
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
        options = {}
        found = self.expected_position()
        if found is not None:
            # the ground says how far the object is: look for shots that see it
            distance = max(
                LocalFrame(pending.origin).distance(pending.origin, found[0]), 1.0
            )
            options = {
                "distance_range": (0.8 * distance, 1.25 * distance),
                "reach": max(SUGGESTION_REACH_M, 2.5 * distance),
            }
        suggestions = suggest_second_shots(
            pending, self._pending_trajectory_bearing, self._candidates, **options
        )
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(WGS84),
            self.iface.mapCanvas().mapSettings().destinationCrs(),
            QgsProject.instance(),
        )
        reliable = [item for item in suggestions if item.is_reliable]
        spread = spread_suggestions(reliable, MAX_SUGGESTIONS_SHOWN)
        for suggestion in spread:
            self.band_suggestions.addPoint(transform.transform(suggestion.origin))
        # the next picture is already beside: the button offers something else
        self.suggested = [
            item for item in spread if item.picture_id != self._neighbour_id
        ]
        self.panel.set_suggestions(len(self.suggested), self._suggested_index)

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
        try:
            QgsProject.instance().layersWillBeRemoved.disconnect(self.on_layers_removed)
        except (TypeError, RuntimeError):
            pass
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


def located_from(feature) -> Located:
    """Read back a feature written by the locate algorithm."""

    def value(name):
        found = feature[name]
        return None if found is None or found == NULL else found

    if value("error"):
        return Located(error=value("error"))
    geometry = feature.geometry().constGet()
    point = QgsPointXY(geometry.x(), geometry.y())
    source = value("ground_source") or ""
    return Located(
        result=TriangulationResult(
            point=point,
            distances=tuple(float(d) for d in value("distances").split(";")),
            intersection_angle=value("angle"),
            horizontal_accuracy=value("accuracy_m"),
            warnings=[w for w in (value("warnings") or "").split("\n") if w],
        ),
        camera_height=value("camera_height"),
        ground_elevation=geometry.z() if source else None,
        ground_source=source,
        notes=[w for w in (value("notes") or "").split("\n") if w],
        radial=value("radial"),
    )
