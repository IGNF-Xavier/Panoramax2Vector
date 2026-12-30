#! python3  # noqa: E265

"""Fixing the position of a campaign, from the capture tab.

Aim at a mark of the ground, point where it really is on the orthophotograph:
the shooting positions of the campaign move by the gap.
"""

from __future__ import annotations

import json
import math
from urllib.parse import unquote

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeatureRequest,
    QgsPointXY,
    QgsProcessingUtils,
    QgsProject,
    QgsRasterLayer,
    QgsRectangle,
    QgsVectorLayer,
)
from qgis.gui import QgsVertexMarker
from qgis.PyQt.QtCore import QCoreApplication, Qt
from qgis.PyQt.QtGui import QColor

from panoramax2vector.gui.wdg_settings import (
    FINE_LAYER,
    add_ortho,
    add_public_pcrs,
    has_ortho,
)
from panoramax2vector.logic import aims, position_fix
from panoramax2vector.logic.calibration import context_from_picture
from panoramax2vector.logic.capture_layers import is_target
from panoramax2vector.logic.campaigns import campaign_code, geopackage_of, read_campaign
from panoramax2vector.logic.local_crs import local_crs
from panoramax2vector.processing.apply_position_fix import CAMPAIGN_FIELD, SOURCE_ID
from panoramax2vector.processing.runner import run_algorithm, start_algorithm
from panoramax2vector.toolbelt import PlgOptionsManager

WGS84 = "EPSG:4326"
#: a landmark further than this from where the picture puts it is another one
FURTHEST_M = 30.0
#: half side of the ground shown to point a landmark, in meters
VIEW_M = 12.0
#: how close to a vertex of a vector reference a click snaps to it
SNAP_PX = 12
#: entry of the list of references adding the open PCRS
PUBLIC_PCRS = "public-pcrs"


