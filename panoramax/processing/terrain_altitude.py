#! python3  # noqa: E265

"""Processing: terrain altitude of points, from the Géoplateforme."""

from __future__ import annotations

from qgis.core import (
    NULL,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsFeatureSink,
    QgsField,
    QgsFields,
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
)
from qgis.PyQt.QtCore import QCoreApplication

from panoramax.logic.field_types import DOUBLE, STRING
from panoramax.service.altimetry import AltimetryClient


class TerrainAltitudeAlgorithm(QgsProcessingAlgorithm):
    INPUT = "INPUT"
    OUTPUT = "OUTPUT"

    #: replaced by the tests, to stay off the network
    altimetry_class = AltimetryClient

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)

    def createInstance(self):
        return type(self)()

    def name(self) -> str:
        return "terrain_altitude"

    def displayName(self) -> str:
        return self.tr("Add terrain altitude (IGN)")

    def shortHelpString(self) -> str:
        return self.tr(
            "Adds the altitude of the ground under each point, from the LiDAR HD "
            "terrain model, else from the RGE ALTI (Géoplateforme, France only). "
            "The position of each point is sent to data.geopf.fr."
        )

    def initAlgorithm(self, configuration=None):
        self.addParameter(
            QgsProcessingParameterFeatureSource(
                self.INPUT,
                self.tr("Points"),
                [QgsProcessing.SourceType.TypeVectorPoint],
            )
        )
        self.addParameter(
            QgsProcessingParameterFeatureSink(
                self.OUTPUT, self.tr("Points with their altitude")
            )
        )

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        fields = QgsFields(source.fields())
        fields.append(QgsField("altitude", DOUBLE))
        fields.append(QgsField("source_altitude", STRING))
        sink, destination = self.parameterAsSink(
            parameters,
            self.OUTPUT,
            context,
            fields,
            source.wkbType(),
            source.sourceCrs(),
        )
        transform = QgsCoordinateTransform(
            source.sourceCrs(),
            QgsCoordinateReferenceSystem("EPSG:4326"),
            context.transformContext(),
        )
        features = list(source.getFeatures())
        points = [transform.transform(f.geometry().asPoint()) for f in features]
        try:
            values, label = self.altimetry_class().elevations(points)
        except Exception as error:  # noqa: BLE001 - said to the user as it is
            raise QgsProcessingException(
                self.tr("The IGN altimetry service does not answer: {}").format(error)
            ) from error
        for feature, value in zip(features, values):
            output = QgsFeature(fields)
            output.setGeometry(feature.geometry())
            output.setAttributes(
                feature.attributes()
                + [NULL if value is None else value, label if value is not None else ""]
            )
            sink.addFeature(output, QgsFeatureSink.Flag.FastInsert)
        return {self.OUTPUT: destination}
