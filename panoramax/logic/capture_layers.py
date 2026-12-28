#! python3  # noqa: E265

"""The capture folder: its GeoPackages are what objects are captured into.

Tables are recognised in the files themselves, so renaming a layer in QGIS
changes nothing.
"""

import json
import os
from pathlib import Path

from qgis.core import QgsProviderRegistry, QgsVectorLayer

from panoramax.logic.data_model import (
    BUNDLED_MODELS,
    ModelError,
    load_model,
    user_models,
)


def table_of(layer):
    """(GeoPackage, table) behind a layer, None for anything else."""
    if not isinstance(layer, QgsVectorLayer) or layer.providerType() != "ogr":
        return None
    path, _, rest = layer.source().partition("|")
    if not path.lower().endswith(".gpkg"):
        return None
    for part in rest.split("|"):
        if part.startswith("layername="):
            return str(Path(path)), part.partition("=")[2]
    return None


def _normal(path) -> str:
    return os.path.normcase(os.path.abspath(str(path)))


def identity(path, table: str) -> tuple:
    """What tells two layers of the same table apart from others."""
    return _normal(path), table


def in_folder(layer, folder) -> bool:
    """Whether a layer is a table of a GeoPackage of the folder."""
    found = table_of(layer)
    return bool(found) and _normal(Path(found[0]).parent) == _normal(folder)


def known_models() -> list:
    """Every model which can be read."""
    found = []
    for file in list(BUNDLED_MODELS.values()) + [path for _n, path in user_models()]:
        try:
            found.append(load_model(file))
        except (ModelError, OSError):
            continue
    return found


def titles_of(tables: set) -> dict:
    """Titles of the tables, from the model which explains most of them."""
    best, common = None, 0
    for model in known_models():
        shared = len({item.table for item in model.layers} & tables)
        if shared > common:
            best, common = model, shared
    return {item.table: item.title for item in best.layers} if best else {}


def tables_in(path) -> list:
    """(table, layer source) of the vector tables of a GeoPackage."""
    metadata = QgsProviderRegistry.instance().providerMetadata("ogr")
    found = []
    for item in metadata.querySublayers(str(path)):
        if item.name() != "layer_styles":
            found.append((item.name(), f"{Path(path)}|layername={item.name()}"))
    return found


def read_memory(text: str) -> dict:
    """A JSON object kept in the settings, empty when there is none."""
    try:
        content = json.loads(text)
    except (TypeError, ValueError):
        return {}
    return content if isinstance(content, dict) else {}
