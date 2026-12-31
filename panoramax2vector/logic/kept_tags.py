#! python3  # noqa: E265

"""The tags of the pictures, kept with their campaign.

Any account may delete a tag on the instance. What was read on the pictures of a
campaign is kept in its row (``tags_photos``) and serves in place of a key a
picture no longer carries. Needs neither QGIS nor Qt.
"""

from __future__ import annotations

import json

from panoramax2vector.logic import calibration_tags
from panoramax2vector.logic.lens_math import TAG as LENS_TAG
from panoramax2vector.logic.lens_math import WARP_TAG

KEYS = (LENS_TAG, WARP_TAG, *calibration_tags.KEYS)


def _said(properties: dict) -> list:
    said = properties.get("semantics")
    return [one for one in said if isinstance(one, dict)] if said else []


def pairs(properties: dict) -> list:
    """[key, value] of the tags of the contract a picture carries."""
    return [
        [one["key"], one["value"]]
        for one in _said(properties)
        if one.get("key") in KEYS and isinstance(one.get("value"), str)
    ]


def loads(text) -> dict:
    """{picture: [[key, value]]} of what a campaign keeps, {} when unreadable."""
    try:
        found = json.loads(text) if text else {}
    except ValueError:
        return {}
    if not isinstance(found, dict):
        return {}
    return {
        picture: [list(one) for one in kept if isinstance(one, list) and len(one) == 2]
        for picture, kept in found.items()
        if isinstance(kept, list)
    }


def merged(stored, seen: dict) -> str:
    """What to keep: what is read now, else what was kept, key by key.

    :param stored: the text the campaign keeps
    :param seen: {picture: [[key, value]]} read now
    """
    found = loads(stored)
    for picture, read in seen.items():
        keys = {key for key, _value in read}
        kept = [one for one in found.get(picture, []) if one[0] not in keys]
        if kept or read:
            found[picture] = kept + [list(one) for one in read]
    if not found:
        return ""
    return json.dumps(found, ensure_ascii=False, separators=(",", ":"))


def forgotten(stored, removed: dict) -> str:
    """What to keep once tags were removed on purpose: they must not come back.

    :param removed: {picture: keys} published as removed
    """
    found = loads(stored)
    for picture, keys in removed.items():
        found[picture] = [one for one in found.get(picture, []) if one[0] not in keys]
    found = {picture: kept for picture, kept in found.items() if kept}
    if not found:
        return ""
    return json.dumps(found, ensure_ascii=False, separators=(",", ":"))


def restored(properties: dict, kept: list) -> dict | None:
    """The properties with the kept tags of the keys they no longer carry,
    None when nothing is missing."""
    carried = {one.get("key") for one in _said(properties)}
    missing = [
        {"key": key, "value": value} for key, value in kept if key not in carried
    ]
    if not missing:
        return None
    return {**properties, "semantics": _said(properties) + missing}


def restore(picture, stored: dict) -> bool:
    """Give a picture back the tags it lost. True when it did.

    :param stored: what :func:`loads` read
    """
    found = restored(picture.properties, stored.get(picture.get_id(), []))
    if found is None:
        return False
    picture.properties = found
    picture.read_tags()
    return True
