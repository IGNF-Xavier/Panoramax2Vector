#! python3  # noqa: E265

"""What is surveyed: the layers which receive objects, and their models.

A layer receives objects when the user ticked it, or by default when it was made
for the capture. Which model it belongs to is read from its table, so renaming a
layer in QGIS changes nothing.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

from qgis.core import QgsProviderRegistry, QgsVectorLayer

from panoramax2vector.logic.catalogue import kinds_of
from panoramax2vector.logic.data_model import (
    BUNDLED_MODELS,
    DataModel,
    ModelError,
    load_model,
    user_models,
)

#: Property of a layer, saved in the project: whether it receives objects.
TARGET = "panoramax/target"

#: The default priority: an object two models know goes to the first.
BUNDLED_ORDER = ("pcrs", "mobilier")
MODEL_COLOURS = {"pcrs": "#7e57c2", "mobilier": "#00897b"}
USER_COLOURS = ("#ef6c00", "#1e88e5", "#c2185b", "#6d4c41")
#: Layers of no model
OWN_COLOUR = "#757575"


@dataclass(frozen=True)
class KnownModel:
    #: key of a bundled model, path of a user's one
    key: str
    name: str
    path: str
    model: DataModel
    colour: str

    @property
    def tables(self) -> set:
        return {item.table for item in self.model.layers}

    def codes(self, table: str, field: str) -> set:
        """Values the model gives to a field of a table, as text."""
        return {
            str(code)
            for item in self.model.layers
            if item.table == table
            for entry in item.fields
            if entry.name == field
            for _label, code in entry.values
        }


def available_models() -> list:
    """Every model which can be read, in the default order."""
    files = [(key, BUNDLED_MODELS[key]) for key in BUNDLED_ORDER]
    files += [(str(path), path) for _name, path in user_models()]
    found, own = [], 0
    for key, file in files:
        try:
            model = load_model(file)
        except (ModelError, OSError):
            continue
        colour = MODEL_COLOURS.get(key)
        if colour is None:
            colour = USER_COLOURS[own % len(USER_COLOURS)]
            own += 1
        found.append(KnownModel(key, model.name, str(file), model, colour))
    return found


def ordered(models: list, keys: list) -> list:
    """The models of these keys first, in that order, then the others."""
    by_key = {item.key: item for item in models}
    first = [by_key[key] for key in dict.fromkeys(keys) if key in by_key]
    return first + [item for item in models if item not in first]


def table_of(layer):
    """(GeoPackage, table) behind a layer, None for anything else."""
    if not isinstance(layer, QgsVectorLayer) or layer.providerType() != "ogr":
        return None
    return _table_in(layer.source())


@lru_cache(maxsize=1024)
def _table_in(source: str):
    path, _, rest = source.partition("|")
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


def made_for_capture(layer) -> bool:
    return layer.fields().lookupField("url_photo") >= 0


def is_target(layer) -> bool:
    """Whether the layer receives captured objects."""
    value = layer.customProperty(TARGET)
    if value is None:
        return made_for_capture(layer)
    return value in (True, "true", 1, "1")


def set_target(layer, wanted: bool) -> None:
    layer.setCustomProperty(TARGET, bool(wanted))


def models_of(layer, models: list) -> list:
    """The models which declare the table of the layer."""
    found = table_of(layer)
    if not found or not made_for_capture(layer):
        return []
    return [item for item in models if found[1] in item.tables]


def stands(layer, label: str, models: list) -> bool:
    """Whether an object of this type of the layer has a top to measure.

    A model says which of its types lie on the ground; anything else may stand.
    """
    found = models_of(layer, models)
    if not found:
        return True
    table = table_of(layer)[1]
    flat = next(item for item in found[0].model.layers if item.table == table).flat
    return "*" not in flat and label not in flat


def active_models(layers: list, models: list, keys: list, order=()) -> list:
    """The models in use by these layers, by priority.

    The chosen ones which own a layer, and, for the layers none of them owns,
    the model which explains most of them.

    :param keys: models chosen by the user
    :param order: their priority, when the user changed the default one
    """
    chosen = [item for item in models if item.key in keys]
    active = [
        item for item in chosen if any(models_of(x, [item]) for x in layers)
    ]
    left = [x for x in layers if not models_of(x, active) and models_of(x, models)]
    while left:
        best = max(models, key=lambda m: sum(bool(models_of(x, [m])) for x in left))
        active.append(best)
        left = [x for x in left if not models_of(x, [best])]
    return [item for item in ordered(models, list(order)) if item in active]


def attributed_kinds(layers: list, models: list) -> list:
    """The kinds of the layers, each with the models it comes from."""
    by_id = {layer.id(): layer for layer in layers}
    found = []
    for kind in kinds_of(layers):
        layer = by_id[kind.layer_id]
        declaring = models_of(layer, models)
        if declaring and kind.field:
            table = table_of(layer)[1]
            holding = [
                item
                for item in declaring
                if str(kind.value) in item.codes(table, kind.field)
            ]
            declaring = holding or declaring  # a type the user added
        found.append(replace(kind, models=tuple(item.key for item in declaring)))
    return found


def tables_in(path) -> list:
    """(table, layer source) of the vector tables of a GeoPackage."""
    metadata = QgsProviderRegistry.instance().providerMetadata("ogr")
    found = []
    for item in metadata.querySublayers(str(path)):
        if item.name() != "layer_styles":
            found.append((item.name(), f"{Path(path)}|layername={item.name()}"))
    return found


def titles_of(tables: set, models: list | None = None) -> dict:
    """Titles of the tables, from the models which declare them."""
    models = available_models() if models is None else models
    best = sorted(models, key=lambda m: -len(m.tables & tables))
    titles: dict = {}
    for known in best:
        if known.tables & tables:
            for item in known.model.layers:
                titles.setdefault(item.table, item.title)
    return titles


def read_memory(text: str) -> dict:
    """A JSON object kept in the settings, empty when there is none."""
    try:
        content = json.loads(text)
    except (TypeError, ValueError):
        return {}
    return content if isinstance(content, dict) else {}
