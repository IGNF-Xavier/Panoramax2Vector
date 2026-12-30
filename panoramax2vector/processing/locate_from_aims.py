#! python3  # noqa: E265

"""Processing: positions computed from aims taken in pictures."""

from __future__ import annotations

from qgis.core import (
    NULL,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsFeatureSink,
    QgsField,
    QgsFields,
    QgsGeometry,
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
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QCoreApplication

from panoramax2vector.logic.field_types import BOOLEAN, DOUBLE, INTEGER, STRING
from panoramax2vector.logic.locate import locate
from panoramax2vector.logic.photogrammetry import (
    DEFAULT_ANGULAR_ACCURACY_DEG,
    DEFAULT_POSITION_ACCURACY_M,
    Sighting,
    compute_height,
)
from panoramax2vector.logic.terrain import elevations
from panoramax2vector.service.altimetry import AltimetryClient

#: Fields expected in the aims layer: (name, type).
AIM_FIELDS = (
    ("object_id", STRING),
    ("picture_id", STRING),
    ("azimuth", DOUBLE),
    ("elevation", DOUBLE),
    ("tilt_known", BOOLEAN),
)

#: Fields of the located objects: (name, type).
RESULT_FIELDS = (
    ("object_id", STRING),
    ("aims", INTEGER),
    ("accuracy_m", DOUBLE),
    ("angle", DOUBLE),
    ("distances", STRING),
    ("camera_height", DOUBLE),
    ("ground_source", STRING),
    ("radial", DOUBLE),
    ("height", DOUBLE),
    ("warnings", STRING),
    ("notes", STRING),
    ("error", STRING),
)


def _fields(definitions) -> QgsFields:
    fields = QgsFields()
    for name, kind in definitions:
        fields.append(QgsField(name, kind))
    return fields


class LocateFromAimsAlgorithm(QgsProcessingAlgorithm):
    INPUT = "INPUT"
    CAMERA_HEIGHT = "CAMERA_HEIGHT"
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
        return "locate_from_aims"

    def displayName(self) -> str:
        return self.tr("Locate objects from aims")

    def shortHelpString(self) -> str:
        return self.tr(
            "Computes a position for each object from the aims taken in pictures. "
            "Input: points at the shooting positions with the fields object_id, "
            "picture_id, azimuth (degrees from north), elevation (degrees, negative "
            "downwards), tilt_known and optionally apex_elevation, a second angle "
            "towards the top of the object, which gives its height, and "
            "position_accuracy, the accuracy of each shot in meters. One aim is intersected with the terrain, two "
            "or more with each other. Objects that cannot be located have no "
            "geometry and a reason in the 'error' field."
        )

    def flags(self):
        return super().flags() | QgsProcessingAlgorithm.Flag.FlagNoThreading

    def initAlgorithm(self, configuration=None):
        self.addParameter(
            QgsProcessingParameterFeatureSource(
                self.INPUT,
                self.tr("Aims"),
                [QgsProcessing.SourceType.TypeVectorPoint],
            )
        )
        for name, label, default in (
            (self.CAMERA_HEIGHT, self.tr("Camera height, for single aims (m)"), 1.6),
            (
                self.ANGULAR_ACCURACY,
                self.tr("Accuracy of an aim (degrees)"),
                DEFAULT_ANGULAR_ACCURACY_DEG,
            ),
            (
                self.POSITION_ACCURACY,
                self.tr("Accuracy of shooting positions (m)"),
                DEFAULT_POSITION_ACCURACY_M,
            ),
        ):
            self.addParameter(
                QgsProcessingParameterNumber(
                    name,
                    label,
                    QgsProcessingParameterNumber.Type.Double,
                    defaultValue=default,
                    minValue=0,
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
            QgsProcessingParameterFeatureSink(self.OUTPUT, self.tr("Located objects"))
        )

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        missing = [
            name
            for name, _kind in AIM_FIELDS[:4]
            if source.fields().lookupField(name) < 0
        ]
        if missing:
            raise QgsProcessingException(
                self.tr("Missing fields in the aims: {}").format(", ".join(missing))
            )

        height = self.parameterAsDouble(parameters, self.CAMERA_HEIGHT, context)
        angular = self.parameterAsDouble(parameters, self.ANGULAR_ACCURACY, context)
        position = self.parameterAsDouble(parameters, self.POSITION_ACCURACY, context)
        dem = self.parameterAsRasterLayer(parameters, self.DEM, context)
        client = (
            self.altimetry_class()
            if self.parameterAsBool(parameters, self.USE_IGN, context)
            else None
        )

        def terrain(points):
            return elevations(points, dem, client)

        wgs84 = QgsCoordinateReferenceSystem("EPSG:4326")
        sink, destination = self.parameterAsSink(
            parameters,
            self.OUTPUT,
            context,
            _fields(RESULT_FIELDS),
            QgsWkbTypes.Type.PointZ,
            wgs84,
        )

        transform = QgsCoordinateTransform(
            source.sourceCrs(), wgs84, context.transformContext()
        )
        has_tilt = source.fields().lookupField("tilt_known") >= 0
        has_top = source.fields().lookupField("apex_elevation") >= 0
        has_accuracy = source.fields().lookupField("position_accuracy") >= 0
        objects: dict = {}
        tops: dict = {}
        for feature in source.getFeatures():
            origin = transform.transform(QgsPointXY(feature.geometry().asPoint()))
            if has_top and feature["apex_elevation"] not in (None, NULL):
                position = len(objects.get(str(feature["object_id"]), []))
                tops[str(feature["object_id"])] = (
                    position,
                    float(feature["apex_elevation"]),
                )
            objects.setdefault(str(feature["object_id"]), []).append(
                Sighting(
                    picture_id=str(feature["picture_id"]),
                    origin=origin,
                    azimuth=float(feature["azimuth"]),
                    elevation=float(feature["elevation"]),
                    tilt_known=bool(feature["tilt_known"]) if has_tilt else True,
                    position_accuracy=(
                        float(feature["position_accuracy"])
                        if has_accuracy
                        and feature["position_accuracy"] not in (None, NULL)
                        else None
                    ),
                )
            )

        for number, (object_id, sightings) in enumerate(objects.items()):
            if feedback.isCanceled():
                break
            feedback.setProgress(100 * number / len(objects))
            located = locate(sightings, angular, position, height, terrain)
            output = self._feature(object_id, sightings, located)
            if object_id in tops and located.result is not None:
                position, apex = tops[object_id]
                height = compute_height(
                    located.result.distances[position],
                    sightings[position].elevation,
                    apex,
                )
                if height > 0:
                    output["height"] = height
            sink.addFeature(output, QgsFeatureSink.Flag.FastInsert)
        return {self.OUTPUT: destination}

    @staticmethod
    def _feature(object_id: str, sightings: list, located) -> QgsFeature:
        feature = QgsFeature(_fields(RESULT_FIELDS))
        feature["object_id"] = object_id
        feature["aims"] = len(sightings)
        feature["error"] = located.error
        result = located.result
        if result is None:
            return feature
        feature.setGeometry(
            QgsGeometry(
                QgsPoint(
                    result.point.x(),
                    result.point.y(),
                    located.ground_elevation or 0.0,
                )
            )
        )
        feature["accuracy_m"] = result.horizontal_accuracy
        feature["angle"] = result.intersection_angle
        feature["distances"] = ";".join(repr(value) for value in result.distances)
        feature["camera_height"] = located.camera_height
        feature["ground_source"] = located.ground_source
        if located.ground_elevation is None:
            feature["ground_source"] = None
        feature["radial"] = located.radial
        feature["warnings"] = "\n".join(result.warnings)
        feature["notes"] = "\n".join(located.notes)
        return feature
