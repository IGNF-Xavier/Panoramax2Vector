#! python3  # noqa: E265

"""Processing: move captured objects by the position fix of their campaign."""

from __future__ import annotations

import json
import math

from qgis.core import (
    NULL,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsFeatureSink,
    QgsField,
    QgsFields,
    QgsGeometry,
    QgsPointXY,
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingOutputNumber,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterDefinition,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterFile,
    QgsProcessingParameterString,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QCoreApplication

from panoramax2vector.logic import aims, position_fix, shapes
from panoramax2vector.logic.campaigns import read_campaign
from panoramax2vector.logic.field_types import INTEGER
from panoramax2vector.logic.photogrammetry import LocalFrame

CAMPAIGN_FIELD = "campagne"
#: id of the object moved, in an output holding only those
SOURCE_ID = "fid_source"
#: a corner this far from where the shape puts it was edited by hand, in meters
EDITED_M = 0.05


def move_geometry(geometry: QgsGeometry, moves: list, transform) -> QgsGeometry:
    """A geometry with each vertex moved by meters.

    :param moves: (east, north) per vertex, in the order of the aims; the
        closing vertex of a ring takes the move of the first one
    :param transform: from WGS84 to the coordinate system of the geometry
    """
    result = QgsGeometry(geometry)
    for index, vertex in enumerate(list(geometry.vertices())):
        shift = moves[index % len(moves)]
        where = transform.transform(
            QgsPointXY(vertex.x(), vertex.y()),
            QgsCoordinateTransform.TransformDirection.ReverseTransform,
        )
        where = transform.transform(position_fix.moved(where, shift))
        point = vertex.clone()
        point.setX(where.x())
        point.setY(where.y())
        result.get().moveVertex(_vertex_id(result, index), point)
    return result


def _vertex_id(geometry: QgsGeometry, index: int):
    _found, identifier = geometry.vertexIdFromVertexNr(index)
    return identifier


def move_closed_surface(
    geometry: QgsGeometry, moves: list, transform, shape: str
) -> QgsGeometry:
    """A surface closed from three aimed corners, with each corner moved.

    The corner which was not aimed at follows the three others. A rectangle is
    then closed again, unless its corners were edited since.

    :param moves: (east, north) of the three aimed corners
    """
    (e0, n0), (e1, n1), (e2, n2) = moves
    result = move_geometry(geometry, [*moves, (e0 - e1 + e2, n0 - n1 + n2)], transform)
    if shape != shapes.RECTANGLE:
        return result

    def corners(of: QgsGeometry) -> list:
        return [
            transform.transform(
                QgsPointXY(vertex.x(), vertex.y()),
                QgsCoordinateTransform.TransformDirection.ReverseTransform,
            )
            for vertex in list(of.vertices())[:4]
        ]

    before = corners(geometry)
    frame = LocalFrame(before[0])
    flat = [frame.to_enu(point) for point in before]
    try:
        kept = shapes.fourth_corner(*flat[:3], shape)
        if max(math.dist(a, b) for a, b in zip(kept, flat[2:])) > EDITED_M:
            return result
        closed = shapes.fourth_corner(
            *(frame.to_enu(point) for point in corners(result)[:3]), shape
        )
    except ValueError:  # three corners on a line: no rectangle to keep
        return result
    for index, east_north in zip((2, 3), closed):
        where = transform.transform(frame.to_wgs84(*east_north))
        point = list(result.vertices())[index].clone()
        point.setX(where.x())
        point.setY(where.y())
        result.get().moveVertex(_vertex_id(result, index), point)
    return result


def edited_by_hand(feature, transform) -> bool:
    """Whether the geometry of a feature is no longer where its aims put it.

    Aims which do not keep where each vertex was cannot tell.

    :param transform: from WGS84 to the coordinate system of the geometry
    """
    geometry = feature.geometry()
    try:
        content = json.loads(str(feature[aims.FIELD]))
        kept = [QgsPointXY(*point["position"]) for point in content["points"]]
    except (ValueError, KeyError, TypeError):
        return False
    found = [
        transform.transform(
            QgsPointXY(vertex.x(), vertex.y()),
            QgsCoordinateTransform.TransformDirection.ReverseTransform,
        )
        for vertex in geometry.vertices()
    ]
    frame = LocalFrame(kept[0])
    found = [frame.to_enu(point) for point in found]
    wanted = [frame.to_enu(point) for point in kept]
    surface = geometry.type() == QgsWkbTypes.GeometryType.PolygonGeometry
    shape = content.get("forme")
    if surface and shape in shapes.SHAPES and len(wanted) == 3 and len(found) == 5:
        try:  # the corner which was not aimed at, then the ring closes
            wanted.append(shapes.fourth_corner(*wanted, shape))
        except ValueError:
            return True
    if surface:
        wanted.append(wanted[0])
    if len(found) != len(wanted):
        return True
    return any(math.dist(a, b) > EDITED_M for a, b in zip(found, wanted))


def fixed_feature(
    feature, landmarks: list, transform, campaign: str | None = None
) -> QgsFeature | None:
    """A feature moved by a fix, None when it keeps no aims or does not move.

    :param campaign: only the aims made in it take the fix
    """
    index = feature.fields().lookupField(aims.FIELD)
    text = feature[index] if index >= 0 else None
    if text in (None, NULL, ""):
        return None
    content, moves = position_fix.refit(text, landmarks, _shot_times(feature), campaign)
    if all(abs(east) < 0.005 and abs(north) < 0.005 for east, north in moves):
        return None
    output = QgsFeature(feature)
    geometry = feature.geometry()
    shape = json.loads(content).get("forme")
    # three aims, four corners and the closing one
    corners = sum(1 for _ in geometry.vertices())
    if shape in shapes.SHAPES and len(moves) == 3 and corners == 5:
        output.setGeometry(move_closed_surface(geometry, moves, transform, shape))
    else:
        output.setGeometry(move_geometry(geometry, moves, transform))
    output.setAttribute(index, content)
    summary = feature.fields().lookupField(aims.SUMMARY_FIELD)
    if summary >= 0:
        output.setAttribute(summary, aims.per_camera(content) or None)
    for name, value in zip(
        (position_fix.STATE_FIELD, position_fix.METERS_FIELD),
        position_fix.status(content),
    ):
        where = feature.fields().lookupField(name)
        if where >= 0:
            output.setAttribute(where, value)
    return output


def _shot_times(feature) -> dict:
    """{picture id: when shot}, for aims kept by an earlier version."""
    index = feature.fields().lookupField("photos_sources")
    try:
        photos = json.loads(str(feature[index])) if index >= 0 else []
        found = {
            photo["photo"]: position_fix.parse_time(photo.get("prise_de_vue"))
            for photo in photos
        }
    except (ValueError, KeyError, TypeError):
        return {}
    return {name: time for name, time in found.items() if time is not None}


class ApplyPositionFixAlgorithm(QgsProcessingAlgorithm):
    INPUT = "INPUT"
    CAMPAIGNS = "CAMPAIGNS"
    LANDMARKS = "LANDMARKS"
    CAMPAIGN = "CAMPAIGN"
    ONLY_MOVED = "ONLY_MOVED"
    OUTPUT = "OUTPUT"
    MOVED = "MOVED"
    WITHOUT_AIMS = "WITHOUT_AIMS"
    EDITED = "EDITED"

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)

    def createInstance(self):
        return type(self)()

    def name(self) -> str:
        return "apply_position_fix"

    def displayName(self) -> str:
        return self.tr("Move objects by the position fix of their campaign")

    def shortHelpString(self) -> str:
        return self.tr(
            "Moves captured objects by the position fix measured on landmarks for "
            "their campaign, kept in the table of campaigns of a capture "
            "GeoPackage. Uses the 'campagne' and 'visees' fields. The input layer "
            "is not changed; running it again on its result changes nothing. A "
            "geometry retouched by hand since its aims is left as it is. It "
            "can be run long after the capture; the fields 'recalage' and "
            "'recalage_m' then say what was done."
        )

    def initAlgorithm(self, configuration=None):
        self.addParameter(
            QgsProcessingParameterFeatureSource(
                self.INPUT,
                self.tr("Objects"),
                [QgsProcessing.SourceType.TypeVectorAnyGeometry],
            )
        )
        self.addParameter(
            QgsProcessingParameterFile(
                self.CAMPAIGNS,
                self.tr("Capture GeoPackage holding the table of campaigns"),
                extension="gpkg",
                optional=True,
            )
        )
        self.addParameter(
            QgsProcessingParameterString(
                self.CAMPAIGN, self.tr("Only this campaign"), optional=True
            )
        )
        for parameter in (
            QgsProcessingParameterString(
                self.LANDMARKS,
                self.tr("Landmarks, instead of those of the GeoPackage"),
                optional=True,
            ),
            QgsProcessingParameterBoolean(
                self.ONLY_MOVED, self.tr("Keep only the objects moved"), False
            ),
        ):
            parameter.setFlags(
                parameter.flags() | QgsProcessingParameterDefinition.Flag.FlagAdvanced
            )
            self.addParameter(parameter)
        self.addParameter(
            QgsProcessingParameterFeatureSink(self.OUTPUT, self.tr("Moved objects"))
        )
        self.addOutput(QgsProcessingOutputNumber(self.MOVED, self.tr("Objects moved")))
        self.addOutput(
            QgsProcessingOutputNumber(
                self.WITHOUT_AIMS, self.tr("Objects without kept aims")
            )
        )
        self.addOutput(
            QgsProcessingOutputNumber(
                self.EDITED, self.tr("Objects retouched by hand, left as they are")
            )
        )

    def prepareAlgorithm(self, parameters, context, feedback) -> bool:
        # Read in the interface thread: the layer may belong to the project, and
        # be removed while the algorithm runs in the background.
        source = self.parameterAsSource(parameters, self.INPUT, context)
        if source is None:
            raise QgsProcessingException(
                self.invalidSourceError(parameters, self.INPUT)
            )
        self._fields = QgsFields(source.fields())
        self._wkb_type = source.wkbType()
        self._crs = QgsCoordinateReferenceSystem(source.sourceCrs())
        self._features = list(source.getFeatures())
        return True

    def processAlgorithm(self, parameters, context, feedback):
        if self._fields.lookupField(CAMPAIGN_FIELD) < 0:
            raise QgsProcessingException(
                self.tr("The layer has no field '{}'.").format(CAMPAIGN_FIELD)
            )
        path = self.parameterAsFile(parameters, self.CAMPAIGNS, context)
        given = self.parameterAsString(parameters, self.LANDMARKS, context)
        wanted = self.parameterAsString(parameters, self.CAMPAIGN, context)
        only_moved = self.parameterAsBool(parameters, self.ONLY_MOVED, context)
        if given and not wanted:
            raise QgsProcessingException(
                self.tr("Say which campaign these landmarks belong to.")
            )
        if not given and not path:
            raise QgsProcessingException(
                self.tr("Give the capture GeoPackage, or the landmarks.")
            )
        if given.strip() not in ("", "[]") and not position_fix.loads(given):
            raise QgsProcessingException(self.tr("These landmarks cannot be read."))
        fields = QgsFields(self._fields)
        if only_moved:
            fields.append(QgsField(SOURCE_ID, INTEGER))
        sink, destination = self.parameterAsSink(
            parameters,
            self.OUTPUT,
            context,
            fields,
            self._wkb_type,
            self._crs,
        )
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem("EPSG:4326"),
            self._crs,
            context.transformContext(),
        )
        known, count, without, edited = {}, 0, 0, 0
        total = max(len(self._features), 1)
        for number, feature in enumerate(self._features):
            if feedback.isCanceled():
                break
            feedback.setProgress(100 * number / total)
            code = str(feature[CAMPAIGN_FIELD])
            index = feature.fields().lookupField(aims.FIELD)
            stored = feature[index] if index >= 0 else None
            empty, output = stored in (None, NULL, ""), None
            # each aim takes the fix of the campaign its picture belongs to
            codes = [code] if empty else aims.campaigns(stored, code)
            for one in [one for one in codes if not wanted or one == wanted]:
                if one not in known:
                    known[one] = self._read_fix(path, one, given, feedback)
            if empty:
                without += not wanted or code == wanted
            else:
                try:
                    output = _fix_each_campaign(feature, known, codes, transform)
                    if output is not None and edited_by_hand(feature, transform):
                        output, edited = None, edited + 1
                except ValueError as error:
                    feedback.reportError(f"{feature.id()}: {error}")
            count += output is not None
            written = _written(feature, output, fields if only_moved else None)
            if written is not None:
                sink.addFeature(written, QgsFeatureSink.Flag.FastInsert)
        feedback.pushInfo(self.tr("{} object(s) moved.").format(count))
        if edited:
            feedback.pushInfo(
                self.tr("{} object(s) retouched by hand, left as they are.").format(
                    edited
                )
            )
        return {
            self.OUTPUT: destination,
            self.MOVED: count,
            self.WITHOUT_AIMS: without,
            self.EDITED: edited,
        }

    def _read_fix(self, path, code: str, given: str, feedback) -> list | None:
        """Landmarks of a campaign, saying when the stored ones cannot be read."""
        kept = (read_campaign(path, code) or {}) if not given else {}
        if position_fix.unreadable(kept.get("recalage_reperes")):
            feedback.pushWarning(
                self.tr(
                    "Campaign {}: its landmarks cannot be read, its objects are "
                    "left as they are."
                ).format(code)
            )
        return _landmarks(path, code, given)


