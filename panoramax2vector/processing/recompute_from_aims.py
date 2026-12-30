#! python3  # noqa: E265

"""Processing: compute objects again from the aims kept with them."""

from __future__ import annotations

import json

from qgis.core import (
    NULL,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsFeatureSink,
    QgsField,
    QgsFields,
    QgsPoint,
    QgsPointXY,
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterNumber,
    QgsProcessingParameterRasterLayer,
    QgsProcessingParameterString,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QCoreApplication

from panoramax2vector.logic import aims, shapes
from panoramax2vector.logic.field_types import STRING
from panoramax2vector.logic.locate import locate
from panoramax2vector.logic.photogrammetry import (
    DEFAULT_ANGULAR_ACCURACY_DEG,
    DEFAULT_POSITION_ACCURACY_M,
    compute_height,
)
from panoramax2vector.logic.terrain import elevations
from panoramax2vector.service.altimetry import AltimetryClient

#: Fields which take the height of an object.
HEIGHT_FIELDS = ("hauteur", "hauteurObsPoseSol")
CAMPAIGN_FIELD = "campagne"


class RecomputeFromAimsAlgorithm(QgsProcessingAlgorithm):
    INPUT = "INPUT"
    CAMPAIGN = "CAMPAIGN"
    CAMERA_HEIGHT = "CAMERA_HEIGHT"
    HEADING_SHIFT = "HEADING_SHIFT"
    ANGULAR_ACCURACY = "ANGULAR_ACCURACY"
    POSITION_ACCURACY = "POSITION_ACCURACY"
    USE_IGN = "USE_IGN"
    DEM = "DEM"
    OUTPUT = "OUTPUT"

    #: replaced by the tests, to stay off the network
    altimetry_class = AltimetryClient

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)

    def createInstance(self):
        return type(self)()

    def name(self) -> str:
        return "recompute_from_aims"

    def displayName(self) -> str:
        return self.tr("Compute objects again from their aims")

    def shortHelpString(self) -> str:
        return self.tr(
            "Computes the geometry and the height of captured objects again from "
            "the aims kept in their 'visees' field, after a change of camera "
            "height, of heading correction or of terrain model. A camera height and "
            "a turn belong to one campaign and only change the aims made in it: name "
            "it when the objects come from several. An object aimed at from several "
            "campaigns is computed with the settings of each camera, noted in its "
            "'calcul_campagnes' field. The input layer is not changed. Objects "
            "without aims are copied as they are."
        )

    def flags(self):
        return super().flags() | QgsProcessingAlgorithm.Flag.FlagNoThreading

    def initAlgorithm(self, configuration=None):
        self.addParameter(
            QgsProcessingParameterFeatureSource(
                self.INPUT,
                self.tr("Objects"),
                [QgsProcessing.SourceType.TypeVectorAnyGeometry],
            )
        )
        self.addParameter(
            QgsProcessingParameterString(
                self.CAMPAIGN,
                self.tr("Campaign the height and the turn belong to"),
                optional=True,
            )
        )
        for name, label, default, optional in (
            (
                self.CAMERA_HEIGHT,
                self.tr("Camera height (m), empty: as captured"),
                None,
                True,
            ),
            (self.HEADING_SHIFT, self.tr("Turn of the aims (degrees)"), 0.0, False),
            (
                self.ANGULAR_ACCURACY,
                self.tr("Accuracy of an aim (degrees)"),
                DEFAULT_ANGULAR_ACCURACY_DEG,
                False,
            ),
            (
                self.POSITION_ACCURACY,
                self.tr("Accuracy of shooting positions (m)"),
                DEFAULT_POSITION_ACCURACY_M,
                False,
            ),
        ):
            self.addParameter(
                QgsProcessingParameterNumber(
                    name,
                    label,
                    QgsProcessingParameterNumber.Type.Double,
                    defaultValue=default,
                    optional=optional,
                )
            )
        self.addParameter(
            QgsProcessingParameterBoolean(
                self.USE_IGN, self.tr("IGN terrain altitude (France)"), True
            )
        )
        self.addParameter(
            QgsProcessingParameterRasterLayer(
                self.DEM, self.tr("Elevation raster"), optional=True
            )
        )
        self.addParameter(
            QgsProcessingParameterFeatureSink(
                self.OUTPUT, self.tr("Recomputed objects")
            )
        )

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        if source.fields().lookupField(aims.FIELD) < 0:
            raise QgsProcessingException(
                self.tr("The layer has no field '{}'.").format(aims.FIELD)
            )
        wanted = self.parameterAsString(parameters, self.CAMPAIGN, context).strip()
        campaigns = source.fields().lookupField(CAMPAIGN_FIELD)
        if wanted and campaigns < 0:
            raise QgsProcessingException(
                self.tr("The layer has no field '{}'.").format(CAMPAIGN_FIELD)
            )
        dem = self.parameterAsRasterLayer(parameters, self.DEM, context)
        client = (
            self.altimetry_class()
            if self.parameterAsBool(parameters, self.USE_IGN, context)
            else None
        )
        settings = {
            "angular": self.parameterAsDouble(
                parameters, self.ANGULAR_ACCURACY, context
            ),
            "position": self.parameterAsDouble(
                parameters, self.POSITION_ACCURACY, context
            ),
            "height": (
                None
                if parameters.get(self.CAMERA_HEIGHT) is None
                else self.parameterAsDouble(parameters, self.CAMERA_HEIGHT, context)
            ),
            "turn": self.parameterAsDouble(parameters, self.HEADING_SHIFT, context),
            "terrain": lambda points: elevations(points, dem, client),
        }
        features = list(source.getFeatures())
        overridden = settings["height"] is not None or bool(settings["turn"])
        if overridden and not wanted:
            found = {
                code
                for feature in features
                if feature[aims.FIELD] not in (None, NULL, "")
                for code in aims.campaigns(
                    feature[aims.FIELD], _code(feature, campaigns)
                )
            }
            if len(found) > 1:
                raise QgsProcessingException(
                    self.tr(
                        "These objects come from several campaigns ({}): name the "
                        "one this camera height or turn belongs to."
                    ).format(", ".join(sorted(code or "?" for code in found)))
                )
        fields = QgsFields(source.fields())
        if fields.lookupField(aims.SUMMARY_FIELD) < 0:
            fields.append(QgsField(aims.SUMMARY_FIELD, STRING))
        added = fields.count() - source.fields().count()
        sink, destination = self.parameterAsSink(
            parameters,
            self.OUTPUT,
            context,
            fields,
            source.wkbType(),
            source.sourceCrs(),
        )
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem("EPSG:4326"),
            source.sourceCrs(),
            context.transformContext(),
        )
        total, failures, mixed = len(features) or 1, 0, 0
        for number, feature in enumerate(features):
            if feedback.isCanceled():
                break
            feedback.setProgress(100 * number / total)
            output = QgsFeature(fields)
            output.setId(feature.id())
            output.setGeometry(feature.geometry())
            output.setAttributes(feature.attributes() + [None] * added)
            text = feature[aims.FIELD]
            code = _code(feature, campaigns)
            if text not in (None, NULL, "") and (
                not wanted or wanted in aims.campaigns(text, code)
            ):
                original = QgsFeature(output)
                try:
                    mixed += self._recompute(
                        output, text, transform, settings, wanted, code
                    )
                except ValueError as error:
                    failures += 1
                    feedback.reportError(f"{feature.id()}: {error}")
                    output = original
            sink.addFeature(output, QgsFeatureSink.Flag.FastInsert)
        if mixed:
            feedback.pushWarning(
                self.tr(
                    "{} object(s) aimed at from several campaigns: each aim was "
                    "computed with the settings of its own camera, noted in the "
                    "'calcul_campagnes' field."
                ).format(mixed)
            )
        if failures:
            feedback.pushWarning(
                self.tr("{} object(s) could not be computed again.").format(failures)
            )
        return {self.OUTPUT: destination}

    @staticmethod
    def _recompute(
        feature, text, transform, settings: dict, wanted: str, code: str
    ) -> bool:
        """Compute one object again, in place.

        :param wanted: campaign the height and the turn belong to, empty for all
        :param code: the one of the object, for aims which do not say
        :return: whether its aims come from several campaigns
        """
        content = aims.parse(text)
        has_z = QgsWkbTypes.hasZ(feature.geometry().wkbType())
        points, accuracies, heights = [], [], []
        _new_settings(content, settings, wanted, code)
        # noted with the object: the camera of its first aim
        camera = content["points"][0]["aims"][0].camera_height
        for point in content["points"]:
            sightings = point["aims"]
            located = locate(
                sightings,
                settings["angular"],
                settings["position"],
                camera,
                settings["terrain"],
            )
            if located.result is None:
                raise ValueError(located.error)
            height = None
            top = point["top"]
            if top is not None:
                for index, sighting in enumerate(sightings):
                    if sighting.picture_id == top.picture_id:
                        value = compute_height(
                            located.result.distances[index],
                            sighting.elevation,
                            top.elevation,
                        )
                        height = value if value > 0 else None
                        break
            heights.append(height)
            accuracies.append(located.result.horizontal_accuracy)
            where = transform.transform(QgsPointXY(located.result.point))
            altitude = (located.ground_elevation or 0.0) + (
                height if height and point["top_in_z"] else 0.0
            )
            points.append(
                QgsPoint(where.x(), where.y(), altitude)
                if has_z
                else QgsPoint(where.x(), where.y())
            )

        if content.get("forme") and len(points) == 3:
            points = shapes.complete_ring(
                points, transform.destinationCrs(), content["forme"]
            )
        feature.setGeometry(aims.assemble(points, feature.geometry().wkbType()))
        content_text = str(text)
        if settings["height"] or settings["turn"]:
            content_text = _updated(content_text, settings, wanted, code)
        summary = aims.per_camera(content_text)
        values = {
            "precision_m": round(max(accuracies), 1),
            "hauteur_camera_m": round(camera, 2),
            aims.SUMMARY_FIELD: summary or None,
            aims.FIELD: content_text,
        }
        measured = [value for value in heights if value is not None]
        if measured:
            values.update({name: round(measured[0], 2) for name in HEIGHT_FIELDS})
        for name, value in values.items():
            index = feature.fields().lookupField(name)
            if index >= 0:
                feature.setAttribute(index, value)
        return len(aims.campaigns(content_text, code)) > 1


