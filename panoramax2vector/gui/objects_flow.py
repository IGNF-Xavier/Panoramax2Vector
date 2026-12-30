#! python3  # noqa: E265

"""From the objects boxed in the pictures to captured objects.

The search is the Processing algorithm ``detect_objects``, run in the background.
The proposals are reviewed one after the other, along the way, in the tab where
everything else is captured. A proposal accepted goes through the capture of any
object: the same aims, the same form, the same attributes.
"""

from __future__ import annotations

import json
import re
from contextlib import contextmanager
from functools import partial
from pathlib import Path

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeatureRequest,
    QgsField,
    QgsPointXY,
    QgsProcessingUtils,
    QgsProject,
    QgsRectangle,
    QgsReferencedRectangle,
    QgsSpatialIndex,
    QgsWkbTypes,
)
from qgis.gui import QgsRubberBand
from qgis.PyQt.QtCore import QCoreApplication, QRect, QTimer
from qgis.PyQt.QtGui import QColor

from panoramax2vector.gui.wdg_objects import CROPS
from panoramax2vector.logic import aims, dismissed
from panoramax2vector.logic.campaigns import geopackage_of
from panoramax2vector.logic.catalogue import plain
from panoramax2vector.logic.detected import SIGN_TAG
from panoramax2vector.logic.field_types import STRING
from panoramax2vector.logic.locate import locate
from panoramax2vector.logic.photogrammetry import LocalFrame
from panoramax2vector.processing.detect_objects import MAX_SIDE_M, width_m
from panoramax2vector.processing.runner import start_algorithm

WGS84 = "EPSG:4326"
#: a captured sign this close to a proposal of its code stands for it
CAPTURED_M = 4.0
#: the same for other objects, which may stand in rows
CAPTURED_OBJECT_M = 1.5
#: how far from a proposal the object captured from it is looked for
SAME_BOX_REACH_M = 40.0
#: two aims this close in one picture point at the same box, in degrees: the
#: heading correction may have changed, not the height of the box
SAME_BOX_SITE = 0.1
SAME_BOX_AZIMUTH = 5.0
#: a close-up shows this many times the box, at least so many pixels
CROP_AROUND = {True: 3.0, False: 1.3}  # a sign, anything else
CROP_MIN_PX = 96
NAMES = Path(__file__).parents[1] / "resources" / "signs_fr.json"