def _written(feature, output, only_moved_fields) -> QgsFeature | None:
    """What the output holds of a feature.

    :param output: the feature moved, None when it was not
    :param only_moved_fields: fields of an output keeping only the objects
        moved, None for an output keeping them all
    """
    if only_moved_fields is None:
        return QgsFeature(feature) if output is None else output
    if output is None:
        return None
    moved = QgsFeature(only_moved_fields)
    moved.setGeometry(output.geometry())
    moved.setAttributes(output.attributes() + [feature.id()])
    return moved


def _fix_each_campaign(
    feature, known: dict, codes: list, transform
) -> QgsFeature | None:
    """A feature moved by the fix of each campaign it was aimed at in.

    :param known: {campaign: landmarks, None when it has no fix}
    :param codes: campaigns of the aims of the feature
    :return: None when nothing moves
    """
    output = None
    for code in codes:
        if known.get(code) is None:
            continue
        before = feature if output is None else output
        fixed = fixed_feature(before, known[code], transform, code)
        if fixed is not None:
            output = fixed
    return output


def _landmarks(path: str, code: str, given: str) -> list | None:
    """Landmarks of a campaign, None when no fix was ever measured for it."""
    if given:
        return position_fix.loads(given)
    text = (read_campaign(path, code) or {}).get("recalage_reperes")
    if text in (None, NULL, "") or position_fix.unreadable(text):
        return None
    return position_fix.loads(text)
