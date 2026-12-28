#! python3  # noqa: E265

"""The layers of a data model in a GeoPackage, with their forms and symbols.

Running it again on a file completes it: missing layers, fields and values of
lists are added, and nothing already there is removed or renamed. That is how a
capture follows a new version of a standard.
"""

from __future__ import annotations

from pathlib import Path

from qgis.core import (
    QgsCategorizedSymbolRenderer,
    QgsCoordinateReferenceSystem,
    QgsDefaultValue,
    QgsEditFormConfig,
    QgsEditorWidgetSetup,
    QgsField,
    QgsFieldConstraints,
    QgsFields,
    QgsProject,
    QgsRendererCategory,
    QgsSingleSymbolRenderer,
    QgsSymbol,
    QgsVectorFileWriter,
    QgsVectorLayer,
    QgsWkbTypes,
)
from qgis.PyQt.QtGui import QColor

from panoramax.logic.data_model import DataModel, ModelField, ModelLayer
from panoramax.logic.field_types import BOOLEAN, DATE, DOUBLE, INTEGER, STRING

_TYPES = {
    "string": STRING,
    "boolean": BOOLEAN,
    "integer": INTEGER,
    "number": DOUBLE,
    "date": DATE,
}

#: Where the object stands, geocoded and left open to correction.
LOCATION_FIELDS = (
    ModelField("adresse", "string", "Adresse"),
    ModelField("code_postal", "string", "Code postal"),
    ModelField("code_insee", "string", "Code INSEE"),
    ModelField("commune", "string", "Commune"),
)

#: Fields filled in by the plugin, read only in the form.
MEASURED_FIELDS = (
    ModelField("hauteur", "number", "Hauteur (m)"),
    ModelField("precision_m", "number", "Précision (m)"),
    ModelField("methode", "string", "Méthode"),
    ModelField("date_photo", "string", "Date de la photo"),
    ModelField("url_photo", "string", "Photo"),
    ModelField("source", "string", "Source"),
    ModelField("campagne", "string", "Campagne photo"),
    ModelField("hauteur_camera_m", "number", "Hauteur de caméra (m)"),
)

PALETTE = (
    "#1e88e5",
    "#e53935",
    "#43a047",
    "#fb8c00",
    "#8e24aa",
    "#00897b",
    "#6d4c41",
    "#d81b60",
    "#00acc1",
    "#f4511e",
    "#5e35b1",
    "#546e7a",
)


def all_fields(layer: ModelLayer) -> tuple:
    """Fields of the model, then those the plugin needs and the model lacks."""
    declared = {field.name for field in layer.fields}
    return layer.fields + tuple(
        field
        for field in LOCATION_FIELDS + MEASURED_FIELDS
        if field.name not in declared
    )


def source_of(path: str | Path, layer: ModelLayer) -> str:
    return f"{Path(path)}|layername={layer.table}"


def open_layers(path: str | Path, model: DataModel) -> list:
    """The layers of a model already written in a GeoPackage."""
    return [
        QgsVectorLayer(source_of(path, item), item.title, "ogr")
        for item in model.layers
    ]


def create_layers(
    path: str | Path, crs: QgsCoordinateReferenceSystem, model: DataModel
) -> list:
    """Create the model in a GeoPackage, or complete what is there.

    :param path: GeoPackage to create or complete
    :param crs: coordinate system of the new tables
    :return: the layers, in the order of the model
    :raises OSError: when a table cannot be written
    """
    path = Path(path)
    layers = []
    for item in model.layers:
        layer = (
            QgsVectorLayer(source_of(path, item), item.title, "ogr")
            if path.exists()
            else None
        )
        if layer is None or not layer.isValid():
            _write_table(path, item, crs)
            layer = QgsVectorLayer(source_of(path, item), item.title, "ogr")
            if not layer.isValid():
                raise OSError(f"{item.table} cannot be read back from {path}")
            _configure(layer, all_fields(item))
            _symbolise(layer, item)
            _save_style(layer)
        elif _complete(layer, item):
            _save_style(layer)
        layers.append(layer)
    return layers


def _write_table(path: Path, item: ModelLayer, crs) -> None:
    fields = QgsFields()
    for field in all_fields(item):
        fields.append(QgsField(field.name, _TYPES[field.type]))

    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = item.table
    if path.exists():
        options.actionOnExistingFile = (
            QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer
        )
    writer = QgsVectorFileWriter.create(
        str(path),
        fields,
        QgsWkbTypes.parseType(item.geometry),
        crs,
        QgsProject.instance().transformContext(),
        options,
    )
    error = writer.errorMessage()
    del writer  # closes the file
    if error:
        raise OSError(error)


