#! python3  # noqa: E265

"""Capture data models, read from JSON files.

A model says which layers to create, with which fields and lists of values. It
is data rather than code so that a standard can change, or a user can have their
own vocabulary, without a new release of the plugin. The models shipped with the
plugin are in ``resources/models``.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from qgis.core import QgsApplication

MODELS_DIR = Path(__file__).resolve().parent.parent / "resources" / "models"

#: Models shipped with the plugin, by key.
BUNDLED_MODELS = {
    "mobilier": MODELS_DIR / "mobilier_urbain.json",
    "pcrs": MODELS_DIR / "pcrs_2.0.json",
}

FIELD_TYPES = ("string", "boolean", "integer", "number", "date")
GEOMETRIES = (
    "PointZ",
    "LineStringZ",
    "PolygonZ",
    "Point",
    "LineString",
    "Polygon",
    "MultiPointZ",
    "MultiLineStringZ",
    "MultiPolygonZ",
)


def user_models_dir() -> Path:
    """Where the models imported or edited by the user are kept."""
    return Path(QgsApplication.qgisSettingsDirPath()) / "panoramax2vector" / "models"


def user_models() -> list:
    """(name, path) of the user's usable models, by name."""
    found = []
    for path in sorted(user_models_dir().glob("*.json")):
        try:
            found.append((load_model(path).name, path))
        except ModelError:
            continue
    return sorted(found, key=lambda item: item[0].lower())


def save_model(content: dict, path: str | Path | None = None) -> Path:
    """Check a model and write it, without ever leaving an unusable file.

    :param content: the JSON content of the model
    :param path: file to replace; a new one, named after the model, when None
    :raises ModelError: with the reason, nothing being written then
    """
    folder = user_models_dir()
    folder.mkdir(parents=True, exist_ok=True)
    if path is None:
        name = str(content.get("name") or "model")
        stem = re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_") or "model"
        path = folder / f"{stem}.json"
        number = 2
        while path.exists():
            path = folder / f"{stem}_{number}.json"
            number += 1
    path = Path(path)
    draft = path.with_suffix(".tmp")
    draft.write_text(
        json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    try:
        load_model(draft)
    except ModelError:
        draft.unlink()
        raise
    draft.replace(path)
    return path


class ModelError(ValueError):
    """Raised when a model file cannot be used."""


@dataclass(frozen=True)
class ModelField:
    name: str
    type: str
    label: str
    #: (label shown, value stored) pairs, empty for a free entry
    values: tuple = ()
    required: bool = False
    default: str | None = None
    #: QGIS expression giving the default value
    expression: str | None = None


@dataclass(frozen=True)
class ModelLayer:
    table: str
    title: str
    geometry: str
    colour: str
    fields: tuple
    #: field whose values get one colour each
    symbology: str | None = None
    #: types lying on the ground, with no top to measure; "*" for all of them
    flat: tuple = ()


@dataclass(frozen=True)
class DataModel:
    name: str
    version: str
    layers: tuple
    standards: tuple = ()
    #: what it covers, in a few words
    description: str = ""


def load_model(path: str | Path) -> DataModel:
    """Read and check a model file.

    A model is read once, until its file changes: the list of types asks for it
    at every step of a capture.

    :raises ModelError: with the reason, when the file cannot be used
    """
    try:
        state = os.stat(path)
    except OSError as error:
        raise ModelError(f"{path}: {error}") from error
    return _read_model(str(path), state.st_mtime_ns, state.st_size)


@lru_cache(maxsize=32)
def _read_model(path: str, _changed: int, _size: int) -> DataModel:
    try:
        content = json.loads(Path(path).read_text(encoding="utf-8"))
        lists = content.get("lists", {})
        common = content.get("common", [])
        layers = tuple(_layer(item, lists, common) for item in content["layers"])
        model = DataModel(
            name=content["name"],
            version=str(content.get("version", "")),
            layers=layers,
            standards=tuple(content.get("standards", [])),
            description=str(content.get("description", "")),
        )
    except KeyError as error:
        raise ModelError(f"{path}: missing key {error}") from error
    except (OSError, ValueError, TypeError, AttributeError) as error:
        raise ModelError(f"{path}: {error}") from error
    tables = [layer.table for layer in model.layers]
    if not tables or len(set(tables)) != len(tables):
        raise ModelError(f"{path}: layers need distinct 'table' names")
    return model


def _layer(item: dict, lists: dict, common: list) -> ModelLayer:
    table = item["table"]
    if item["geometry"] not in GEOMETRIES:
        raise ModelError(f"{table}: unknown geometry '{item['geometry']}'")
    defaults = item.get("defaults", {})
    fields = tuple(
        _field(entry, lists, defaults, table) for entry in item["fields"] + common
    )
    names = [field.name for field in fields]
    if len(set(names)) != len(names):
        raise ModelError(f"{table}: a field is declared twice")
    symbology = item.get("symbology")
    if symbology and not any(f.name == symbology and f.values for f in fields):
        raise ModelError(f"{table}: 'symbology' must name a field with values")
    return ModelLayer(
        table=table,
        title=item["title"],
        geometry=item["geometry"],
        colour=item.get("colour", "#1e88e5"),
        fields=fields,
        symbology=symbology,
        flat=_flat(item.get("flat", [])),
    )


def _flat(value) -> tuple:
    if value is True:
        return ("*",)
    return tuple(str(label) for label in value or ())


def _field(entry: dict, lists: dict, defaults: dict, table: str) -> ModelField:
    name = entry["name"]
    if entry["type"] not in FIELD_TYPES:
        raise ModelError(f"{table}.{name}: unknown type '{entry['type']}'")
    values = entry.get("values", [])
    if isinstance(values, str):
        if values not in lists:
            raise ModelError(f"{table}.{name}: unknown list '{values}'")
        values = lists[values]
    return ModelField(
        name=name,
        type=entry["type"],
        label=entry.get("label", name),
        values=tuple(
            tuple(value) if isinstance(value, list) else (value, value)
            for value in values
        ),
        required=bool(entry.get("required", False)),
        default=defaults.get(name, entry.get("default")),
        expression=entry.get("expression"),
    )


def precision_category(metres: float) -> str:
    """PCRS code of the interval an accuracy falls in."""
    centimetres = metres * 100
    for limit, code in ((2, "002"), (5, "005"), (10, "010"), (40, "040")):
        if centimetres <= limit:
            return code
    return "150" if centimetres <= 150 else "999"
