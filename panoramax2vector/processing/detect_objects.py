#! python3  # noqa: E265

"""Processing: objects proposed from the boxes Panoramax publishes."""

from __future__ import annotations

import json
import math
from types import SimpleNamespace

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsFeature,
    QgsFeatureSink,
    QgsField,
    QgsFields,
    QgsGeometry,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingOutputNumber,
    QgsProcessingParameterExtent,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFile,
    QgsProcessingParameterNumber,
    QgsProcessingParameterString,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QCoreApplication

from panoramax2vector.logic import aims, kept_tags, measured_tilt, position_fix
from panoramax2vector.logic.calibration import context_from_picture
from panoramax2vector.logic.calibration_tags import annotation_role
from panoramax2vector.logic.campaigns import (
    CHECKED,
    campaign_code,
    measures_of,
    read_campaign,
    read_shots,
)
from panoramax2vector.logic.detected import (
    SIGN_TAG,
    detections,
    find_objects,
    pairs_of,
    read_box,
)
from panoramax2vector.logic.field_types import DOUBLE, INTEGER, STRING
from panoramax2vector.logic.lens import all_lenses
from panoramax2vector.logic.lens_choice import (
    chosen_lens,
    declared_stretched,
    lens_setting,
)
from panoramax2vector.logic.photogrammetry import is_panoramic
from panoramax2vector.model.picture import Picture
from panoramax2vector.service.api_client import ApiClient
from panoramax2vector.toolbelt import PlgOptionsManager

#: Pictures asked for at once; a full answer means the area must be split.
PAGE = 1000
#: Times an area is split in four.
MAX_SPLITS = 5
#: Widest area searched, in meters.
MAX_SIDE_M = 1500.0
#: Other pictures kept with an object, to aim at it again, and how near.
NEIGHBOURS = 6
NEIGHBOUR_M = (2.0, 25.0)
#: A second aim crossing the first at less than this says little.
GOOD_ANGLE_DEG = 14.0

#: Fields of the proposed objects: (name, type).
OBJECT_FIELDS = (
    ("tag", STRING),
    ("code", STRING),
    ("tags", STRING),
    ("detection_ia", INTEGER),
    ("vues", INTEGER),
    ("confiance", DOUBLE),
    ("hauteur_m", DOUBLE),
    ("taille_m", DOUBLE),
    ("orientation", DOUBLE),
    ("precision_m", DOUBLE),
    ("une_visee", INTEGER),
    ("sans_position", INTEGER),
    ("campagne", STRING),
    ("date_prise_de_vue", STRING),
    ("rang", STRING),
    ("campagnes", STRING),
    ("photos", STRING),
    ("visees", STRING),
    ("cadres", STRING),
    ("voisines", STRING),
)


def width_m(rectangle) -> float:
    """Longest side of a WGS84 rectangle, in meters."""
    latitude = math.radians(rectangle.yMinimum())
    return max(
        rectangle.width() * 111320 * math.cos(latitude), rectangle.height() * 111132
    )


def _fields() -> QgsFields:
    fields = QgsFields()
    for name, kind in OBJECT_FIELDS:
        fields.append(QgsField(name, kind))
    return fields


def _neighbours(found, shots: dict) -> list:
    """Other pictures from which to aim at an object again, the best first.

    Those of its sequence which look at it, crossing the first aim well; the ones
    taken before it, where it is still ahead, come first.

    :param shots: {picture id: (sequence, moment, position, heading, field)}
    """
    first = min(
        found.detections,
        key=lambda d: math.hypot(*_offset(d.sighting.origin, found.point)),
    ).sighting
    mine = shots.get(first.picture_id)
    if mine is None:
        return []
    taken = found.pictures()
    ranked = []
    for name, (sequence, moment, position, heading, field_of_view) in shots.items():
        if sequence != mine[0] or name == first.picture_id or name in taken:
            continue
        east, north = _offset(position, found.point)
        distance = math.hypot(east, north)
        if found.unplaced:  # its distance is unknown: the pictures just before
            ranked.append(((moment > mine[1], abs(moment - mine[1])), name))
            continue
        if not NEIGHBOUR_M[0] <= distance <= NEIGHBOUR_M[1]:
            continue
        bearing = math.degrees(math.atan2(east, north))
        off = abs((bearing - heading + 180.0) % 360.0 - 180.0)
        if not is_panoramic(field_of_view) and off > field_of_view / 2.0 - 8.0:
            continue
        crossing = abs((bearing - first.azimuth + 180.0) % 360.0 - 180.0)
        ranked.append(((crossing < GOOD_ANGLE_DEG, moment > mine[1], distance), name))
    return [name for _rank, name in sorted(ranked)[:NEIGHBOURS]]