def _value_map(values) -> QgsEditorWidgetSetup:
    return QgsEditorWidgetSetup(
        "ValueMap", {"map": [{label: code} for label, code in values]}
    )


def _configure(layer: QgsVectorLayer, fields: tuple) -> None:
    """Labels, lists, defaults and constraints of some fields."""
    config = layer.editFormConfig()
    measured = {field.name for field in MEASURED_FIELDS}
    for field in fields:
        index = layer.fields().lookupField(field.name)
        layer.setFieldAlias(index, field.label)
        if field.values:
            layer.setEditorWidgetSetup(index, _value_map(field.values))
        if field.expression:
            layer.setDefaultValueDefinition(index, QgsDefaultValue(field.expression))
        elif field.default is not None:
            quoted = str(field.default).replace("'", "''")
            layer.setDefaultValueDefinition(index, QgsDefaultValue(f"'{quoted}'"))
        elif field.type == "boolean":
            layer.setDefaultValueDefinition(index, QgsDefaultValue("false"))
        # an object without its main characteristic cannot be used: refuse it
        if field.required:
            layer.setFieldConstraint(
                index,
                QgsFieldConstraints.Constraint.ConstraintNotNull,
                QgsFieldConstraints.ConstraintStrength.ConstraintStrengthHard,
            )
        if field.name in measured:
            config.setReadOnly(index, True)
    fid = layer.fields().lookupField("fid")
    config.setReadOnly(fid, True)
    layer.setEditorWidgetSetup(fid, QgsEditorWidgetSetup("Hidden", {}))
    # these layers are made to be described: ask even when QGIS is set not to
    config.setSuppress(QgsEditFormConfig.FeatureFormSuppress.SuppressOff)
    layer.setEditFormConfig(config)


def _complete(layer: QgsVectorLayer, item: ModelLayer) -> bool:
    """Add what a newer model brings. Return whether anything changed."""
    fields = all_fields(item)
    missing = [f for f in fields if layer.fields().lookupField(f.name) < 0]
    if missing:
        added = layer.dataProvider().addAttributes(
            [QgsField(f.name, _TYPES[f.type]) for f in missing]
        )
        if not added:
            raise OSError(f"{item.table}: new fields cannot be added")
        layer.updateFields()
        _configure(layer, tuple(missing))
    changed = bool(missing)

    for field in fields:
        if not field.values or field in missing:
            continue
        index = layer.fields().lookupField(field.name)
        setup = layer.editorWidgetSetup(index)
        if setup.type() != "ValueMap":
            continue  # the user chose another widget: leave it
        current = [
            (label, code)
            for entry in setup.config().get("map", [])
            for label, code in entry.items()
        ]
        known = {code for _label, code in current}
        new = [(label, code) for label, code in field.values if code not in known]
        if not new:
            continue
        layer.setEditorWidgetSetup(index, _value_map(current + new))
        changed = True
        renderer = layer.renderer()
        if field.name == item.symbology and isinstance(
            renderer, QgsCategorizedSymbolRenderer
        ):
            for number, (label, code) in enumerate(new, start=len(current)):
                symbol = _symbol(layer, PALETTE[number % len(PALETTE)])
                renderer.addCategory(QgsRendererCategory(code, symbol, label))
    return changed


def _symbol(layer: QgsVectorLayer, colour: str) -> QgsSymbol:
    geometry = layer.geometryType()
    symbol = QgsSymbol.defaultSymbol(geometry)
    colour = QColor(colour)
    if geometry == QgsWkbTypes.GeometryType.PolygonGeometry:
        colour.setAlpha(150)
    symbol.setColor(colour)
    if geometry == QgsWkbTypes.GeometryType.PointGeometry:
        symbol.setSize(3.4)
    elif geometry == QgsWkbTypes.GeometryType.LineGeometry:
        symbol.setWidth(1.0)
    return symbol


def _symbolise(layer: QgsVectorLayer, item: ModelLayer) -> None:
    """One colour per value of the symbology field, one per layer otherwise."""
    if not item.symbology:
        layer.setRenderer(QgsSingleSymbolRenderer(_symbol(layer, item.colour)))
        return
    field = next(f for f in item.fields if f.name == item.symbology)
    categories = [
        QgsRendererCategory(
            code, _symbol(layer, PALETTE[number % len(PALETTE)]), label
        )
        for number, (label, code) in enumerate(field.values)
    ]
    layer.setRenderer(QgsCategorizedSymbolRenderer(item.symbology, categories))


def _save_style(layer: QgsVectorLayer) -> None:
    """Keep forms and symbols in the GeoPackage, so they follow the file."""
    save = getattr(layer, "saveStyleToDatabaseV2", None) or layer.saveStyleToDatabase
    save("default", "Panoramax", True, "")
