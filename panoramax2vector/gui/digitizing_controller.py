#! python3  # noqa: E265

"""Glue between the picture viewer, the digitizing panel and the target layer.

The controller owns a :class:`DigitizingSession`, turns the aims performed in
the picture into sightings, mirrors the state on the map canvas and finally
creates the feature using the attribute form configured on the layer itself.
"""

from __future__ import annotations

import html
import json
import math
import tempfile
import typing
from dataclasses import replace
from datetime import date
from functools import partial
from pathlib import Path

from qgis.core import (
    QgsApplication,
    NULL,
    QgsVectorLayer,
    QgsProcessingException,
    QgsFeature,
    QgsField,
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCsException,
    QgsEditFormConfig,
    QgsGeometry,
    QgsPoint,
    QgsPointXY,
    QgsProcessingUtils,
    QgsProject,
    QgsSettings,
    QgsVectorLayerUtils,
    QgsWkbTypes,
)
from qgis.gui import (
    QgsAttributeEditorContext,
    QgsAttributeForm,
    QgsMessageBar,
    QgsRubberBand,
)
from qgis.PyQt.QtCore import (
    QCoreApplication,
    QDate,
    QDir,
    QObject,
    QStandardPaths,
    Qt,
    QUrl,
)
from qgis.PyQt.QtGui import QColor, QDesktopServices
from qgis.PyQt.QtWidgets import QFileDialog

from panoramax2vector.gui.model_dots import dot_html
from panoramax2vector.gui.campaign_flow import CampaignFlow
from panoramax2vector.gui.position_fix_flow import PositionFixFlow
from panoramax2vector.gui.publication_flow import PublicationFlow
from panoramax2vector.gui.objects_flow import ObjectsFlow
from panoramax2vector.gui.style import localised
from panoramax2vector.gui.wdg_settings import add_ortho, has_ortho
from panoramax2vector.gui.wdg_survey import ModelRow
from panoramax2vector.logic import aims as kept_aims
from panoramax2vector.logic import (
    calibration_tags,
    kept_tags,
    picture_checks,
    position_fix,
    shapes,
)
from panoramax2vector.logic.aimed_pixel import (
    attitude_source,
    model_of,
    declared_tilt_accuracy,
    heading_established,
)
from panoramax2vector.logic.catalogue import kinds_of, table_name, type_field
from panoramax2vector.logic.capture_layers import (
    OWN_COLOUR,
    TARGET,
    active_models,
    attributed_kinds,
    available_models,
    identity,
    is_target,
    made_for_capture,
    models_of,
    ordered,
    stands,
    read_memory,
    set_target,
    table_of,
    tables_in,
    titles_of,
)
from panoramax2vector.logic.calibration import (
    CalibrationContext,
    CalibrationLibrary,
    context_from_picture,
)
from panoramax2vector.logic.campaigns import (
    SHOTS_TABLE,
    TABLE as CAMPAIGN_TABLE,
    CALIBRATED,
    CHECKED,
    ORIGINS,
    TITLE,
    campaign_code,
    geopackage_of,
    has_table,
    link_campaigns,
    read_campaign,
    shot_row,
    table_source,
)
from panoramax2vector.logic.field_types import STRING
from panoramax2vector.logic.digitizing import (
    DEFAULT_CAMERA_HEIGHT_M,
    DigitizingSession,
    SessionState,
)
from panoramax2vector.logic.photogrammetry import (
    MAX_SUGGESTION_DISTANCE_M,
    LocalFrame,
    Sighting,
    TriangulationResult,
    epipolar_samples,
    expected_direction,
    is_camera_height_plausible,
    is_panoramic,
    plausible_offset_range,
    crossing_shots,
    spread_suggestions,
    suggest_second_shots,
)
from panoramax2vector.logic.detected import detections, is_crossing
from panoramax2vector.logic.ground import ground_point
from panoramax2vector.logic.height_calibration import (
    CalibrationError,
    combine,
    object_distance,
)
from panoramax2vector.logic.data_model import (
    BUNDLED_MODELS,
    ModelError,
    load_model,
    precision_category,
)
from panoramax2vector.logic.lens import TAG as LENS_TAG
from panoramax2vector.logic.lens import (
    WARP_TAG,
    STRETCHED,
    all_lenses,
    fits_picture,
    from_tag,
    from_warp_tag,
    load_lenses,
    tag_problem,
)
from panoramax2vector.logic.lens_choice import (
    chosen_lens,
    declared_stretched,
    lens_ratio,
    lens_record,
    lens_setting,
    recorded_lens,
)
from panoramax2vector.logic.lens_math import Warp
from panoramax2vector.logic.local_crs import is_suitable, local_crs
from panoramax2vector.logic.locate import Located, locate
from panoramax2vector.logic.model_layers import (
    add_value,
    ensure_capture_fields,
    open_layers,
)
from panoramax2vector.logic.terrain import elevations
from panoramax2vector.service.altimetry import AltimetryClient
from panoramax2vector.service.sign_in import SignIn
from panoramax2vector.processing.runner import run_algorithm, start_algorithm
from panoramax2vector.toolbelt import PlgLogger, PlgOptionsManager

if typing.TYPE_CHECKING:
    from qgis.core import QgisInterface

WGS84 = "EPSG:4326"

#: Spread of the calibration measures above which they are not to be trusted.
CALIBRATION_TOLERANCE = 0.08

#: a view wider than this, in degrees, does not say where the survey is
LOCAL_VIEW_DEG = 3.0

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