def _offset(origin, point) -> tuple[float, float]:
    """(east, north) from a position to a point, in meters."""
    latitude = math.radians(origin.y())
    return (
        (point.x() - origin.x()) * 111320 * math.cos(latitude),
        (point.y() - origin.y()) * 111132,
    )


def _tilt_reader(measured: dict):
    """The tilt the operator gave a picture, as the panel applies it.

    :param measured: {picture: measure} kept in the GeoPackage, filled as the
        campaigns are read; those of this computer win
    """
    local = measured_tilt.load(PlgOptionsManager.get_plg_settings().tilt_measures)
    return lambda picture: local.get(picture.id) or measured.get(picture.id)


def _lens_reader(recorded: dict):
    """The lens of each flat picture, as chosen in the panel.

    :param recorded: {campaign: what the GeoPackage keeps of the choice}, filled
        as the pictures are read
    """
    try:
        choices = json.loads(PlgOptionsManager.get_plg_settings().lens_choices)
    except (TypeError, ValueError):
        choices = {}
    choices = choices if isinstance(choices, dict) else {}
    lenses = all_lenses()

    def lens_of(picture):
        if declared_stretched(choices.get(lens_setting(picture))):
            picture.stretched = True  # said by the operator: nothing to read it
        return chosen_lens(
            picture,
            choices,
            lenses,
            recorded.get(campaign_code(context_from_picture(picture)), ""),
        )

    return lens_of


