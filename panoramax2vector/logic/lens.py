#! python3  # noqa: E265

"""Lens models of the flat pictures: where their files are.

The models are data rather than code, in the ``cameras.json`` format of OpenSfM,
also written by OpenDroneMap. A picture may carry its own in the
``camera:distortion`` tag (StreetCam2Panoramax sends it), the plugin ships some
in ``resources/lenses`` and a user can import their own. What a model does is in
``lens_math.py``.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from qgis.core import QgsApplication

from panoramax2vector.logic.lens_math import (
    PROJECTIONS,
    TAG,
    WARP_TAG,
    Lens,
    LensError,
    Warp,
    from_tag,
    from_warp_tag,
    load_lenses,
    parse_cameras,
    parse_lens,
    parse_warp,
    tag_problem,
)

__all__ = [
    "LENSES_DIR",
    "PROJECTIONS",
    "TAG",
    "WARP_TAG",
    "Lens",
    "LensError",
    "Warp",
    "all_lenses",
    "from_tag",
    "from_warp_tag",
    "import_lens",
    "load_lenses",
    "parse_cameras",
    "parse_lens",
    "parse_warp",
    "streetcam_lenses_dir",
    "tag_problem",
    "user_lenses_dir",
]

LENSES_DIR = Path(__file__).resolve().parent.parent / "resources" / "lenses"


def user_lenses_dir() -> Path:
    """Where the models imported by the user are kept."""
    return Path(QgsApplication.qgisSettingsDirPath()) / "panoramax2vector" / "lenses"


def streetcam_lenses_dir() -> Path:
    """Where StreetCam2Panoramax keeps the models imported in it."""
    root = os.environ.get("APPDATA") or Path.home() / ".config"
    return Path(root) / "streetcam2panoramax" / "objectifs"


def _newest_first(folder: Path) -> list:
    """The camera files of a folder: the latest import of a camera wins."""
    return sorted(
        folder.glob("*.json"), key=lambda path: path.stat().st_mtime, reverse=True
    )


def all_lenses() -> list:
    """Usable models, the user's first: a camera of the same key replaces ours.

    The models imported in this plugin, then those of StreetCam2Panoramax, then
    the bundled ones.
    """
    found = {}
    for paths in (
        _newest_first(user_lenses_dir()),
        _newest_first(streetcam_lenses_dir()),
        sorted(LENSES_DIR.glob("*.json")),
    ):
        for path in paths:
            try:
                lenses = load_lenses(path)
            except LensError:
                continue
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