def sign_names() -> dict:
    try:
        return json.loads(NAMES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def label_of(code: str, names: dict) -> str:
    """``FR:B6d;FR:M6h`` read as ``B6d · No stopping (+ M6h)``."""
    first, *plates = code.split(";")
    short = first.removeprefix("FR:")
    name = names.get(short.split("[")[0]) if first.startswith("FR:") else None
    label = f"{short} \u00b7 {name}" if name else short
    if plates:
        label += f" (+ {', '.join(p.removeprefix('FR:') for p in plates)})"
    return label


def close_up(pixmap, box, around: float = 3.0):
    """The square around an object, cut out of its picture."""
    width, height = pixmap.width(), pixmap.height()
    left, top, right, bottom = box
    side = max((right - left) * width, (bottom - top) * height) * around
    side = int(min(max(side, CROP_MIN_PX), height))
    x = int((left + right) / 2 * width - side / 2)
    y = int((top + bottom) / 2 * height - side / 2)
    return pixmap.copy(QRect(x, y, side, side))


class ObjectsFlow:
    """The proposals of the last search, and what becomes of each."""

    def __init__(self, controller) -> None:
        self.controller = controller
        self.page = controller.panel.found
        #: number (its rank along the way) to proposal
        self.proposals: dict = {}
        self.names = sign_names()
        self._marks = self._band("#ff9800", 9)
        self._mark = self._band("#d50000", 14)
        #: proposal being captured, None outside a capture
        self.capturing = None
        #: proposal under review, whose pictures show its frame
        self.looked = None
        #: only the objects of this kind are reviewed, all of them when empty
        self.only = ""
        #: the review is set aside to capture other objects
        self.aside = False
        #: the kinds of the layers, while a whole list is being written
        self._kinds = None
        self._reset_memory()
        self.page.searchRequested.connect(self.search)
        self.page.shown.connect(self.show)
        self.page.validateRequested.connect(self.capture)
        self.page.dismissRequested.connect(self.dismiss)
        self.page.fieldEdited.connect(self.field_edited)
        self.page.restoreRequested.connect(self.restore)
        self.page.barChanged.connect(self.bar_changed)
        controller.panel.modeChosen.connect(self.set_mode)
        self.page.stepRequested.connect(self.step)
        self.page.undoRequested.connect(self.undo)
        self.page.typeChosen.connect(self.choose_type)
        self.page.pictureChosen.connect(self.look_at)
        self.page.edited.connect(self.edit)
        self.page.kindChosen.connect(self.choose_kind)
        self.page.backRequested.connect(self.back_to_object)

    def _reset_memory(self) -> None:
        self.edits: dict = {}  # number: (code, plate) chosen by the operator
        self.kinds: dict = {}  # number: key of the kind chosen instead
        self.history: list = []  # what Undo brings back
        self._crops: dict = {}  # (number, picture id): (pixmap, caption)
        self._asked: set = set()
        self._addresses: dict = {}
        self._opening: set = set()  # captures waiting for their picture
        self._completed = 0  # signs given the code computed since
        self.attributes: dict = {}  # number: what the operator filled in
        self._set_aside: dict = {}  # number: proposal not to be shown

    def tr(self, message: str) -> str:
        return QCoreApplication.translate("ObjectsFlow", message)

    # -- what a proposal is -------------------------------------------------

    def is_sign(self, number: int) -> bool:
        return self.proposals[number]["tag"] == SIGN_TAG

    def kinds_now(self) -> list:
        return self.controller.capture_kinds() if self._kinds is None else self._kinds

    @contextmanager
    def _same_kinds(self):
        """Read the kinds once for everything done inside."""
        before, self._kinds = self._kinds, self.kinds_now()
        try:
            yield
        finally:
            self._kinds = before

    def point_kinds(self) -> list:
        return [k for k in self.controller.capture_kinds() if k.vertices == 1]

    def kind_of(self, number: int):
        """The kind of object the operator says a proposal is, None until then.

        The tags are what the author of the box wrote: they inform, the operator
        chooses. The one match made beforehand is for what the Panoramax instance
        detects by itself, the road signs.
        """
        kinds = self.kinds_now()
        one = self.proposals[number]
        chosen = self.kinds.get(number)
        kind = next((k for k in kinds if k.key == chosen), None)
        if kind is not None:
            return kind
        if one["tag"] == SIGN_TAG and one["detection_ia"]:
            for kind in kinds:
                label = plain(kind.label)
                if "panneau" in label and "signalisation" in label:
                    return kind
        return None

    def title_of(self, number: int) -> str:
        if self.is_sign(number):
            code, plate = self.answer(number)
            if not code:
                return self.tr("Road sign, no code yet")
            return label_of(code, self.names) + (f" (+ {plate})" if plate else "")
        kind = self.kind_of(number)
        return kind.label if kind else self.proposals[number]["tag"][4:]

    def _group(self, number: int) -> str:
        sign = self.proposals[number]
        return f"{sign['tag']} {sign['code'].split(';')[0]}"

    def _group_label(self, number: int) -> str:
        sign = self.proposals[number]
        if sign["tag"] != SIGN_TAG:
            return self.title_of(number)
        code = sign["code"].split(";")[0]
        return label_of(code, self.names) if code else self.tr("Signs without a code")

    def _mode(self, number: int) -> str:
        """What is to be captured: "point", "trace" or "untyped"."""
        kind = self.kind_of(number)
        if kind is None:
            return "untyped"
        if kind.vertices > 1:
            return "trace"
        return "point"

    # -- searching ----------------------------------------------------------

    def search(self, min_views: int = 2) -> None:
        self.controller.panel.choose_mode("found")
        self.aside = False
        canvas = self.controller.iface.mapCanvas()
        crs = canvas.mapSettings().destinationCrs()
        area = QgsReferencedRectangle(canvas.extent(), crs)
        wide = width_m(
            QgsCoordinateTransform(
                crs, QgsCoordinateReferenceSystem(WGS84), QgsProject.instance()
            ).transformBoundingBox(canvas.extent())
        )
        if wide > MAX_SIDE_M:
            self.page.set_status(
                self.tr("The map shows {0:.1f} km: zoom in, {1:.1f} km at most.").format(
                    wide / 1000, MAX_SIDE_M / 1000
                )
            )
            return
        path = geopackage_of(self.controller.panel.target_layer())
        self.page.set_busy(True)
        start_algorithm(
            "detect_objects",
            {
                "EXTENT": area,
                "INSTANCE": self.controller.map_tool.instance_url,
                "CAMPAIGNS": str(path) if path else "",
                "CAMERA_HEIGHT": self.controller.session.camera_height,
                "MIN_VIEWS": min_views,
                "OUTPUT": "TEMPORARY_OUTPUT",
            },
            self._found,
        )

    def _found(self, succeeded: bool, results: dict, context) -> None:
        if self.controller._closed:
            return
        self.page.set_busy(False)
        if not succeeded:
            self.page.set_status(
                self.tr(
                    "The search failed: check the network and the Panoramax2Vector log "
                    "of QGIS."
                )
            )
            return
        output = QgsProcessingUtils.mapLayerFromString(results["OUTPUT"], context)
        found = [
            {
                **{name: feature[name] or "" for name in output.fields().names()},
                "point": QgsPointXY(feature.geometry().asPoint()),
                "boxes": json.loads(feature["cadres"] or "{}"),
            }
            for feature in output.getFeatures()
        ]
        found.sort(key=lambda one: one["rang"])
        self._reset_memory()
        self.proposals = dict(enumerate(found))
        near = self._features_near(list(self.proposals.values()))
        captured = [n for n in self.proposals if self._captured(n, near)]
        for number in captured:
            del self.proposals[number]
        records = dismissed.read(self._store_path())
        self._set_aside = {
            number: one
            for number, one in self.proposals.items()
            if any(self._same_box(one, record["visees"]) for record in records)
        }
        for number in self._set_aside:
            del self.proposals[number]
        self.page.set_loaded(True)
        self.page.set_aside(len(self._set_aside))
        self.looked, self.only = None, ""
        self.aside = False
        self.page.set_undo("")
        self._show_rows()
        self._draw()
        self.page.set_status(self._summary(results, len(captured)))
        if self.proposals and self._free():
            self.show(self._nearest())
        else:
            self.page.set_card(None)

    def _summary(self, results: dict, captured: int) -> str:
        """Only what calls for an action, or explains what is missing."""
        said = []
        if self._completed:
            said.append(
                self.tr(
                    "{} codes computed since were added to signs already captured: "
                    "save the layer."
                ).format(self._completed)
            )
        if captured:
            said.append(self.tr("{} already captured.").format(captured))
        if results.get("UNCODED"):
            said.append(
                self.tr(
                    "Some signs have no code yet: Panoramax computes them later. "
                    "Record them as they are, a search in a day or two adds the codes."
                )
            )
        if not self.proposals and not captured:
            said.append(self.tr("Nothing is boxed here, or not in enough pictures."))
        return " ".join(said)

    def _map_centre(self) -> QgsPointXY:
        canvas = self.controller.iface.mapCanvas()
        return QgsCoordinateTransform(
            canvas.mapSettings().destinationCrs(),
            QgsCoordinateReferenceSystem(WGS84),
            QgsProject.instance(),
        ).transform(canvas.extent().center())

    def _nearest(self) -> int:
        """The proposal under review starts from: the closest to the middle."""
        centre = self._map_centre()
        frame = LocalFrame(centre)
        return min(
            self.visible(),
            key=lambda n: frame.distance(centre, self.proposals[n]["point"]),
        )

    def _features_near(self, proposals: list) -> list:
        """What the capture layers hold around these proposals, read once.

        :return: (layer, comment index, aims index, spatial index, features by
            id, to WGS84, from WGS84) for each layer holding something there
        """
        if not proposals:
            return []
        frame = LocalFrame(proposals[0]["point"])
        offsets = [frame.to_enu(one["point"]) for one in proposals]
        wide = SAME_BOX_REACH_M
        easts, norths = [e for e, _ in offsets], [n for _, n in offsets]
        area = QgsRectangle(
            frame.to_wgs84(min(easts) - wide, min(norths) - wide),
            frame.to_wgs84(max(easts) + wide, max(norths) + wide),
        )
        wgs84 = QgsCoordinateReferenceSystem(WGS84)
        found = []
        for layer in self.controller.capture_layers():
            fields = layer.fields()
            comment = fields.lookupField("commentaire")
            seen = fields.lookupField("visees")
            if comment < 0 and seen < 0:
                continue
            there = QgsCoordinateTransform(wgs84, layer.crs(), QgsProject.instance())
            request = QgsFeatureRequest(there.transformBoundingBox(area))
            features = {f.id(): f for f in layer.getFeatures(request)}
            if not features:
                continue
            index = QgsSpatialIndex()
            for feature in features.values():
                index.addFeature(feature)
            back = QgsCoordinateTransform(layer.crs(), wgs84, QgsProject.instance())
            found.append((layer, comment, seen, index, features, back, there))
        return found

    def _captured(self, number: int, near: list | None = None) -> bool:
        """Whether a layer already holds this object.

        A sign captured before its code was computed receives it here.

        :param near: the features around, when several proposals are looked up
        """
        one = self.proposals[number]
        if near is None:
            near = self._features_near([one])
        sign = one["tag"] == SIGN_TAG
        code = one["code"].split(";")[0]
        reach_m = CAPTURED_M if sign and code else CAPTURED_OBJECT_M
        frame = LocalFrame(one["point"])
        wide = SAME_BOX_REACH_M
        reach = QgsRectangle(
            frame.to_wgs84(-wide, -wide), frame.to_wgs84(wide, wide)
        )
        # B1 is not B14
        written = re.compile(re.escape(code) + r"(?!\w)") if code else None
        for layer, comment, seen, index, features, back, there in near:
            for found in index.intersects(there.transformBoundingBox(reach)):
                feature = features[found]
                if written and comment >= 0 and written.search(str(feature[comment])):
                    where = back.transform(feature.geometry().boundingBox().center())
                    if frame.distance(one["point"], where) <= reach_m:
                        return True
                if seen < 0 or not self._same_box(one, str(feature[seen])):
                    continue
                if code:
                    self._complete(layer, feature, number)
                return True
        return False

    def _same_box(self, one: dict, recorded: str) -> bool:
        """Whether recorded aims point at a box of a proposal."""
        if not any(name in recorded for name in one["boxes"]):
            return False
        try:
            content = aims.parse(recorded)
            points = content["points"]
        except (ValueError, KeyError, TypeError):
            return False
        # captured from the annotation itself: the clicks are on the ground
        frames = content.get("annotation") or {}
        if any(frames.get(name) == list(box) for name, box in one["boxes"].items()):
            return True
        mine = {aim.picture_id: aim for aim in self._aims(one)}
        for point in points:
            for aim in point["aims"]:
                other = mine.get(aim.picture_id)
                if (
                    other is not None
                    and abs(aim.elevation - other.elevation) < SAME_BOX_SITE
                    and abs((aim.azimuth - other.azimuth + 180) % 360 - 180)
                    < SAME_BOX_AZIMUTH
                ):
                    return True
        return False

    def _complete(self, layer, feature, number: int) -> None:
        """Write the code of a sign captured without one, nothing else is changed."""
        fields = layer.fields()
        comment = fields.lookupField("commentaire")
        field = fields.lookupField("code_panneau")
        waiting = comment >= 0 and str(feature[comment]).startswith(
            self.tr("Sign, no code yet")
        )
        # a code chosen by hand stays
        empty = str(feature[field] or "") in ("", "NULL") if field >= 0 else waiting
        if not empty or not (layer.isEditable() or layer.startEditing()):
            return
        code, plate = self.answer(number)
        if field >= 0:
            layer.changeAttributeValue(feature.id(), field, code)
        plate_field = fields.lookupField("plaquette")
        if plate and plate_field >= 0:
            if str(feature[plate_field] or "") in ("", "NULL"):
                layer.changeAttributeValue(feature.id(), plate_field, plate)
        if waiting:
            layer.changeAttributeValue(
                feature.id(), comment, self.tr("Sign {}").format(code)
            )
        layer.triggerRepaint()
        self._completed += 1

    # -- objects nothing frames ----------------------------------------------

    def new_object(self) -> None:
        """Set the review aside and aim at anything, framed or not."""
        controller = self.controller
        if not controller.capture_layers():
            controller.panel.go_to("survey")
            controller.panel.set_message(
                self.tr("Say first what you survey, then add the object."), "warning"
            )
            return
        if not self._free():
            self.page.set_status(
                self.tr("Finish or cancel the object in progress first.")
            )
            return
        self.aside = True
        self.page.set_status("")
        controller.start_by_sight()
        controller.refresh()
        controller.panel.set_message(
            self.tr("New object: click it in a picture, then in another one.")
            if controller.current_picture is not None
            else self.tr("Click on the map to open a picture, then click the object."),
            "info",
        )

    def resume(self) -> None:
        """Back to the objects found."""
        if not self._free():
            self.page.set_status(
                self.tr("Finish or cancel the object in progress first.")
            )
            return
        self.aside = False
        self.page.set_status("")
        visible = self.visible()
        if self.looked in visible:
            self.show(self.looked)
        elif visible:
            self.show(visible[0])
        else:
            self.sync()

    # -- the list and the map -----------------------------------------------

    def visible(self) -> list:
        """Numbers of the proposals under review, along the way."""
        return [
            number
            for number in sorted(self.proposals)
            if not self.only or self._group(number) == self.only
        ]

    def _show_rows(self) -> None:
        with self._same_kinds():
            self._write_rows()

    def _write_rows(self) -> None:
        self.page.set_rows(
            [
                (
                    number,
                    self.title_of(number),
                    self.proposals[number]["vues"],
                    self.proposals[number]["date_prise_de_vue"],
                )
                for number in self.visible()
            ]
        )
        counts: dict = {}
        for number in sorted(self.proposals):
            group = self._group(number)
            label, count = counts.get(group, (self._group_label(number), 0))
            counts[group] = (label, count + 1)
        self.page.set_types(
            [
                (group, label, count)
                for group, (label, count) in sorted(
                    counts.items(), key=lambda one: (-one[1][1], one[1][0])
                )
            ],
            self.only,
        )

    def _draw(self, current: int = -1) -> None:
        """The proposals on the map, the one looked at standing out.

        Marks of the canvas, not a layer: nothing is added to the project.
        """
        for band in (self._marks, self._mark):
            band.reset(QgsWkbTypes.GeometryType.PointGeometry)
        transform = self._to_canvas()
        for number, one in self.proposals.items():
            band = self._mark if number == current else self._marks
            band.addPoint(transform.transform(one["point"]))

    def _to_canvas(self) -> QgsCoordinateTransform:
        canvas = self.controller.iface.mapCanvas()
        return QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(WGS84),
            canvas.mapSettings().destinationCrs(),
            QgsProject.instance(),
        )

    def _band(self, colour: str, size: int) -> QgsRubberBand:
        band = QgsRubberBand(
            self.controller.iface.mapCanvas(), QgsWkbTypes.GeometryType.PointGeometry
        )
        band.setColor(QColor(colour))
        band.setIcon(QgsRubberBand.IconType.ICON_FULL_DIAMOND)
        band.setIconSize(size)
        band.setWidth(2)
        return band

    def mark_at(self, point: QgsPointXY) -> bool:
        """Open the proposal whose mark was clicked on the map.

        :param point: clicked place, in the coordinates of the map
        :return: whether there was one
        """
        if not self.proposals or not self._free():
            return False
        transform = self._to_canvas()
        reach = 10 * self.controller.iface.mapCanvas().mapUnitsPerPixel()
        near = min(
            self.visible(),
            key=lambda n: point.distance(
                transform.transform(self.proposals[n]["point"])
            ),
            default=None,
        )
        if near is None:
            return False
        if point.distance(transform.transform(self.proposals[near]["point"])) > reach:
            return False
        self.show(near)
        return True

    def open(self, number: int) -> None:
        """A frame was clicked in a picture: review its object."""
        if number in self.proposals and self._free():
            if self.only and self._group(number) != self.only:
                self.only = ""
                self._show_rows()
            self.show(number, turn=False)

    def clear(self) -> None:
        """Forget the proposals and their marks."""
        self.proposals, self.capturing, self.looked, self.only = {}, None, None, ""
        self.aside = False
        self._reset_memory()
        self.page.set_loaded(False)
        self.page.set_aside(0)
        self._show_rows()
        self._draw()
        self.page.set_card(None)
        self.page.set_status("")
        self.page.set_undo("")

    # -- looking ------------------------------------------------------------

    def _aims(self, one: dict) -> list:
        """Its aims, the closest first."""
        frame = LocalFrame(one["point"])
        return sorted(
            aims.parse(one["visees"])["points"][0]["aims"],
            key=lambda aim: frame.distance(one["point"], aim.origin),
        )

    def show(self, number: int, turn: bool = True) -> None:
        """Review a proposal.

        :param turn: open its closest picture; not when the one on screen was
            used to ask for it
        """
        if number not in self.proposals:
            return
        self.aside = False
        self.controller.panel.choose_mode("found")
        self.looked = number
        self._leave_aiming()
        self._relocate(number)
        canvas = self.controller.iface.mapCanvas()
        canvas.setCenter(self._to_canvas().transform(self.proposals[number]["point"]))
        canvas.refresh()
        self._draw(number)
        self._show_card(number)
        self.sync()
        current = self.controller.current_picture
        shown = current is not None and current.get_id() in self.pictures()
        if shown:
            self.controller.update_pair()  # its picture is on screen already
        self.controller.refresh_overlay()
        if turn or not shown:
            self.look_at(self._aims(self.proposals[number])[0].picture_id)
        self._load_crops(number)
        self._prepare_next(number)

    def _relocate(self, number: int) -> None:
        """A single aim on the ground follows the camera height of the moment."""
        one = self.proposals[number]
        if not one["une_visee"] or one["sans_position"]:
            return
        session = self.controller.session
        located = locate(
            self._aims(one),
            session.angular_accuracy,
            session.position_accuracy,
            session.camera_height,
        )
        if located.result is not None:
            one["point"] = located.result.point
            one["precision_m"] = round(located.result.horizontal_accuracy, 1)

    def look_at(self, picture_id: str) -> None:
        """Show a picture of the object in the main view, turned to it."""
        aim = self.aim_in(picture_id)
        if aim is not None:
            self.controller.map_tool.open_picture(
                picture_id, aim.azimuth, aim.elevation
            )

    def back_to_object(self) -> None:
        if self.looked in self.proposals:
            self.show(self.looked)

    def _show_card(self, number: int) -> None:
        one = self.proposals[number]
        sign = self.is_sign(number)
        mode = self._mode(number)
        code, plate = self.answer(number)
        visible = self.visible()
        if sign:
            known = [f"FR:{short}" for short in self.names]
            if code and code not in known:
                known.insert(0, code)
            self.page.set_codes([(k, label_of(k, self.names)) for k in known])
        kind = self.kind_of(number)
        # an unknown tag may be anything, a line or a surface too
        self.page.set_kinds(
            [(k.key, k.label) for k in self.controller.capture_kinds()],
            kind.key if kind else "",
        )
        self._show_fields(number)
        self.page.set_card(
            {
                "detected": bool(one["detection_ia"]),
                "number": number,
                "title": self.title_of(number),
                "tags": one["tags"],
                "sign": sign,
                "code": code,
                "plate": plate,
                "mode": mode,
                "hint": self._hint(number, mode),
                "ready": mode != "untyped",
                "top": self.controller.top_expected(kind),
            }
        )
        self.page.select(number)
        self.page.set_progress(
            visible.index(number) + 1 if number in visible else 0,
            len(visible),
            len(self.history),
        )
        self._show_quality(one)
        self._show_address(number)
        self.mark_current()

    def _show_fields(self, number: int) -> None:
        """The attributes of the object, known ones filled in."""
        kind = self.kind_of(number)
        layer = QgsProject.instance().mapLayer(kind.layer_id) if kind else None
        if layer is None:
            self.page.fields.clear()
        else:
            known = dict(self.controller._last_values.get(layer.id(), {}))
            known.update(self._said(number))
            known.update(self.attributes.get(number, {}))
            self.page.fields.show_fields(layer, kind.field, known)
        self.page.align_labels()

    def field_edited(self, name: str, value) -> None:
        if self.looked in self.proposals:
            self.attributes.setdefault(self.looked, {})[name] = value

    def _hint(self, number: int, mode: str) -> str:
        """What the card adds about the object."""
        one = self.proposals[number]
        lines = []
        if mode == "untyped":
            lines.append(self.tr("Choose its type."))
        elif mode == "trace":
            lines.append(self.tr("A line or a surface: trace it, point after point."))
        if one["sans_position"] or one["une_visee"]:
            lines.append(
                self.tr(
                    "Framed in one picture only: look for it in the picture on the "
                    "right for your second click."
                )
            )
        return " ".join(lines)

    def _show_quality(self, one: dict) -> None:
        """How well the frames show the object: it is only to find it."""
        views = len(one["boxes"])
        text = (
            self.tr("framed on 1 picture")
            if views == 1
            else self.tr("framed on {} pictures").format(views)
        )
        self.page.set_quality(text, views > 1)

    def _show_address(self, number: int) -> None:
        self.page.set_address(self._addresses.get(number, ""))
        if number in self._addresses or self.proposals[number]["sans_position"]:
            return
        one = self.proposals[number]

        def found(text: str) -> None:
            if self.proposals.get(number) is one:
                self._addresses[number] = text
                if self.looked == number:
                    self.page.set_address(text)

        self.controller.address_of(one["point"], found)

    # -- close-ups ----------------------------------------------------------

    def _crop_names(self, one: dict) -> list:
        aimed = [aim.picture_id for aim in self._aims(one)]
        names = [name for name in aimed if name in one["boxes"]]
        names += [name for name in one["boxes"] if name not in names]
        return names[:CROPS]

    def _load_crops(self, number: int, keep: bool = True) -> None:
        """Ask for the pictures of an object, to cut its close-ups out of them.

        :param keep: the pictures are about to be looked at, keep them ready
        """
        one = self.proposals[number]
        if keep:
            self._draw_crops()
        map_tool = self.controller.map_tool
        fetch = map_tool.request_picture_by_id if keep else map_tool.preload_picture
        for name in self._crop_names(one):
            if (number, name) not in self._asked:
                self._asked.add((number, name))
                fetch(name, partial(self._cut, number, name, one))

    def _cut(self, number: int, name: str, one: dict, picture, pixmap) -> None:
        if self.controller._closed or self.proposals.get(number) is not one:
            return
        if picture is None or pixmap is None or pixmap.isNull():
            self._asked.discard((number, name))  # asked again next time
            return
        self._crops[(number, name)] = (
            close_up(pixmap, one["boxes"][name], CROP_AROUND[one["tag"] == SIGN_TAG]),
            picture.get_date(),
        )
        if number == self.looked:
            self._draw_crops()

    def _draw_crops(self) -> None:
        one = self.proposals.get(self.looked)
        if one is None:
            return
        current = self.controller.current_picture
        main = current.get_id() if current else None
        crops = []
        for name in self._crop_names(one):
            crop, caption = self._crops.get((self.looked, name), (None, ""))
            crops.append((name, crop, caption, name == main))
        self.page.set_crops(crops)

    def mark_current(self) -> None:
        current = self.controller.current_picture
        name = current.get_id() if current else ""
        self.page.mark(name)
        self.page.set_away(
            bool(name)
            and self.looked in self.proposals
            and name not in self.pictures()
        )

    def _prepare_next(self, number: int) -> None:
        """Have the close-ups of the following object before they are wanted."""
        visible = self.visible()
        if number in visible and len(visible) > 1:
            self._load_crops(
                visible[(visible.index(number) + 1) % len(visible)], keep=False
            )

    def step(self, step: int) -> None:
        visible = self.visible()
        if not visible or not self._free():
            return
        if self.looked in visible:
            self.show(visible[(visible.index(self.looked) + step) % len(visible)])
        else:
            self.show(visible[0])

    def choose_type(self, group: str) -> None:
        self.only = group
        self.page.set_status("")
        self._show_rows()
        visible = self.visible()
        if visible and self._free():
            self.show(visible[0])

    def choose_kind(self, key: str) -> None:
        """The object looked at is of another type than proposed."""
        if self.looked in self.proposals and key:
            self.kinds[self.looked] = key
            self._show_rows()
            self._show_card(self.looked)

    # -- the pictures of an object ------------------------------------------

    def frames_of(self, picture_id: str) -> list:
        """(box, name, proposal to open) of the objects framed in a picture.

        The one looked at cannot be opened again: a click there is an aim.
        """
        frames = []
        here = [n for n in self.visible() if picture_id in self.proposals[n]["boxes"]]
        if not here:
            return frames
        with self._same_kinds():
            for number in here:
                if self.is_sign(number):
                    code = self.answer(number)[0]
                    name = code.removeprefix("FR:") if code else "?"
                else:
                    name = self.title_of(number)
                box = self.proposals[number]["boxes"][picture_id]
                frames.append(
                    (tuple(box), name, -1 if number == self.looked else number)
                )
        return frames

    def pictures(self) -> list:
        """The pictures of the object looked at: framed, then around it.

        None while another object is being captured: the walk goes on as usual.
        """
        one = self.proposals.get(self.looked)
        session = self.controller.session
        if one is None or self.aside:
            return []
        busy = bool(session.vertices) or session.pending is not None
        if busy and self.capturing != self.looked:
            return []
        names = [aim.picture_id for aim in self._aims(one)]
        names += [name for name in one["boxes"] if name not in names]
        if self._wants_aim(one):
            names += self._others(one)
        return list(dict.fromkeys(names))

    def _others(self, one: dict) -> list:
        return [name for name in str(one["voisines"]).split(";") if name]

    def _wants_aim(self, one: dict) -> bool:
        """One frame only: the pictures around may show it a second time."""
        return bool(one["une_visee"])

    def companion(self, picture_id: str, next_id: str | None) -> str | None:
        """The picture to show beside one of the object looked at.

        The next picture of the sequence often does not show the object: both
        views then would not show the same thing. It is kept when it does,
        another picture of the object takes its place otherwise. An object with
        one aim gets the picture best placed for a second one.
        """
        names = self.pictures()
        if picture_id not in names:
            return None
        one = self.proposals[self.looked]
        if self._wants_aim(one):
            first = self._aims(one)[0].picture_id
            others = [n for n in self._others(one) if n != picture_id]
            if others and picture_id == first:
                return others[0]
        if next_id in names:
            return next_id
        return next((name for name in names if name != picture_id), None)

    def aim_in(self, picture_id: str):
        """The aim of the object looked at in a picture, to turn a view to it."""
        one = self.proposals.get(self.looked)
        if one is None:
            return None
        return next(
            (aim for aim in self._aims(one) if aim.picture_id == picture_id), None
        )

    def annotation(self) -> dict | None:
        """The frames of the annotation being captured, kept with the object."""
        one = self.proposals.get(self.capturing)
        if one is None:
            return None
        return {name: list(box) for name, box in one["boxes"].items()}

    def release(self) -> None:
        """What is aimed at from now on is not an annotation any more."""
        self.capturing = None

    # -- answering ----------------------------------------------------------

    def answer(self, number: int) -> tuple:
        """(code, plate) the sign will be recorded with."""
        if number in self.edits:
            return self.edits[number]
        code, *plates = self.proposals[number]["code"].split(";")
        return code, ", ".join(plate.removeprefix("FR:") for plate in plates)

    def edit(self, code: str, plate: str) -> None:
        if self.looked in self.proposals and self.is_sign(self.looked):
            self.edits[self.looked] = (code, plate)
            self._show_fields(self.looked)  # the comment says the code
            self.controller.refresh_overlay()

    def _free(self) -> bool:
        """Whether nothing is in progress which a proposal would disturb."""
        controller = self.controller
        session = controller.session
        return not (
            controller.form is not None
            or controller.calibrating is not None
            or controller.fix.active
            or (session.is_active and (session.vertices or session.pending))
        )

    def sync(self) -> None:
        """Show the mode of what is going on, and the buttons which go with it."""
        controller = self.controller
        session = controller.session
        busy = bool(session.vertices) or session.pending is not None
        if busy or controller.form is not None:
            ours = self.looked in self.proposals and self.capturing == self.looked
            mode = "found" if ours else "new"
        else:
            mode = controller.panel.chosen_mode
        controller.panel.show_mode(mode, self._free())

    def bar_changed(self) -> None:
        """The buttons under the pictures changed, what is said above too."""
        self.controller.panel.show_buttons()
        self.controller.refresh_overlay()

    def hint(self) -> str:
        """What to do now about the annotations, above the buttons."""
        if self.looked not in self.proposals:
            return self.tr("Load the annotations of the area shown on the map.")
        if self.page.asking:
            return self.tr("Why is it set aside?")
        kind = self.kind_of(self.looked)
        if kind is not None and kind.vertices > 1:
            return self.tr("Click each point of the object on the ground.")
        if self.controller.top_expected(kind):
            return self.tr("Click the foot of the object on the ground, then its top.")
        return self.tr("Click the foot of the object, on the ground.")

    def _leave_aiming(self) -> None:
        """A session nothing was aimed in gives way to the annotations."""
        session = self.controller.session
        if session.is_active and not (session.vertices or session.pending):
            self.controller.abort_feature()

    def set_mode(self, mode: str) -> None:
        """The operator chose what to do: survey anything, or check annotations."""
        self.page.ask_reason(False)
        if mode == "found":
            if self._free():
                self._leave_aiming()
            self.resume()
            self.sync()
            self.controller.refresh_overlay()  # what is said follows the mode
            return
        if self._free():
            self._leave_aiming()
        self.aside = True
        self.page.set_status("")
        self.controller.refresh()

    # -- setting aside -------------------------------------------------------

    def _store_path(self):
        """The GeoPackage keeping what is set aside, None when there is none."""
        layers = [self.controller.panel.target_layer()]
        layers += self.controller.capture_layers()
        return next((p for p in map(geopackage_of, layers) if p is not None), None)

    @staticmethod
    def _key(one: dict) -> str:
        return json.dumps(sorted(one["boxes"]))

    def restore(self) -> None:
        """Bring back what was set aside here."""
        if not self._free():
            return
        path = self._store_path()
        for number, one in self._set_aside.items():
            dismissed.remove(path, self._key(one))
            self.proposals[number] = one
        self.history = [done for done in self.history if done[0] != "dismiss"]
        back, self._set_aside = sorted(self._set_aside), {}
        self.page.set_aside(0)
        self._show_undo()
        self._show_rows()
        if back:
            self.show(back[0])

    def dismiss(self, number: int, reason: str = "") -> None:
        if number not in self.proposals:
            return
        position = self._position(number)
        title = self.title_of(number)
        one = self.proposals.pop(number)
        self.history.append(("dismiss", number, one, title))
        self._set_aside[number] = one
        self.page.set_aside(len(self._set_aside))
        said = self.tr("Set aside: it will not be proposed again.")
        path = self._store_path()
        if path is None:
            said = self.tr("Set aside until the next load: no GeoPackage keeps it.")
        else:
            try:
                dismissed.add(path, one["visees"], self._key(one), reason)
            except OSError as error:
                said = str(error)
        self.page.set_status(said)
        self._show_undo()
        if self.capturing == number:
            self.capturing = None
        self._move_on(number, position)

    def _show_undo(self) -> None:
        """Say what Undo would bring back."""
        if not self.history:
            self.page.set_undo("")
            return
        action, _number, _one, title, *_ = self.history[-1]
        text = self.tr("{} added") if action == "save" else self.tr("{} dismissed")
        self.page.set_undo(text.format(title.split(" (")[0]))

    def _position(self, number: int) -> int:
        visible = self.visible()
        return visible.index(number) if number in visible else 0

    def _move_on(self, gone: int, position: int) -> None:
        """Review the proposal which took the place of one answered."""
        if self.only and not self.visible():
            self.only = ""  # this type is done
        self._show_rows()
        visible = self.visible()
        if self.looked != gone and self.looked in self.proposals:
            self._draw(self.looked)
            self._show_card(self.looked)
            return
        self.looked = None
        if visible and self._free():
            self.show(visible[min(position, len(visible) - 1)])
            return
        self._draw()
        self.page.set_card(None)
        self.controller.update_pair()
        self.controller.refresh_overlay()

    def undo(self) -> None:
        """Bring back the last proposal answered."""
        if not self.history or not self._free():
            return
        action, number, one, _title, *saved = self.history.pop()
        self._show_undo()
        if action == "save":
            layer = QgsProject.instance().mapLayer(saved[0])
            if (
                layer is None
                or not layer.isEditable()
                or not layer.getFeature(saved[1]).isValid()
            ):
                self.page.set_status(
                    self.tr("The layer has been saved since: remove the object there.")
                )
                return
            layer.deleteFeature(saved[1])
            layer.triggerRepaint()
        if action == "dismiss":
            dismissed.remove(self._store_path(), self._key(one))
            self._set_aside.pop(number, None)
            self.page.set_aside(len(self._set_aside))
        self.proposals[number] = one
        if self.only and self._group(number) != self.only:
            self.only = ""
        self.page.set_status(self.tr("Proposal brought back."))
        self._show_rows()
        self.show(number)

    # -- capturing ----------------------------------------------------------

    def values(self) -> dict:
        """What a proposal says of the object being captured."""
        one = self.proposals.get(self.capturing)
        vertices = self.controller.session.vertices
        if one is None or not vertices:
            return {}
        return {
            **self._said(self.capturing),
            **self.attributes.get(self.capturing, {}),
        }

    def _said(self, number: int) -> dict:
        """What the annotation itself says, as attributes."""
        one = self.proposals[number]
        if one["tag"] != SIGN_TAG:  # what its author said of it
            return {"commentaire": one["tags"]} if one["tags"] else {}
        code, plate = self.answer(number)
        detected = one["code"].split(";")[0]
        comment = (
            self.tr("Sign {}").format(code) if code else self.tr("Sign, no code yet")
        )
        if plate:
            comment += ", " + self.tr("plate: {}").format(plate)
        if detected and code != detected:
            comment += " " + self.tr("(detected {})").format(detected)
        return {"commentaire": comment, "code_panneau": code, "plaquette": plate}

    def form_title(self, title: str) -> str:
        """The form of a proposal says which one it describes."""
        if self.capturing not in self.proposals:
            return title
        return f"{self.title_of(self.capturing)} \u2014 {title}"

    def capture(self, number: int) -> None:
        """Turn to the object and wait for the operator to click it."""
        one = self.proposals.get(number)
        controller = self.controller
        if one is None:
            return
        if not self._free():
            self.page.set_status(
                self.tr("Finish or cancel the object in progress first.")
            )
            return
        if not controller.capture_layers():
            controller.panel.go_to("survey")
            controller.panel.set_message(
                self.tr("Say first what you survey, then add the object."), "warning"
            )
            return
        if number in self._opening:
            return  # pressed twice
        self._opening.add(number)
        first = self._aims(one)[0]

        def opened(picture, _pixmap) -> None:
            self._opening.discard(number)
            if controller._closed or self.proposals.get(number) is not one:
                return
            if picture is None:
                self.page.set_status(
                    self.tr("The picture cannot be read: try again in a moment.")
                )
                return
            if not self._free():
                return
            controller.map_tool.show_picture(picture)
            controller.viewer.show()
            controller.viewer.pano_widget.center_on_direction(
                first.azimuth, first.elevation
            )
            self.looked = number
            self.begin()

        controller.map_tool.request_picture_by_id(first.picture_id, opened)

    def begin(self) -> bool:
        """The next clicks in the pictures capture the object looked at.

        :return: whether it can be captured
        """
        number, controller = self.looked, self.controller
        if number not in self.proposals or not self._free():
            return False
        if not controller.capture_layers():
            return False
        controller.start_by_sight()
        self.capturing = number
        kind = self.kind_of(number)
        if kind is not None:
            if self.is_sign(number):
                self._make_room(kind.layer_id)
            controller.prepare_kind(kind)
        else:  # said once it is located
            controller.refresh()
        return True

    def _make_room(self, layer_id: str) -> None:
        """Give a layer of an earlier model the fields of a sign."""
        layer = QgsProject.instance().mapLayer(layer_id)
        if layer is None or layer.fields().lookupField("campagne") < 0:
            return  # not made by the plugin: the comment says it all
        missing = [
            QgsField(name, STRING)
            for name in ("code_panneau", "plaquette")
            if layer.fields().lookupField(name) < 0
        ]
        if not missing:
            return
        if layer.isEditable():
            for field in missing:
                layer.addAttribute(field)
        elif layer.dataProvider().addAttributes(missing):
            layer.updateFields()

    def saved(self, layer, feature) -> None:
        """An object was added: drop the proposal it came from."""
        one = self.proposals.get(self.capturing)
        if one is None:
            return
        number, self.capturing = self.capturing, None
        title = self.title_of(number)
        position = self._position(number)
        del self.proposals[number]
        self.history.append(("save", number, one, title, layer.id(), feature.id()))
        self.page.set_status(self.tr("Object captured."))
        self._show_undo()
        # once the capture has finished with this object
        QTimer.singleShot(0, partial(self._next_after_save, number, position))

    def _next_after_save(self, number: int, position: int) -> None:
        if self.controller._closed:
            return
        self.page.setFocus()
        self._move_on(number, position)
