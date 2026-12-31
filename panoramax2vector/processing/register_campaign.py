#! python3  # noqa: E265

"""Processing: record a picture campaign in a capture GeoPackage."""

from __future__ import annotations

import json

from qgis.core import (
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingParameterFile,
    QgsProcessingParameterNumber,
    QgsProcessingParameterString,
)
from qgis.PyQt.QtCore import QCoreApplication, QDateTime, Qt

from panoramax2vector.logic import kept_tags, position_fix
from panoramax2vector.logic.campaigns import (
    TABLE,
    read_campaign,
    table_source,
    write_campaign,
    write_shots,
)

#: what a position fix writes in the record of a campaign
FIX_COLUMNS = (
    "recalage_reperes",
    "recalage_reference",
    "recalage_mesures",
    "decalage_est_m",
    "decalage_nord_m",
)


class RegisterCampaignAlgorithm(QgsProcessingAlgorithm):
    DATABASE = "DATABASE"
    OUTPUT = "OUTPUT"
    PICTURES = "PICTURES"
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
        ("HEIGHT_METHOD", "hauteur_methode"),
        ("LENS", "objectif"),
        ("LENS_MODEL", "objectif_modele"),
        ("LANDMARKS", "recalage_reperes"),
        ("SHIFT_REFERENCE", "recalage_reference"),
        ("PASSES", "recalage_passes"),
        ("TAGS", "tags_photos"),
    )
    #: JSON {picture: keys} published as removed: not to be kept any longer
    REMOVED_TAGS = "REMOVED_TAGS"
    NUMBERS = (
        ("HEIGHT", "hauteur_camera_m"),
        ("MEASURES", "hauteur_mesures"),
        ("SPREAD", "hauteur_ecart_m"),
        ("MEASURED", "hauteur_etalonnee_m"),
        ("HEADING", "correction_cap_deg"),
        ("SHIFT_EAST", "decalage_est_m"),
        ("SHIFT_NORTH", "decalage_nord_m"),
        ("SHIFT_COUNT", "recalage_mesures"),
    )
    INTEGERS = ("MEASURES", "SHIFT_COUNT")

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
            "and how it was obtained, heading correction, lens, position fix, license. "
            "The objects refer to it by their 'campagne' field. The pictures aimed at are "
            "kept in a second table, with their tilt and the position fix applied."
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
            "HEIGHT_METHOD": self.tr("Calibration method"),
            "LENS": self.tr("Lens model"),
            "LENS_MODEL": self.tr("Lens model chosen, as data"),
            "HEADING": self.tr("Heading correction (degrees)"),
            "SHIFT_EAST": self.tr("Position fix to the east (m)"),
            "SHIFT_NORTH": self.tr("Position fix to the north (m)"),
            "SHIFT_COUNT": self.tr("Landmarks used"),
            "SHIFT_REFERENCE": self.tr("Data the landmarks were pointed on"),
            "LANDMARKS": self.tr("Landmarks of the position fix"),
            "PASSES": self.tr("Milestones accepted without a landmark"),
            "TAGS": self.tr("Tags read on the pictures, as JSON"),
        }
        for key, _column in self.TEXTS:
            self.addParameter(
                QgsProcessingParameterString(
                    key, labels[key], optional=key != "CAMPAIGN"
                )
            )
        self.addParameter(
            QgsProcessingParameterString(
                self.PICTURES,
                self.tr("Pictures aimed at, as a JSON list"),
                optional=True,
            )
        )
        self.addParameter(
            QgsProcessingParameterString(
                self.REMOVED_TAGS,
                self.tr("Tags removed by publishing, as JSON"),
                optional=True,
            )
        )
        for key, _column in self.NUMBERS:
            self.addParameter(
                QgsProcessingParameterNumber(
                    key,
                    labels[key],
                    type=(
                        QgsProcessingParameterNumber.Type.Integer
                        if key in self.INTEGERS
                        else QgsProcessingParameterNumber.Type.Double
                    ),
                    optional=True,
                )
            )

    def processAlgorithm(self, parameters, context, feedback):
        path = self.parameterAsString(parameters, self.DATABASE, context)
        row = {
            "mise_a_jour": QDateTime.currentDateTime().toString(Qt.DateFormat.ISODate)
        }
        for key, column in self.TEXTS:
            if parameters.get(key) is not None:
                row[column] = self.parameterAsString(parameters, key, context)
        for key, column in self.NUMBERS:
            if parameters.get(key) is None:
                continue
            integer = key in self.INTEGERS
            read = self.parameterAsInt if integer else self.parameterAsDouble
            row[column] = read(parameters, key, context)
        if not row.get("campagne"):
            raise QgsProcessingException(self.tr("The campaign needs a name."))
        stored = read_campaign(path, row["campagne"]) or {}
        removed = self._removed(parameters, context)
        if "tags_photos" in row or removed:
            # added to what is kept, never in its place, but for what was
            # removed on purpose
            text = kept_tags.forgotten(stored.get("tags_photos"), removed)
            row["tags_photos"] = kept_tags.merged(
                text, kept_tags.loads(row.get("tags_photos"))
            )
        kept = stored.get("recalage_reperes")
        if "recalage_reperes" in row and position_fix.unreadable(kept):
            for column in FIX_COLUMNS:
                row.pop(column, None)
            feedback.pushWarning(
                self.tr(
                    "Campaign {}: its landmarks cannot be read, they are left as "
                    "they are."
                ).format(row["campagne"])
            )
        try:
            write_campaign(path, row)
            self._write_pictures(path, row, parameters, context)
        except OSError as error:
            raise QgsProcessingException(str(error)) from error
        feedback.pushInfo(f"{TABLE}: {row['campagne']}")
        return {self.OUTPUT: table_source(path)}

    def _removed(self, parameters, context) -> dict:
        """{picture: keys} published as removed, {} when unreadable."""
        text = self.parameterAsString(parameters, self.REMOVED_TAGS, context)
        try:
            found = json.loads(text or "{}")
            return {picture: set(keys) for picture, keys in found.items()}
        except (ValueError, TypeError, AttributeError):
            return {}

    def _write_pictures(self, path, row: dict, parameters, context) -> None:
        """The pictures aimed at, fixed as the landmarks of the campaign say."""
        given = self.parameterAsString(parameters, self.PICTURES, context)
        try:
            shots = json.loads(given) if given else []
        except ValueError as error:
            raise QgsProcessingException(
                self.tr("The list of pictures cannot be read.")
            ) from error
        if not shots and "recalage_reperes" not in row:
            return
        kept = (read_campaign(path, row["campagne"]) or {}).get("recalage_reperes")
        landmarks = (
            None if position_fix.unreadable(kept) else position_fix.loads(kept or "")
        )
        write_shots(path, row["campagne"], shots, landmarks, row["mise_a_jour"])
