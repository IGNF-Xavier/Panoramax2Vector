#! python3  # noqa: E265

"""Everything that can be captured, read from the forms of the layers.

A kind of object is a value of the type list of a layer, whatever model or user
made that layer. A layer without such a list is one kind by itself.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from qgis.core import QgsVectorLayer, QgsWkbTypes

#: Vertices needed by each geometry.
MINIMUM_VERTICES = {
    QgsWkbTypes.GeometryType.PointGeometry: 1,
    QgsWkbTypes.GeometryType.LineGeometry: 2,
    QgsWkbTypes.GeometryType.PolygonGeometry: 3,
}


@dataclass(frozen=True)
class Kind:
    layer_id: str
    layer_name: str
    label: str
    #: field and stored value of the type, empty for a layer without a list
    field: str
    value: object
    vertices: int
    #: keys of the models it comes from, none for a layer of the user's own
    models: tuple = ()

    @property
    def key(self) -> str:
        """Identity which lasts across projects."""
        model = f"{self.models[0]}|" if self.models else ""
        return f"{model}{self.layer_name}|{self.label}"

    def fits(self, count: int) -> bool:
        """Whether an object of this kind can still hold that many vertices."""
        return self.vertices > 1 or count <= 1


def type_field(layer: QgsVectorLayer) -> int:
    """Index of the field which says what an object is, -1 when there is none."""
    for index, field in enumerate(layer.fields()):
        name = field.name().lower()
        if not (name.startswith("type") or name == "nature"):
            continue
        if layer.editorWidgetSetup(index).type() == "ValueMap":
            return index
    return -1


def values_of(layer: QgsVectorLayer, index: int) -> list:
    """(label, stored value) of a list, in its order."""
    entries = layer.editorWidgetSetup(index).config().get("map", [])
    if isinstance(entries, dict):
        entries = [{label: value} for label, value in entries.items()]
    return [(label, value) for entry in entries for label, value in entry.items()]


def kinds_of(layers) -> list:
    """The kinds the layers can hold, layer after layer."""
    found = []
    for layer in layers:
        vertices = MINIMUM_VERTICES.get(layer.geometryType())
        if vertices is None:
            continue
        index = type_field(layer)
        if index < 0:
            found.append(
                Kind(layer.id(), layer.name(), layer.name(), "", None, vertices)
            )
            continue
        name = layer.fields()[index].name()
        found.extend(
            Kind(layer.id(), layer.name(), label, name, value, vertices)
            for label, value in values_of(layer, index)
        )
    return found


def plain(text: str) -> str:
    """Without accents nor case, to search."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def merged(kinds: list, order: list) -> list:
    """Offer once what several models know, from the first of them.

    :param order: keys of the models, by priority
    :return: (kind, keys of the other models knowing it) pairs
    """
    rank = {key: number for number, key in enumerate(order)}

    def first(kind) -> int:
        return min(rank.get(key, len(rank)) for key in kind.models)

    best: dict = {}
    owners: dict = {}
    for kind in kinds:
        if kind.models:
            twin = (plain(kind.label), kind.vertices)
            best[twin] = min(best.get(twin, len(rank)), first(kind))
            owners.setdefault(twin, set()).update(kind.models)
    found = []
    for kind in kinds:
        twin = (plain(kind.label), kind.vertices)
        if not kind.models:  # the user's own layers are never hidden
            found.append((kind, ()))
        elif first(kind) == best[twin]:
            others = owners[twin] - set(kind.models)
            found.append(
                (kind, tuple(sorted(others, key=lambda k: rank.get(k, len(rank)))))
            )
    return found


def table_name(title: str, taken=()) -> str:
    """A table name made from the title of a new layer."""
    base = re.sub(r"[^a-z0-9]+", "_", plain(title)).strip("_") or "objets"
    name, number = base, 2
    while name in taken:
        name, number = f"{base}_{number}", number + 1
    return name
