#! python3  # noqa: E265

"""Processing: measure how far captured objects are from reference points."""

from __future__ import annotations

import math
from statistics import median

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
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterNumber,
    QgsProcessingParameterString,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QCoreApplication

from panoramax2vector.logic.field_types import DOUBLE, STRING
from panoramax2vector.logic.local_crs import local_crs

#: names of the numbers the comparison gives
STATISTICS = ("COUNT", "MEDIAN", "MAX", "MEAN_EAST", "MEAN_NORTH", "SCATTER")


def pair(objects: list, references: list, reach: float, by_name: bool) -> list:
    """Match objects and references, each used once.

    :param objects: list of (name, QgsPointXY) in meters
    :param references: same
    :param reach: furthest a pair may stand apart
    :param by_name: pair equal names instead of the nearest points
    :return: list of (object index, reference index)
    """
    candidates = []
    for i, (name, where) in enumerate(objects):
        for j, (other, there) in enumerate(references):
            distance = math.hypot(where.x() - there.x(), where.y() - there.y())
            if (by_name and name == other) or (not by_name and distance <= reach):
                candidates.append((distance, i, j))
    used_i, used_j, pairs = set(), set(), []
    for _distance, i, j in sorted(candidates):
        if i not in used_i and j not in used_j:
            used_i.add(i)
            used_j.add(j)
            pairs.append((i, j))
    return pairs


def statistics(gaps: list) -> dict:
    """What a list of (east, north) gaps says.

    The mean is the shift shared by the objects, which a position fix removes;
    the scatter is what remains once it is removed.
    """
    if not gaps:
        return dict.fromkeys(STATISTICS, 0.0)
    east = sum(g[0] for g in gaps) / len(gaps)
    north = sum(g[1] for g in gaps) / len(gaps)
    distances = [math.hypot(*g) for g in gaps]
    return {
        "COUNT": len(gaps),
        "MEDIAN": median(distances),
        "MAX": max(distances),
        "MEAN_EAST": east,
        "MEAN_NORTH": north,
        "SCATTER": median(math.hypot(g[0] - east, g[1] - north) for g in gaps),
    }


class ComparePositionsAlgorithm(QgsProcessingAlgorithm):
    INPUT = "INPUT"
    REFERENCE = "REFERENCE"
    FIELD = "FIELD"
    REACH = "REACH"
    OUTPUT = "OUTPUT"

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)

    def createInstance(self):
        return type(self)()

    def name(self) -> str:
        return "compare_positions"

    def displayName(self) -> str:
        return self.tr("Compare positions with reference points")

    def shortHelpString(self) -> str:
        return self.tr(
            "Draws a line from each object to its reference point and gives the "
            "gaps: median, largest, shift shared by all (which a position fix "
            "removes) and scatter left once it is removed. Pairs are made by the "
            "field given, present in both layers, else by the nearest points."
        )

    def initAlgorithm(self, configuration=None):
        for name, label in (
            (self.INPUT, self.tr("Objects")),
            (self.REFERENCE, self.tr("Reference points")),
        ):
            self.addParameter(
                QgsProcessingParameterFeatureSource(
                    name, label, [QgsProcessing.SourceType.TypeVectorPoint]
                )
            )
        self.addParameter(
            QgsProcessingParameterString(
                self.FIELD,
                self.tr("Field pairing the two layers (empty: nearest)"),
                optional=True,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.REACH,
                self.tr("Furthest a pair may stand apart (m)"),
                QgsProcessingParameterNumber.Type.Double,
                defaultValue=10.0,
                minValue=0.1,
            )
        )
        self.addParameter(
            QgsProcessingParameterFeatureSink(self.OUTPUT, self.tr("Gaps"))
        )
        for name in STATISTICS:
            self.addOutput(QgsProcessingOutputNumber(name, name))

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        reference = self.parameterAsSource(parameters, self.REFERENCE, context)
        field = self.parameterAsString(parameters, self.FIELD, context).strip()
        for layer in (source, reference):
            if field and layer.fields().lookupField(field) < 0:
                raise QgsProcessingException(
                    self.tr("The layer has no field '{}'.").format(field)
                )
        first = next(reference.getFeatures(), None)
        if first is None:
            raise QgsProcessingException(self.tr("There is no reference point."))
        # gaps are read in meters, to the east and to the north
        geographic = QgsCoordinateTransform(
            reference.sourceCrs(),
            QgsCoordinateReferenceSystem("EPSG:4326"),
            context.transformContext(),
        ).transform(QgsPointXY(next(first.geometry().vertices())))
        plane = local_crs(geographic.x(), geographic.y())

        def points(layer) -> tuple[list, list]:
            turn = QgsCoordinateTransform(
                layer.sourceCrs(), plane, context.transformContext()
            )
            kept, named = [], []
            for feature in layer.getFeatures():
                if feature.geometry().isEmpty():
                    continue
                where = turn.transform(
                    QgsPointXY(next(feature.geometry().vertices()))
                )
                value = feature[field] if field else feature.id()
                named.append(("" if value == NULL else str(value), where))
                kept.append(feature)
            return kept, named

        features, objects = points(source)
        _references, targets = points(reference)
        pairs = pair(
            objects,
            targets,
            self.parameterAsDouble(parameters, self.REACH, context),
            bool(field),
        )

        fields = QgsFields()
        for name, kind in (
            ("objet", STRING),
            ("reference", STRING),
            ("campagne", STRING),
            ("ecart_m", DOUBLE),
            ("ecart_est_m", DOUBLE),
            ("ecart_nord_m", DOUBLE),
            ("precision_estimee_m", DOUBLE),
        ):
            fields.append(QgsField(name, kind))
        sink, destination = self.parameterAsSink(
            parameters,
            self.OUTPUT,
            context,
            fields,
            QgsWkbTypes.Type.LineString,
            plane,
        )

        def value_of(feature, name):
            index = feature.fields().lookupField(name)
            return None if index < 0 or feature[index] == NULL else feature[index]

        gaps = []
        for i, j in pairs:
            (name, where), (other, there) = objects[i], targets[j]
            east, north = where.x() - there.x(), where.y() - there.y()
            gaps.append((east, north))
            line = QgsFeature(fields)
            line.setGeometry(QgsGeometry.fromPolylineXY([there, where]))
            line.setAttributes(
                [
                    name,
                    other,
                    value_of(features[i], "campagne"),
                    round(math.hypot(east, north), 3),
                    round(east, 3),
                    round(north, 3),
                    value_of(features[i], "precision_m"),
                ]
            )
            sink.addFeature(line, QgsFeatureSink.Flag.FastInsert)

        result = statistics(gaps)
        feedback.pushInfo(
            self.tr(
                "{0} pair(s). Median gap {1:.2f} m, largest {2:.2f} m. Shared "
                "shift {3:+.2f} m east, {4:+.2f} m north; scatter left {5:.2f} m."
            ).format(
                int(result["COUNT"]),
                result["MEDIAN"],
                result["MAX"],
                result["MEAN_EAST"],
                result["MEAN_NORTH"],
                result["SCATTER"],
            )
        )
        left = len(objects) - len(pairs)
        if left:
            feedback.pushWarning(
                self.tr("{} object(s) without a reference point.").format(left)
            )
        return {self.OUTPUT: destination, **result}
