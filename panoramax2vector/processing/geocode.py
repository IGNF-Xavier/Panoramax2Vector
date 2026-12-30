#! python3  # noqa: E265

"""Processing: address and municipality of objects, from the Géoplateforme."""

from __future__ import annotations

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsFeatureSink,
    QgsField,
    QgsFields,
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingOutputNumber,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
)
from qgis.PyQt.QtCore import QCoreApplication

from panoramax2vector.logic.field_types import STRING
from panoramax2vector.service.geocoding import GeocodingClient

LOCATION_NAMES = ("adresse", "code_postal", "code_insee", "commune")


class GeocodeAlgorithm(QgsProcessingAlgorithm):
    INPUT = "INPUT"
    OVERWRITE = "OVERWRITE"
    OUTPUT = "OUTPUT"
    FAILED = "FAILED"

    #: replaced by the tests, to stay off the network
    geocoder_class = GeocodingClient

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)

    def createInstance(self):
        return type(self)()

    def name(self) -> str:
        return "geocode"

    def displayName(self) -> str:
        return self.tr("Add address and municipality")

    def shortHelpString(self) -> str:
        return self.tr(
            "Fills the fields adresse, code_postal, code_insee and commune. In France "
            "the address is the one of the cadastral parcel the object stands in "
            "front of, otherwise the nearest one within 50 m, otherwise only the "
            "municipality is given (Géoplateforme). Outside France OpenStreetMap "
            "answers, one object a second, without INSEE code: its data is under "
            "the ODbL licence, to be credited. The position of each object is sent "
            "to data.geopf.fr, and outside France to nominatim.openstreetmap.org."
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
            QgsProcessingParameterBoolean(
                self.OVERWRITE, self.tr("Replace values already there"), False
            )
        )
        self.addParameter(
            QgsProcessingParameterFeatureSink(self.OUTPUT, self.tr("Geocoded objects"))
        )
        self.addOutput(
            QgsProcessingOutputNumber(self.FAILED, self.tr("Objects not geocoded"))
        )

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        overwrite = self.parameterAsBool(parameters, self.OVERWRITE, context)
        fields = QgsFields(source.fields())
        for name in LOCATION_NAMES:
            if fields.lookupField(name) < 0:
                fields.append(QgsField(name, STRING))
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
        geocoder = self.geocoder_class()
        total, failures = source.featureCount() or 1, 0
        for number, feature in enumerate(source.getFeatures()):
            if feedback.isCanceled():
                break
            feedback.setProgress(100 * number / total)
            output = QgsFeature(fields)
            output.setGeometry(feature.geometry())
            for index, field in enumerate(source.fields()):
                output[field.name()] = feature[index]
            geometry = feature.geometry()
            if not geometry.isEmpty():
                try:
                    point = geometry.pointOnSurface().asPoint()
                    values = geocoder.locate(transform.transform(point))
                except Exception as error:  # noqa: BLE001 - one object, not all
                    failures += 1
                    feedback.reportError(str(error))
                    values = {}
                for name, value in values.items():
                    index = fields.lookupField(name)
                    if overwrite or not output.attribute(index):
                        output[name] = value
            sink.addFeature(output, QgsFeatureSink.Flag.FastInsert)
        if failures:
            feedback.pushWarning(
                self.tr("{} object(s) could not be geocoded.").format(failures)
            )
        return {self.OUTPUT: destination, self.FAILED: failures}
