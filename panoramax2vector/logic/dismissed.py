"""Objects of the pictures set aside, kept so that they do not come back.

One table of the capture GeoPackage holds them, with why they were set aside.
"""

from __future__ import annotations

from datetime import datetime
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

from panoramax2vector.logic.field_types import STRING

#: Table of the objects set aside in a capture GeoPackage.
TABLE = "annotations_ecartees"
TITLE = "Annotations écartées"
COLUMNS = ("visees", "cadres", "motif", "date")


def _layer(path: Path) -> QgsVectorLayer | None:
    metadata = QgsProviderRegistry.instance().providerMetadata("ogr")
    if not path.exists() or not any(
        item.name() == TABLE for item in metadata.querySublayers(str(path))
    ):
        return None
    layer = QgsVectorLayer(f"{path}|layername={TABLE}", TITLE, "ogr")
    return layer if layer.isValid() else None


def read(path: str | Path | None) -> list:
    """What was set aside: dictionaries of COLUMNS."""
    table = _layer(Path(path)) if path else None
    if table is None:
        return []
    return [
        {name: str(feature[name] or "") for name in COLUMNS}
        for feature in table.getFeatures()
    ]


def add(path: str | Path, visees: str, cadres: str, motif: str) -> None:
    """Note an object set aside.

    :raises OSError: when the table cannot be written
    """
    path = Path(path)
    table = _layer(path)
    if table is None:
        fields = QgsFields()
        for name in COLUMNS:
            fields.append(QgsField(name, STRING))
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
        table = _layer(path)
        if error or table is None:
            raise OSError(error or f"{TABLE} cannot be read from {path}")
    feature = QgsFeature(table.fields())
    for name, value in zip(
        COLUMNS,
        (visees, cadres, motif, datetime.now().isoformat(timespec="seconds")),
    ):
        feature.setAttribute(name, value)
    if not table.dataProvider().addFeatures([feature])[0]:
        raise OSError(f"{TABLE} cannot be written in {path}")


def remove(path: str | Path | None, cadres: str = "") -> None:
    """Take back what was set aside: one object, or all of them."""
    table = _layer(Path(path)) if path else None
    if table is None:
        return
    table.dataProvider().deleteFeatures(
        [
            feature.id()
            for feature in table.getFeatures()
            if not cadres or str(feature["cadres"]) == cadres
        ]
    )
