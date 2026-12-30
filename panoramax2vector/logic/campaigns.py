#! python3  # noqa: E265

"""Campaigns: the pictures taken by one camera and one operator on one day.

That is the unit a camera height or a heading correction holds for. Each object
captured records the campaign of its picture, and the GeoPackage keeps one row
per campaign with what was known about it, the camera height included.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransformContext,
    QgsFeature,
    QgsField,
    QgsFields,
    QgsProviderRegistry,
    QgsVectorFileWriter,
    QgsVectorLayer,
    QgsWkbTypes,
)

from panoramax2vector.logic.field_types import DOUBLE, INTEGER, STRING

#: Table of the campaigns in a capture GeoPackage.
TABLE = "campagnes_photos"
TITLE = "Campagnes photos"

COLUMNS = (
    ("campagne", STRING),
    ("date_prise_de_vue", STRING),
    ("auteur", STRING),
    ("appareil", STRING),
    ("instance", STRING),
    ("licence", STRING),
    ("hauteur_camera_m", DOUBLE),
    ("hauteur_origine", STRING),
    ("hauteur_mesures", INTEGER),
    ("hauteur_ecart_m", DOUBLE),
    ("hauteur_etalonnee_m", DOUBLE),
    ("hauteur_reference", STRING),
    ("correction_cap_deg", DOUBLE),
    ("decalage_est_m", DOUBLE),
    ("decalage_nord_m", DOUBLE),
    ("recalage_mesures", INTEGER),
    ("recalage_reperes", STRING),
    ("recalage_reference", STRING),
    ("objectif", STRING),
    ("mise_a_jour", STRING),
)

#: How a height is described in the table.
CALIBRATED, ENTERED = "étalonnée", "saisie"
ORIGINS = {
    "calibrated": CALIBRATED,
    "recorded": ENTERED,
    "metadata": "métadonnées",
    "tag": "tag des photos",
    "tag_unchecked": "tag des photos non vérifié",
    "inherited": "reprise non vérifiée",
    "default": "par défaut non vérifiée",
}
#: Origins somebody checked: they are used again as they are.
CHECKED = (CALIBRATED, ENTERED)


def campaign_code(context) -> str:
    """Short name of a campaign, the same on every computer.

    The shooting day, then four characters standing for the camera and the
    operator; empty when the pictures say neither.
    """
    if not context.is_defined:
        return ""
    digest = hashlib.sha1(context.rig_key.encode("utf-8")).hexdigest()[:4]
    day = context.day.replace("-", "") or "sansdate"
    return f"{day}-{digest.upper()}"


def geopackage_of(layer) -> Path | None:
    """The GeoPackage a layer is stored in, when it is one."""
    if layer is None or layer.providerType() != "ogr":
        return None
    path = layer.source().split("|")[0]
    return Path(path) if path.lower().endswith(".gpkg") else None


def table_source(path: str | Path) -> str:
    return f"{Path(path)}|layername={TABLE}"


def has_table(path: str | Path) -> bool:
    # asked before writing: a table which cannot be opened is never recreated
    metadata = QgsProviderRegistry.instance().providerMetadata("ogr")
    return Path(path).exists() and any(
        item.name() == TABLE for item in metadata.querySublayers(str(path))
    )


def _find(table: QgsVectorLayer, code: str):
    return next((f for f in table.getFeatures() if f["campagne"] == code), None)


def read_campaign(path: str | Path, code: str) -> dict | None:
    """What a GeoPackage says of a campaign, None when nothing."""
    if not code or not has_table(path):
        return None
    table = QgsVectorLayer(table_source(path), TITLE, "ogr")
    found = _find(table, code) if table.isValid() else None
    if found is None:
        return None
    # an empty cell is a null QVariant under Qt5: give None instead
    return {
        name: None if str(found[name]) == "NULL" else found[name]
        for name, _type in COLUMNS
        if table.fields().lookupField(name) >= 0
    }


def _create_table(path: Path) -> None:
    fields = QgsFields()
    for name, field_type in COLUMNS:
        fields.append(QgsField(name, field_type))
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = TABLE
    if path.exists():
        options.actionOnExistingFile = (
            QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer
        )
    writer = QgsVectorFileWriter.create(
        str(path),
        fields,
        QgsWkbTypes.Type.NoGeometry,
        QgsCoordinateReferenceSystem(),
        QgsCoordinateTransformContext(),
        options,
    )
    error = writer.errorMessage()
    del writer  # closes the file
    if error:
        raise OSError(error)


def write_campaign(path: str | Path, row: dict) -> None:
    """Add a campaign to a GeoPackage, or bring its row up to date.

    :raises OSError: when the table cannot be written
    """
    path = Path(path)
    if not has_table(path):
        _create_table(path)
    table = QgsVectorLayer(table_source(path), TITLE, "ogr")
    if not table.isValid():
        raise OSError(f"{TABLE} cannot be read from {path}")
    # a table made by an earlier version lacks the newer columns
    missing = [
        QgsField(name, field_type)
        for name, field_type in COLUMNS
        if name in row and table.fields().lookupField(name) < 0
    ]
    if missing:
        if not table.dataProvider().addAttributes(missing):
            raise OSError(f"{TABLE} cannot be extended in {path}")
        table.updateFields()
    values = {
        table.fields().lookupField(name): value
        for name, value in row.items()
        if table.fields().lookupField(name) >= 0
    }
    found = _find(table, row["campagne"])
    if found is None:
        feature = QgsFeature(table.fields())
        for index, value in values.items():
            feature.setAttribute(index, value)
        done = table.dataProvider().addFeatures([feature])[0]
    else:
        done = table.dataProvider().changeAttributeValues({found.id(): values})
    if not done:
        raise OSError(f"{TABLE} cannot be written in {path}")
