#! python3  # noqa: E265

"""Processing: close surfaces of which three corners were captured."""

from __future__ import annotations

import json

from qgis.core import (
    NULL,
    QgsFeature,
    QgsFeatureSink,
    QgsGeometry,
    QgsLineString,
    QgsMultiPolygon,
    QgsPolygon,
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QCoreApplication

from panoramax2vector.logic import aims, shapes


class CompleteSurfacesAlgorithm(QgsProcessingAlgorithm):
    INPUT = "INPUT"
    SHAPE = "SHAPE"
    OUTPUT = "OUTPUT"

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)

    def createInstance(self):
        return type(self)()

    def name(self) -> str:
        return "complete_surfaces"

    def displayName(self) -> str:
        return self.tr("Close surfaces from three corners")

    def shortHelpString(self) -> str:
        return self.tr(
            "Adds the fourth corner of the polygons which have three, as a "
            "rectangle (right angles, the first side is kept) or as a "
            "parallelogram. Other polygons are copied as they are. The input "
            "layer is not changed."
        )

    def initAlgorithm(self, configuration=None):
        self.addParameter(
            QgsProcessingParameterFeatureSource(
                self.INPUT,
                self.tr("Surfaces"),
                [QgsProcessing.SourceType.TypeVectorPolygon],
            )
        )
        self.addParameter(
            QgsProcessingParameterEnum(
                self.SHAPE,
                self.tr("Shape"),
                [self.tr("Rectangle"), self.tr("Parallelogram")],
                defaultValue=0,
            )
        )
        self.addParameter(
            QgsProcessingParameterFeatureSink(
                self.OUTPUT, self.tr("Closed surfaces")
            )
        )

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        shape = shapes.SHAPES[self.parameterAsEnum(parameters, self.SHAPE, context)]
        if (
            QgsWkbTypes.geometryType(source.wkbType())
            != QgsWkbTypes.GeometryType.PolygonGeometry
        ):
            raise QgsProcessingException(
                self.tr("The input layer must hold surfaces.")
            )
        sink, destination = self.parameterAsSink(
            parameters,
            self.OUTPUT,
            context,
            source.fields(),
            source.wkbType(),
            source.sourceCrs(),
        )
        kept = source.fields().lookupField(aims.FIELD)
        completed = 0
        for feature in source.getFeatures():
            if feedback.isCanceled():
                break
            output = QgsFeature(feature)
            try:
                geometry = _completed(feature.geometry(), source.sourceCrs(), shape)
            except ValueError:
                feedback.reportError(
                    self.tr("{}: the three corners are on a line.").format(feature.id())
                )
                geometry = None
            if geometry is not None:
                output.setGeometry(geometry)
                completed += 1
                text = feature[aims.FIELD] if kept >= 0 else None
                if text not in (None, NULL, ""):
                    output.setAttribute(kept, _with_shape(str(text), shape))
            sink.addFeature(output, QgsFeatureSink.Flag.FastInsert)
        feedback.pushInfo(self.tr("{} surface(s) closed.").format(completed))
        return {self.OUTPUT: destination}


def _completed(geometry, crs, shape: str) -> QgsGeometry | None:
    """The geometry with its triangles closed, None when it has none."""
    parts, changed = [], False
    for part in geometry.constParts():
        ring = part.exteriorRing()
        corners = [ring.pointN(rank) for rank in range(ring.numPoints() - 1)]
        polygon = part.clone()
        if len(corners) == 3:
            corners = shapes.complete_ring(corners, crs, shape)
            outline = QgsLineString(corners + [corners[0]])
            polygon = QgsPolygon()
            polygon.setExteriorRing(outline)
            changed = True
        parts.append(polygon)
    if not changed:
        return None
    if not QgsWkbTypes.isMultiType(geometry.wkbType()):
        return QgsGeometry(parts[0])
    together = QgsMultiPolygon()
    for polygon in parts:
        together.addGeometry(polygon)
    return QgsGeometry(together)


def _with_shape(text: str, shape: str) -> str:
    """The kept aims, saying how the surface was closed."""
    try:
        content = json.loads(text)
        content["forme"] = shape
    except (ValueError, TypeError):
        return text
    return json.dumps(content, ensure_ascii=False, separators=(",", ":"))
