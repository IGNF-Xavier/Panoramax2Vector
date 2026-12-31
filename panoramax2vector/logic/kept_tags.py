#! python3  # noqa: E265

"""The tags of the pictures, kept with their campaign.

Any account may delete a tag on the instance. What was read on the pictures of a
campaign is kept in its row (``tags_photos``) and serves in place of a key a
picture no longer carries. The lens is the exception: it is one value written
under either of two keys, and a picture carrying one takes back neither. Needs
neither QGIS nor Qt.
"""

from __future__ import annotations

import json

from panoramax2vector.logic import calibration_tags
from panoramax2vector.logic.lens_math import TAG as LENS_TAG
from panoramax2vector.logic.lens_math import WARP_TAG

#: two ways of saying the same: the lens of a picture
LENS_KEYS = (LENS_TAG, WARP_TAG)
KEYS = (*LENS_KEYS, *calibration_tags.KEYS)


def _name(key) -> str:
    """A key without the source some instances put before it: "source|key"."""
    return str(key).rsplit("|", 1)[-1]


def _answered(keys) -> set:
    """The keys nothing kept may stand in for, given those a picture carries."""
    names = {_name(key) for key in keys}
    return names | set(LENS_KEYS) if names & set(LENS_KEYS) else names


def _said(properties: dict) -> list:
    said = properties.get("semantics")
    return [one for one in said if isinstance(one, dict)] if said else []


def pairs(properties: dict) -> list:
    """[key, value] of the tags of the contract a picture carries."""
    return [
        [_name(one["key"]), one["value"]]
        for one in _said(properties)
        if _name(one.get("key")) in KEYS and isinstance(one.get("value"), str)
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
        keys = _answered(key for key, _value in read)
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
    carried = _answered(one.get("key") for one in _said(properties))
    missing = [
        {"key": key, "value": value} for key, value in kept if key not in carried
    ]
    if not missing:
        return None
    return {**properties, "semantics": _said(properties) + missing}


def taken_back(picture) -> list:
    """[key, value] of the kept tags a picture was given back."""
    return list(getattr(picture, "kept_tags", []))


def restore(picture, stored: dict) -> bool:
    """Give a picture back the tags it lost. True when it did.

    :param stored: what :func:`loads` read
    """
    kept = stored.get(picture.get_id(), [])
    found = restored(picture.properties, kept)
    if found is None:
        return False
    added = found["semantics"][len(_said(picture.properties)) :]
    picture.kept_tags = taken_back(picture) + [
        [one["key"], one["value"]] for one in added
    ]
    picture.properties = found
    picture.read_tags()
    return True


def follow_instance(picture) -> bool:
    """Take off a picture what was given back to it. True when something was."""
    added = taken_back(picture)
    if not added:
        return False
    said = [
        one
        for one in _said(picture.properties)
        if [one.get("key"), one.get("value")] not in added
    ]
    picture.properties = {**picture.properties, "semantics": said}
    picture.kept_tags = []
    picture.read_tags()
    return True
