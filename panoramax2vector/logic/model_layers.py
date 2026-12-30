#! python3  # noqa: E265

"""The layers of a data model in a GeoPackage, with their forms and symbols.

Running it again on a file completes it: missing layers, fields and values of
lists are added, and nothing already there is removed or renamed. That is how a
capture follows a new version of a standard.
"""

from __future__ import annotations

from pathlib import Path

from qgis import core
from qgis.core import (
    Qgis,
    QgsAction,
    QgsAttributeEditorField,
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

from panoramax2vector.logic.catalogue import values_of
from panoramax2vector.logic.data_model import DataModel, ModelField, ModelLayer
from panoramax2vector.logic.field_types import BOOLEAN, DATE, DOUBLE, INTEGER, STRING
from panoramax2vector.logic.local_crs import is_suitable

#: QGIS 3.30 and later: text and expressions inside a form
QgsAttributeEditorTextElement = getattr(core, "QgsAttributeEditorTextElement", None)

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
    ModelField("photos_sources", "string", "Photos sources"),
    ModelField("source", "string", "Source"),
    ModelField("campagne", "string", "Campagne photo"),
    ModelField("calcul_campagnes", "string", "Calcul sur plusieurs campagnes"),
    ModelField("hauteur_camera_m", "number", "Hauteur de caméra (m)"),
    ModelField("objectif", "string", "Objectif"),
    ModelField("visees", "string", "Visées"),
    ModelField("recalage", "string", "Recalage"),
    ModelField("recalage_m", "number", "Recalage (m)"),
)

#: Given to surfaces only, and kept up to date by QGIS when they are reshaped.
SURFACE_FIELD = ModelField("surface_m2", "number", "Surface (m²)")