class PositionFixFlow:
    """The position fixes of the campaigns, and the steps measuring one."""

    def __init__(self, controller) -> None:
        self.controller = controller
        #: campaign being fixed, None outside the steps
        self.context = None
        #: (sighting, computed position) waiting for the point on the map
        self.measured = None
        #: last aim at the mark, to cross with one from another picture
        self.first = None
        self._marker = None
        self._previous_extent = None
        self._read: dict = {}  # (GeoPackage, campaign): landmarks
        #: objects the fix would move, and those it cannot, counted in the
        #: background
        self.movable_count = self.kept_count = 0
        self._counting = self._moving = 0  # tasks still running
        self._generation = 0  # a count asked again makes the older one stale
        self._moved = 0
        self._problem = ""
        self._reference = ""  # id of the layer the landmarks are pointed on
        self._hidden: list = []  # tree nodes hidden to show it
        try:
            self._fixes = dict(
                json.loads(PlgOptionsManager().get_plg_settings().position_fixes)
            )
        except (ValueError, TypeError):
            self._fixes = {}
        # what cannot be read would be written over what the GeoPackage keeps
        self._fixes = {
            code: text
            for code, text in self._fixes.items()
            if not position_fix.unreadable(text)
        }

    # -- what is known ------------------------------------------------------

    @property
    def active(self) -> bool:
        return self.context is not None

    def landmarks(self, context) -> list:
        """Landmarks of a campaign: measured here, else in the GeoPackage."""
        code = campaign_code(context)
        if not code:
            return []
        if code in self._fixes:
            return position_fix.loads(self._fixes[code])
        return self._stored(code) or []

    def _stored(self, code: str) -> list | None:
        """Landmarks the GeoPackage keeps, None when they cannot be read."""
        path = geopackage_of(self.controller.panel.target_layer())
        if path is None:
            return []
        key = (str(path), code)
        if key not in self._read:
            text = (read_campaign(path, code) or {}).get("recalage_reperes")
            self._read[key] = (
                None if position_fix.unreadable(text) else position_fix.loads(text)
            )
        return self._read[key]

    def unreadable(self, context) -> bool:
        """Whether landmarks are kept for a campaign which cannot be read."""
        code = campaign_code(context)
        return bool(code) and self._stored(code) is None

    def _say_unreadable(self) -> None:
        self.controller.panel.set_message(self._unreadable_message(), "error")

    def _unreadable_message(self) -> str:
        return self.tr(
            "The landmarks of this campaign cannot be read in the GeoPackage: "
            "they are left as they are. Correct or empty the field "
            "recalage_reperes first."
        )

    def position_of(self, picture) -> tuple[QgsPointXY, tuple]:
        """Shooting position used for a picture, and the shift it carries."""
        published = QgsPointXY(picture.get_geom())
        # the steps measure against what is published
        if self.active:
            return published, position_fix.NO_SHIFT
        shift = position_fix.shift_for(
            picture, self.landmarks(context_from_picture(picture))
        )
        if shift is None:
            return published, position_fix.NO_SHIFT
        return position_fix.moved(published, shift), shift

    def describe(self, picture) -> str:
        """What the fix does to the picture on screen, for the position line."""
        if picture is None:
            return ""
        context = context_from_picture(picture)
        landmarks = position_fix.active(self.landmarks(context))
        if not landmarks and self.unreadable(context):
            return self._unreadable_message()
        if not landmarks:
            return self._describe_tags(picture)
        shift = position_fix.shift_at(
            landmarks,
            QgsPointXY(picture.get_geom()),
            position_fix.shot_time(picture),
        )
        if getattr(picture, "rtk_fix", False):
            return self.tr("RTK position: left as published.")
        if shift is None:
            return self.tr(
                "Not fixed here: no landmark within {0:.0f} m and {1:.0f} min."
            ).format(position_fix.REACH_M, position_fix.REACH_S / 60)
        return self.tr("Fixed by {0:.1f} m.").format(math.hypot(*shift))

    def _describe_tags(self, picture) -> str:
        """What the fix carried by the tags of a picture does."""
        calibration = getattr(picture, "calibration", None)
        shift = getattr(calibration, "shift", None)
        if shift is None:
            return ""
        if getattr(picture, "rtk_fix", False):
            return self.tr("RTK position: left as published.")
        text = self.tr("Fixed by {0:.1f} m, as the tags of the picture say.").format(
            math.hypot(shift.east, shift.north)
        )
        if shift.reference:
            text += " " + self.tr("Pointed on {0}, {1} landmark(s).").format(
                shift.reference, len(calibration.landmarks)
            )
        return text

    def campaign_fields(self, context) -> dict:
        """Parameters of the campaign record, once a fix has been touched here."""
        code = campaign_code(context)
        if code not in self._fixes:
            return {}
        landmarks = position_fix.loads(self._fixes[code])
        east, north, _spread = position_fix.summary(landmarks)
        return {
            "LANDMARKS": position_fix.dumps(landmarks),
            "SHIFT_EAST": round(east, 3),
            "SHIFT_NORTH": round(north, 3),
            "SHIFT_COUNT": len(position_fix.active(landmarks)),
            "SHIFT_REFERENCE": position_fix.references(landmarks),
        }

    # -- the steps ------------------------------------------------------------

    def start(self) -> None:
        controller = self.controller
        picture = controller.current_picture
        context = None if picture is None else context_from_picture(picture)
        if context is None or not campaign_code(context):
            controller.panel.set_message(
                self.tr("Display a picture first: its campaign is what gets fixed."),
                "warning",
            )
            return
        if controller.session.vertices:
            controller.panel.set_message(
                self.tr("Finish or cancel the object in progress first."), "warning"
            )
            return
        if self.unreadable(context):
            self._say_unreadable()
            return
        controller.close_form()
        if controller.panel.survey_open():
            controller.close_survey()
        controller.stop_calibration()
        controller.session.cancel_pending()
        self.context = context
        self.first = None
        if not has_ortho(QgsProject.instance()):
            add_ortho(QgsProject.instance())
        self.measured = None
        self._reference = self._default_reference()
        self._reveal_reference()
        self.show()
        controller.refresh_overlay()

    def stop(self) -> None:
        if not self.active:
            return
        self._release_map()
        self._restore_layers()
        self.context = self.measured = self.first = None
        self.controller.panel.hide_fix()
        self.controller.show_position_accuracy()
        self.controller.refresh_overlay()

    def aim(self, sighting, picture) -> None:
        """A click in a picture while fixing: the foot of a landmark.

        One aim needs the terrain; a second one from another picture crosses
        the first and needs neither the terrain nor the camera height.
        """
        context = context_from_picture(picture)
        if campaign_code(context) != campaign_code(self.context):
            if self.unreadable(context):
                self._say_unreadable()
                return
            self.context = context  # browsed to another campaign: fix that one
            self.first = None
        session = self.controller.session
        previous, self.first = self.first, sighting
        located, shot = None, sighting
        if previous is not None and previous.picture_id != sighting.picture_id:
            located, shot = session.locate([previous, sighting]), previous
        if located is None or located.result is None:
            located, shot = session.locate([sighting]), sighting
        if located.result is None:
            self._release_map()
            self.measured = None
            self.show(
                self.tr("Now aim at the same mark from another picture.")
                if previous is None
                else located.error
            )
            return
        self._release_map()
        self.measured = (shot, QgsPointXY(located.result.point))
        self._mark(self.measured[1])
        self.controller.map_tool.pick = self.point
        self.show()

    def point(self, map_point) -> None:
        """A click on the map: where the landmark really is."""
        if not self.active or self.measured is None:
            return
        map_point, snapped = self._snap(QgsPointXY(map_point))
        true = QgsCoordinateTransform(
            self._canvas().mapSettings().destinationCrs(),
            QgsCoordinateReferenceSystem(WGS84),
            QgsProject.instance(),
        ).transform(QgsPointXY(map_point))
        sighting, computed = self.measured
        layer = QgsProject.instance().mapLayer(self._reference)
        landmark = position_fix.measure(
            sighting.origin,
            computed,
            true,
            sighting.picture_id,
            sighting.time,
            "" if layer is None else layer.name(),
        )
        gap = math.hypot(landmark.east, landmark.north)
        if gap > FURTHEST_M:
            self.show(
                self.tr(
                    "{0:.0f} m from where the picture puts it: point the same mark, "
                    "or aim again."
                ).format(gap)
            )
            return
        self.store(self.landmarks(self.context) + [landmark])
        self._release_map()
        self.measured = self.first = None
        self.show(self.tr("Snapped to a vertex of the reference.") if snapped else "")

    def remove(self) -> None:
        if not self.active:
            return
        self.store([])
        self._release_map()
        self.measured = self.first = None
        self.show()

    def store(self, landmarks: list) -> None:
        """Keep the landmarks of the campaign being fixed."""
        code = campaign_code(self.context)
        self._fixes[code] = position_fix.dumps(landmarks)
        PlgOptionsManager.set_value_from_key("position_fixes", json.dumps(self._fixes))
        controller = self.controller
        controller.write_campaign(controller.panel.target_layer(), self.context, {})
        self._read.clear()

    @property
    def busy(self) -> bool:
        """Whether a task of the fix is still running."""
        return bool(self._counting or self._moving)

    def hint(self) -> str:
        """Instruction displayed above the pictures while fixing."""
        if self.measured is None:
            return self.tr("Aim at a mark of the ground you can also see on the map.")
        return self.tr("Click on the map where this mark really is.")

    def show(self, problem: str = "") -> None:
        """Say the step and what is fixed, and count what it would move."""
        self._problem = problem
        self._count()
        self._render()
        self.controller.refresh_overlay()

    def _render(self) -> None:
        problem = self._problem
        landmarks = self.landmarks(self.context)
        if self.measured is None:
            step = self.tr(
                "1/2: aim at a mark of the ground you can also see on the "
                "reference below: manhole cover, end of a crossing stripe. The "
                "closer, the better."
            )
        else:
            step = self.tr(
                "2/2: click on the map where this mark really is. The orange cross "
                "is where the pictures put it; aiming at the mark in the other "
                "picture first makes the cross surer."
            )
        used = position_fix.active(landmarks)
        lines = []
        if not used:
            lines.append(
                self.tr(
                    "Optional, and it can wait: after capturing, the objects "
                    "already captured follow the fix."
                )
            )
        picture = self.controller.current_picture
        if picture is not None and getattr(picture, "rtk_fix", False):
            lines.append(
                self.tr("These positions are RTK fixed: there is nothing to fix.")
            )
        if not used and any(position_fix.tag_shift(picture)):
            lines.append(
                self.tr(
                    "These pictures already carry a position fix of {0:.1f} m. "
                    "Landmarks set here replace it for the whole campaign."
                ).format(math.hypot(*position_fix.tag_shift(picture)))
            )
        if self.measured is None and not self.controller.height_is_checked():
            lines.append(
                self.tr(
                    "The camera height is not checked: a single aim is only as good "
                    "as it is. Calibrate it first, or take a mark close by."
                )
            )
        if used:
            east, north, spread = position_fix.summary(landmarks)
            lines.append(
                self.tr(
                    "Fix: {0:.1f} m ({1:+.1f} m east, {2:+.1f} m north), "
                    "{3} landmark(s)."
                ).format(math.hypot(east, north), east, north, len(used))
            )
            lines.append(
                self.tr("It holds within {0:.0f} m and {1:.0f} min of them.").format(
                    position_fix.REACH_M, position_fix.REACH_S / 60
                )
            )
            lines.append(self._checked(used, spread))
        kept = self.kept_count
        if used and kept:
            lines.append(
                self.tr(
                    "Objects of this campaign without kept aims, left where they "
                    "are: {0}."
                ).format(kept)
            )
        if self._moving:
            lines.append(self.tr("Moving the objects..."))
        if problem:
            lines.append(problem)
        self.controller.panel.show_fix(
            step,
            "\n".join(lines),
            movable=0 if self._moving else self.movable_count,
            removable=bool(landmarks),
            calibrate=self.measured is None and not self.controller.height_is_checked(),
            references=[(layer.name(), layer.id()) for layer in self.references()]
            + [(self.tr("Add the public PCRS (where there is one)"), PUBLIC_PCRS)],
            reference=self._reference,
        )

    def _checked(self, landmarks: list, spread: float) -> str:
        """How good the fix is between its landmarks."""
        results, _context = run_algorithm(
            "check_position_fix",
            {
                "LANDMARKS": position_fix.dumps(landmarks),
                "OUTPUT": "TEMPORARY_OUTPUT",
            },
        )
        stops, checked = int(results["STOPS"]), int(results["CHECKED"])
        if not checked:
            if stops >= 3:
                return self.tr("The landmarks are too far apart to check one another.")
            text = self.tr(
                "With landmarks in three places, the extension can say how good "
                "the fix is between them."
            )
            if len(landmarks) > 1:
                text = (
                    self.tr("The landmarks differ by up to {0:.1f} m.").format(spread)
                    + " "
                    + text
                )
            return text
        text = self.tr(
            "Check, each landmark found again from the others: median {0:.1f} m, "
            "at worst {1:.1f} m."
        ).format(results["MEDIAN"], results["MAX"])
        if stops > checked:
            text += " " + self.tr("Too far to be checked: {0}.").format(stops - checked)
        return text

    # -- what the landmarks are pointed on -----------------------------------

    def references(self) -> list:
        """Layers of the project which can say where a mark really is."""
        found = []
        for node in QgsProject.instance().layerTreeRoot().findLayers():
            layer = node.layer()
            if isinstance(layer, QgsRasterLayer) or (
                isinstance(layer, QgsVectorLayer)
                and layer.isSpatial()
                # never what was captured: it would confirm its own error
                and layer.fields().lookupField(CAMPAIGN_FIELD) < 0
                and not is_target(layer)
            ):
                found.append(layer)
        return found

    def _default_reference(self) -> str:
        """The one used last, else a PCRS, else the finest orthophotograph."""
        layers = self.references()
        last = PlgOptionsManager().get_plg_settings().fix_reference
        for wanted in (
            lambda layer: layer.name() == last,
            lambda layer: "pcrs" in layer.name().lower(),
            lambda layer: f"LAYER={FINE_LAYER}&" in unquote(layer.source()),
        ):
            found = next((layer.id() for layer in layers if wanted(layer)), None)
            if found:
                return found
        return layers[0].id() if layers else ""

    def set_reference(self, key: str) -> None:
        if not self.active:
            return
        if key == PUBLIC_PCRS:
            layer = add_public_pcrs(QgsProject.instance())
            if layer is None:
                self.show(self.tr("The PCRS of the Géoplateforme does not answer."))
                return
            key = layer.id()
        layer = QgsProject.instance().mapLayer(key)
        if layer is None:
            return
        self._reference = key
        PlgOptionsManager.set_value_from_key("fix_reference", layer.name())
        self._reveal_reference()
        self.show(self._problem)

    def _reveal_reference(self) -> None:
        """Show the reference, hiding for the time of the fix what covers it."""
        self._restore_layers()
        root = QgsProject.instance().layerTreeRoot()
        node = root.findLayer(self._reference) if self._reference else None
        if node is None:
            return
        node.setItemVisibilityCheckedParentRecursive(True)
        if not isinstance(node.layer(), QgsRasterLayer):
            return
        for other in root.findLayers():
            if other.layerId() == self._reference:
                break
            if isinstance(other.layer(), QgsRasterLayer) and other.isVisible():
                other.setItemVisibilityChecked(False)
                self._hidden.append(other.layerId())

    def _restore_layers(self) -> None:
        root = QgsProject.instance().layerTreeRoot()
        for layer_id in self._hidden:
            node = root.findLayer(layer_id)
            if node is not None:
                node.setItemVisibilityChecked(True)
        self._hidden = []

    def _snap(self, map_point: QgsPointXY) -> tuple[QgsPointXY, bool]:
        """The nearest vertex of a vector reference, within a few pixels.

        The layers stored in the same file as the chosen one count too: a
        vector PCRS comes as several of them.
        """
        chosen = QgsProject.instance().mapLayer(self._reference)
        if not isinstance(chosen, QgsVectorLayer):
            return map_point, False
        settings = self._canvas().mapSettings()
        reach = SNAP_PX * settings.mapUnitsPerPixel()
        around = QgsRectangle(
            map_point.x() - reach,
            map_point.y() - reach,
            map_point.x() + reach,
            map_point.y() + reach,
        )
        best, nearest = map_point, reach
        source = chosen.source().split("|")[0]
        for layer in self.references():
            if not isinstance(layer, QgsVectorLayer) or (
                layer.id() != chosen.id() and layer.source().split("|")[0] != source
            ):
                continue
            to_canvas = QgsCoordinateTransform(
                layer.crs(), settings.destinationCrs(), QgsProject.instance()
            )
            rect = to_canvas.transformBoundingBox(
                around, QgsCoordinateTransform.TransformDirection.ReverseTransform
            )
            for feature in layer.getFeatures(QgsFeatureRequest().setFilterRect(rect)):
                for vertex in feature.geometry().vertices():
                    where = to_canvas.transform(QgsPointXY(vertex.x(), vertex.y()))
                    if where.distance(map_point) <= nearest:
                        best, nearest = where, where.distance(map_point)
        return best, best != map_point

    # -- objects already captured -------------------------------------------

    def _start_on_layers(self, done) -> int:
        """Run the fix on each layer holding objects of campaigns, in the background.

        :param done: called with (layer id, succeeded, results, context)
        :return: how many tasks were started
        """
        if not self.active:
            return 0
        code = campaign_code(self.context)
        landmarks = position_fix.dumps(self.landmarks(self.context))
        layers = [
            layer.id()
            for layer in self.controller.vector_layers()
            if layer.fields().lookupField(CAMPAIGN_FIELD) >= 0
        ]
        for layer_id in layers:
            start_algorithm(
                "apply_position_fix",
                {
                    "INPUT": layer_id,
                    "LANDMARKS": landmarks,
                    "CAMPAIGN": code,
                    "ONLY_MOVED": True,
                    "OUTPUT": "TEMPORARY_OUTPUT",
                },
                lambda succeeded, results, context, layer_id=layer_id: done(
                    layer_id, succeeded, results, context
                ),
            )
        return len(layers)

    def _count(self) -> None:
        """Count what the fix would move, without holding the interface."""
        self._generation += 1
        generation = self._generation
        self.movable_count = self.kept_count = self._counting = 0

        def counted(_layer_id, succeeded, results, _context) -> None:
            if generation != self._generation:
                return
            self._counting -= 1
            if succeeded:
                self.movable_count += int(results["MOVED"])
                self.kept_count += int(results["WITHOUT_AIMS"])
            if self.active:
                self._render()

        self._counting = self._start_on_layers(counted)

    def apply(self) -> None:
        """Move the objects of the campaign, as an edit that can be undone."""
        if self._moving or not self.active:
            return
        context = self.context
        self._moved = 0

        def moved(layer_id, succeeded, results, processing) -> None:
            self._moving -= 1
            layer = QgsProject.instance().mapLayer(layer_id)
            if succeeded and layer is not None and results["MOVED"]:
                output = QgsProcessingUtils.mapLayerFromString(
                    results["OUTPUT"], processing
                )
                self._write(layer, list(output.getFeatures()), context)
            if not self._moving and self.active:
                self.show(
                    self.tr(
                        "{0} object(s) moved. Save your edits, or undo them."
                    ).format(self._moved)
                )

        self._moving = self._start_on_layers(moved)
        self._render()

    def _write(self, layer, features: list, context) -> None:
        """Put the moved objects in their layer."""
        if not layer.isEditable() and not layer.startEditing():
            return
        names = (
            aims.FIELD,
            aims.SUMMARY_FIELD,
            position_fix.STATE_FIELD,
            position_fix.METERS_FIELD,
        )
        fields = layer.fields()
        layer.beginEditCommand(self.tr("Position fix of the campaign"))
        for feature in features:
            identifier = feature[SOURCE_ID]
            layer.changeGeometry(identifier, feature.geometry())
            for name in names:
                index = fields.lookupField(name)
                if index >= 0:
                    layer.changeAttributeValue(identifier, index, feature[name])
            self._moved += 1
        layer.endEditCommand()
        layer.triggerRepaint()
        # so that the file of these objects also says how they were moved
        self.controller.write_campaign(layer, context, {})

    # -- map ------------------------------------------------------------------

    def _canvas(self):
        return self.controller.iface.mapCanvas()

    def _mark(self, position: QgsPointXY) -> None:
        """Cross the computed position and come close to it."""
        canvas = self._canvas()
        crs = canvas.mapSettings().destinationCrs()
        to_canvas = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(WGS84), crs, QgsProject.instance()
        )
        where = to_canvas.transform(position)
        self._marker = QgsVertexMarker(canvas)
        self._marker.setIconType(QgsVertexMarker.IconType.ICON_CROSS)
        self._marker.setColor(QColor("#ff6f00"))
        self._marker.setIconSize(16)
        self._marker.setPenWidth(3)
        self._marker.setCenter(where)

        plane = local_crs(position.x(), position.y())
        centre = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(WGS84), plane, QgsProject.instance()
        ).transform(position)
        square = QgsRectangle(
            centre.x() - VIEW_M,
            centre.y() - VIEW_M,
            centre.x() + VIEW_M,
            centre.y() + VIEW_M,
        )
        self._previous_extent = canvas.extent()
        try:
            canvas.setExtent(
                QgsCoordinateTransform(
                    plane, crs, QgsProject.instance()
                ).transformBoundingBox(square)
            )
            canvas.refresh()
        except Exception as error:  # noqa: BLE001 - the zoom is a comfort only
            self.controller.log(
                message=f"Position fix: no zoom on the landmark ({error})",
                log_level=Qgis.MessageLevel.Info,
            )
        canvas.setCursor(Qt.CursorShape.CrossCursor)

    def _release_map(self) -> None:
        """Give the map back: clicks open pictures again, the view returns."""
        self.controller.map_tool.pick = None
        if self._marker is not None:
            self._canvas().scene().removeItem(self._marker)
            self._marker = None
        if self._previous_extent is not None:
            self._canvas().setExtent(self._previous_extent)
            self._canvas().refresh()
            self._previous_extent = None

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)
