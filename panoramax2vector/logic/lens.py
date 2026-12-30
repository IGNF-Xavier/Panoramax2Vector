#! python3  # noqa: E265

"""Lens models of the flat pictures: where their files are.

The models are data rather than code, in the ``cameras.json`` format of OpenSfM,
also written by OpenDroneMap. A picture may carry its own in the
``camera:distortion`` tag (StreetCam2Panoramax sends it), the plugin ships some
in ``resources/lenses`` and a user can import their own, among which the
``warp.json`` of stretched pictures (SuperView, HyperView). What a model does is
in ``lens_math.py``.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from qgis.core import QgsApplication

from panoramax2vector.logic.lens_math import (
    PROJECTIONS,
    RATIO_TOLERANCE,
    TAG,
    WARP_TAG,
    Lens,
    LensError,
    Warp,
    from_tag,
    from_warp_tag,
    parse_cameras,
    parse_lens,
    parse_warp,
    tag_problem,
)

__all__ = [
    "LENSES_DIR",
    "PROJECTIONS",
    "RATIO_TOLERANCE",
    "STRETCHED",
    "TAG",
    "WARP_TAG",
    "Lens",
    "LensError",
    "Warp",
    "all_lenses",
    "fits_picture",
    "from_tag",
    "from_warp_tag",
    "import_lens",
    "load_lenses",
    "parse_cameras",
    "parse_lens",
    "parse_warp",
    "read_lens_file",
    "streetcam_lenses_dir",
    "tag_problem",
    "user_lenses_dir",
]

LENSES_DIR = Path(__file__).resolve().parent.parent / "resources" / "lenses"

#: why an entry for stretched pictures is left aside
STRETCHED = "stretched pictures without the settings to straighten them"


def read_lens_file(path: str | Path) -> tuple[list, list]:
    """The cameras of a file, and why some of its entries are left aside.

    A stretched entry (``warp.json``) is read as a warp. One which only names
    the field of the pictures, the camera having written no settings, is left
    aside and does not spoil the others. A camera or a warp which cannot be used
    rejects the whole file, and is named.

    :raises LensError: with the reason, when the file gives no camera
    """
    path = Path(path)
    try:
        content = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, ValueError) as error:
        raise LensError(str(error)) from error
    if not isinstance(content, dict) or not content:
        raise LensError("the file holds no camera")
    if {"width", "projection_type", "camera"} & set(content):
        content = {path.stem: content}
    lenses, aside = [], []
    for key, entry in content.items():
        kind = _kind(entry)
        if kind == STRETCHED:
            aside.append(f"{key}: {STRETCHED}")
            continue
        try:
            if kind == WARP_TAG:
                lenses.append(parse_warp(entry, _warp_key(key, entry)))
            else:
                lenses.append(parse_lens(entry, key))
        except LensError as error:
            raise LensError(f"camera '{key}': {error}") from error
    if not lenses:
        raise LensError(" ; ".join(aside))
    return lenses, aside


def _kind(entry) -> str:
    """What an entry of a file is: a warp, one without settings, or a camera."""
    if not isinstance(entry, dict):
        return ""
    if entry.get("camera"):
        return WARP_TAG
    if set(entry) - {"images"} == {"field"} or entry.get("projection_type") == "warp":
        return STRETCHED
    return ""


def _warp_key(key: str, entry: dict) -> str:
    """The key of a warp: SuperView and HyperView of a camera are two."""
    field = str(entry.get("field") or "").strip().lower()
    return f"{key} {field}" if field and field not in key.lower() else key


def fits_picture(model, camera: str, width: int, height: int) -> bool:
    """Whether a lens or a warp was made for such a picture."""
    if not isinstance(model, Warp):
        return model.fits(camera, width, height)
    if width and height:
        if abs(width / height - model.width / model.height) > RATIO_TOLERANCE:
            return False
    name = camera.strip().lower().removeprefix("gopro ")
    return bool(name) and name in f"{model.key} {model.name}".lower()


def load_lenses(path: str | Path) -> list:
    """The cameras of a file, see :func:`read_lens_file`."""
    return read_lens_file(path)[0]


def user_lenses_dir() -> Path:
    """Where the models imported by the user are kept."""
    return Path(QgsApplication.qgisSettingsDirPath()) / "panoramax2vector" / "lenses"


def streetcam_lenses_dir() -> Path:
    """Where StreetCam2Panoramax keeps the models imported in it."""
    # the rule of StreetCam2Panoramax
    root = (
        os.environ.get("APPDATA")
        or os.environ.get("XDG_CONFIG_HOME")
        or Path.home() / ".config"
    )
    return Path(root) / "streetcam2panoramax" / "objectifs"


def _newest_first(folder: Path) -> list:
    """The camera files of a folder: the latest import of a camera wins."""
    return sorted(
        folder.glob("*.json"), key=lambda path: path.stat().st_mtime, reverse=True
    )


def all_lenses(problems: list | None = None) -> list:
    """Usable models, the user's first: a camera of the same key replaces ours.

    The models imported in this plugin, then those of StreetCam2Panoramax, then
    the bundled ones.

    :param problems: receives, for each file or entry left aside, its reason
    """
    problems = [] if problems is None else problems
    found = {}
    for paths in (
        _newest_first(user_lenses_dir()),
        _newest_first(streetcam_lenses_dir()),
        sorted(LENSES_DIR.glob("*.json")),
    ):
        for path in paths:
            try:
                lenses, aside = read_lens_file(path)
            except LensError as error:
                problems.append(f"{path.name}: {error}")
                continue
            problems.extend(f"{path.name}: {reason}" for reason in aside)
            for lens in lenses:
                found.setdefault(lens.key, lens)
    return list(found.values())


def import_lens(source: str | Path) -> Path:
    """Add a camera file to the user's ones, under its name.

    Every ``cameras.json`` has that name: a file of the same name holding other
    cameras is kept, the new one gets a number.

    :raises LensError: when the file cannot be used
    """
    source = Path(source)
    load_lenses(source)
    content = source.read_text(encoding="utf-8-sig")
    folder = user_lenses_dir()
    folder.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", source.stem).strip("_") or "lens"
    path, number = folder / f"{stem}.json", 2
    keys = {lens.key for lens in load_lenses(source)}
    while path.exists():
        try:
            if {lens.key for lens in load_lenses(path)} <= keys:
                break  # the same cameras again: the newer values replace them
        except LensError:
            break
        path, number = folder / f"{stem}_{number}.json", number + 1
    path.write_text(content, encoding="utf-8")
    return path
