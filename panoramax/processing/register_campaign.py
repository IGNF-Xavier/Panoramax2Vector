#! python3  # noqa: E265

"""Processing: record a picture campaign in a capture GeoPackage."""

from __future__ import annotations

from qgis.core import (
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingParameterFile,
    QgsProcessingParameterNumber,
    QgsProcessingParameterString,
)
from qgis.PyQt.QtCore import QCoreApplication, QDateTime, Qt

from panoramax.logic.campaigns import TABLE, table_source, write_campaign


class RegisterCampaignAlgorithm(QgsProcessingAlgorithm):
    DATABASE = "DATABASE"
    OUTPUT = "OUTPUT"
    #: parameter, column
    TEXTS = (
        ("CAMPAIGN", "campagne"),
        ("DATE", "date_prise_de_vue"),
        ("AUTHOR", "auteur"),
        ("CAMERA", "appareil"),
        ("INSTANCE", "instance"),
        ("LICENSE", "licence"),
        ("HEIGHT_ORIGIN", "hauteur_origine"),
        ("REFERENCE", "hauteur_reference"),
        ("LENS", "objectif"),
    )
    NUMBERS = (
        ("HEIGHT", "hauteur_camera_m"),
        ("MEASURES", "hauteur_mesures"),
        ("SPREAD", "hauteur_ecart_m"),
        ("MEASURED", "hauteur_etalonnee_m"),
        ("HEADING", "correction_cap_deg"),
    )

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)

    def createInstance(self):
        return type(self)()

    def name(self) -> str:
        return "register_campaign"

    def displayName(self) -> str:
        return self.tr("Record a picture campaign")

    def shortHelpString(self) -> str:
        return self.tr(
            "Adds to a capture GeoPackage, or brings up to date, the row of a "
            "picture campaign (one camera, one operator, one day): camera height "
            "and how it was obtained, heading correction, license. The objects "
            "refer to it by their 'campagne' field."
        )

    def flags(self):
        return super().flags() | QgsProcessingAlgorithm.Flag.FlagNoThreading

    def initAlgorithm(self, configuration=None):
        self.addParameter(
            QgsProcessingParameterFile(
                self.DATABASE, self.tr("GeoPackage"), extension="gpkg"
            )
        )
        labels = {
            "CAMPAIGN": self.tr("Campaign"),
            "DATE": self.tr("Shooting date"),
            "AUTHOR": self.tr("Author"),
            "CAMERA": self.tr("Camera"),
            "INSTANCE": self.tr("Panoramax instance"),
            "LICENSE": self.tr("License"),
            "HEIGHT_ORIGIN": self.tr("Origin of the camera height"),
            "HEIGHT": self.tr("Camera height (m)"),
            "MEASURES": self.tr("Measures used"),
            "SPREAD": self.tr("Half spread (m)"),
            "MEASURED": self.tr("Calibrated camera height (m)"),
            "REFERENCE": self.tr("Calibrated on"),
            "LENS": self.tr("Lens model"),
            "HEADING": self.tr("Heading correction (degrees)"),
        }
        for key, _column in self.TEXTS:
            self.addParameter(
                QgsProcessingParameterString(
                    key, labels[key], optional=key != "CAMPAIGN"
                )
            )
        for key, _column in self.NUMBERS:
            self.addParameter(
                QgsProcessingParameterNumber(
                    key,
                    labels[key],
                    type=(
                        QgsProcessingParameterNumber.Type.Integer
                        if key == "MEASURES"
                        else QgsProcessingParameterNumber.Type.Double
                    ),
                    optional=True,
                )
            )

    def processAlgorithm(self, parameters, context, feedback):
        path = self.parameterAsString(parameters, self.DATABASE, context)
        row = {
            "mise_a_jour": QDateTime.currentDateTime().toString(
                Qt.DateFormat.ISODate
            )
        }
        for key, column in self.TEXTS:
            if parameters.get(key) is not None:
                row[column] = self.parameterAsString(parameters, key, context)
        for key, column in self.NUMBERS:
            if parameters.get(key) is None:
                continue
            read = self.parameterAsInt if key == "MEASURES" else self.parameterAsDouble
            row[column] = read(parameters, key, context)
        if not row.get("campagne"):
            raise QgsProcessingException(self.tr("The campaign needs a name."))
        try:
            write_campaign(path, row)
        except OSError as error:
            raise QgsProcessingException(str(error)) from error
        feedback.pushInfo(f"{TABLE}: {row['campagne']}")
        return {self.OUTPUT: table_source(path)}