#: Fields a layer made by an earlier version does not have yet.
ADDED_FIELDS = (
    "objectif",
    "visees",
    "photos_sources",
    "recalage",
    "recalage_m",
    "calcul_campagnes",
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
    surface = (SURFACE_FIELD,) if "Polygon" in layer.geometry else ()
    return layer.fields + tuple(
        field
        for field in LOCATION_FIELDS + surface + MEASURED_FIELDS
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
            photo_links(layer)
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
    # the height may be typed too, when it was measured by other means
    measured = {field.name for field in MEASURED_FIELDS} - {"hauteur"}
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
        if field.name == SURFACE_FIELD.name:
            # on the plane of the layer, else on the ellipsoid of the project
            area = "area($geometry)" if is_suitable(layer.crs()) else "$area"
            layer.setDefaultValueDefinition(
                index, QgsDefaultValue(f"round({area}, 2)", True)
            )
            config.setReadOnly(index, True)
        if field.name in measured:
            config.setReadOnly(index, True)
    fid = layer.fields().lookupField("fid")
    config.setReadOnly(fid, True)
    layer.setEditorWidgetSetup(fid, QgsEditorWidgetSetup("Hidden", {}))
    # these layers are made to be described: ask even when QGIS is set not to
    config.setSuppress(QgsEditFormConfig.FeatureFormSuppress.SuppressOff)
    layer.setEditFormConfig(config)


def ensure_capture_fields(layer: QgsVectorLayer) -> bool:
    """Give a layer of an earlier version the fields added since.

    Only a GeoPackage layer the plugin made, without unsaved edits.

    :return: whether a field was added
    """
    fields = layer.fields()
    if (
        layer.providerType() != "ogr"
        or ".gpkg" not in layer.source().lower()
        or fields.lookupField("campagne") < 0
    ):
        return False
    _unlock_height(layer)
    if layer.isModified():
        return False
    missing = tuple(
        item
        for item in MEASURED_FIELDS
        if item.name in ADDED_FIELDS and fields.lookupField(item.name) < 0
    )
    surface = layer.geometryType() == QgsWkbTypes.GeometryType.PolygonGeometry
    if surface and fields.lookupField(SURFACE_FIELD.name) < 0:
        missing += (SURFACE_FIELD,)
    if not missing:
        return False
    # left in edit mode with nothing to save: closed so the fields can be added
    if layer.isEditable() and not layer.commitChanges():
        return False
    if not layer.dataProvider().addAttributes(
        [QgsField(item.name, _TYPES[item.type]) for item in missing]
    ):
        return False
    layer.updateFields()
    _configure(layer, missing)
    _show_in_form(layer, missing)
    return True


def _unlock_height(layer: QgsVectorLayer) -> None:
    """Layers of an earlier version did not let the height be typed."""
    index = layer.fields().lookupField("hauteur")
    config = layer.editFormConfig()
    if index >= 0 and config.readOnly(index):
        config.setReadOnly(index, False)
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
        _show_in_form(layer, tuple(missing))
    if any(field.name == "photos_sources" for field in missing):
        photo_links(layer)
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


def add_value(layer: QgsVectorLayer, index: int, label: str):
    """Add a kind to the list of a field, and keep it in the GeoPackage.

    :return: the value stored for this label, the existing one if it is there
    """
    current = values_of(layer, index)
    for known, code in current:
        if known.casefold() == label.casefold():
            return code
    codes = [str(code) for _label, code in current]
    value = label
    if codes and all(code.isdigit() for code in codes):  # a coded list
        value = str(max(int(code) for code in codes) + 1).zfill(len(codes[0]))
    layer.setEditorWidgetSetup(index, _value_map(current + [(label, value)]))
    renderer = layer.renderer()
    if isinstance(renderer, QgsCategorizedSymbolRenderer) and (
        renderer.classAttribute() == layer.fields()[index].name()
    ):
        symbol = _symbol(layer, PALETTE[len(current) % len(PALETTE)])
        renderer.addCategory(QgsRendererCategory(value, symbol, label))
    _save_style(layer)
    return value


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


#: The pictures of an object, one line each, built from the list it keeps. The
#: first link opens the picture in the plugin, the last one on the web.
PHOTO_TABLE = """[% CASE WHEN coalesce("photos_sources", '') = '' THEN '' ELSE
'<table cellspacing="8"><tr><th align="left">Voir dans QGIS</th>'
|| '<th align="left">Prise de vue</th><th align="left">Campagne</th>'
|| '<th align="left">Sur le web</th></tr>'
|| array_to_string(array_foreach(
     generate_series(1, array_length(from_json("photos_sources"))),
     with_variable('photo', array_get(from_json("photos_sources"), @element - 1),
       with_variable('quand', coalesce(map_get(@photo, 'prise_de_vue'), ''),
         '<tr><td><a href="panoramaxqgis:' || map_get(@photo, 'photo')
         || '?azimut=' || coalesce(to_string(map_get(@photo, 'azimut')), '')
         || '&amp;site=' || coalesce(to_string(map_get(@photo, 'site')), '')
         || '">Photo ' || to_string(@element) || '</a></td><td>'
         || CASE WHEN substr(@quand, 5, 1) = '-' THEN
              substr(@quand, 9, 2) || '/' || substr(@quand, 6, 2) || '/'
              || substr(@quand, 1, 4) || ' ' || substr(@quand, 12, 8)
            ELSE @quand END
         || '</td><td>' || coalesce(map_get(@photo, 'campagne'), '')
         || '</td><td><a href="' || map_get(@photo, 'url')
         || '">Panoramax</a></td></tr>'))), '')
|| '</table>' END %]"""


def _photo_action(description: str, command: str) -> QgsAction:
    kind = getattr(QgsAction, "OpenUrl", None)
    if kind is None:
        kind = Qgis.AttributeActionType.OpenUrl
    action = QgsAction(kind, description, command)
    action.setActionScopes({"Feature", "Canvas", "Field"})
    return action


def photo_links(layer: QgsVectorLayer) -> None:
    """Make the pictures of an object one click away: form and attribute table.

    The form shows them as a table. It needs QGIS 3.30: before, the list stays
    readable as text and the actions of the layer open the pictures.
    """
    actions = layer.actions()
    for number in (1, 2, 3):
        photo = f'array_get(from_json("photos_sources"), {number - 1})'
        actions.addAction(
            _photo_action(
                f"Voir la photo {number} dans QGIS",
                f"[% 'panoramaxqgis:' || map_get({photo}, 'photo') %]",
            )
        )
    first = 'array_get(from_json("photos_sources"), 0)'
    actions.addAction(
        _photo_action("Voir la photo 1 sur Panoramax", f"[% map_get({first}, 'url') %]")
    )

    if QgsAttributeEditorTextElement is None:
        return
    config = layer.editFormConfig()
    generated = config.layout() != _drag_and_drop()
    if generated:
        config.setLayout(_drag_and_drop())
    # asked for only now: changing the layout copies the configuration
    root = config.invisibleRootContainer()
    if generated:
        root.clear()
        for index, field in enumerate(layer.fields()):
            # the pictures are shown as a table below; the aims are for programs
            if field.name() not in ("fid", "url_photo", "photos_sources", "visees"):
                root.addChildElement(QgsAttributeEditorField(field.name(), index, root))
    table = QgsAttributeEditorTextElement("Photos sources", root)
    table.setText(PHOTO_TABLE)
    root.addChildElement(table)
    layer.setEditFormConfig(config)


def _drag_and_drop():
    """The layout made field by field, under its name before QGIS 3.32."""
    layouts = getattr(Qgis, "AttributeFormLayout", None)
    if layouts is None:
        return QgsEditFormConfig.EditorLayout.TabLayout
    return layouts.DragAndDrop


def _show_in_form(layer: QgsVectorLayer, fields: tuple) -> None:
    """Put new fields in a form laid out field by field, above the pictures."""
    config = layer.editFormConfig()
    if config.layout() != _drag_and_drop():
        return  # the generated form shows every field
    root = config.invisibleRootContainer()
    shown = {element.name() for element in root.children()}
    added = [
        item.name
        for item in fields
        if item.name not in shown | {"url_photo", "photos_sources", "visees"}
    ]
    if not added:
        return
    kept = [element.clone(root) for element in root.children()]
    last = [element for element in kept if element.name() == "Photos sources"]
    root.clear()
    for element in kept:
        if element not in last:
            root.addChildElement(element)
    for name in added:
        index = layer.fields().lookupField(name)
        root.addChildElement(QgsAttributeEditorField(name, index, root))
    for element in last:
        root.addChildElement(element)
    layer.setEditFormConfig(config)


def _symbolise(layer: QgsVectorLayer, item: ModelLayer) -> None:
    """One colour per value of the symbology field, one per layer otherwise."""
    if not item.symbology:
        layer.setRenderer(QgsSingleSymbolRenderer(_symbol(layer, item.colour)))
        return
    field = next(f for f in item.fields if f.name == item.symbology)
    categories = [
        QgsRendererCategory(code, _symbol(layer, PALETTE[number % len(PALETTE)]), label)
        for number, (label, code) in enumerate(field.values)
    ]
    layer.setRenderer(QgsCategorizedSymbolRenderer(item.symbology, categories))


def _save_style(layer: QgsVectorLayer) -> None:
    """Keep forms and symbols in the GeoPackage, so they follow the file."""
    save = getattr(layer, "saveStyleToDatabaseV2", None) or layer.saveStyleToDatabase
    save("default", "Panoramax2Vector", True, "")
