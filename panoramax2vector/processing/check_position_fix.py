#! python3  # noqa: E265

"""Processing: how good a position fix is between its landmarks."""

from __future__ import annotations

from pathlib import Path

import statistics
from datetime import datetime, timezone

from qgis.core import (
    NULL,
    QgsCoordinateReferenceSystem,
    QgsFeature,
    QgsFeatureSink,
    QgsField,
    QgsFields,
    QgsGeometry,
    QgsPointXY,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingOutputNumber,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFile,
    QgsProcessingParameterString,
    QgsVectorLayer,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QCoreApplication

from panoramax2vector.logic import position_fix
from panoramax2vector.logic.campaigns import read_campaign
from panoramax2vector.logic.field_types import DOUBLE, INTEGER, STRING


class CheckPositionFixAlgorithm(QgsProcessingAlgorithm):
    CAMPAIGNS = "CAMPAIGNS"
    CAMPAIGN = "CAMPAIGN"
    LANDMARKS = "LANDMARKS"
    OUTPUT = "OUTPUT"
    STOPS = "STOPS"
    CHECKED = "CHECKED"
    MEDIAN = "MEDIAN"
    MAX = "MAX"

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)

    def createInstance(self):
        return type(self)()

    def name(self) -> str:
        return "check_position_fix"

    def displayName(self) -> str:
        return self.tr("Check the position fix of a campaign")

    def shortHelpString(self) -> str:
        return self.tr(
            "Leaves out each place where landmarks were measured in turn and "
            "finds its shift again from the others: the gap says how good the "
            "fix is between the landmarks. It takes landmarks in three places. "
            "The output is one point per place, to see what is covered."
        )

    def initAlgorithm(self, configuration=None):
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
                self.CAMPAIGN, self.tr("Campaign"), optional=True
            )
        )
        self.addParameter(
            QgsProcessingParameterString(
                self.LANDMARKS,
                self.tr("Landmarks, instead of those of the GeoPackage"),
                optional=True,
            )
        )
        self.addParameter(
            QgsProcessingParameterFeatureSink(
                self.OUTPUT, self.tr("Places of the landmarks")
            )
        )
        for name, label in (
            (self.STOPS, self.tr("Places measured")),
            (self.CHECKED, self.tr("Places checked")),
            (self.MEDIAN, self.tr("Median gap (m)")),
            (self.MAX, self.tr("Largest gap (m)")),
        ):
            self.addOutput(QgsProcessingOutputNumber(name, label))

    def processAlgorithm(self, parameters, context, feedback):
        text = self.parameterAsString(parameters, self.LANDMARKS, context)
        if not text:
            path = self.parameterAsFile(parameters, self.CAMPAIGNS, context)
            code = self.parameterAsString(parameters, self.CAMPAIGN, context)
            if not path or not code:
                raise QgsProcessingException(
                    self.tr(
                        "Give the landmarks, or the GeoPackage and the campaign."
                    )
                )
            if Path(path).is_file() and not QgsVectorLayer(path, "", "ogr").isValid():
                raise QgsProcessingException(
                    self.tr("This GeoPackage cannot be read: {}").format(path)
                )
            text = (read_campaign(path, code) or {}).get("recalage_reperes")
        landmarks = position_fix.loads(None if text == NULL else text)
        if not landmarks and str(text or "").strip() not in ("", "[]", "NULL"):
            raise QgsProcessingException(self.tr("These landmarks cannot be read."))

        fields = QgsFields()
        for name, kind in (
            ("heure", STRING),
            ("reperes", INTEGER),
            ("est_m", DOUBLE),
            ("nord_m", DOUBLE),
            ("ecart_m", DOUBLE),
        ):
            fields.append(QgsField(name, kind))
        sink, destination = self.parameterAsSink(
            parameters,
            self.OUTPUT,
            context,
            fields,
            QgsWkbTypes.Type.Point,
            QgsCoordinateReferenceSystem("EPSG:4326"),
        )
        groups = position_fix.stops(landmarks)
        found, _alone = position_fix.check(landmarks)
        gaps = {id(mark): gap for gap, mark in found}
        for group in groups:
            first = group[0]
            gap = gaps.get(id(first))
            feature = QgsFeature(fields)
            feature.setGeometry(
                QgsGeometry.fromPointXY(QgsPointXY(first.lon, first.lat))
            )
            feature.setAttributes(
                [
                    (
                        NULL
                        if first.time is None
                        else datetime.fromtimestamp(
                            first.time, timezone.utc
                        ).isoformat()
                    ),
                    len(group),
                    round(sum(m.east for m in group) / len(group), 2),
                    round(sum(m.north for m in group) / len(group), 2),
                    NULL if gap is None else round(gap, 2),
                ]
            )
            sink.addFeature(feature, QgsFeatureSink.Flag.FastInsert)

        values = [gap for gap, _mark in found]
        if values:
            feedback.pushInfo(
                self.tr("Median gap {0:.2f} m, largest {1:.2f} m.").format(
                    statistics.median(values), max(values)
                )
            )
        return {
            self.OUTPUT: destination,
            self.STOPS: len(groups),
            self.CHECKED: len(values),
            self.MEDIAN: statistics.median(values) if values else 0.0,
            self.MAX: max(values) if values else 0.0,
        }