def _new_settings(content: dict, settings: dict, wanted: str, code: str) -> None:
    """Give the height and the turn to the aims of the campaign they belong to."""
    for point in content["points"]:
        top = point["top"]
        for sighting in point["aims"] + ([top] if top else []):
            if sighting.camera_height is None:
                sighting.camera_height = content["hauteur_camera_m"]
            if wanted and (sighting.campaign or code) != wanted:
                continue  # another camera: its own settings stand
            sighting.azimuth = (sighting.azimuth + settings["turn"]) % 360.0
            if settings["height"]:
                sighting.camera_height = settings["height"]


def _code(feature, index: int) -> str:
    """Campaign an object is noted with, empty when it says none."""
    value = None if index < 0 else feature[index]
    return "" if value in (None, NULL) else str(value)


def _updated(text: str, settings: dict, wanted: str, code: str) -> str:
    """The kept aims, with the settings they have just been computed with."""
    content = json.loads(text)
    height, turn = settings["height"], settings["turn"]
    heading = content.get("correction_cap_deg", 0.0)
    for point in content["points"]:
        for aim in point["visees"] + [point.get("sommet")]:
            if not aim or (wanted and (aim.get("campagne") or code) != wanted):
                continue
            if turn:
                aim["azimut"] = round((aim["azimut"] + turn) % 360.0, 3)
                aim["correction_cap_deg"] = round(
                    aim.get("correction_cap_deg", heading) + turn, 2
                )
            if height:
                aim["hauteur_m"] = round(height, 3)
    first = content["points"][0]["visees"][0]
    content["hauteur_camera_m"] = first.get("hauteur_m", content["hauteur_camera_m"])
    content["correction_cap_deg"] = first.get("correction_cap_deg", heading)
    return json.dumps(content, ensure_ascii=False, separators=(",", ":"))