class DetectObjectsAlgorithm(QgsProcessingAlgorithm):
    EXTENT = "EXTENT"
    INSTANCE = "INSTANCE"
    CAMPAIGNS = "CAMPAIGNS"
    CAMERA_HEIGHT = "CAMERA_HEIGHT"
    MIN_VIEWS = "MIN_VIEWS"
    MIN_CONFIDENCE = "MIN_CONFIDENCE"
    SKIPPED = "SKIPPED"
    OUTPUT = "OUTPUT"
    PICTURES = "PICTURES"
    BOXES = "BOXES"
    IGNORED = "IGNORED"
    UNCODED = "UNCODED"

    #: replaced by the tests, to stay off the network
    client_class = ApiClient

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)

    def createInstance(self):
        return type(self)()

    def name(self) -> str:
        return "detect_objects"

    def displayName(self) -> str:
        return self.tr("Propose objects from Panoramax annotations")

    def shortHelpString(self) -> str:
        return self.tr(
            "Reads the boxes published with the pictures of an area, road signs "
            "detected by the instance and objects framed by the contributors with "
            "whatever tags they chose, and crosses the aims of several pictures to place each object. Nothing is "
            "detected on this computer. The result is a list of proposals to "
            "check: an object hidden, unread or seen too few times is missing, and "
            "positions carry the error of the shooting positions. An object framed "
            "in one picture only is placed by its foot, approximately. Give a "
            "capture GeoPackage to use the camera height, heading correction and "
            "position fix of its campaigns."
        )

    def initAlgorithm(self, configuration=None):
        self.addParameter(QgsProcessingParameterExtent(self.EXTENT, self.tr("Area")))
        self.addParameter(
            QgsProcessingParameterString(
                self.INSTANCE,
                self.tr("Panoramax instance"),
                "https://explore.panoramax.fr",
            )
        )
        self.addParameter(
            QgsProcessingParameterFile(
                self.CAMPAIGNS,
                self.tr("Capture GeoPackage, for the settings of its campaigns"),
                optional=True,
                fileFilter="GeoPackage (*.gpkg)",
            )
        )
        for name, label, default, kind, lowest in (
            (
                self.CAMERA_HEIGHT,
                self.tr("Camera height, when the campaign has none (m)"),
                1.6,
                QgsProcessingParameterNumber.Type.Double,
                0,
            ),
            (
                self.MIN_VIEWS,
                self.tr("Pictures which must agree on a detected object"),
                2,
                QgsProcessingParameterNumber.Type.Integer,
                2,
            ),
            (
                self.MIN_CONFIDENCE,
                self.tr("Lowest confidence of a detection (0 to 1)"),
                0.5,
                QgsProcessingParameterNumber.Type.Double,
                0,
            ),
        ):
            self.addParameter(
                QgsProcessingParameterNumber(
                    name, label, kind, defaultValue=default, minValue=lowest
                )
            )
        self.addParameter(
            QgsProcessingParameterString(
                self.SKIPPED,
                self.tr("Objects to leave aside (osm|key=value;osm|key=*)"),
                defaultValue="osm|shop=*",
                optional=True,
            )
        )
        self.addParameter(
            QgsProcessingParameterFeatureSink(self.OUTPUT, self.tr("Proposed objects"))
        )
        for name, label in (
            (self.PICTURES, self.tr("Pictures read")),
            (self.BOXES, self.tr("Boxes used")),
            (self.IGNORED, self.tr("Boxes left aside")),
            (self.UNCODED, self.tr("Road signs without a code")),
        ):
            self.addOutput(QgsProcessingOutputNumber(name, label))

    def _pictures(self, client, area: tuple, feedback, depth: int = 0) -> dict:
        """Search results of an area by picture id, split while they overflow."""
        west, south, east, north = area
        try:
            answer = client.get(
                "api/search",
                {"bbox": f"{west},{south},{east},{north}", "limit": PAGE},
            )
        except Exception as error:  # noqa: BLE001 - said in the words of the server
            raise QgsProcessingException(str(error)) from error
        features = (answer or {}).get("features") or []
        found = {feature["id"]: feature for feature in features}
        if len(features) < PAGE or feedback.isCanceled():
            return found
        if depth >= MAX_SPLITS:
            feedback.pushWarning(
                self.tr("Too many pictures at one place: some were not read.")
            )
            return found
        lon, lat = (west + east) / 2.0, (south + north) / 2.0
        for part in (
            (west, south, lon, lat),
            (lon, south, east, lat),
            (west, lat, lon, north),
            (lon, lat, east, north),
        ):
            found.update(self._pictures(client, part, feedback, depth + 1))
        return found

    def processAlgorithm(self, parameters, context, feedback):
        wgs84 = QgsCoordinateReferenceSystem("EPSG:4326")
        rectangle = self.parameterAsExtent(parameters, self.EXTENT, context, wgs84)
        if rectangle.isNull() or rectangle.isEmpty():
            raise QgsProcessingException(self.tr("The area is empty."))
        area = (
            rectangle.xMinimum(),
            rectangle.yMinimum(),
            rectangle.xMaximum(),
            rectangle.yMaximum(),
        )
        side = width_m(rectangle)
        if side > MAX_SIDE_M:
            raise QgsProcessingException(
                self.tr(
                    "The area is {:.1f} km wide: zoom in, {:.1f} km at most."
                ).format(side / 1000, MAX_SIDE_M / 1000)
            )

        client = self.client_class(
            self.parameterAsString(parameters, self.INSTANCE, context).rstrip("/")
        )
        geopackage = self.parameterAsFile(parameters, self.CAMPAIGNS, context)
        default_height = self.parameterAsDouble(parameters, self.CAMERA_HEIGHT, context)
        confidence = self.parameterAsDouble(parameters, self.MIN_CONFIDENCE, context)
        min_views = self.parameterAsInt(parameters, self.MIN_VIEWS, context)
        written = self.parameterAsString(parameters, self.SKIPPED, context) or ""
        skipped = {tag.strip() for tag in written.split(";") if tag.strip()}

        feedback.setProgress(1)
        features = self._pictures(client, area, feedback)
        feedback.pushInfo(self.tr("{} pictures read.").format(len(features)))

        recorded: dict = {}
        lens_of = _lens_reader(recorded)
        measured: dict = {}
        tilt_of = _tilt_reader(measured)
        settings: dict = {}
        unread_fixes: set = set()  # campaigns whose landmarks cannot be read
        tagged: set = set()  # campaigns whose pictures give the camera height
        stored: dict = {}  # tags each campaign keeps of its pictures
        shots: dict = {}
        detected = []
        unread = ignored = uncoded = left_aside = 0
        for feature in features.values():
            if feedback.isCanceled():
                break
            properties = feature.get("properties") or {}
            annotations = [  # those framing a measure are no objects
                one
                for one in properties.get("annotations") or []
                if not annotation_role(one)
            ]
            try:
                picture = Picture(feature)
            except (KeyError, TypeError, ValueError, AttributeError):
                unread += 1
                continue
            moment = position_fix.shot_time(picture)
            left_aside += bool(picture.calibration.problems)
            if picture.heading is not None:
                shots[picture.id] = (
                    feature.get("collection"),
                    moment or 0.0,
                    picture.geom,
                    float(picture.heading),
                    float(picture.field_of_view or 80),
                )
            if not annotations:
                continue
            for annotation in annotations:
                tag, code, *_ = read_box(annotation, skipped)
                if not tag:
                    ignored += bool(pairs_of(annotation))
                elif tag == SIGN_TAG and not code:
                    uncoded += 1
            code = campaign_code(context_from_picture(picture))
            if code not in stored:
                row = read_campaign(geopackage, code) if geopackage else None
                stored[code] = kept_tags.loads((row or {}).get("tags_photos"))
            kept_tags.restore(picture, stored[code])
            tag = picture.calibration.height
            if code not in settings or (tag is not None and code not in tagged):
                row = read_campaign(geopackage, code) if geopackage else None
                recorded[code] = (row or {}).get("objectif_modele") or ""
                shots_kept = read_shots(geopackage, code) if geopackage else []
                measured.update(measures_of(shots_kept))
                settings[code] = self._settings(
                    row or {}, default_height, None if tag is None else tag.meters
                )
                if position_fix.unreadable((row or {}).get("recalage_reperes")):
                    if code not in unread_fixes:
                        feedback.pushWarning(
                            self.tr(
                                "Campaign {}: its landmarks cannot be read, its "
                                "position fix is not applied."
                            ).format(code)
                        )
                    unread_fixes.add(code)
                if tag is not None:
                    tagged.add(code)
            height, offset, landmarks, instance = settings[code]
            shift = position_fix.shift_for(picture, landmarks) or (0.0, 0.0)
            origin = position_fix.moved(picture.geom, shift)
            detected.extend(
                detection
                for detection in detections(
                    picture,
                    annotations,
                    offset,
                    origin,
                    shift,
                    moment,
                    code,
                    skipped,
                    lens_of,
                    tilt_of,
                    replaced=bool(landmarks),
                )
                if detection.confidence >= confidence
            )
        if unread:
            feedback.pushWarning(
                self.tr("{} pictures could not be read.").format(unread)
            )
        if left_aside:
            feedback.pushWarning(
                self.tr(
                    "{} pictures have a calibration tag which was left aside: "
                    "unreadable, or of another version."
                ).format(left_aside)
            )
        feedback.pushInfo(self.tr("{} boxes of objects.").format(len(detected)))

        found = find_objects(
            detected,
            min_views,
            {code: values[0] for code, values in settings.items()},
            default_height,
            lambda percent: feedback.setProgress(20 + 0.8 * percent),
            feedback.isCanceled,
        )

        sink, destination = self.parameterAsSink(
            parameters,
            self.OUTPUT,
            context,
            _fields(),
            QgsWkbTypes.Type.Point,
            wgs84,
        )
        for one in found:
            height, offset, _landmarks, instance = settings[one.campaign]
            sightings = [d.sighting for d in one.detections]
            feature = QgsFeature(_fields())
            feature.setGeometry(QgsGeometry.fromPointXY(one.point))
            published = [s.position_accuracy for s in sightings]
            published = [value for value in published if value is not None]
            # the one of the positions, and the spread of the aims
            accuracy = math.hypot(max(published) if published else 4.0, one.residual)
            first = min(
                sightings, key=lambda s: math.hypot(*_offset(s.origin, one.point))
            )
            values = {
                "tag": one.tag,
                "code": one.code,
                "tags": next((d.tags for d in one.detections if d.tags), ""),
                "detection_ia": int(any(not d.drawn for d in one.detections)),
                "vues": len(sightings),
                "confiance": round(one.confidence, 2),
                "hauteur_m": round(height + one.above_camera, 2),
                "taille_m": round(one.size, 2),
                "orientation": round(one.facing) % 360,
                "precision_m": round(accuracy, 1),
                "une_visee": int(one.single),
                "sans_position": int(one.unplaced),
                "campagne": one.campaign,
                "date_prise_de_vue": max(s.picture_date for s in sightings),
                # where it stands along the way
                "rang": f"{one.campaign} {(first.time or 0.0):017.3f}",
                "campagnes": ";".join(one.campaigns),
                "photos": ";".join(s.picture_id for s in sightings),
                "visees": aims.record(
                    [SimpleNamespace(sightings=sightings, top=None, point=one.point)],
                    height,
                    offset,
                    instance=instance,
                ),
                "cadres": json.dumps(
                    {
                        d.sighting.picture_id: [round(value, 5) for value in d.box]
                        for d in one.detections + one.framed
                    }
                ),
                "voisines": ";".join(_neighbours(one, shots)),
            }
            for name, value in values.items():
                feature[name] = value
            sink.addFeature(feature, QgsFeatureSink.Flag.FastInsert)
        feedback.pushInfo(self.tr("{} objects proposed.").format(len(found)))
        return {
            self.OUTPUT: destination,
            self.PICTURES: len(features),
            self.BOXES: len(detected),
            self.IGNORED: ignored,
            self.UNCODED: uncoded,
        }

    @staticmethod
    def _settings(
        row: dict, default_height: float, tag_height: float | None = None
    ) -> tuple:
        """(camera height, heading correction, landmarks, instance) of a campaign.

        A height somebody checked in the GeoPackage comes before the one of the
        picture tags, which comes before an unchecked one.
        """
        height = row.get("hauteur_camera_m")
        if tag_height is not None and row.get("hauteur_origine") not in CHECKED:
            height = tag_height
        return (
            float(height or default_height),
            float(row.get("correction_cap_deg") or 0.0),
            position_fix.loads(row.get("recalage_reperes") or ""),
            str(row.get("instance") or ""),
        )
