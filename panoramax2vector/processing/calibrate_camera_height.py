#! python3  # noqa: E265

"""Processing: height of a camera, from known sizes aimed at in pictures."""

from __future__ import annotations

from qgis.core import (
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingOutputNumber,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterNumber,
)
from qgis.PyQt.QtCore import QCoreApplication

from panoramax2vector.logic.height_calibration import (
    STRIPE_WIDTH_M,
    CalibrationError,
    camera_height,
    camera_height_from_object,
    combine,
)


def _number(feature, name: str) -> float | None:
    """An optional numeric column: None when absent or empty."""
    if feature.fields().lookupField(name) < 0:
        return None
    value = feature[name]
    # an empty cell is a null QVariant under Qt5
    return None if value is None or str(value) == "NULL" else float(value)


class CalibrateCameraHeightAlgorithm(QgsProcessingAlgorithm):
    INPUT = "INPUT"
    WIDTH = "WIDTH"
    CAMERA_HEIGHT = "CAMERA_HEIGHT"
    SPREAD = "SPREAD"
    MEASURES = "MEASURES"

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)

    def createInstance(self):
        return type(self)()

    def name(self) -> str:
        return "calibrate_camera_height"

    def displayName(self) -> str:
        return self.tr("Calibrate the camera height from a known size")

    def shortHelpString(self) -> str:
        return self.tr(
            "Height of the camera above the ground, from aims at something of known "
            "size. A mark on the road, such as a stripe of a pedestrian crossing "
            "(0.50 m wide in France), takes three points, in the order of the "
            "table: two on one edge, then one on the other edge. An upright object "
            "of known height takes two: its foot, then its top. Columns: "
            "measure_id, azimuth, elevation (degrees, negative downwards); for an "
            "object, height (its real height, m) and, optionally, ground (terrain "
            "altitude at its foot minus under the camera, m). The median of the "
            "measures is given, with half of their spread."
        )

    def initAlgorithm(self, configuration=None):
        self.addParameter(
            QgsProcessingParameterFeatureSource(
                self.INPUT,
                self.tr("Aims"),
                [QgsProcessing.SourceType.TypeVector],
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.WIDTH,
                self.tr("Real width (m)"),
                QgsProcessingParameterNumber.Type.Double,
                defaultValue=STRIPE_WIDTH_M,
                minValue=0.05,
                maxValue=50.0,
            )
        )
        for name, label in (
            (self.CAMERA_HEIGHT, self.tr("Camera height (m)")),
            (self.SPREAD, self.tr("Half spread (m)")),
            (self.MEASURES, self.tr("Measures used")),
        ):
            self.addOutput(QgsProcessingOutputNumber(name, label))

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        width = self.parameterAsDouble(parameters, self.WIDTH, context)
        for name in ("measure_id", "azimuth", "elevation"):
            if source.fields().lookupField(name) < 0:
                raise QgsProcessingException(
                    self.tr("The input has no '{}' column.").format(name)
                )

        measures: dict = {}
        objects: dict = {}  # measure: (known height, ground offset)
        for feature in source.getFeatures():
            measure = str(feature["measure_id"])
            measures.setdefault(measure, []).append(
                (float(feature["azimuth"]), float(feature["elevation"]))
            )
            known = _number(feature, "height")
            if known is not None:
                objects[measure] = (known, _number(feature, "ground") or 0.0)

        reasons = {
            "too_high": self.tr("aim lower, at the road close to the vehicle"),
            "edge_too_short": self.tr("the two points of the first edge are too close"),
            "same_edge": self.tr("the third point must be on the other edge"),
            "too_far": self.tr("this mark is too far: take one closer to the vehicle"),
            "not_above": self.tr("the top is not above the foot"),
            "too_small": self.tr(
                "the object looks too small, or its top is under its foot"
            ),
            "implausible": self.tr("the height found is not plausible"),
        }
        heights, rejected = [], []
        for measure, aims in measures.items():
            if measure in objects:
                if len(aims) != 2:
                    rejected.append(self.tr("an object needs exactly two points"))
                    continue
            elif len(aims) != 3:
                rejected.append(self.tr("a measure needs exactly three points"))
                continue
            try:
                if measure in objects:
                    heights.append(camera_height_from_object(*aims, *objects[measure]))
                else:
                    heights.append(camera_height(*aims, width))
            except CalibrationError as error:
                rejected.append(reasons[error.reason])
                feedback.pushWarning(f"{measure}: {reasons[error.reason]}")
        if not heights:
            raise QgsProcessingException(
                self.tr("No usable measure: {}.").format(
                    rejected[0] if rejected else self.tr("no aim")
                )
            )
        height, spread = combine(heights)
        return {
            self.CAMERA_HEIGHT: round(height, 3),
            self.SPREAD: round(spread, 3),
            self.MEASURES: len(heights),
        }
