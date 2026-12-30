#! python3  # noqa: E265

"""A lens typed by the operator, written as the file anybody could import.

The values are those of a ``cameras.json`` of OpenSfM. For a stretched picture
they describe the camera before stretching: the polynomial is that of a
``warp.json``, which cannot be typed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from panoramax2vector.logic.aimed_pixel import model_of
from panoramax2vector.logic.lens_math import (
    PROJECTIONS,
    LensError,
    Warp,
    parse_lens,
    parse_warp,
)


def fields_of(projection: str) -> tuple:
    """Names of the values a projection takes, the focal ones first."""
    required, optional = PROJECTIONS[projection]
    return required + optional


def number(text) -> float | None:
    """A value as typed, with a comma or a point; None for nothing.

    :raises LensError: when it is not a number
    """
    text = str(text).strip().replace(",", ".").replace("−", "-")
    if not text:
        return None
    try:
        return float(text)
    except ValueError as error:
        raise LensError(f"'{text}' is not a number") from error


def typed_camera(
    projection: str,
    width: int,
    height: int,
    values: dict,
    camera_model: str = "",
    label: str = "typed",
) -> dict:
    """The camera of the typed values, checked as an imported one is.

    :param values: {name: text}, see :func:`fields_of`
    :param label: what the name says of where the values come from
    :raises LensError: with the reason, when it cannot be used
    """
    name = f"{camera_model or 'camera'} {width}x{height}, {label}"
    camera = {
        "projection_type": projection,
        "width": int(width),
        "height": int(height),
        "name": name,
        "source": "typed",
    }
    if camera_model:
        camera["camera_model"] = camera_model
    for field in fields_of(projection):
        value = number(values.get(field, ""))
        if value is not None:
            camera[field] = value
    parse_lens(camera, name)
    return camera


def typed_entry(camera: dict, warp: Warp | None = None, label: str = "typed") -> tuple:
    """(key, entry) of a file holding a typed camera.

    :param warp: of the pictures when they are stretched: the camera typed
        replaces the one it straightens them to
    :raises LensError: when the warp cannot be read with this camera
    """
    if warp is None:
        model = camera.get("camera_model", "camera")
        key = f"saisie {model} {camera['width']}x{camera['height']}".lower()
        return key, camera
    entry = model_of(warp)
    del entry["cle"]
    typed_before = warp.key.endswith(" saisie")
    key = warp.key if typed_before else f"{warp.key} saisie"
    entry["name"] = warp.name if typed_before else f"{warp.name}, {label}"
    entry["camera"] = camera
    parse_warp(entry, key)
    return key, entry


def write_entry(folder: str | Path, key: str, entry: dict) -> Path:
    """A lens file of one entry, ready to be imported."""
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", key).strip("_") or "lens"
    path = Path(folder) / f"{stem}.json"
    path.write_text(json.dumps({key: entry}, indent=1), encoding="utf-8")
    return path
