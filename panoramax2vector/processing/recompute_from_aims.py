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
            "a turn belong to one campaign: name it, the other objects are then "
            "copied as they are. The input layer is not changed. Objects without "
            "aims are copied as they are."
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
                self.tr("Campaign, empty: every object"),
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
        sink, destination = self.parameterAsSink(
            parameters,
            self.OUTPUT,
            context,
            source.fields(),
            source.wkbType(),
            source.sourceCrs(),
        )
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem("EPSG:4326"),
            source.sourceCrs(),
            context.transformContext(),
        )
        total, failures = source.featureCount() or 1, 0
        changed: set = set()  # campaigns whose objects took the new settings
        for number, feature in enumerate(source.getFeatures()):
            if feedback.isCanceled():
                break
            feedback.setProgress(100 * number / total)
            output = QgsFeature(feature)
            text = feature[aims.FIELD]
            code = "" if campaigns < 0 else str(feature[campaigns])
            if text not in (None, NULL, "") and (not wanted or code == wanted):
                try:
                    self._recompute(output, text, transform, settings)
                    changed.add(code)
                except ValueError as error:
                    failures += 1
                    feedback.reportError(f"{feature.id()}: {error}")
                    output = QgsFeature(feature)
            sink.addFeature(output, QgsFeatureSink.Flag.FastInsert)
        overridden = settings["height"] is not None or settings["turn"]
        if overridden and len(changed) > 1:
            feedback.pushWarning(
                self.tr(
                    "The same camera height and turn were applied to {} campaigns: "
                    "name one to leave the others as they are."
                ).format(len(changed))
            )
        if failures:
            feedback.pushWarning(
                self.tr("{} object(s) could not be computed again.").format(failures)
            )
        return {self.OUTPUT: destination}

    @staticmethod
    def _recompute(feature, text, transform, settings: dict) -> None:
        content = aims.parse(text)
        camera = settings["height"] or content["hauteur_camera_m"]
        has_z = QgsWkbTypes.hasZ(feature.geometry().wkbType())
        points, accuracies, heights = [], [], []
        for point in content["points"]:
            sightings = point["aims"]
            for sighting in sightings + ([point["top"]] if point["top"] else []):
                sighting.azimuth = (sighting.azimuth + settings["turn"]) % 360.0
                if settings["height"]:
                    sighting.camera_height = settings["height"]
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
        values = {
            "precision_m": round(max(accuracies), 1),
            "hauteur_camera_m": round(camera, 2),
        }
        measured = [value for value in heights if value is not None]
        if measured:
            values.update({name: round(measured[0], 2) for name in HEIGHT_FIELDS})
        content_text = text
        if settings["height"] or settings["turn"]:
            content_text = _updated(
                str(text), camera, settings["turn"], bool(settings["height"])
            )
        values[aims.FIELD] = content_text
        for name, value in values.items():
            index = feature.fields().lookupField(name)
            if index >= 0:
                feature.setAttribute(index, value)


def _updated(text: str, camera: float, turn: float, new_height: bool) -> str:
    """The kept aims, with the settings they have just been computed with."""
    content = json.loads(text)
    content["hauteur_camera_m"] = round(camera, 3)
    if turn:
        content["correction_cap_deg"] = round(
            content.get("correction_cap_deg", 0.0) + turn, 2
        )
    for point in content["points"]:
        for aim in point["visees"] + [point.get("sommet")]:
            if not aim:
                continue
            if turn:
                aim["azimut"] = round((aim["azimut"] + turn) % 360.0, 3)
            if new_height:
                aim["hauteur_m"] = round(camera, 3)
    return json.dumps(content, ensure_ascii=False, separators=(",", ":"))