def picture_url(picture_id) -> str:
    """Where anybody can look at a picture."""
    return f"https://explore.panoramax.fr?pic={picture_id}"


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
        #: picture whose lens model is being asked for
        self._lens_asked = None
        self.calibration_library = CalibrationLibrary()
        self.calibration_key = None
        # camera heights, kept per session like the heading corrections
        self.height_library = CalibrationLibrary()
        self.height_key = None
        self.altimetry = AltimetryClient()
        #: lens models of flat pictures, the plugin's and the user's
        self.lenses = self._read_lenses()
        #: pictures with an annotated crossing by sequence, and the one shown
        self._crossings: dict = {}
        self._crossing_shown: dict = {}
        #: shots which see a place, by (instance, place), and those searched
        self._places: dict = {}
        self._place_keys: set = set()
        #: {campaign: {picture: tags read on it}}, kept with the campaign
        self._seen_tags: dict = {}
        #: {campaign: {picture: Picture}} given tags the instance no longer has
        self._kept_pictures: dict = {}
        self.suggested: list = []
        self._suggested_index = -1
        self._suggested_for = None
        self._suggestion_shown = None
        #: every reliable view of the pending aim, whatever its campaign
        self._seeing: list = []
        #: the first aim whose best view was brought up: once is enough
        self._advised_for = None
        #: (pending aim, ground point) and ((picture, aim), altitude)
        self._expected = (None, None)
        self._viewpoint = (None, None)
        self._form_bar = None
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
        #: camera height the tags of the pictures gave, by campaign
        self._tag_heights: dict = {}
        #: tags left aside already written in the log
        self._reported: set = set()
        #: campaign of the picture on screen, and what was asked or said of each
        self.campaign = ""
        self._postponed: set = set()
        self._reminded: set = set()
        #: campaign of the stripes being measured
        self.calibration_context: CalibrationContext | None = None
        #: pictures aimed at, to know the campaign of each object
        self._aimed: dict = {}
        #: an aim waiting for the terrain altitude
        self._reading_terrain = False
        self._closed = False  # what arrives afterwards is dropped
        self._heights_asked: set = set()
        #: what is surveyed, kept while the panel is being written
        self._reading: dict | None = None
        #: address of the object in progress, asked for in the background
        self._address: dict | None = None
        self._addresses_waited = 0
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
        self.second_view.stepped.connect(self.step_object_picture)
        self.viewer.secondCampaignChosen.connect(self.show_campaign_view)
        for view in (self.viewer.pano_widget, self.second_view.pano_widget):
            view.command.connect(self.on_command)
        self.panel.pinRequested.connect(self.pin_current_picture)
        self.panel.onlyMineToggled.connect(self.show_only_mine)
        self._wire_account()
        self.panel.unpinRequested.connect(self.unpin)
        self.panel.refineRequested.connect(self.session.start_refinement)
        self.panel.useHeightRequested.connect(self.use_vertex_height)
        self.panel.restoreHeightRequested.connect(self.restore_calibrated_height)
        self.panel.referenceChanged.connect(self.change_reference)
        self.panel.objectMeasureRequested.connect(self.add_object_measure)
        self.panel.calibrateRequested.connect(self.start_calibration)
        self.panel.crossingRequested.connect(self.show_crossing)
        self.panel.calibrationApplied.connect(self.apply_calibration)
        self.panel.calibrationCancelled.connect(self.stop_calibration)
        self.panel.calibrationPostponed.connect(self.postpone_calibration)
        self.session.changed.connect(self.refresh)
        self.session.message.connect(self.on_session_message)
        self.panel.startRequested.connect(self.start_feature)
        self.panel.undoRequested.connect(self.undo_aim)
        self.panel.pointRefineRequested.connect(self.session.start_refinement)
        self.panel.removeVertexRequested.connect(self.session.remove_last_vertex)
        self.panel.finishRequested.connect(self.finish_feature)
        self.panel.cancelRequested.connect(self.abort_feature)
        self.panel.groundRequested.connect(self.ground_pending)
        self.panel.shapeRequested.connect(self.close_shape)
        self.panel.settingsChanged.connect(self.apply_settings)
        self.panel.lensChosen.connect(self.choose_lens)
        self._records: dict = {}  # (GeoPackage, campaign): its row
        #: position of a campaign fixed on landmarks
        self.fix = PositionFixFlow(self)
        self.found = ObjectsFlow(self)
        #: the campaign tab: what is known, tilt and lens given by the operator
        self.campaign_flow = CampaignFlow(self)
        #: publishing the tags of the campaign, from the same tab
        self.publication = PublicationFlow(self)
        self.panel.fixRequested.connect(self.campaign_flow.stop)
        self.panel.calibrateRequested.connect(self.campaign_flow.stop)
        map_tool.hit = self.found.mark_at
        viewer.pano_widget.frameClicked.connect(self.found.open)
        second_view.pano_widget.frameClicked.connect(self.found.open)
        self.panel.fixRequested.connect(self.fix.start)
        self.panel.fixOrthoRequested.connect(self.fix.use_ortho)
        self.panel.fixApplyRequested.connect(self.fix.apply)
        self.panel.fixReferenceChanged.connect(self.fix.set_reference)
        self.panel.lensImportRequested.connect(self.ask_lens_file)
        self.panel.lensConfirmed.connect(self.confirm_lens)
        self.panel.cbo_layer.layerChanged.connect(self._on_layer_chosen)
        self.panel.surveyRequested.connect(self.show_survey)
        self.panel.survey.startRequested.connect(self.apply_survey)
        self.panel.survey.cancelled.connect(self.close_survey)
        self.panel.survey.openRequested.connect(self.ask_open_layers)
        self.panel.survey.fileRequested.connect(self.ask_survey_file)
        self.panel.survey.modelsRequested.connect(self.show_models)
        self.panel.tabChanged.connect(self.on_tab_changed)
        self.panel.models.state = self.models_state
        self.panel.models.surveyModels.connect(self.survey_with)
        self.panel.models.editing.connect(lambda wide: self.viewer.widen_panel(wide))
        #: the file picked on the page, and whether the page came by itself
        self._picked_file = None
        self._survey_auto = False
        self._surveying = False  # the survey tab is filled and not left
        #: what to survey, chosen before anything said where: (keys, others)
        self._pending_survey = None
        #: whether a target layer was proposed since the panel was made
        self._target_proposed = False
        self.session.vertexAdded.connect(self.check_campaigns)
        #: the object was started by aiming: what it is gets said afterwards
        self.by_sight = False
        self.chosen = None
        self.panel.chooser.chosen.connect(self.choose_kind)
        self.panel.chooser.typeWanted.connect(self.create_type)
        self.panel.chooser.layerWanted.connect(self.create_layer)
        self.panel.rechooseRequested.connect(self.forget_kind)
        self.panel.topRequested.connect(self.aim_at_top)
        self.panel.checkRequested.connect(self.aim_again)
        self.panel.uncheckRequested.connect(self.remove_last_aim)
        self.panel.suggestedViewRequested.connect(self.show_suggested_view)
        self.panel.saveFormRequested.connect(self.save_form)
        self.panel.closeFormRequested.connect(self.close_form)
        QgsProject.instance().layersWillBeRemoved.connect(self.on_layers_removed)
        # the tree, not the project: a layer counts once it has its place there
        QgsProject.instance().layerTreeRoot().addedChildren.connect(
            self.on_layers_changed
        )
        QgsProject.instance().layersRemoved.connect(self.on_layers_changed)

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
            self.campaign_flow.stop()
            self.fix.stop()
            self.found.clear()
            self.viewer.pano_widget.clear_overlay()
            self.pinned = False
            self._neighbour_id = None
            self.second_view.clear()
            self.viewer.set_second_view_visible(False)
        if self.enabled and not self.capture_layers():
            self.load_survey()
        layers = self.capture_layers() if self.enabled else []
        if layers and not self._target_proposed:
            # the first of the model, not whichever comes first in the alphabet
            self._target_proposed = True
            self.panel.select_layer(layers[0])
        self.on_layers_changed()
        self.refresh()
        self.show_lens()
        # nothing to fill: the choice comes by itself
        if self.enabled and not self.capture_layers():
            self.show_survey()
            self._survey_auto = True
        else:
            self.close_survey()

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
            pending = self.session.pending
            shown = campaign_code(context_from_picture(self.current_picture))
            if pending is not None and pending.campaign == shown:
                pending.azimuth = (pending.azimuth + delta) % 360.0
                pending.heading_offset = offset
            # the correction belongs to the rig that took the picture on screen
            context = context_from_picture(self.current_picture, offset)
            self.calibration_library.record(context)
            self.calibration_key = context.key if context.is_defined else None
            PlgOptionsManager.set_value_from_key(
                "heading_calibration", self.calibration_library.to_json()
            )
        self._apply_heading()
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
                context.reference, context.kind = known.reference, known.kind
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
        self.campaign_flow.refresh()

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
            kind=str(row.get("hauteur_methode") or ""),
            measures=int(row.get("hauteur_mesures") or 0),
            spread=float(row.get("hauteur_ecart_m") or 0.0),
        )

    def refresh_camera_height(self) -> None:
        """Camera height of the picture on screen, and where it comes from.

        What the operator typed or calibrated for this session wins, then what
        the acquisition recorded, then the value of another day with the same
        rig, and only then the default.
        """
        self.show_campaign()
        current = context_from_picture(self.current_picture)
        self.campaign = campaign_code(current)
        origin, found, height = self._campaign_height(self.current_picture)
        self.show_height_status(current, found, origin)
        # within a session, a value just adopted or typed is left alone
        if current.is_defined and (
            current.key != self.height_key
            or origin in ("recorded", "tag", "tag_unchecked", "metadata")
        ):
            self.height_key = current.key
            self.panel.set_camera_height(height)
            self.session.camera_height = self.panel.camera_height()
        self.campaign_flow.refresh()

    def _campaign_height(self, picture) -> tuple:
        """(origin, record, height) of the camera of the campaign of a picture."""
        context = context_from_picture(picture)
        recorded = self.known_height(context)
        if recorded is not None:
            return "recorded", recorded, recorded.offset
        tag = self.tag_height(picture, campaign_code(context))
        if tag is not None:
            return "tag" if tag.checked else "tag_unchecked", tag, tag.meters
        metadata = getattr(picture, "camera_height", None)
        if metadata is not None:
            return "metadata", None, metadata
        inherited = self.height_library.latest_for_rig(context)
        if inherited is not None:
            return "inherited", inherited, inherited.offset
        return "default", None, DEFAULT_CAMERA_HEIGHT_M

    def height_of(self, picture) -> tuple[float, str]:
        """(camera height, where it comes from) of an aim taken in a picture.

        The one of the panel for the campaign on screen; the second view may
        show another campaign, which has its own.
        """
        if campaign_code(context_from_picture(picture)) == self.campaign:
            return self.session.camera_height, self.height_source
        origin, _record, height = self._campaign_height(picture)
        return height, origin

    def height_accuracy_of(self, picture, height: float) -> float | None:
        """Uncertainty of a camera height that several measures gave."""
        origin, record, _height = self._campaign_height(picture)
        if origin not in ("recorded", "tag") or (record.measures or 0) < 2:
            return None
        measured = record.measured if origin == "recorded" else record.meters
        if abs(height - measured) >= 0.005:  # typed since
            return None
        return picture_checks.height_accuracy(record.spread)

    def accuracy_of(self, picture) -> float | None:
        """Horizontal accuracy of the position used for a picture."""
        replaced = bool(self.fix.landmarks(context_from_picture(picture)))
        return picture_checks.position_accuracy(picture, replaced)

    def picture_warnings(self, picture) -> str:
        """Why a picture is to be aimed in with care, empty when nothing says so."""
        found = []
        blurred = getattr(picture, "blur", None)
        if blurred:
            moved, turned = blurred
            why = []
            if (moved or 0.0) >= picture_checks.BLUR_MOVE_M:
                why.append(
                    self.tr(
                        "the vehicle moved {0:.0f} cm while the shutter was open"
                    ).format(moved * 100)
                )
            if (turned or 0.0) >= picture_checks.BLUR_ROTATION_PX:
                why.append(
                    self.tr(
                        "the camera turned while the shutter was open ({0:.0f} px)"
                    ).format(turned)
                )
            found.append(self.tr("Probably blurred: {0}.").format(", ".join(why)))
        video = getattr(getattr(picture, "calibration", None), "video", None)
        lens = self.lens_of(picture) if video is not None else None
        if lens is not None:
            reasons = {
                picture_checks.RATIO: self.tr("shape of the picture"),
                picture_checks.FIELD: self.tr("field of view setting"),
                picture_checks.STABILISATION: self.tr("stabilisation"),
            }
            why = picture_checks.video_mismatch(
                video,
                lens.name,
                lens.width / lens.height if lens.height else 0.0,
                isinstance(lens, Warp),
            )
            if why:
                found.append(
                    self.tr(
                        "The video of this picture does not fit the lens model: {0}."
                    ).format(", ".join(reasons[one] for one in why))
                )
        return " ".join(found)

    def show_picture_warnings(self) -> None:
        """Under the pictures: what they say against aiming in them."""
        texts = []
        if self.current_picture is not None:
            texts.append(self.picture_warnings(self.current_picture))
        count, keys = self.kept_in_use()
        if count:
            texts.append(
                self.tr(
                    "Tags the instance no longer has are taken from those kept with "
                    "the campaign, on {0} picture(s): {1}. “Follow the instance”, in "
                    "the Campaign tab, forgets them."
                ).format(count, ", ".join(keys))
            )
        other = self.second_view.picture
        if other is not None and not self.second_view.isHidden():
            text = self.picture_warnings(other)
            if text:
                texts.append(self.tr("Picture on the right: {0}").format(text))
        self.panel.set_picture_warning(" ".join(text for text in texts if text))

    def keep_tags(self, picture) -> None:
        """Remember the tags of a picture for its campaign, and give it back
        those its campaign keeps and the instance no longer has."""
        if picture is None or getattr(picture, "properties", None) is None:
            return
        context = context_from_picture(picture)
        code = campaign_code(context)
        if not code:
            return
        given = kept_tags.taken_back(picture)
        read = [one for one in kept_tags.pairs(picture.properties) if one not in given]
        if read:
            self._seen_tags.setdefault(code, {})[picture.get_id()] = read
        stored = self.campaign_record(context).get("tags_photos")
        kept_tags.restore(picture, kept_tags.loads(stored))
        if kept_tags.taken_back(picture):
            self._kept_pictures.setdefault(code, {})[picture.get_id()] = picture
        else:
            self._kept_pictures.get(code, {}).pop(picture.get_id(), None)

    def kept_in_use(self) -> tuple:
        """(number of pictures, keys) of the campaign on screen for which values
        kept with it stand in for tags the instance no longer has."""
        if self.current_picture is None:
            return 0, []
        code = campaign_code(context_from_picture(self.current_picture))
        pictures = self._kept_pictures.get(code, {}).values()
        keys = {key for one in pictures for key, _value in kept_tags.taken_back(one)}
        return len(pictures), sorted(keys)

    def forget_kept(self, identifier: str) -> None:
        """A picture was read again: nothing kept stands in for it any more."""
        for pictures in self._kept_pictures.values():
            pictures.pop(identifier, None)

    def follow_instance(self) -> None:
        """Forget the tags kept with the campaign on screen: from now on its
        pictures say what the instance says."""
        if self.current_picture is None:
            return
        context = context_from_picture(self.current_picture)
        code = campaign_code(context)
        if not code:
            return
        loaded = [self.current_picture, self.second_view.picture]
        loaded += [p for pictures in self.fix._pictures.values() for p in pictures]
        loaded += list(self._kept_pictures.pop(code, {}).values())
        for picture in loaded:
            if picture and campaign_code(context_from_picture(picture)) == code:
                kept_tags.follow_instance(picture)
        stored = kept_tags.loads(self.campaign_record(context).get("tags_photos"))
        removed = {
            picture: [key for key, _value in pairs] for picture, pairs in stored.items()
        }
        self.write_campaign(
            self.panel.target_layer(),
            context,
            {"removed_tags": removed},
            linked_only=False,
        )
        self._tag_heights.pop(code, None)
        self.apply_tilt()
        self.show_lens()
        self.show_position_accuracy()
        self.refresh_camera_height()
        self.refresh_overlay()
        self.show_picture_warnings()

    def tag_height(self, picture, campaign: str):
        """Camera height the tags give for a picture, else for its campaign."""
        height = getattr(getattr(picture, "calibration", None), "height", None)
        if not campaign:
            return height
        if height is not None:
            self._tag_heights[campaign] = height
        return self._tag_heights.get(campaign)

    def restore_calibrated_height(self) -> None:
        """Drop the typed height and go back to the measured one."""
        known = self.known_height(context_from_picture(self.current_picture))
        if known is not None and known.measured:
            self.panel.spin_camera_height.setValue(known.measured)

    def ask_about_campaign(self) -> None:
        """Ask to calibrate when the pictures on screen have no checked height."""
        unchecked = self.height_source in ("default", "inherited", "tag_unchecked")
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
                "<b>Campaign of {0} ({1}) not calibrated</b>: heights and distances "
                "are approximate. A pedestrian crossing or an object of known "
                "height calibrates it."
            ).format(current.day or campaign_code(current), current.author)
        )

    def postpone_calibration(self) -> None:
        self._postponed.add(self.campaign)
        self.ask_about_campaign()

    def height_is_checked(self) -> bool:
        """Whether the camera height comes from somewhere it can be trusted."""
        return self.height_source in ("calibrated", "recorded", "tag", "metadata")

    def show_height_status(self, current, found, origin: str) -> None:
        self.height_source = origin
        self.ask_about_campaign()
        known = ""
        if origin == "recorded" and self.campaign:
            text = (
                self.tr("Camera height {0:.2f} m calibrated for this campaign.")
                if found.method == "calibrated"
                else self.tr("Camera height {0:.2f} m entered for this campaign.")
            )
            known = "{0} <a href='redo'>{1}</a>".format(
                text.format(found.offset), self.tr("Redo")
            )
        self.panel.show_calibrated(known)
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
        elif origin == "tag":
            self.panel.set_height_status(
                self.tr("Read from the tags of the pictures."), "info"
            )
        elif origin == "tag_unchecked":
            self.panel.set_height_status(
                self.tr(
                    "Read from the tags of the pictures, which do not say it was "
                    "measured: check it, or calibrate."
                ),
                "warning",
            )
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
        if origin == "recorded":
            self._say_height_gap(found)

    def _say_height_gap(self, found) -> None:
        """A local height is kept, but the pictures announcing another one say so."""
        tag = self.tag_height(self.current_picture, self.campaign)
        if tag is None or abs(tag.meters - found.offset) < 0.01:
            return
        self.panel.set_height_status(
            self.tr(
                "Your value for this campaign, {0:.2f} m, is used. The tags of the "
                "pictures say {1:.2f} m."
            ).format(found.offset, tag.meters),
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
        self.fix.stop()
        self.close_form()
        if self.session.pending is not None:
            self.session.cancel_pending()
        self.calibrating = []
        self.measures_heights, self.measures_references = [], []
        self.calibration_context = None
        self.ask_about_campaign()
        self.show_calibration()
        self.refresh_overlay()

    def show_crossing(self) -> None:
        """Go to the next picture of the sequence where a crossing is annotated."""
        picture = self.current_picture
        sequence = getattr(picture, "sequence_id", "")
        if not sequence:
            return
        if sequence in self._crossings:
            self._open_crossing(sequence)
            return
        self.panel.set_message(self.tr("Looking for annotated crossings..."))
        self.map_tool.api_client.request_crossings(
            sequence, partial(self._on_crossings, sequence, picture.get_geom())
        )

    def _on_crossings(self, sequence: str, around: QgsPointXY, pictures) -> None:
        if pictures is None:  # the next click asks again
            self.panel.set_message(
                self.tr("The search for annotated crossings failed."), "warning"
            )
            return
        frame = LocalFrame(around)
        self._crossings[sequence] = sorted(
            pictures, key=lambda one: frame.distance(around, one.get_geom())
        )
        self._crossing_shown[sequence] = -1
        self._open_crossing(sequence)

    def _open_crossing(self, sequence: str) -> None:
        found = self._crossings[sequence]
        if not found:
            self.panel.set_message(
                self.tr(
                    "No crossing is annotated in this sequence: take any one you see."
                )
            )
            return
        index = (self._crossing_shown[sequence] + 1) % len(found)
        self._crossing_shown[sequence] = index
        picture = found[index]
        boxes = picture.properties.get("annotations") or []
        aimed = detections(picture, [one for one in boxes if is_crossing(one)])
        towards = (
            (aimed[0].sighting.azimuth, aimed[0].sighting.elevation)
            if aimed
            else (None, None)
        )
        self.map_tool.open_picture(picture.get_id(), *towards)
        self.panel.set_message(
            self.tr("Annotated crossing {0} of {1}.").format(index + 1, len(found))
        )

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
                self.tr(
                    "1/3: click the foot of the object, where it meets the ground."
                ),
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
                # a single measure has no spread: "± 0" would read as exact
                self.tr("Height kept: {0:.2f} m").format(height)
                if len(self.measures_heights) == 1
                else self.tr("Height kept: {0:.2f} m (± {1:.2f} m)").format(
                    height, spread
                )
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
            kind=self.reference_kind(),
        )
        self.write_campaign(self.panel.target_layer(), context, {})
        self.stop_calibration()
        self.panel.set_message(
            self.tr("Camera height set to {0:.2f} m.").format(height)
        )

    def reference_kind(self) -> str:
        """What most measures were taken on, in the terms of the contract."""
        stripes = self.measures_references.count(None)
        if 2 * stripes >= len(self.measures_references):
            return "bande_pietonne"
        return "objet_connu"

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

    def undo_aim(self) -> None:
        """Take back the aim just made: the one waiting, else the last added."""
        session = self.session
        if session.pending is None and session.state not in (
            SessionState.AWAIT_APEX,
            SessionState.AWAIT_REFINE,
        ):
            session.remove_last_aim()
        else:
            session.cancel_pending()

    def use_vertex_height(self) -> None:
        """Adopt the camera height deduced from the last two-aim vertex."""
        vertex = self.session.last_vertex
        height = vertex.camera_height if vertex is not None else self._known_height
        if height is not None:
            self.panel.spin_camera_height.setValue(height)

    def tilt_of(self, picture) -> tuple[float, float]:
        """(pitch, roll) to correct on a picture."""
        return self.campaign_flow.tilt_of(picture)

    def offset_of(self, picture) -> float:
        """Heading correction of the camera of a picture.

        The one of the panel for the campaign on screen; the second view may
        show another campaign, which has its own.
        """
        if heading_established(picture):
            return 0.0
        context = context_from_picture(picture)
        shown = context_from_picture(self.current_picture)
        if picture is None or campaign_code(context) == campaign_code(shown):
            return self.heading_offset
        library = self.calibration_library
        known = library.get(context)
        if known is None:
            stored = self.campaign_record(context).get("correction_cap_deg")
            if stored is not None:
                return float(stored)
            known = library.latest_for_rig(context)
        return known.offset if known else 0.0

    def campaign_record(self, context: CalibrationContext) -> dict:
        """What the GeoPackage of the target layer keeps of a campaign."""
        path = geopackage_of(self.panel.target_layer())
        code = campaign_code(context)
        if path is None or not code:
            return {}
        key = (str(path), code)
        if key not in self._records:
            self._records[key] = read_campaign(path, code) or {}
        return self._records[key]

    def _apply_heading(self) -> None:
        self.viewer.pano_widget.set_heading_offset(self.offset_of(self.current_picture))
        self.second_view.pano_widget.set_heading_offset(
            self.offset_of(self.second_view.picture)
        )

    def apply_tilt(self) -> None:
        """Give each view the camera of its picture: attitude, heading and lens."""
        self._apply_heading()
        for widget, picture in (
            (self.viewer.pano_widget, self.current_picture),
            (self.second_view.pano_widget, self.second_view.picture),
        ):
            widget.set_tilt(*self.tilt_of(picture))
            widget.set_lens(self.lens_of(picture))
        self.campaign_flow.refresh()

    def ignored_tags(self, picture) -> str:
        """Tags of a picture left aside, with the reason, empty when there is none."""
        if picture is None:
            return ""
        calibration = getattr(picture, "calibration", None)
        found = [
            (problem.key, self._tag_reason(problem))
            for problem in getattr(calibration, "problems", ())
        ]
        if self._flat(picture):
            for key, value in (
                (LENS_TAG, getattr(picture, "lens_tag", "")),
                (WARP_TAG, getattr(picture, "warp_tag", "")),
            ):
                reason = tag_problem(value, key == WARP_TAG)
                if reason:
                    found.append((key, reason))
        for key, reason in found:
            said = (campaign_code(context_from_picture(picture)), key, reason)
            if said not in self._reported:
                self._reported.add(said)
                self.log(
                    message=f"Tag {key} of picture {picture.get_id()} ignored: "
                    f"{reason}",
                    log_level=Qgis.MessageLevel.Warning,
                )
        if not found:
            return ""
        return self.tr("Tag ignored: {0}").format(
            " ; ".join(f"{key} ({reason})" for key, reason in dict.fromkeys(found))
        )

    def _tag_reason(self, problem) -> str:
        """Why a calibration tag was left aside, in words."""
        return {
            calibration_tags.TOO_LONG: self.tr("longer than 2048 characters"),
            calibration_tags.UNREADABLE: self.tr("unreadable"),
            calibration_tags.UNKNOWN_VERSION: self.tr("unknown version {0}"),
            calibration_tags.MISSING: self.tr("'{0}' is missing"),
            calibration_tags.OUT_OF_RANGE: self.tr("'{0}' is out of range"),
            calibration_tags.CONFLICT: self.tr("several different values"),
        }[problem.reason].format(problem.detail)

    def show_position_accuracy(self) -> None:
        """Say how well the shot on screen is positioned."""
        picture = self.current_picture
        value = None if picture is None else self.accuracy_of(picture)
        if picture is None:
            text = ""
        elif value is None:
            text = self.tr("not published: {0:.1f} m assumed").format(
                self.panel.position_accuracy()
            )
        elif picture.rtk_fix:
            text = self.tr("± {0:.2f} m (fixed RTK)").format(value)
        else:
            text = self.tr("± {0:.1f} m, published with the picture").format(value)
        fixed = self.fix.describe(picture)
        self.panel.set_position_status(
            ". ".join(
                part for part in (text, fixed, self.ignored_tags(picture)) if part
            )
        )
        offered = (
            picture is not None
            and bool(campaign_code(context_from_picture(picture)))
            and not getattr(picture, "rtk_fix", False)
        )
        self.panel.offer_fix(offered)
        self.panel.offer_campaign_fix(offered)
        self.campaign_flow.refresh()

    # ------------------------------------------------------------------
    # Lenses of flat pictures
    # ------------------------------------------------------------------

    @staticmethod
    def _flat(picture) -> bool:
        return picture is not None and not is_panoramic(
            picture.get_field_of_view() or 80
        )

    def _read_lenses(self) -> list:
        """The lens models known here; what is left aside is kept and logged."""
        problems: list = []
        lenses = all_lenses(problems)
        self.lens_problems = problems
        for problem in problems:
            self.log(
                message=f"Lens model left aside: {problem}",
                log_level=Qgis.MessageLevel.Warning,
            )
        return lenses

    def lenses_left_aside(self) -> str:
        """Lens files or cameras not offered, with the reason, empty when none."""
        if not self.lens_problems:
            return ""
        stretched = self.tr(
            "entry for stretched pictures, their correction is read from the picture"
        )
        return self.tr("Not in this list: {0}").format(
            " ; ".join(
                problem.replace(STRETCHED, stretched) for problem in self.lens_problems
            )
        )

    def _rig_setting(self, picture) -> str:
        """Under which name the last model of a camera is remembered."""
        rig = context_from_picture(picture).rig_key
        return f"rig:{rig}|{lens_ratio(picture)}"

    def _lens_choices(self) -> dict:
        try:
            choices = json.loads(PlgOptionsManager.get_plg_settings().lens_choices)
        except (TypeError, ValueError):
            return {}
        return choices if isinstance(choices, dict) else {}

    def lens_of(self, picture):
        """Lens model of a picture, None for a 360° one.

        See :func:`~panoramax2vector.logic.lens_choice.chosen_lens`: proposed
        objects are read with the same answer.
        """
        if not self._flat(picture):
            return None
        return chosen_lens(
            picture, self._lens_choices(), self.lenses, self._stored_lens(picture)
        )

    def _stored_lens(self, picture) -> str:
        """The choice of lens the GeoPackage keeps for the campaign of a picture."""
        record = self.campaign_record(context_from_picture(picture))
        return record.get("objectif_modele") or ""

    def lens_record_of(self, picture) -> str | None:
        """What the GeoPackage will keep of the choice made for a picture."""
        if not self._flat(picture):
            return None
        return lens_record(picture, self._lens_choices(), self.lens_of(picture))

    def lens_pending(self, picture) -> bool:
        """Whether a recognised model waits for the operator's answer."""
        return self.lens_unanswered(picture) and self.lens_recognised(picture)

    def lens_unanswered(self, picture) -> bool:
        """Whether nothing says yet which lens took these pictures."""
        if (
            not self._flat(picture)
            or getattr(picture, "stretched", False)
            or from_tag(getattr(picture, "lens_tag", ""))
        ):
            return False
        choice = self._lens_choices().get(lens_setting(picture))
        if choice is None:
            return not recorded_lens(self._stored_lens(picture), picture)[0]
        if declared_stretched(choice):
            return False
        # the chosen model has been removed since
        return bool(choice) and not any(item.key == choice for item in self.lenses)

    def lens_recognised(self, picture) -> bool:
        """Whether a model was made for the camera and shape of a picture."""
        if getattr(picture, "stretched", False):
            return from_warp_tag(getattr(picture, "warp_tag", "")) is not None
        sensor = picture.sensor or (0, 0)
        camera = picture.get_camera_model()
        return any(item.fits(camera, *sensor) for item in self._plain_lenses())

    def _plain_lenses(self) -> list:
        """Models of pictures which are not stretched: a warp is never proposed,
        nothing in such a picture says it was stretched."""
        return [item for item in self.lenses if not isinstance(item, Warp)]

    def lens_label(self, picture) -> str | None:
        """What objects and campaigns keep of the lens, None for a 360° picture."""
        if not self._flat(picture):
            return None
        lens = self.lens_of(picture)
        if lens:
            return lens.name
        choice = self._lens_choices().get(lens_setting(picture)) or ""
        if declared_stretched(choice):
            return self.tr("Stretched picture, not corrected")
        if getattr(picture, "stretched", False) and not self.lens_recognised(picture):
            return self.tr("Stretched picture, not corrected")
        if self.lens_recognised(picture):
            return self.tr("No correction (ideal lens)")
        return self.tr("No lens model recognised")

    def lens_candidates(self, picture) -> list:
        """Models made for the camera and shape of a picture, likeliest first."""
        sensor = picture.sensor or (0, 0)
        camera = picture.get_camera_model()
        before = self._lens_choices().get(self._rig_setting(picture))
        recorded = self.campaign_record(context_from_picture(picture)).get("objectif")
        # the sort is stable: imported models stay ahead of the bundled ones
        return sorted(
            (item for item in self._plain_lenses() if item.fits(camera, *sensor)),
            key=lambda item: (
                item.name != recorded,
                item.key != before,
                (item.width, item.height) != tuple(sensor),
            ),
        )

    def picture_optics(self, picture) -> str:
        """What a picture says of its camera, for the operator to judge a model."""
        camera = picture.get_camera_model()
        maker = getattr(picture, "manufacturer", "")
        if maker and not camera.lower().startswith(maker.lower()):
            camera = f"{maker} {camera}".strip()
        parts = [camera or self.tr("unknown camera")]
        sensor = picture.sensor
        if sensor:
            parts.append(f"{sensor[0]} × {sensor[1]} px")
        focal = getattr(picture, "focal_length", None)
        if focal:
            parts.append(f"{focal:g} mm")
        equivalent = getattr(picture, "focal_35mm", None)
        if equivalent:
            parts.append(self.tr("{0} mm in 35 mm terms").format(f"{equivalent:g}"))
        zoom = getattr(picture, "digital_zoom", None)
        if zoom and zoom > 1.01:
            parts.append(
                self.tr("digital zoom {0}: a lens model does not apply").format(
                    f"{zoom:.2g}"
                )
            )
        return ", ".join(parts)

    def ask_about_lens(self, picture=None) -> None:
        """Ask to confirm the lens of flat pictures of a campaign without model."""
        picture = picture or self.current_picture
        if not (self.enabled and self.lens_unanswered(picture)):
            self._lens_asked = None
            self.panel.ask_lens("")
            return
        self._lens_asked = picture
        context = context_from_picture(picture)
        candidates = self.lens_candidates(picture)
        optics = html.escape(self.picture_optics(picture))
        if candidates:
            text = self.tr(
                "<b>Lens of the campaign of {0}</b> ({1}): {2}.<br>Recognised: "
                "<b>{3}</b>. Is it right? Otherwise choose on the 'Lens' line."
            ).format(
                context.day,
                html.escape(context.author),
                optics,
                html.escape(candidates[0].name),
            )
        else:
            text = self.tr(
                "<b>Lens not recognised</b> ({0}).<br>Distortion is not corrected; "
                "you can go on."
            ).format(optics)
        self.panel.ask_lens(text, candidates[0].key if candidates else None)

    def show_lens(self) -> None:
        """List the models which may apply to the picture on screen."""
        picture = self.current_picture
        if not self._flat(picture):
            self.panel.set_lenses(None)
            self.ask_about_lens()
            return
        sensor = picture.sensor or (0, 0)
        camera = picture.get_camera_model()
        lens = self.lens_of(picture)
        if getattr(picture, "stretched", False):
            warp = from_warp_tag(getattr(picture, "warp_tag", ""))
            text = self.tr("From the picture: {0}")
            items = [(LENS_TAG, text.format(warp.name))] if warp else []
            items += [
                (item.key, item.name)
                for item in self.lenses
                if isinstance(item, Warp) and fits_picture(item, camera, *sensor)
            ]
            current = "" if lens is None else LENS_TAG
            if lens is not None and lens != warp:
                current = lens.key
            self.panel.set_lenses(items, current, aside=self.lenses_left_aside())
            self.ask_about_lens()
            return
        ordered = sorted(
            self.lenses,
            key=lambda lens: (
                not fits_picture(lens, camera, *sensor),
                lens.name.lower(),
            ),
        )
        items = [(item.key, item.name) for item in ordered]
        own = from_tag(getattr(picture, "lens_tag", ""))
        if own:
            items.insert(
                0, (LENS_TAG, self.tr("From the picture: {0}").format(own.name))
            )
        if lens and lens.key not in [key for key, _name in items]:
            items.append((lens.key, lens.name))  # only the GeoPackage knows it
        self.panel.set_lenses(
            items,
            lens.key if lens else "",
            self.lens_pending(picture),
            self.lenses_left_aside(),
        )

        self.ask_about_lens()

    def choose_lens(self, key: str, picture=None) -> None:
        """Remember the model of the campaign of a picture and apply it."""
        picture = picture or self.current_picture
        if not self._flat(picture):
            return
        choices = self._lens_choices()
        choices[lens_setting(picture)] = key
        if key != LENS_TAG and not declared_stretched(key):
            choices[self._rig_setting(picture)] = key
        PlgOptionsManager.set_value_from_key("lens_choices", json.dumps(choices))
        self.apply_tilt()
        self.show_lens()
        self.refresh_overlay()
        self.write_campaign(
            self.panel.target_layer(),
            context_from_picture(picture),
            {
                "lens": self.lens_label(picture),
                "lens_model": self.lens_record_of(picture),
            },
        )

    def confirm_lens(self, key: str) -> None:
        """Answer to the question about new pictures."""
        picture = self._lens_asked
        if picture is None:
            return
        self.choose_lens(key, picture)
        self.panel.set_message(self.tr("Lens of the campaign noted: you can aim."))

    def ask_lens_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self.panel,
            self.tr("Import a lens model"),
            "",
            self.tr("Lens model") + " (*.json)",
        )
        if path:
            self.add_lens(path)

    def add_lens(self, path: str) -> bool:
        """Import a lens model and use it for the picture on screen."""
        try:
            results, _ = run_algorithm("import_lens", {"INPUT": path})
        except QgsProcessingException as error:
            self.panel.set_message(str(error), "warning")
            return False
        self.lenses = self._read_lenses()
        # of the cameras of the file, the one made for the picture asked about
        imported = load_lenses(results["OUTPUT"])
        picture = self._lens_asked or self.current_picture
        sensor = (picture.sensor if picture else None) or (0, 0)
        camera = picture.get_camera_model() if picture else ""
        used = next(
            (lens for lens in imported if fits_picture(lens, camera, *sensor)),
            imported[0],
        )
        self.choose_lens(used.key, picture)
        self.show_lens()
        self.panel.set_message(
            self.tr("Lens model added: {0}.").format(results["NAME"])
        )
        return True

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
            "&field=azimuth:double&field=elevation:double&field=tilt_known:boolean"
            "&field=position_accuracy:double",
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
                    sighting.position_accuracy,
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
        pending, self._pending_survey = self._pending_survey, None
        if pending and self.enabled:  # now it is known where the survey is
            self.apply_survey(*pending)
        self.drop_suggested_view()
        self.keep_tags(self.current_picture)
        self.apply_tilt()
        self.show_lens()
        self.show_position_accuracy()
        self.refresh_camera_height()
        self.refresh_calibration_status()
        self.update_pair()
        self.fix.picture_shown()
        self.refresh_overlay()
        self.turn_to_work(self.viewer.pano_widget, self.current_picture)
        self.turn_to_work(self.second_view.pano_widget, self.second_view.picture)
        self.fix.turn_view()  # the landmark chosen wins over the work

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
        # an object boxed in the pictures is checked in two which show it
        other = self.found.companion(current.get_id(), next_id)
        wanted = other or next_id
        shown = self.second_view.picture
        if wanted and wanted == self._neighbour_id:
            if shown is None or shown.get_id() == wanted:
                return  # already there, or on its way
        self.second_view.clear()
        self.viewer.set_second_view_visible(True)
        self._neighbour_id = wanted
        if not wanted:
            self.second_view.set_title(self.tr("Last picture of the sequence."))
            return
        self.second_view.set_title(self.tr("Loading the next picture..."))
        if wanted != next_id:  # it may belong to another sequence
            self.map_tool.request_picture_by_id(
                wanted, partial(self.on_neighbour_loaded, wanted)
            )
            return
        self.map_tool.request_neighbour(
            next_id,
            current.get_sequence_id(),
            partial(self.on_neighbour_loaded, next_id),
        )

    def object_pictures(self) -> list:
        """Pictures of the object looked at which the main view does not show.

        They may come from several passes, out of reach of the arrows.
        """
        current = self.current_picture
        if not (self.enabled and current is not None and self.panel.pair_view()):
            return []
        if self.pinned:
            return []
        if self.form is not None and self.session.vertices:
            names = [s.picture_id for s in self.session.last_vertex.sightings]
        else:
            names = self.found.pictures()
        return [name for name in dict.fromkeys(names) if name != current.get_id()]

    def step_object_picture(self, step: int) -> None:
        """Show another picture of the object beside the main one.

        Neither the main view nor the object being described move.
        """
        others = self.object_pictures()
        if not others:
            return
        if self._neighbour_id in others:
            wanted = others[(others.index(self._neighbour_id) + step) % len(others)]
        else:
            wanted = others[0]
        self.second_view.clear()
        self.viewer.set_second_view_visible(True)
        self._neighbour_id = wanted
        self.second_view.set_title(self.tr("Loading the next picture..."))
        self.map_tool.request_picture_by_id(
            wanted, partial(self.on_neighbour_loaded, wanted)
        )

    def show_object_pictures(self) -> None:
        """Say under the second view which pictures of the object it can show."""
        others = self.object_pictures()
        shown = self.second_view.picture
        position = 0
        if shown is not None and shown.get_id() in others:
            position = others.index(shown.get_id()) + 1
        self.second_view.set_object_pictures(position, len(others))

    def on_neighbour_loaded(self, picture_id: str, picture, pixmap) -> None:
        """Show the next picture, unless the user has moved on meanwhile."""
        if picture_id != self._neighbour_id or self.pinned or not self.enabled:
            return
        if picture is None:
            self._neighbour_id = None
            self.second_view.set_title(self.tr("The next picture could not be loaded."))
            return
        current = self.current_picture
        next_id = getattr(current, "get_next", lambda: None)()
        self.second_view.show_neighbour(
            picture,
            pixmap,
            picture.get_field_of_view(),
            self.map_tool.heading_of(picture),
            of_object=picture_id != next_id,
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
        aim = self.found.aim_in(picture.get_id())
        if aim is not None:  # turned to the object, wherever the main view looks
            self.second_view.pano_widget.center_on_direction(aim.azimuth, aim.elevation)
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
                        or expected_direction(
                            pending, self.fix.position_of(picture)[0], height
                        )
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
        east, north = LocalFrame(self.fix.position_of(picture)[0]).to_enu(
            self.session.refined_vertex.point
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
        self._apply_heading()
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
        stored = inherited = None
        if recorded is None:
            stored = self.campaign_record(current).get("correction_cap_deg")
            if stored is None:
                inherited = self.calibration_library.latest_for_rig(current)

        if current.is_defined and current.key != self.calibration_key:
            # another session: adopt its own value, the latest of that rig, or none
            self.calibration_key = current.key
            source = recorded or inherited
            kept = source.offset if source else 0.0
            self.set_heading_offset(kept if stored is None else float(stored))

        offset = self.heading_offset

        if heading_established(self.current_picture):
            self.panel.set_calibration_status(
                self.tr(
                    "The heading of this picture was set before it was sent: "
                    "no correction is added."
                ),
                "info",
            )
            return

        if recorded is not None:
            self.panel.set_calibration_status(
                self.tr(
                    "Correction of {0:+.1f}° measured on this very session "
                    "({1}, {2}): verified."
                ).format(offset, recorded.rig_label, recorded.day),
                "info",
            )
            return

        if stored is not None:
            self.panel.set_calibration_status(
                self.tr(
                    "Correction of {0:+.1f}° kept in the GeoPackage for this campaign."
                ).format(offset),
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
        self.by_sight, self.chosen = False, None
        self.session.single_point = self.is_single_point(layer)
        self.session.start()
        # the instruction is above the pictures: repeat it only without any
        self.panel.set_message(
            (
                ""
                if self.current_picture is not None
                else self.tr("Click on the map to display a picture, then aim.")
            ),
            "info",
        )

    # -- by sight: aim first, say what it is afterwards --------------------

    def vector_layers(self) -> list:
        """The spatial layers of the project, in the order QGIS lists them."""
        root = QgsProject.instance().layerTreeRoot()
        return [
            node.layer()
            for node in root.findLayers()
            if isinstance(node.layer(), QgsVectorLayer) and node.layer().isSpatial()
        ]

    def capture_layers(self) -> list:
        """The layers which receive the captured objects."""
        return [layer for layer in self.vector_layers() if is_target(layer)]

    def survey_models(self) -> list:
        """The models of the layers surveyed, by priority."""
        return self._read_once(
            "models",
            lambda: active_models(
                self.capture_layers(),
                available_models(),
                self.survey_keys(),
                self.survey_order(),
            ),
        )

    def _read_once(self, name: str, read):
        """A value kept while the panel is being written, read again after."""
        if self._reading is None:
            return read()
        if name not in self._reading:
            self._reading[name] = read()
        return self._reading[name]

    def capture_kinds(self) -> list:
        return self._read_once(
            "kinds",
            lambda: attributed_kinds(self.capture_layers(), self.survey_models()),
        )

    def start_by_sight(self) -> None:
        """A new object, of a kind not said yet."""
        self.apply_settings()
        self.drop_suggested_view()
        self.by_sight, self.chosen = True, None
        self.found.release()
        self.session.single_point = False
        self.session.start()
        self.panel.set_message("", "info")

    def show_kinds(self) -> None:
        """Put the question once something is located, until it is answered."""
        if not self.by_sight and not self.session.is_active:
            count = 0
        else:
            count = len(self.session.vertices)
        asking = (
            self.by_sight
            and self.chosen is None
            and self.form is None
            and self.calibrating is None
            and self.session.state is not SessionState.AWAIT_APEX
        )
        self.panel.chooser.set_type_layers(
            [
                (layer.id(), layer.name())
                for layer in self.capture_layers()
                if type_field(layer) >= 0
            ]
        )
        models = self.survey_models() if asking and count else []
        self.panel.show_kinds(
            self.capture_kinds() if asking and count else [],
            self.recent_kinds(),
            count if asking else 0,
            [(item.key, item.name, item.colour) for item in models],
        )

    def recent_kinds(self) -> list:
        text = PlgOptionsManager.get_value_from_key("recent_kinds", "", str)
        return list(read_memory(text).get("keys", []))

    def choose_kind(self, kind) -> None:
        """The object is of this kind: its layer takes it from here."""
        layer = QgsProject.instance().mapLayer(kind.layer_id)
        if layer is None or not self.session.vertices:
            return
        if not layer.isEditable() and not layer.startEditing():
            self.panel.set_message(
                self.tr("The target layer could not be switched to edit mode."),
                "error",
            )
            return
        keys = [kind.key] + [k for k in self.recent_kinds() if k != kind.key]
        PlgOptionsManager.set_value_from_key(
            "recent_kinds", json.dumps({"keys": keys[:8]})
        )
        self.chosen = kind
        self.panel.select_layer(layer)
        if kind.vertices == 1:
            self.session.cancel_pending()  # a point has no next vertex
            self.session.single_point = True
            # already located: its top is still to be clicked
            self.session.measure_height = self.wants_top()
            if not (self.session.measure_height and self.session.ask_top()):
                self.finish_feature()
        else:
            self.panel.set_message(
                self.tr("{0}: aim at the next point, then 'Finish'.").format(
                    kind.label
                ),
                "info",
            )
            self.refresh()

    def prepare_kind(self, kind) -> None:
        """A kind said before the first aim: a line or a surface to be traced."""
        layer = QgsProject.instance().mapLayer(kind.layer_id)
        if layer is None or not (layer.isEditable() or layer.startEditing()):
            self.panel.set_message(
                self.tr("The target layer could not be switched to edit mode."),
                "error",
            )
            return
        self.chosen = kind
        self.panel.select_layer(layer)
        if kind.vertices > 1:
            text = self.tr("{0}: aim at each point, then 'Finish'.")
        elif self.top_expected(kind):
            text = self.tr("{0}: click its foot on the ground, then its top.")
        else:
            text = self.tr("{0}: click its foot on the ground.")
        self.panel.set_message(text.format(kind.label), "info")
        self.refresh()

    def forget_kind(self) -> None:
        """Back to the list, keeping the vertices."""
        self.chosen = None
        self.session.single_point = False
        self.panel.set_message("", "info")
        self.refresh()

    def create_type(self, label: str, layer_id: str) -> None:
        """A kind asked for in the chooser."""
        layer = QgsProject.instance().mapLayer(layer_id)
        if layer is None:
            return
        self.panel.chooser.close_form()
        self.add_new_type(layer, label)

    def add_new_type(self, layer, label: str) -> None:
        """A kind the lists lack, then taken for the object at hand."""
        index = type_field(layer)
        value = add_value(layer, index, label)
        kind = next(kind for kind in kinds_of([layer]) if kind.value == value)
        if kind.fits(len(self.session.vertices)) and self.session.vertices:
            self.choose_kind(kind)
        else:
            self.show_kinds()

    def create_layer(self, title: str, geometry: str) -> None:
        """A layer asked for in the chooser, which says why it cannot be."""
        self.panel.set_message("", "info")
        if self.add_new_layer(title, geometry) is None:
            self.panel.chooser.fail(
                self.panel.lbl_state.text()
                or self.tr("This layer could not be created.")
            )
        else:
            self.panel.chooser.close_form()

    def add_new_layer(self, title: str, geometry: str):
        """A layer the model lacks, beside the others in their GeoPackage."""
        model_layer = next(
            (layer for layer in self.capture_layers() if table_of(layer)), None
        )
        if model_layer is None:
            return None
        path = table_of(model_layer)[0]
        table = table_name(title, {name for name, _source in tables_in(path)})
        content = {
            "name": title,
            "layers": [
                {
                    "table": table,
                    "title": title,
                    "geometry": geometry,
                    "fields": [
                        {
                            "name": "type",
                            "type": "string",
                            "label": "Type",
                            "values": [title],
                        },
                        {
                            "name": "etat",
                            "type": "string",
                            "label": "État",
                            "values": ["neuf", "bon", "moyen", "dégradé"],
                        },
                        {
                            "name": "observation",
                            "type": "string",
                            "label": "Observation",
                        },
                    ],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as folder:
            model_file = Path(folder) / f"{table}.json"
            model_file.write_text(json.dumps(content), encoding="utf-8")
            try:
                run_algorithm(
                    "create_layers",
                    {
                        "MODEL_FILE": str(model_file),
                        "CRS": model_layer.crs(),
                        "OUTPUT": path,
                    },
                )
            except (ModelError, QgsProcessingException) as error:
                self.panel.set_message(str(error), "error")
                return None
        layer = QgsVectorLayer(f"{path}|layername={table}", title, "ogr")
        project = QgsProject.instance()
        set_target(layer, True)
        project.addMapLayer(layer, False)
        # of no model: in a group which says it is the user's
        self.group_of(self.tr("My layers")).addLayer(layer)
        kind = kinds_of([layer])[0]
        if kind.fits(len(self.session.vertices)) and self.session.vertices:
            self.choose_kind(kind)
        else:
            self.show_kinds()
        return layer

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
        self.fix.stop()
        self.stop_calibration()
        self.close_form()
        self.by_sight, self.chosen = False, None
        self.found.release()
        self.session.abort()
        self.unpin()
        if self.enabled and self.current_picture is not None:
            text = ""
        elif self.capture_kinds():
            text = self.tr("Display a picture, then aim at an object.")
        elif self.panel.target_layer() is None:
            text = ""  # no "New object" button: the panel offers to get layers
        else:
            text = self.tr("Click on 'New object' to start a capture.")
        self.panel.set_message(text, "info")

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
        if name == "cancel" and self.campaign_flow.measuring:
            self.campaign_flow.undo()
            return
        button().click()  # a disabled button ignores it

    def on_session_message(self, text: str, is_error: bool) -> None:
        if not is_error and self.session.state is SessionState.AWAIT_SECOND:
            text = ""  # said above the pictures already
        self.panel.set_message(text, "error" if is_error else "info")

    def on_aimed_main(self, azimuth: float, elevation: float) -> None:
        """A click in the main viewer."""
        seen = self.viewer.pano_widget.aimed_pixel
        self.handle_aim(azimuth, elevation, self.current_picture, seen)

    def on_aimed_pinned(self, azimuth: float, elevation: float) -> None:
        """A click in the pinned view."""
        seen = self.second_view.pano_widget.aimed_pixel
        self.handle_aim(azimuth, elevation, self.second_view.picture, seen)

    def _can_aim(self, picture) -> bool:
        """Whether a click on this picture can be an aim; say why when not."""
        if self.panel.tab() in ("models", "settings"):
            self.panel.show_tab("capture")  # an aim brings the capture back
        if self.panel.survey_open() and self.capture_kinds():
            self.panel.survey.fail(self.tr("Press 'Start' before aiming."))
            return False
        if picture is None:
            reason = self.tr(
                "No picture is displayed yet. Click on the map to open one, "
                "then aim at the object."
            )
        elif (
            not self.session.is_active
            and self.calibrating is None
            and not self.fix.active
            and not self.capture_kinds()
        ):
            if self.panel.target_layer() is None:
                reason = self.tr(
                    "Nothing receives objects yet: "
                    "<a href='survey'>choose what you survey</a>."
                )
            else:
                reason = self.tr("Click on 'New object' before aiming at the picture.")
        elif self.lens_pending(picture):
            # a recognised model is to be confirmed first
            self.ask_about_lens(picture)
            reason = self.tr(
                "First say which lens took these pictures (question above): "
                "the aim depends on it."
            )
        else:
            return True
        self.panel.set_message(reason, "warning")
        return False

    def handle_aim(self, azimuth: float, elevation: float, picture, seen=None) -> None:
        """Turn a click into a sighting, or explain why it cannot be one.

        :param seen: the pixel clicked, kept to compute the aim again later
        """
        if not self.enabled:
            return
        if self.campaign_flow.measuring:  # this click traces a vertical
            self.campaign_flow.aim(picture, seen)
            return
        if self.calibrating is None and self.form is not None:
            if not self.measuring_top and not self.checking:
                return
        if self._reading_terrain:
            self.panel.set_message(
                self.tr("Still reading the terrain altitude, click again in a moment."),
                "warning",
            )
            return
        # never fail silently: a click that does nothing is impossible to debug
        if not self._can_aim(picture):
            return
        self.log(
            message=(
                f"Aim in {picture.get_id()[:8]}: azimuth {azimuth:.1f} deg, "
                f"elevation {elevation:.1f} deg, picture heading "
                f"{getattr(picture, 'heading', None)}, "
                f"correction {self.offset_of(picture):+.1f}"
            ),
            log_level=Qgis.MessageLevel.Info,
        )
        where, shift = self.fix.position_of(picture)
        height, height_origin = self.height_of(picture)
        context = context_from_picture(picture)
        offset = self.offset_of(picture)
        lens = self.lens_label(picture)
        measured = self.campaign_flow.source_of(picture)
        sighting = Sighting(
            camera_height=height,
            campaign=campaign_code(context),
            camera=context.camera_model,
            heading_offset=offset,
            lens=lens or "",
            pixel=seen
            and replace(
                seen,
                attitude_source=measured
                or attitude_source(picture, seen.pitch, seen.roll),
            ),
            model=model_of(self.lens_of(picture)) if self._flat(picture) else None,
            picture_id=picture.get_id(),
            origin=where,
            shift=shift,
            tag_shift=position_fix.tag_shift(picture),
            azimuth=azimuth,
            elevation=elevation,
            picture_date=self.picture_date(picture),
            tilt_known=bool(measured)
            or bool(getattr(picture, "has_tilt", lambda: False)()),
            position_accuracy=self.accuracy_of(picture),
            tilt_accuracy=None if measured else declared_tilt_accuracy(picture),
            height_accuracy=self.height_accuracy_of(picture, height),
            time=position_fix.shot_time(picture),
            rtk=bool(getattr(picture, "rtk_fix", False)),
        )
        self._aimed[sighting.picture_id] = {
            "context": context,
            "lens": lens,
            "lens_model": self.lens_record_of(picture),
            "picture": shot_row(
                picture,
                self.tilt_of(picture),
                position_fix.tag_shift(picture),
                measured,
            ),
            "shot": str(
                getattr(picture, "date_local", None)
                or getattr(picture, "date", "")
                or ""
            )
            or self.picture_date(picture),
            "instance": str(getattr(picture, "instance_name", "") or ""),
            "license": str(getattr(picture, "license_name", "") or ""),
            "height": round(height, 2),
            "origin": height_origin,
        }
        if not (
            self.session.is_active or self.fix.active or self.calibrating is not None
        ):
            # with an annotation on screen, the click is on that object
            if not (self.panel.mode == "found" and self.found.begin()):
                self.start_by_sight()
        self._once_terrain_known(
            self._terrain_needs(sighting), lambda: self._take_aim(sighting, picture)
        )

    # -- terrain, asked for in the background --------------------------------

    def _terrain_needs(self, sighting: Sighting) -> list:
        """What an aim will ask of the terrain, as calls taking a terrain."""
        vertex = self.session.refined_vertex
        if self.calibrating is not None:
            others = list(self.calibrating)
        elif self.fix.active:
            others = [self.fix.first] if self.fix.first else []
        elif self.form is not None:
            others = list(vertex.sightings) if self.checking and vertex else []
        elif self.session.state is SessionState.AWAIT_SECOND:
            others = [self.session.pending]
        elif self.session.state is SessionState.AWAIT_REFINE and vertex:
            others = list(vertex.sightings)
        elif self.session.single_point and vertex:  # one more aim on the point
            others = list(vertex.sightings)
        else:
            others = []
        height = self.session.camera_height

        def solve(sightings):
            return lambda terrain: locate(
                sightings,
                self.session.angular_accuracy,
                self.session.position_accuracy,
                height,
                terrain,
            )

        calls = [solve([sighting])]
        if others:
            calls.append(solve(others + [sighting]))
        # the mark showing where to aim next
        calls.append(lambda terrain: ground_point(sighting, height, terrain))
        shown = (self.current_picture, self.second_view.picture)
        below = [self.fix.position_of(p)[0] for p in shown if p is not None]
        calls.extend(lambda terrain, p=p: terrain([p]) for p in below)
        return calls

    def _missing_terrain(self, calls: list) -> list:
        """Points these calls would have to wait for."""
        client = self.altimetry
        if not self.panel.use_terrain() or not isinstance(client, AltimetryClient):
            return []
        raster, missing = self.panel.dem_layer(), []

        def probe(points: list) -> tuple[list, str]:
            if raster is None and not client.has(points):
                missing.extend(points)
                return [0.0] * len(points), ""
            return self.ground_elevations(points)

        for call in calls:
            call(probe)
        return missing

    def _once_terrain_known(self, calls: list, action, rounds: int = 3) -> None:
        """Run an action once the altitudes it needs have been read.

        They are read by a Processing algorithm in the background, then the
        action runs without waiting. A position computed from them may ask for
        one more point, hence the rounds.
        """
        missing = self._missing_terrain(calls) if rounds else []
        if not missing:
            action()
            return
        layer = QgsVectorLayer("Point?crs=EPSG:4326", "terrain", "memory")
        features = []
        for point in missing:
            feature = QgsFeature()
            feature.setGeometry(QgsGeometry.fromPointXY(point))
            features.append(feature)
        layer.dataProvider().addFeatures(features)
        before = self._capture_state()
        self._reading_terrain = True
        self.panel.set_message(self.tr("Reading the terrain altitude..."))

        def read(succeeded: bool, _results: dict, _context) -> None:
            self._reading_terrain = False
            if self._closed or before != self._capture_state():
                return  # cancelled meanwhile: the click belongs to what was
            self.panel.set_message("")
            self._once_terrain_known(calls, action, rounds - 1 if succeeded else 0)

        start_algorithm(
            "terrain_altitude",
            {"INPUT": layer, "OUTPUT": "TEMPORARY_OUTPUT"},
            read,
        )

    def _read_quietly(self, point: QgsPointXY) -> None:
        """Read one altitude for the marks, without a word nor a wait."""
        asked = (round(point.x(), 7), round(point.y(), 7))
        if asked in self._heights_asked:
            return
        self._heights_asked.add(asked)
        layer = QgsVectorLayer("Point?crs=EPSG:4326", "terrain", "memory")
        feature = QgsFeature()
        feature.setGeometry(QgsGeometry.fromPointXY(point))
        layer.dataProvider().addFeatures([feature])

        def read(succeeded: bool, _results: dict, _context) -> None:
            self._heights_asked.discard(asked)
            if succeeded and self.enabled and not self._closed:
                self.refresh_overlay()

        start_algorithm(
            "terrain_altitude",
            {"INPUT": layer, "OUTPUT": "TEMPORARY_OUTPUT"},
            read,
        )

    @property
    def busy(self) -> bool:
        """Whether something is still being read in the background."""
        return bool(
            self._reading_terrain
            or self._addresses_waited
            or self._heights_asked
            or self.fix.busy
        )

    def _capture_state(self) -> tuple:
        return (
            self.enabled,
            self.session.state,
            len(self.session.vertices),
            id(self.session.pending),
            id(self.form),
            self.fix.active,
            self.calibrating is None,
        )

    def _take_aim(self, sighting: Sighting, picture) -> None:
        """Give an aim to whatever was waiting for it."""
        if self.calibrating is not None:
            self.calibration_aim(sighting)
            return
        if self.fix.active:
            self.fix.aim(sighting, picture)
            return
        if self.form is not None:
            if self.checking:
                self.check_aim(sighting)
            else:
                self.measure_top(sighting)
            return
        if self.session.single_aim:
            self.remind_height()
        self.session.measure_height = self.wants_top()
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

    def check_campaigns(self, vertex) -> None:
        """Warn when an object mixes campaigns: their GNSS do not agree."""
        keys = {
            self._aimed[sighting.picture_id]["context"].key
            for one in [*self.session.vertices, vertex]
            for sighting in one.sightings
            if sighting.picture_id in self._aimed
        }
        if len(keys) < 2:
            return
        text = self._mixed_warning()
        vertex.notes.append(text)
        self.panel.set_message(text, "warning")

    def _mixed_warning(self) -> str:
        return self.tr(
            "These aims come from two campaigns: each is computed with the settings "
            "of its own camera, which is noted with the object. Their GPS may differ "
            "by several metres: better aim twice in the same one."
        )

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
                "A few clicks calibrate it: 'Calibrate the height', or the campaign settings."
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

    def top_expected(self, kind=None) -> bool:
        """Whether an object of this kind, or of the one chosen, gets a height."""
        if not self.panel.measure_height():
            return False
        kind = kind or self.chosen
        if kind is None:
            layer = self.panel.target_layer()
        else:
            layer = QgsProject.instance().mapLayer(kind.layer_id)
        if layer is None:
            return True
        return stands(layer, kind.label if kind else "", self.survey_models())

    def wants_top(self) -> bool:
        """Whether the point being captured is measured at its top too."""
        if self.undecided or not self.top_expected():
            return False
        # a line or a surface takes its height once it is finished
        return self.session.single_point or self.panel.height_everywhere()

    def wants_third_aim(self) -> bool:
        """Whether the point just located by two aims is to be checked."""
        vertex = self.session.last_vertex
        return (
            self.panel.chk_third.isChecked()
            and not self.session.single_aim
            and self.session.state
            in (SessionState.AWAIT_FIRST, SessionState.AWAIT_APEX)
            and vertex is not None
            and len(vertex.sightings) == 2
            and not vertex.checks
        )

    @property
    def undecided(self) -> bool:
        """An object located by sight, not yet said what it is."""
        return self.by_sight and self.chosen is None

    def ready_to_describe(self) -> bool:
        """Whether a point is complete and trustworthy enough to open its form."""
        return (
            self.form is None
            and not self.undecided  # no layer has a claim on it yet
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
        if self.undecided:
            return

        try:
            geometry = self.build_geometry(layer)
        except ValueError as error:
            if self.session.shape:  # the corners stay, to be closed otherwise
                self.session.open_shape()
                self.refresh()
            self.panel.set_message(str(error), "error")
            return

        ensure_capture_fields(layer)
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

    # -- corners which cannot be aimed at twice, or at all -----------------

    def ground_pending(self) -> None:
        """The point waiting for its second aim is seen from this picture only."""
        if not self.session.ground_pending():
            return
        if self.ready_to_describe():
            self.finish_feature()
        else:
            self.remind_height()

    def close_shape(self, shape: str) -> None:
        """Three corners of a quadrilateral: deduce the fourth and describe it."""
        height = self.session.camera_height
        # a picture showing all three places them alone: the altitudes first
        calls = [
            lambda terrain, sighting=sighting: locate(
                [sighting],
                self.session.angular_accuracy,
                self.session.position_accuracy,
                height,
                terrain,
            )
            for vertex in self.session.vertices
            for sighting in vertex.sightings
        ]

        def close() -> None:
            if self.session.close_shape(shape):
                self.finish_feature()

        self._once_terrain_known(calls, close)

    def completed(self, geometry, crs, shape: str) -> QgsGeometry:
        """A triangle closed into a quadrilateral, by the Processing algorithm.

        :raises ValueError: when the three corners are on a line
        """
        surface = QgsVectorLayer(
            QgsWkbTypes.displayString(geometry.wkbType()), "surface", "memory"
        )
        surface.setCrs(crs)
        feature = QgsFeature()
        feature.setGeometry(geometry)
        surface.dataProvider().addFeatures([feature])
        results, context = run_algorithm(
            "complete_surfaces",
            {
                "INPUT": surface,
                "SHAPE": shapes.SHAPES.index(shape),
                "OUTPUT": "TEMPORARY_OUTPUT",
            },
        )
        found = next(context.getMapLayer(results["OUTPUT"]).getFeatures())
        closed = QgsGeometry(found.geometry())
        if sum(1 for _ in closed.vertices()) < 5:
            raise ValueError(
                self.tr("The three corners are on a line: no surface to close.")
            )
        return closed

    def preview_corners(self) -> list:
        """(point, ground altitude) of the corners of a surface being closed."""
        vertices = self.session.vertices
        if not self.session.shape or len(vertices) != 3:
            return []
        try:
            ring = shapes.complete_ring(
                [QgsPoint(v.point.x(), v.point.y()) for v in vertices],
                QgsCoordinateReferenceSystem(WGS84),
                self.session.shape,
            )
        except ValueError:
            return []
        grounds = [vertex.ground_elevation for vertex in vertices]
        if None not in grounds:
            grounds.append(grounds[0] + grounds[2] - grounds[1])
        else:
            grounds.append(None)
        return [(QgsPointXY(p.x(), p.y()), g) for p, g in zip(ring, grounds)]

    def capture_method(self) -> str:
        """In words, how the points of the object were obtained."""
        vertices = self.session.vertices
        aims = max(len(vertex.sightings) for vertex in vertices)
        text = self.tr("single aim") if aims == 1 else self.tr("{} aims").format(aims)
        grounded = sum(1 for vertex in vertices if len(vertex.sightings) == 1)
        together = {
            v.sightings[0].picture_id for v in vertices if len(v.sightings) == 1
        }
        if self.session.shape and aims == 1 and len(together) == 1:
            text = self.tr("3 corners from one picture")
        elif grounded and aims > 1:
            text += ", " + self.tr("{} point(s) from one picture").format(grounded)
        if self.session.shape:
            name = (
                self.tr("rectangle")
                if self.session.shape == shapes.RECTANGLE
                else self.tr("parallelogram")
            )
            text += ", " + self.tr("4th corner deduced ({})").format(name)
        return text

    def precision(self) -> float:
        """Accuracy of the object: of its worst point, more for a deduced one."""
        values = [vertex.result.horizontal_accuracy for vertex in self.session.vertices]
        pictures = {
            sighting.picture_id
            for vertex in self.session.vertices
            for sighting in vertex.sightings
        }
        # seen from one picture the errors move together, else they add up in
        # the fourth corner
        if self.session.shape and len(pictures) > 1:
            return math.sqrt(sum(value * value for value in values))
        return max(values)

    def measures(self) -> dict:
        """What the capture itself tells about the object."""
        first = self.session.vertices[0].sightings[0]
        aimed = self._aimed.get(first.picture_id)
        record = self.aims_record()
        fixed, moved = position_fix.status(record)
        return {
            position_fix.STATE_FIELD: fixed,
            position_fix.METERS_FIELD: moved,
            "campagne": first.campaign
            or (campaign_code(aimed["context"]) if aimed else ""),
            kept_aims.SUMMARY_FIELD: kept_aims.per_camera(record) or None,
            "hauteur_camera_m": round(self._object_height(), 2),
            "precision_m": round(self.precision(), 1),
            "methode": self.capture_method(),
            "date_photo": first.picture_date,
            "url_photo": picture_url(first.picture_id),
            "photos_sources": json.dumps(self.photos_used()),
            "objectif": self.lenses_applied(),
            "visees": record,
        }

    def _object_height(self) -> float:
        """Camera height noted with an object: the one of its first aim."""
        own = self.session.vertices[0].sightings[0].camera_height
        return self.session.camera_height if own is None else own

    def photos_used(self) -> list:
        """The pictures aimed at, each with its campaign and when it was taken."""
        photos = {}
        for vertex in self.session.vertices:
            for sighting in vertex.sightings:
                aimed = self._aimed.get(sighting.picture_id) or {}
                photos.setdefault(
                    sighting.picture_id,
                    {
                        "photo": sighting.picture_id,
                        "url": picture_url(sighting.picture_id),
                        # an object may be aimed at from several campaigns
                        "campagne": sighting.campaign,
                        "prise_de_vue": aimed.get("shot") or sighting.picture_date,
                        # where the object is, seen from there
                        "azimut": round(sighting.azimuth, 1),
                        "site": round(sighting.elevation, 1),
                    },
                )
        return list(photos.values())

    def lenses_applied(self) -> str | None:
        """The lens of each picture aimed at, None when all are 360°."""
        labels = []
        for vertex in self.session.vertices:
            for sighting in vertex.sightings:
                label = (self._aimed.get(sighting.picture_id) or {}).get("lens")
                if label and label not in labels:
                    labels.append(label)
        return " ; ".join(labels) or None

    def aims_record(self) -> str:
        """The aims of the object in progress, as kept with it."""
        vertices = self.session.vertices
        aimed = self._aimed.get(vertices[0].sightings[0].picture_id) or {}
        first = vertices[0].sightings[0].heading_offset
        return kept_aims.record(
            vertices,
            self._object_height(),
            self.heading_offset if first is None else first,
            aimed.get("lens"),
            aimed.get("instance", ""),
            annotation=self.found.annotation(),
            shape=self.session.shape,
        )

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
            # the chosen field, and the usual ones (CNIG accessibility included)
            for name in self.height_fields(layer):
                put(name, round(heights[0], 2))
        put(self.panel.source_field(), self.source_reference())
        put("urlMedia", measures["url_photo"])
        for name, value in measures.items():
            put(name, value)
        for name, value in self.found.values().items():
            put(name, value)
        # the PCRS says accuracy and survey date its own way
        put("precisionPlanimetrique", precision_category(measures["precision_m"]))
        put("dateLeve", QDate.fromString(measures["date_photo"][:10], "dd/MM/yyyy"))
        self._address = self.ask_address(layer, fields)
        if self.chosen is not None and self.chosen.layer_id == layer.id():
            put(self.chosen.field, self.chosen.value)

    def ask_address(self, layer, fields) -> dict | None:
        """Look for the address of the object in the background.

        The object does not wait for it: it is filled in when it arrives, in
        the form still open or in the object already added.

        :return: the request, None when the layer takes no address
        """
        wanted = ("adresse", "code_postal", "code_insee", "commune")
        if not self.panel.chk_geocode.isChecked() or all(
            fields.lookupField(name) < 0 for name in wanted
        ):
            return None
        vertices = self.session.vertices
        place = self._place_layer(
            QgsPointXY(
                sum(vertex.point.x() for vertex in vertices) / len(vertices),
                sum(vertex.point.y() for vertex in vertices) / len(vertices),
            )
        )
        request = {"layer": layer.id(), "feature": None, "form": None}
        self._addresses_waited += 1

        def found(succeeded: bool, results: dict, context) -> None:
            self._addresses_waited -= 1
            if self._closed:
                return
            values = {}
            if succeeded and not results["FAILED"]:
                output = QgsProcessingUtils.mapLayerFromString(
                    results["OUTPUT"], context
                )
                answer = next(output.getFeatures())
                values = {name: answer[name] for name in wanted if answer[name]}
            else:
                self.panel.set_message(
                    self.tr(
                        "The Géoplateforme does not answer: the address is left "
                        "empty. The algorithm 'Add address and municipality' fills "
                        "it later."
                    ),
                    "warning",
                )
            self._put_address(request, values)

        start_algorithm(
            "geocode", {"INPUT": place, "OUTPUT": "TEMPORARY_OUTPUT"}, found
        )
        return request

    @staticmethod
    def _place_layer(point: QgsPointXY) -> QgsVectorLayer:
        """A layer of one WGS 84 point, the input of the geocoding."""
        place = QgsVectorLayer("Point?crs=EPSG:4326", "place", "memory")
        feature = QgsFeature()
        feature.setGeometry(QgsGeometry.fromPointXY(point))
        place.dataProvider().addFeatures([feature])
        return place

    def address_of(self, point: QgsPointXY, done) -> None:
        """Look for the address of a place in the background.

        :param done: called with ``street, town``, not at all without an answer
        """
        if not self.panel.chk_geocode.isChecked():
            return

        def found(succeeded: bool, results: dict, context) -> None:
            if self._closed or not succeeded or results["FAILED"]:
                return
            output = QgsProcessingUtils.mapLayerFromString(results["OUTPUT"], context)
            answer = next(output.getFeatures())
            done(
                ", ".join(
                    str(answer[name]) for name in ("adresse", "commune") if answer[name]
                )
            )

        start_algorithm(
            "geocode",
            {"INPUT": self._place_layer(point), "OUTPUT": "TEMPORARY_OUTPUT"},
            found,
        )

    def _put_address(self, request: dict, values: dict) -> None:
        """Fill the empty address fields of the object a request was made for."""
        if request["feature"] is None:  # still in its form, or given up
            if request["form"] is not None and request["form"] is self.form:
                current = self.form.currentFormFeature()
                # an empty text box of a form reads as the word QGIS shows for it
                empty = (None, NULL, "", QgsApplication.nullRepresentation())
                for name, value in values.items():
                    index = current.fields().lookupField(name)
                    if index >= 0 and current[index] in empty:
                        self.form.changeAttribute(name, value)
            return
        layer = QgsProject.instance().mapLayer(request["layer"])
        if layer is None or not layer.isEditable():
            return
        feature = layer.getFeature(request["feature"])
        if not feature.isValid():
            return  # saved or removed meanwhile
        for name, value in values.items():
            index = layer.fields().lookupField(name)
            if index >= 0 and feature[index] in (None, NULL, ""):
                layer.changeAttributeValue(feature.id(), index, value)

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
        # its warnings about fields not filled yet greet the user before they
        # have typed anything: saving says what is missing
        if self._form_bar is None:  # one is enough, and it must outlive forms
            self._form_bar = QgsMessageBar(self.panel)
            self._form_bar.setVisible(False)
        form.setMessageBar(self._form_bar)
        form.featureSaved.connect(self._on_form_saved)
        self.form, self.form_layer = form, layer
        if self._address is not None:
            self._address["form"] = form
        self.moved = False
        title = layer.name()
        owners = models_of(layer, self.survey_models())
        if owners:
            title = f"{title} \u00b7 {owners[0].name}"
        self.panel.show_form(
            form, self.found.form_title(title), bool(self.height_fields(layer))
        )
        self.set_aiming(False)
        if self.panel.lbl_state.tone == "info":
            self.panel.set_message("")  # the form says how well it is located
        self.show_aims()
        self.refresh_overlay()
        self.offer_top(layer)

    def offer_top(self, layer) -> None:
        """A fence or a wall just traced: one click on its top, or none."""
        if (
            layer.geometryType() == QgsWkbTypes.GeometryType.PointGeometry
            or any(v.height is not None for v in self.session.vertices)
            or not self.height_fields(layer)
            or not self.top_expected()
        ):
            return
        self.aim_at_top()
        self.panel.set_message(
            self.tr(
                "Click its top, above one of its points, to get the height. Or save "
                "without it."
            )
        )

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
            for name in (
                "precision_m",
                "methode",
                "objectif",
                "recalage",
                "recalage_m",
                kept_aims.SUMMARY_FIELD,
            )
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
        summary = kept_aims.per_camera(self.aims_record())
        if summary:  # the top may have been aimed at in another campaign
            if self.form_layer.fields().lookupField(kept_aims.SUMMARY_FIELD) >= 0:
                self.form.changeAttribute(kept_aims.SUMMARY_FIELD, summary)
            self.panel.set_message(self._mixed_warning(), "warning")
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
            self.panel.show_form_error(self.tr("Fill in the required values."))
            return
        feature = self._saved_feature
        if self.moved:  # the form kept the geometry it was opened with
            layer.changeGeometry(feature.id(), self.build_geometry(layer))
        # checks and a top measured from the form came after it was filled
        record = self.aims_record()
        for name, value in (
            (kept_aims.FIELD, record),
            (kept_aims.SUMMARY_FIELD, kept_aims.per_camera(record) or None),
            ("objectif", self.lenses_applied()),
        ):
            index = layer.fields().lookupField(name)
            if index >= 0:
                layer.changeAttributeValue(feature.id(), index, value)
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
        if self.by_sight:  # not saved: what it is may have been wrong
            self.chosen = None
            self.session.single_point = False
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
        lens, model = aimed.get("lens"), aimed.get("lens_model")
        current = self.current_picture
        if (
            lens is None
            and self._flat(current)
            and not self.lens_pending(current)
            and campaign_code(context_from_picture(current)) == campaign_code(context)
        ):
            lens, model = self.lens_label(current), self.lens_record_of(current)
        pictures = aimed.get("pictures")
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
            "HEIGHT_METHOD": (known.kind or None) if known is not None else None,
            "HEADING": heading.offset if heading is not None else None,
            "INSTANCE": aimed.get("instance"),
            "LICENSE": aimed.get("license"),
            "LENS": lens,
            "LENS_MODEL": model,
            "PICTURES": json.dumps(pictures, ensure_ascii=False) if pictures else None,
            "TAGS": kept_tags.merged(
                "", self._seen_tags.get(campaign_code(context), {})
            )
            or None,
            **self.fix.campaign_fields(context),
        }
        if aimed.get("removed_tags"):  # published as removed
            row["REMOVED_TAGS"] = json.dumps(aimed["removed_tags"])
        # nothing known of the height: leave what the record already says
        if known is None and "height" not in aimed:
            row["HEIGHT_ORIGIN"] = row["MEASURES"] = row["SPREAD"] = None
        return {key: value for key, value in row.items() if value is not None}

    def write_campaign(
        self,
        layer,
        context: CalibrationContext,
        aimed: dict,
        linked_only: bool = True,
    ) -> None:
        """Keep the campaign beside the objects which refer to it.

        :param linked_only: nothing is written for a layer without the field
            which would refer to the campaign
        """
        path = geopackage_of(layer)
        code = campaign_code(context)
        if not path or not code:
            return
        if linked_only and layer.fields().lookupField("campagne") < 0:
            return
        parameters = {"DATABASE": str(path), **self.campaign_row(context, aimed)}
        try:
            run_algorithm("register_campaign", parameters)
            self._records.clear()
            self.campaign_flow.forget()
        except QgsProcessingException as error:
            self.log(
                message=f"Campaign {code} not recorded: {error}",
                log_level=Qgis.MessageLevel.Warning,
            )
            return
        self.show_campaigns(path)

    def show_campaigns(self, path) -> None:
        """Have the table of campaigns in the project, up to date, and the data
        captured into this GeoPackage joined to it."""
        if not has_table(path):
            return
        source = table_source(path)
        project = QgsProject.instance()
        layers = list(project.mapLayers().values())
        table = next((one for one in layers if one.source() == source), None)
        if table is None:
            table = project.addMapLayer(QgsVectorLayer(source, TITLE, "ogr"))
        else:
            table.dataProvider().reloadData()
        for layer in layers:
            if isinstance(layer, QgsVectorLayer) and layer is not table:
                if geopackage_of(layer) == geopackage_of(table):
                    link_campaigns(layer, table)

    def after_saved(self, layer, feature) -> None:
        """Count the object and get ready for the next one."""
        self.found.saved(layer, feature)
        layer.triggerRepaint()
        if self._address is not None:
            self._address["feature"] = feature.id()
            self._address = None
        for aimed in self._campaigns_aimed():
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
        self.chosen = None
        if self.by_sight:
            self.session.single_point = False
        self.session.start()
        self.panel.set_message(
            self.tr(
                "Object captured ({} vertices). Remember to save your " "edits."
            ).format(count),
            "info",
        )

    def _campaigns_aimed(self) -> list:
        """For each campaign of the object, what was known at its first aim and
        the pictures of it aimed at."""
        campaigns: dict = {}
        for vertex in self.session.vertices:
            for sighting in vertex.sightings + [vertex.top]:
                aimed = self._aimed.get(sighting.picture_id) if sighting else None
                if not aimed:
                    continue
                code = campaign_code(aimed["context"])
                group = campaigns.setdefault(code, {**aimed, "pictures": {}})
                group["pictures"][sighting.picture_id] = aimed["picture"]
        return [
            {**group, "pictures": list(group["pictures"].values())}
            for group in campaigns.values()
        ]

    def on_layers_removed(self, layer_ids) -> None:
        """A form must not outlive its layer."""
        if self.form is not None and self.form_layer.id() in layer_ids:
            self._drop_form()
            self.session.start()

    # -- what is surveyed ----------------------------------------------------

    def survey_keys(self) -> list:
        """Keys of the models chosen, by priority."""
        text = PlgOptionsManager.get_value_from_key("survey_models", "", str)
        return list(read_memory(text).get("keys", []))

    def survey_order(self) -> list:
        """Priority of the models, empty while the default one is kept."""
        text = PlgOptionsManager.get_value_from_key("survey_models", "", str)
        return list(read_memory(text).get("order", []))

    def by_priority(self, keys) -> list:
        """These model keys, the one which wins first."""
        models = ordered(available_models(), self.survey_order())
        return [item.key for item in models if item.key in keys]

    def survey_file(self) -> Path:
        """The GeoPackage which receives the layers to create."""
        if self._picked_file is not None:
            return self._picked_file
        paths = [table_of(x)[0] for x in self.capture_layers() if table_of(x)]
        if paths:  # that of most of the layers surveyed
            return Path(max(paths, key=paths.count))
        return self.new_survey_file()

    def new_survey_file(self) -> Path:
        """A file of the day which holds no survey yet."""
        folder = QgsProject.instance().absolutePath()
        if not folder:
            documents = QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.DocumentsLocation
            )
            folder = str(Path(documents or QDir.homePath()) / "Panoramax")
        stem = f"releve_{date.today():%Y-%m-%d}"
        path, number = Path(folder) / f"{stem}.gpkg", 2
        while path.exists():
            path, number = Path(folder) / f"{stem}_{number}.gpkg", number + 1
        return path

    def previous_survey(self) -> str:
        """The survey of last time, when the project does not show one."""
        stored = PlgOptionsManager.get_plg_settings().survey_file
        if self.capture_layers() or not stored or not Path(stored).is_file():
            return ""
        return stored

    def group_of(self, name: str):
        """The group of this name in the layer tree, made when missing."""
        root = QgsProject.instance().layerTreeRoot()
        return root.findGroup(name) or root.insertGroup(0, name)

    def load_tables(self, path, wanted=None) -> list:
        """Add to the project tables of a GeoPackage it does not have yet.

        :param wanted: keys of the models to keep, None for every table
        """
        if not Path(path).is_file():
            return []
        project = QgsProject.instance()
        loaded = {
            identity(*table_of(layer)): layer
            for layer in project.mapLayers().values()
            if table_of(layer)
        }
        models = ordered(available_models(), self.survey_keys())
        tables = tables_in(path)
        titles = titles_of({name for name, _source in tables}, models)
        found = []
        for name, source in tables:
            if name in (CAMPAIGN_TABLE, SHOTS_TABLE):
                continue
            layer = loaded.get(identity(path, name))
            new = layer is None
            if new:
                layer = QgsVectorLayer(source, titles.get(name, name), "ogr")
                if not layer.isValid() or not layer.isSpatial():
                    continue
            declaring = models_of(layer, models)
            if wanted is not None and declaring:
                if not any(item.key in wanted for item in declaring):
                    continue
                declaring = [item for item in declaring if item.key in wanted]
            set_target(layer, True)
            if new:
                project.addMapLayer(layer, False)
                if declaring:
                    group = declaring[0].name
                elif made_for_capture(layer):
                    group = self.tr("My layers")
                else:
                    group = Path(path).stem
                self.group_of(group).addLayer(layer)
            found.append(layer)
        return found

    def load_survey(self) -> list:
        """Bring back what was surveyed last time."""
        stored = PlgOptionsManager.get_plg_settings().survey_file
        if not stored:
            return []
        return self.load_tables(stored, wanted=self.survey_keys() or None)

    def model_rows(self) -> list:
        """Every model, with what ticking it brings."""
        rows = []
        layers = self.vector_layers()
        for model in ordered(available_models(), self.survey_order()):
            present = {
                table_of(layer)[1] for layer in layers if models_of(layer, [model])
            }
            missing = len(model.tables - present)
            if not missing:
                state = self.tr("in the project")
            elif present:
                state = self.tr("{0} layer(s) to add").format(missing)
            else:
                state = ""
            rows.append(
                ModelRow(
                    model.key,
                    model.name,
                    model.colour,
                    state,
                    model.model.description,
                    tuple(item.title for item in model.model.layers),
                    missing,
                )
            )
        return rows

    def show_survey(self, ticked=None) -> None:
        """Ask what is surveyed, in its tab."""
        self._pending_survey = None
        if self._surveying:
            ticked = self.panel.survey.ticked() if ticked is None else ticked
        else:
            self._picked_file = None
        models = available_models()
        layers = self.vector_layers()
        if ticked is None:
            ticked = [item.key for item in self.survey_models()]
        others = [
            (layer.id(), layer.name(), is_target(layer))
            for layer in layers
            if not models_of(layer, models)
        ]
        first_time = not self.capture_layers()
        if not ticked and not any(on for _id, _name, on in others):
            ticked = self.survey_keys() or ["mobilier"]  # the default model
        self._survey_auto = False
        self.panel.survey.show_state(
            self.model_rows(),
            ticked,
            others,
            str(self.survey_file()),
            can_cancel=True,
            first_time=first_time,
            offer_ortho=not has_ortho(QgsProject.instance()),
            previous=self.previous_survey(),
        )
        self._surveying = True
        self.panel.open_survey(True)

    def close_survey(self) -> None:
        """Leave the survey tab, nothing being changed."""
        self._survey_auto = False
        self._picked_file = None
        was, self._surveying = self._surveying, False
        self.panel.open_survey(False)
        if was:
            self.on_layers_changed()
            self.refresh()

    def on_tab_changed(self, name: str) -> None:
        """The user picked a tab: bring it up to date."""
        if name == "survey":
            self.show_survey()
            return
        if self._surveying:
            self.close_survey()
        if name == "campaign":
            self.campaign_flow.refresh()
        elif name == "models" and self.panel.models.editor() is None:
            self.panel.models.refresh()
        elif name == "settings":
            self.panel.settings.refresh()

    def apply_survey(self, keys: list, others: dict) -> bool:
        """Make the ticked models and layers receive the objects, only them.

        :param keys: models, by priority
        :param others: {layer id: ticked} of the layers of no model
        """
        self._survey_auto = False  # the page stays while layers come
        self._pending_survey = None
        project = QgsProject.instance()
        if self.panel.survey_open() and self.panel.survey.continued():
            self._picked_file = Path(self.panel.survey.continued())
            self.load_tables(self._picked_file)
        models = available_models()
        chosen = [item for item in ordered(models, keys) if item.key in keys]
        file = self.survey_file()
        for layer_id, wanted in others.items():
            layer = project.mapLayer(layer_id)
            if layer is not None:
                set_target(layer, wanted)
        for layer in self.vector_layers():
            declaring = models_of(layer, models)
            if declaring:
                set_target(layer, any(item.key in keys for item in declaring))
        order = self.survey_order()
        if self.panel.survey_open():  # where the user may have changed it
            order = self.panel.survey.order()
        PlgOptionsManager.set_value_from_key(
            "survey_models", json.dumps({"keys": keys, "order": order})
        )
        missing = any(
            model.tables
            - {
                table_of(layer)[1]
                for layer in self.vector_layers()
                if models_of(layer, [model])
            }
            for model in chosen
        )
        if missing and not self.capture_crs().isValid():
            return self._wait_for_a_place(keys, others)
        used = None
        for model in chosen:
            present = {
                table_of(layer)[1]: table_of(layer)[0]
                for layer in self.vector_layers()
                if models_of(layer, [model])
            }
            if not model.tables - set(present):
                continue
            # what is missing goes beside what is there
            paths = list(present.values())
            path = Path(max(paths, key=paths.count)) if paths else file
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
            except OSError as error:
                self.survey_failed(str(error))
                return False
            if not self.create_model(str(path), model.path, skip=set(present)):
                self.survey_failed(self.panel.lbl_state.text())
                return False
            used = used or path
        if used is None:
            paths = [table_of(x)[0] for x in self.capture_layers() if table_of(x)]
            used = Path(max(paths, key=paths.count)) if paths else file
        if used.is_file():
            PlgOptionsManager.set_value_from_key("survey_file", str(used))
        if self.panel.survey_open() and self.panel.survey.wants_ortho():
            add_ortho(project)
        self._picked_file = None
        self.abort_feature()
        self._surveying = False
        self.panel.show_tab("capture")
        layers = self.capture_layers()
        if layers and self.panel.target_layer() not in layers:
            self.panel.select_layer(layers[0])
        self.on_layers_changed()
        self.refresh()
        if layers:
            self.panel.set_message(self.ready_text(), "info")
        return True

    def _wait_for_a_place(self, keys: list, others: dict) -> bool:
        """Create the layers at the first picture: nothing says where yet."""
        if self.panel.survey_open() and self.panel.survey.wants_ortho():
            add_ortho(QgsProject.instance())  # to find the street
        self._pending_survey = (keys, others)
        self._surveying = False
        self.panel.show_tab("capture")
        self.on_layers_changed()
        self.refresh()
        self.panel.set_message(
            self.tr(
                "Click on a Panoramax street: the layers are created there, "
                "in the coordinate system of the place."
            ),
            "warning",
        )
        return True

    def survey_failed(self, reason: str) -> None:
        if self.panel.survey_open():
            self.panel.survey.fail(reason)
        else:
            self.panel.show_tab("capture")
            self.panel.set_message(reason, "error")

    def models_state(self) -> tuple:
        """(keys of the models surveyed, their order), for their tab."""
        keys = [item.key for item in self.survey_models()] or self.survey_keys()
        return keys or ["mobilier"], self.survey_order()

    def survey_with(self, keys: list, order: list) -> None:
        """Survey with exactly the models ticked in their tab."""
        PlgOptionsManager.set_value_from_key(
            "survey_models",
            json.dumps({"keys": self.survey_keys(), "order": order}),
        )
        if self.panel.survey_open():  # ticked there, started there
            self.show_survey(keys)
            return
        self.apply_survey(keys, {})

    def ask_survey_file(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self.panel,
            self.tr("File of the new layers"),
            str(self.survey_file()),
            "GeoPackage (*.gpkg)",
            options=QFileDialog.Option.DontConfirmOverwrite,  # nothing is overwritten
        )
        if path:
            path = path if path.lower().endswith(".gpkg") else path + ".gpkg"
            self.set_survey_file(path)

    def set_survey_file(self, path) -> None:
        self._picked_file = Path(path)
        self.panel.survey.set_file(str(self._picked_file))

    def ask_open_layers(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self.panel,
            self.tr("Open existing layers"),
            str(self.survey_file().parent),
            "GeoPackage (*.gpkg)",
        )
        if paths:
            self.open_files(paths)

    def open_files(self, paths: list) -> list:
        """Load GeoPackages of the user, then show what they hold, ticked."""
        ticked = self.panel.survey.ticked() if self.panel.survey_open() else []
        layers = []
        for path in paths:
            layers.extend(self.load_tables(path))
        if not layers:
            self.survey_failed(self.tr("This file holds no layer to fill."))
            return []
        found = active_models(layers, available_models(), self.survey_keys())
        ticked += [item.key for item in found if item.key not in ticked]
        # what is opened is what is meant, not the default proposed before
        if not any(models_of(x, available_models()) for x in layers):
            ticked = [key for key in ticked if self.model_in_project(key)]
        self.show_survey(ticked)
        self.set_survey_file(paths[0])
        return layers

    def model_in_project(self, key: str) -> bool:
        models = [item for item in available_models() if item.key == key]
        return any(models_of(x, models) for x in self.vector_layers())

    def ready_text(self) -> str:
        """What to do next, once there are layers to fill."""
        if self.current_picture is None:
            return self.tr("Ready: click on a street of the map to see its picture.")
        return self.tr("Capture layers ready: aim at an object in a picture.")

    def capture_crs(self) -> QgsCoordinateReferenceSystem:
        """The system of the project, or one suited to where the pictures are.

        Invalid when neither says where the survey is: a view of a continent is
        not a place, its centre would give the layers a system from elsewhere.
        """
        project = QgsProject.instance()
        if is_suitable(project.crs()):
            return project.crs()
        picture = self.current_picture
        if picture is not None:
            point = picture.get_geom()
        else:
            canvas = self.iface.mapCanvas()
            to_wgs84 = QgsCoordinateTransform(
                canvas.mapSettings().destinationCrs(),
                QgsCoordinateReferenceSystem(WGS84),
                project,
            )
            try:
                view = to_wgs84.transformBoundingBox(canvas.extent())
            except QgsCsException:
                return QgsCoordinateReferenceSystem()
            point = view.center()
            if view.width() > LOCAL_VIEW_DEG or abs(point.y()) > 84.0:
                return QgsCoordinateReferenceSystem()
        return local_crs(point.x(), point.y())

    def summary_text(self) -> str:
        """What is surveyed, in one line with the colour of each model."""
        if self._pending_survey:  # chosen, the layers come with the first picture
            keys = self._pending_survey[0]
            chosen = [m for m in ordered(available_models(), keys) if m.key in keys]
            parts = [f"{dot_html(m.colour)} {html.escape(m.name)}" for m in chosen]
            if parts:
                return (
                    f"{self.tr('I survey:')} "
                    + " &nbsp; ".join(parts)
                    + '<br><span style="color:#757575">'
                    + self.tr("layers created at the first click on a street")
                    + "</span>"
                )
        layers = self.capture_layers()
        if not layers:
            return ""
        models = self.survey_models()
        parts, missing = [], []
        for model in models:
            parts.append(f"{dot_html(model.colour)} {html.escape(model.name)}")
            present = {
                table_of(layer)[1] for layer in layers if models_of(layer, [model])
            }
            lack = len(model.tables - present)
            if lack:
                missing.append(
                    self.tr("{0}: {1} layer(s) not in the project").format(
                        html.escape(model.name), lack
                    )
                )
        own = [layer for layer in layers if not models_of(layer, models)]
        if own:
            label = (
                html.escape(own[0].name())
                if len(own) == 1
                else self.tr("{0} layers of mine").format(len(own))
            )
            parts.append(f"{dot_html(OWN_COLOUR)} {label}")
        text = f"{self.tr('I survey:')} " + " &nbsp; ".join(parts)
        if missing:
            text += f'<br><span style="color:#757575">{", ".join(missing)}</span>'
        return text

    def on_layers_changed(self, *_args) -> None:
        """Keep the panel in step with what can receive objects."""
        refused = [
            layer
            for layer in self.vector_layers()
            if layer.customProperty(TARGET) is not None and not is_target(layer)
        ]
        self.panel.cbo_layer.setExceptedLayerList(refused)
        self.panel.show_summary(self.summary_text())
        # a project opened with its layers: nothing left to ask
        if self._survey_auto and self.capture_layers():
            self._survey_auto = False
            self._surveying = False
            self.panel.open_survey(False)
        if self.enabled:
            self.refresh()

    def show_settings(self) -> None:
        """How it works and the options, in their tab."""
        if self._surveying:
            self.close_survey()
        self.panel.show_tab("settings")
        self.panel.settings.refresh()

    def show_models(self) -> None:
        """Import, edit and use data models, in their tab."""
        if self._surveying:
            self.close_survey()
        if self.panel.models.editor() is None:
            self.panel.models.refresh()
        self.panel.show_tab("models")

    def create_model(self, path: str, model_file: str = "", crs=None, skip=()) -> list:
        """Add the layers of a model to the project and select the first.

        :param skip: tables the project already has, from this file or another
        """
        project = QgsProject.instance()
        model_file = model_file or str(BUNDLED_MODELS["mobilier"])
        crs = crs or self.capture_crs()
        if not crs.isValid():
            self.panel.set_message(
                self.tr(
                    "Zoom the map on the place you survey, or open a picture first: "
                    "the coordinate system of the new layers depends on it."
                ),
                "warning",
            )
            return []
        try:
            model = load_model(model_file)
            results, _context = run_algorithm(
                "create_layers",
                {
                    "MODEL_FILE": model_file,
                    "CRS": crs,
                    "OUTPUT": path,
                },
            )
        except (ModelError, QgsProcessingException) as error:
            self.panel.set_message(str(error), "error")
            return []
        layers = [
            layer
            for item, layer in zip(model.layers, open_layers(results["OUTPUT"], model))
            if item.table not in skip
        ]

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
                group = self.group_of(model.name)
            set_target(layer, True)
            project.addMapLayer(layer, False)
            group.addLayer(layer)
            added.append(layer)
        for layer in added:
            set_target(layer, True)
        self.panel.select_layer(added[0])
        self.panel.set_message(self.ready_text(), "info")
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

        try:
            geometry = kept_aims.assemble(points, layer.wkbType())
        except ValueError as error:
            message = (
                self.tr("A line needs at least two vertices.")
                if str(error) == "line"
                else self.tr("A polygon needs at least three vertices.")
            )
            raise ValueError(message) from error
        if (
            self.session.shape
            and layer.geometryType() == QgsWkbTypes.GeometryType.PolygonGeometry
        ):
            geometry = self.completed(geometry, layer.crs(), self.session.shape)
        return geometry

    # ------------------------------------------------------------------
    # Feedback
    # ------------------------------------------------------------------

    def refresh(self) -> None:
        """Bring the panel up to date with the capture."""
        before, self._reading = self._reading, {}
        try:
            self._write_panel()
        finally:
            self._reading = before

    def _write_panel(self) -> None:
        """Refresh the panel, the picture overlay and the map decorations."""
        self.session.single_point = not self.undecided and self.is_single_point(
            self.panel.target_layer()
        )
        self.panel.refresh(self.session)
        layer = self.panel.target_layer()
        self.panel.offer_corners(
            ground=self.session.state is SessionState.AWAIT_SECOND
            and self.session.pending is not None,
            close=self.session.state is SessionState.AWAIT_FIRST
            and len(self.session.vertices) == 3
            and not self.session.shape
            and not self.undecided
            and layer is not None
            and layer.geometryType() == QgsWkbTypes.GeometryType.PolygonGeometry,
        )
        self.panel.by_sight(
            (self.by_sight or not self.session.is_active)
            and bool(self.capture_kinds()),
            (
                self.chosen.label
                if self.chosen is not None and self.chosen.vertices > 1
                else ""
            ),
        )
        self.show_kinds()
        if self.undecided:
            self.panel.btn_finish.setVisible(False)  # the list is the way on
        if self.session.last_vertex is None and self._known_height is not None:
            self.panel.offer_vertex_height(True)
        self.refresh_overlay()
        self.refresh_rubber_bands()
        self.refresh_suggestions()
        self.show_campaign()
        self.found.sync()

    def show_campaign(self) -> None:
        """Which campaign the height and the lens below are about."""
        self.show_storage()
        picture = self.current_picture
        if picture is not None and self.panel.lbl_state.text() in (
            self.tr("Ready: click on a street of the map to see its picture."),
            self.tr("Capture layers ready: aim at an object in a picture."),
        ):  # said above the buttons already
            self.panel.set_message("", "info")
        if picture is None or not self.enabled:
            self.panel.show_campaign("")
            return
        context = context_from_picture(picture)
        parts = [context.day, context.author, context.camera_model]
        self.panel.show_campaign(
            self.tr("Campaign: {0}").format(
                " · ".join(str(part) for part in parts if part) or self.tr("unknown")
            )
        )
        self.campaign_flow.refresh()
        self.show_account()

    # -- the campaigns of the user -----------------------------------------

    def _wire_account(self) -> None:
        self._sign_in_page = ""
        self.sign_in = SignIn(self.panel)
        box = self.panel.settings.account
        box.signInRequested.connect(self.start_sign_in)
        box.cancelRequested.connect(self.stop_sign_in)
        box.signOutRequested.connect(self.forget_account)
        box.pageRequested.connect(self.open_sign_in_page)
        self.sign_in.waiting.connect(self._on_sign_in_page)
        self.sign_in.signed_in.connect(self._keep_account)
        self.sign_in.failed.connect(self._on_sign_in_failed)
        self.show_account()

    def start_sign_in(self, instance: str) -> None:
        if instance.strip():
            self.panel.settings.account.show_waiting()
            self._sign_in_page = ""
            self.sign_in.start(instance)

    def stop_sign_in(self) -> None:
        self.sign_in.cancel()
        self.panel.settings.account.show_signed_out()

    def _on_sign_in_page(self, url: str) -> None:
        self._sign_in_page = url
        self.open_sign_in_page()

    def open_sign_in_page(self) -> None:
        if self._sign_in_page:
            QDesktopServices.openUrl(QUrl(self._sign_in_page))

    def _on_sign_in_failed(self, why: str) -> None:
        self.panel.settings.account.show_signed_out(
            self.tr("No sign-in was made in five minutes. Try again.")
            if why == "too_long"
            else self.tr("This instance could not be reached: check its address.")
        )

    def show_account(self) -> None:
        settings = PlgOptionsManager().get_plg_settings()
        mine = settings.my_account_name if settings.my_account_id else ""
        self.panel.show_account(mine, settings.only_mine)
        box = self.panel.settings.account
        if settings.my_account_id:
            box.show_signed_in(mine, settings.my_account_instance)
        elif box.state == "in":
            box.show_signed_out()

    def forget_account(self) -> None:
        PlgOptionsManager.set_value_from_key("only_mine", False)
        self._keep_account("", "", "")

    def show_only_mine(self, only: bool) -> None:
        PlgOptionsManager.set_value_from_key("only_mine", only)
        self.map_tool.mark_own_campaigns()

    def _keep_account(self, account_id: str, name: str, instance: str) -> None:
        PlgOptionsManager.set_value_from_key("my_account_id", account_id)
        PlgOptionsManager.set_value_from_key("my_account_name", name)
        PlgOptionsManager.set_value_from_key("my_account_instance", instance)
        self.map_tool.mark_own_campaigns()
        self.show_account()

    def refresh_overlay(self) -> None:
        """Draw the aims and the epipolar guide on both views."""
        self.show_picture_warnings()
        unpin = getattr(self.panel, "btn_unpin", None)
        if unpin is not None:
            unpin.setEnabled(self.pinned)
            unpin.setVisible(self.pinned)
            self.panel.btn_pin.setVisible(
                not self.pinned and self.current_picture is not None
            )
        self.show_object_pictures()
        self.found.mark_current()
        self.decorate(
            self.viewer.pano_widget,
            self.current_picture,
            self.viewer.set_digitizing_hint,
        )
        self.decorate(
            self.second_view.pano_widget,
            self.second_view.picture,
            (
                self.hint_second_view
                if self.pinned
                else lambda _: self.second_view.set_hint(None)
            ),
        )

    def hint_second_view(self, text) -> None:
        """Say over the second picture only what differs from under them."""
        under = getattr(self.viewer, "digitizing_hint", None)
        if under is not None and text == under.text():
            text = None
        self.second_view.set_hint(text)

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
                label = localised(self.tr("top {:.2f} m").format(vertex.height))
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

        corners = self.preview_corners()
        if corners:  # where the deduced corner falls, to be judged by eye
            point, ground = corners[3]
            expected = self.direction_to(picture, point, ground)
            markers.append((*expected, "expected", self.tr("deduced corner")))

        widget.set_sights(*self.fix.sights(picture_id))
        widget.set_loupe(self.fix.active)

        traced, segments = self.campaign_flow.decorations(picture)
        markers.extend(traced)
        widget.set_segments(segments)
        widget.set_frames(self.found.frames_of(picture_id))
        widget.set_aim_markers(markers)
        widget.set_plumb_lines(self.plumb_lines(picture_id))

        samples = []
        if (
            self.session.state is SessionState.AWAIT_SECOND
            and pending is not None
            and pending.picture_id != picture_id
        ):
            samples = epipolar_samples(pending, self.fix.position_of(picture)[0])
            expected = self.expected_aim(picture)
            if expected is not None:
                markers.append((*expected, "expected", self.tr("expected here")))
                widget.set_aim_markers(markers)
        vertex = self.session.refined_vertex
        if self.session.state is SessionState.AWAIT_REFINE and not any(
            sighting.picture_id == picture_id for sighting in vertex.sightings
        ):
            expected = self.direction_to(picture, vertex.point, vertex.ground_elevation)
            markers.append((*expected, "expected", self.tr("expected here")))
            widget.set_aim_markers(markers)
        widget.set_epipolar_samples(samples)

        set_hint(self.current_hint(picture_id))

    def plumb_lines(self, picture_id: str) -> list:
        """(azimuth, elevation, distance) of the feet a top is expected above."""
        if self.calibrating is not None:
            if self.panel.on_object() and len(self.calibrating) == 1:
                foot = self.calibrating[0]
                if foot.picture_id == picture_id:
                    return [(foot.azimuth, foot.elevation, None)]
            return []
        if self.measuring_top:
            vertices = self.session.vertices
        elif self.session.state is SessionState.AWAIT_APEX:
            vertices = self.session.vertices[-1:]
        else:
            return []
        return [
            (sighting.azimuth, sighting.elevation, vertex.result.distances[index])
            for vertex in vertices
            for index, sighting in enumerate(vertex.sightings)
            if sighting.picture_id == picture_id
        ]

    def form_hint(self) -> str:
        """Instruction displayed while calibrating, measuring a tilt, or while a
        form is open."""
        if self.campaign_flow.measuring:
            return self.campaign_flow.step()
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

    def idle_hint(self) -> str:
        """Instruction above a picture while no object is in progress."""
        if self.capture_kinds():
            return self.tr("Aim at the foot of an object.")
        if self.panel.target_layer() is None:
            return self.tr("First create the layers which will receive the objects.")
        return self.tr("Digitizing mode: click on 'New object' to start.")

    def first_hint(self) -> str:
        """What to do while no aim is waiting for its second."""
        if self.session.vertices and self.undecided:
            return self.tr(
                "Located. Say what it is in the panel, or add an aim to check it."
            )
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
        layer = self.panel.target_layer()
        if (
            len(self.session.vertices) == 3
            and not self.session.shape
            and layer is not None
            and layer.geometryType() == QgsWkbTypes.GeometryType.PolygonGeometry
        ):
            return self.tr(
                "Three corners. Aim at the fourth, or close the surface as a "
                "rectangle or a parallelogram."
            )
        if self.session.vertices:
            return self.tr(
                "Vertex {} captured. Aim at the next vertex, or finish the "
                "object from the panel."
            ).format(len(self.session.vertices))
        if self.session.single_aim:
            return self.tr("Aim at the foot of the object, where it meets the ground.")
        return self.tr("Aim at the object to capture (first sighting).")

    def current_hint(self, picture_id: str = "") -> str:
        """Instruction displayed above a picture.

        :param picture_id: identifier of the picture the hint is shown on
        """
        measuring = self.campaign_flow.measuring
        if measuring or self.calibrating is not None or self.form is not None:
            return self.form_hint()
        if self.fix.active:
            return self.fix.hint()
        if not self.session.is_active:
            if self.panel.mode == "found":
                return self.found.hint()
            return self.idle_hint()
        if self.session.state is SessionState.AWAIT_FIRST:
            return self.first_hint()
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
            foot = self.session.last_vertex
            if foot is not None and len(foot.sightings) == 1:
                return self.tr(
                    "Now click the top of the object, in the picture of its foot."
                )
            return self.tr(
                "Now click the top of the object, in one of the two pictures of "
                "its foot."
            )
        if self.session.state is SessionState.AWAIT_REFINE:
            if self.session.refining is not None:
                return self.tr(
                    "Click point {} again, on another picture: move with the arrows."
                ).format(self.session.refining + 1)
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
            corners = self.preview_corners()
            if corners:
                points = [to_canvas(point) for point, _ in corners]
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
        self._show_view(self.suggested[self._suggested_index].picture_id)

    def show_campaign_view(self, picture_id: str) -> None:
        """The view picked in the menu of the second picture."""
        if not picture_id:  # back to the campaign aimed in
            self.drop_suggested_view()
            self._offer_campaigns()
            return
        ids = [item.picture_id for item in self.suggested]
        self._suggested_index = ids.index(picture_id) if picture_id in ids else -1
        self._show_view(picture_id)

    def _show_view(self, wanted: str) -> None:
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
        self.keep_tags(picture)
        self.second_view.pin(
            picture,
            pixmap,
            picture.get_field_of_view(),
            float(self.map_tool.heading_of(picture)),
            title=self.suggested_title(picture),
        )
        self.second_view.pano_widget.set_aiming_enabled(self.enabled)
        self.apply_tilt()
        self.refresh_overlay()
        self.turn_to_work(self.second_view.pano_widget, picture)
        self._offer_campaigns()

    def _offer_campaigns(self) -> None:
        """Fill the menu of the second picture with the campaigns which see it."""
        pending = self.session.pending
        aimed = self._aimed.get(pending.picture_id) if pending else None
        campaigns = getattr(self._candidates, "campaigns", {})
        mine, others = None, {}
        if aimed and self.session.state is SessionState.AWAIT_SECOND:
            context = aimed["context"]
            wanted = (context.day, context.author, context.camera_model)
            for item in self._seeing:  # best first
                campaign = campaigns.get(item.picture_id)
                if campaign == wanted:
                    mine = mine or item
                elif campaign:
                    others.setdefault(campaign, item)
        if not aimed or self.session.state is not SessionState.AWAIT_SECOND:
            self.viewer.set_second_campaigns([])
            return
        if mine is None and not others:
            entries = [(self.tr("No picture here sees this object well"), "")]
        elif mine is None:
            entries = [(self.tr("Same campaign: no good view of this object"), "")]
        else:
            label = self.tr("Same campaign, {0} m away").format(round(mine.baseline))
            entries = [(label, mine.picture_id)]
        for (day, author, camera), item in others.items():
            label = self.tr("{0}, {1}, {2} m away").format(
                day, camera or author, round(item.baseline)
            )
            entries.append((label, item.picture_id))
        shown = self._suggestion_shown or ""
        away = [item.picture_id for item in others.values()]
        self.viewer.set_second_campaigns(entries, shown, shown in away)

    def suggested_title(self, picture) -> str:
        """Its number means nothing out of the campaign aimed in: say which one."""
        plain = self.tr("Suggested: photo {}")
        pending = self.session.pending
        aimed = self._aimed.get(pending.picture_id) if pending else None
        if not aimed:
            return plain
        mine, other = aimed["context"], context_from_picture(picture)
        if (mine.day, mine.author, mine.camera_model) == (
            other.day,
            other.author,
            other.camera_model,
        ):
            return plain
        # the distance the menu says, so that they do not differ by a metre
        away = next(
            (s.baseline for s in self._seeing if s.picture_id == picture.get_id()),
            None,
        )
        if away is None:
            where = self.fix.position_of(picture)[0]
            away = LocalFrame(pending.origin).distance(pending.origin, where)
        return self.tr("Other campaign ({0}, {1}), {2} m away").format(
            other.day, other.camera_model or other.author, round(away)
        )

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
        origin = self.session.pending.origin
        if LocalFrame(origin).distance(origin, found[0]) > MAX_SUGGESTION_DISTANCE_M:
            # near the horizon the ground is met anywhere: a view which has
            # passed the object would be turned ahead, away from it
            return None
        return self.direction_to(picture, *found)

    def direction_to(self, picture, point, altitude) -> tuple[float, float]:
        """(azimuth, elevation) of a point of the ground seen from a picture."""
        key = (picture.get_id(), self.session.pending)
        if self._viewpoint[0] != key:
            below = None
            if altitude is not None:
                where = self.fix.position_of(picture)[0]
                if self._missing_terrain([lambda terrain: terrain([where])]):
                    self._read_quietly(where)  # drawn level until it is known
                    key = (None, None)
                else:
                    (below,), _ = self.ground_elevations([where])
            self._viewpoint = (key, below)
        below = self._viewpoint[1]
        rise = 0.0 if below is None or altitude is None else altitude - below
        east, north = LocalFrame(self.fix.position_of(picture)[0]).to_enu(point)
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
        if self.enabled and self.session.state is SessionState.AWAIT_REFINE:
            self._suggest_crossings()
            return
        pending = self.session.pending
        if pending is None or pending is not self._suggested_for:
            self.suggested, self._suggested_index = [], -1
            self._suggested_for = pending
            self._seeing = []
            self.panel.set_suggestions(0)
            self.viewer.set_second_campaigns([])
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
            found = self.expected_position()
            if found is not None and LocalFrame(pending.origin).distance(
                pending.origin, found[0]
            ) <= (MAX_SUGGESTION_DISTANCE_M):
                # the shots which look at the place, some out of the area searched
                seeing = self._seeing_shots(found[0])
                if seeing:
                    self._candidates = self._candidates.joined(seeing)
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

    def _seeing_shots(self, point: QgsPointXY):
        """The shots which look at a place, None while they are searched for."""
        key = (self.map_tool.api_client.base_url, f"{point.x():.6f},{point.y():.6f}")
        if key in self._places:
            return self._places[key]
        if key not in self._place_keys:
            self._place_keys.add(key)
            self.map_tool.api_client.request_seeing(
                point, partial(self._on_seeing, key)
            )
        return None

    def _on_seeing(self, key, candidates) -> None:
        self._place_keys.discard(key)
        if candidates is None:  # the next refresh tries again
            self.log(
                message="Search for the shots which see a point failed.",
                log_level=Qgis.MessageLevel.Info,
            )
            return
        self._places[key] = candidates
        self.refresh_suggestions()

    def _suggest_crossings(self) -> None:
        """Offer other shots to aim once more at a point already located."""
        vertex = self.session.refined_vertex
        if vertex is None:
            return
        if self._suggested_for is not vertex:
            self.suggested, self._suggested_index = [], -1
            self._suggested_for = vertex
            self._seeing = []
            self.panel.set_suggestions(0)
            self.viewer.set_second_campaigns([])
        seeing = self._seeing_shots(vertex.point)
        if not seeing:
            return
        shift = vertex.sightings[0].shift
        if any(shift):
            seeing_at = [
                (picture_id, position_fix.moved(where, shift))
                for picture_id, where in seeing
            ]
        else:
            seeing_at = seeing
        found = crossing_shots(
            vertex.point, vertex.sightings, seeing_at, getattr(seeing, "views", None)
        )
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(WGS84),
            self.iface.mapCanvas().mapSettings().destinationCrs(),
            QgsProject.instance(),
        )
        self.suggested = spread_suggestions(found, MAX_SUGGESTIONS_SHOWN)
        for suggestion in self.suggested:
            self.band_suggestions.addPoint(transform.transform(suggestion.origin))
        self.panel.set_suggestions(len(self.suggested), self._suggested_index)

    def _cancel_search(self) -> None:
        reply, self._search_reply, self._search_key = self._search_reply, None, None
        if reply is not None:
            reply.abort()

    def _draw_suggestions(self, pending: Sighting) -> None:
        """Mark the best reliable shots on the map."""
        brackets: list = [{}]  # how far the object may be, the surest first
        found = self.expected_position()
        if found is not None:
            # the ground says how far the object is: look for shots that see it
            distance = max(
                LocalFrame(pending.origin).distance(pending.origin, found[0]), 1.0
            )
            brackets.insert(
                0,
                {
                    "distance_range": (0.8 * distance, 1.25 * distance),
                    "reach": min(
                        max(SUGGESTION_REACH_M, 2.5 * distance),
                        MAX_SUGGESTION_DISTANCE_M,
                    ),
                },
            )
        candidates = self._candidates
        if any(pending.shift):  # the other shots are off by as much
            candidates = [
                (picture_id, position_fix.moved(where, pending.shift))
                for picture_id, where in candidates
            ]
        views = getattr(self._candidates, "views", None)
        # an aim near the horizon meets the ground anywhere: if no shot sees
        # the object that far, the usual distances are tried
        for bracket in brackets:
            suggestions = suggest_second_shots(
                pending,
                self._pending_trajectory_bearing,
                candidates,
                views=views,
                **bracket,
            )
            if any(item.is_reliable for item in suggestions):
                break
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(WGS84),
            self.iface.mapCanvas().mapSettings().destinationCrs(),
            QgsProject.instance(),
        )
        self._seeing = [item for item in suggestions if item.is_reliable]
        reliable = self.of_the_same_campaign(pending, self._seeing)
        spread = spread_suggestions(reliable, MAX_SUGGESTIONS_SHOWN)
        for suggestion in spread:
            self.band_suggestions.addPoint(transform.transform(suggestion.origin))
        # the next picture is already beside: the button offers something else
        self.suggested = [
            item for item in spread if item.picture_id != self._neighbour_id
        ]
        self.panel.set_suggestions(len(self.suggested), self._suggested_index)
        self._offer_campaigns()
        self._bring_best_view(pending, spread)

    def _bring_best_view(self, pending: Sighting, spread: list) -> None:
        """The next picture helps when it sees the object from elsewhere. If it
        does not, the best view takes its place."""
        if (
            not spread
            or pending is self._advised_for
            or self.pinned  # the user chose what is beside
            or self.session.state is not SessionState.AWAIT_SECOND
            or self.panel.mode == "found"
            or not self.panel.pair_view()
        ):
            return
        self._advised_for = pending
        if any(item.picture_id == self._neighbour_id for item in self._seeing):
            return
        ids = [item.picture_id for item in self.suggested]
        wanted = spread[0].picture_id
        self._suggested_index = ids.index(wanted) if wanted in ids else -1
        self._show_view(wanted)

    def of_the_same_campaign(self, pending: Sighting, suggestions: list) -> list:
        """Those shot with the first aim: two campaigns disagree by metres.

        The others are offered only when that campaign has nothing to show.
        """
        aimed = self._aimed.get(pending.picture_id)
        campaigns = getattr(self._candidates, "campaigns", {})
        if not aimed or not campaigns:
            return suggestions
        context = aimed["context"]
        wanted = (context.day, context.author, context.camera_model)
        same = [s for s in suggestions if campaigns.get(s.picture_id) == wanted]
        return same or suggestions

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

    def _on_layer_chosen(self, _layer) -> None:
        self._records.clear()
        self.campaign_flow.forget()
        self.refresh()
        # the GeoPackage of the layer may already know the campaign on screen
        self.refresh_camera_height()
        self._adopt_campaign_record()

    def _adopt_campaign_record(self) -> None:
        """The heading correction and the lens the new GeoPackage keeps."""
        picture = self.current_picture
        if picture is None or not self.enabled:
            return
        context = context_from_picture(picture)
        if (
            self.calibration_library.get(context) is None
            and self.campaign_record(context).get("correction_cap_deg") is not None
        ):
            self.calibration_key = None  # adopt it
            self.refresh_calibration_status()
        self.apply_tilt()
        self.show_lens()

    def keep_with(self, layer, context: CalibrationContext) -> None:
        """Give a layer of the user the fields of a capture, then write the
        campaign in its GeoPackage."""
        if geopackage_of(layer) is None:
            return
        if layer.isModified() or (layer.isEditable() and not layer.commitChanges()):
            self.panel.set_message(
                self.tr("Save the edits of the layer first, then try again."), "error"
            )
            return
        if layer.fields().lookupField("campagne") < 0:
            field = QgsField("campagne", STRING)
            if not layer.dataProvider().addAttributes([field]):
                self.panel.set_message(
                    self.tr("The layer does not accept new fields."), "error"
                )
                return
            layer.updateFields()
        ensure_capture_fields(layer)
        self.write_campaign(layer, context, {})
        self.show_storage()

    def show_storage(self) -> None:
        """Say when what is known of the campaign stays on this computer."""
        layer = self.panel.target_layer()
        local = (
            self.enabled
            and self.current_picture is not None
            and layer is not None
            and (
                geopackage_of(layer) is None
                or layer.fields().lookupField("campagne") < 0
            )
        )
        message = self.tr(
            "The height, lens and position fix of this campaign stay on this "
            "computer: the capture layer is not in a GeoPackage with a "
            "'campagne' field."
        )
        self.panel.show_storage(message if local else "")

    def cleanup(self) -> None:
        """Release the canvas decorations."""
        self._closed = True
        self.sign_in.cancel()
        self.publication.close()
        self.fix.stop()
        self._cancel_search()
        # a closed controller must not answer the layers removed after it
        try:
            self.panel.cbo_layer.layerChanged.disconnect(self._on_layer_chosen)
        except (TypeError, RuntimeError):
            pass
        try:
            QgsProject.instance().layersWillBeRemoved.disconnect(self.on_layers_removed)
            QgsProject.instance().layerTreeRoot().addedChildren.disconnect(
                self.on_layers_changed
            )
            QgsProject.instance().layersRemoved.disconnect(self.on_layers_changed)
        except (TypeError, RuntimeError):
            pass
        canvas = self.iface.mapCanvas()
        bands = (
            self.band_rays,
            self.band_geometry,
            self.band_vertices,
            self.band_suggestions,
            self.found._marks,
            self.found._mark,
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
