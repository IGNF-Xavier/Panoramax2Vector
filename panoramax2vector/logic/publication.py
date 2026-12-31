#! python3  # noqa: E265

"""What publishing the corrections of a campaign changes on its pictures.

For each picture: the tags it should carry, from what was set here, and what has
to be sent for that. Only what was set in Panoramax2Vector is published; what
merely comes from the tags of the pictures is left as it is. Needs neither QGIS
nor Qt.
"""

from __future__ import annotations

import hashlib
import json
import math
import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone

from panoramax2vector.logic import calibration_tags as tags
from panoramax2vector.logic import route, shift_math
from panoramax2vector.logic.lens_math import TAG as LENS
from panoramax2vector.logic.lens_math import WARP_TAG as WARP

#: A shift this close to the published one is the same, meters: the tags give
#: the coordinates of the landmarks to about a centimeter.
SAME_SHIFT_M = 0.02
#: A tilt closer than this to the published one is the same, degrees.
SAME_TILT_DEG = 0.05
#: What a tilt given by the operator is worth, degrees.
TILT_UNCERTAINTY_DEG = {"image": 0.5, "saisie": 1.0}
#: Fields of a lens model which decide what it does to a pixel.
OPTICS = ("projection_type", "type", "focal", "focal_x", "focal_y", "c_x", "c_y")
OPTICS += ("k1", "k2", "k3", "k4", "p1", "p2", "x", "y")

#: What happens to a key of a picture.
ADDED, REPLACED, REMOVED = "added", "replaced", "removed"

#: What the operator chooses to publish, and the keys it covers.
HEIGHT_GROUP, LENS_GROUP, TILT_GROUP, FIX_GROUP = "height", "lens", "tilt", "fix"
GROUPS = {
    HEIGHT_GROUP: (tags.HEIGHT,),
    LENS_GROUP: (LENS, WARP),
    TILT_GROUP: (tags.ATTITUDE,),
    FIX_GROUP: (tags.SHIFT, tags.LANDMARK, tags.SKIPPED, tags.ACCURACY),
}
#: pitch and roll of the picture, beside the tags of the tilt
ANGLES = "pers"


@dataclass
class Shot:
    """A picture as the instance publishes it, and what was set for it here."""

    picture_id: str
    collection_id: str
    #: account which sent it
    owner: str
    #: ``semantics``, as published
    semantics: list
    lon: float
    lat: float
    time: float | None = None
    rtk: bool = False
    #: name of the original file
    name: str = ""
    #: ``pers:pitch`` and ``pers:roll``, None when not published
    pitch: float | None = None
    roll: float | None = None
    #: (pitch, roll, source) measured here, None when not
    tilt: tuple | None = None
    #: (key, model as data) of the lens chosen here, None to leave it
    lens: tuple | None = None


@dataclass
class Values:
    """What was set here for the whole campaign."""

    #: content of ``camera:height``, None to leave it
    height: dict | None = None
    #: landmarks of the campaign, None when its position was not fixed here
    landmarks: list | None = None
    #: {picture: whether a milestone was accepted there by hand}
    passes: dict = field(default_factory=dict)


@dataclass
class Change:
    """What to send for one picture."""

    picture_id: str
    collection_id: str
    owner: str
    name: str
    #: ``{"action", "key", "value"}``, deletions first
    semantics: list
    pitch: float | None = None
    roll: float | None = None

    def body(self) -> dict:
        """The body of the ``PATCH``."""
        body: dict = {}
        if self.semantics:
            body["semantics"] = self.semantics
        if self.pitch is not None:
            body["pitch"] = self.pitch
            body["roll"] = self.roll
        return body

    def keys(self) -> dict:
        """{key: added, replaced or removed}."""
        actions: dict = {}
        for one in self.semantics:
            key = one["key"].rsplit("|", 1)[-1]
            actions.setdefault(key, set()).add(one["action"])
        return {
            key: REPLACED if len(done) == 2 else ADDED if "add" in done else REMOVED
            for key, done in actions.items()
        }


def chosen(shots: list, values: Values, groups) -> tuple:
    """The shots and values with only what the operator chose to publish."""
    kept = [
        replace(
            shot,
            lens=shot.lens if LENS_GROUP in groups else None,
            tilt=shot.tilt if TILT_GROUP in groups else None,
        )
        for shot in shots
    ]
    fix = FIX_GROUP in groups
    return kept, Values(
        values.height if HEIGHT_GROUP in groups else None,
        values.landmarks if fix else None,
        values.passes if fix else {},
    )


def summary(changes: list) -> dict:
    """{key: {added, replaced, removed: number of pictures}}, in the order met."""
    found: dict = {}
    for change in changes:
        actions = change.keys()
        if change.pitch is not None:
            actions[ANGLES] = REPLACED
        for key, done in actions.items():
            counts = found.setdefault(key, {ADDED: 0, REPLACED: 0, REMOVED: 0})
            counts[done] += 1
    return found


def _current(shot: Shot, key: str) -> list:
    """The readable contents a picture publishes under a key."""
    found = []
    for item in shot.semantics:
        if str(item.get("key", "")).rsplit("|", 1)[-1] != key:
            continue
        try:
            content = json.loads(item.get("value") or "")
        except ValueError:
            continue
        if isinstance(content, dict):
            found.append(content)
    return found


def _near(first, second, apart: float) -> bool:
    return (
        isinstance(first, (int, float))
        and isinstance(second, (int, float))
        and abs(first - second) < apart
    )


def _optics(model: dict) -> tuple:
    """What a lens model does, whatever it is called and however it is sized."""
    width, height = model.get("width"), model.get("height")
    found = [
        round(value, 6) if isinstance(value, float) else value
        for value in (model.get(name) for name in OPTICS)
    ]
    if width and height:
        found.append(round(width / height, 2))
    if isinstance(model.get("camera"), dict):
        found.append(_optics(model["camera"]))
    return tuple(found)


def _lens(shot: Shot, key: str, model: dict) -> list:
    """The published model when it does the same as the chosen one."""
    said = [one for one in _current(shot, key) if _optics(one) == _optics(model)]
    return said[:1] or [model]


def _height(shot: Shot, wanted: dict) -> list:
    for content in _current(shot, tags.HEIGHT):
        if _near(content.get("m"), wanted["m"], 0.005) and content.get(
            "statut"
        ) == wanted.get("statut"):
            return [content]  # says the same: left as written
    return [wanted]


def _attitude(shot: Shot) -> list:
    pitch, roll, source = shot.tilt
    for content in _current(shot, tags.ATTITUDE):
        if (
            _near(content.get("tangage"), pitch, SAME_TILT_DEG)
            and _near(content.get("roulis"), roll, SAME_TILT_DEG)
            and content.get("source") == source
        ):
            return [content]
    content = {
        "v": 1,
        "tangage": round(pitch, 2),
        "roulis": round(roll, 2),
        "source": source,
    }
    if source in TILT_UNCERTAINTY_DEG:
        content["incertitude"] = TILT_UNCERTAINTY_DEG[source]
    return [content]


def _same_but(current: list, wanted: dict, *ignored: str) -> dict:
    """The published content when only ``ignored`` fields would change."""

    def bare(content: dict) -> dict:
        return {key: value for key, value in content.items() if key not in ignored}

    return next((one for one in current if bare(one) == bare(wanted)), wanted)


def _same_meters(current: list, wanted: dict, *meters: str) -> dict:
    """The published content when it says the same, to the rounding of a tag."""
    for one in current:
        if all(
            _near(one.get(name), wanted[name], SAME_SHIFT_M + 1e-9) for name in meters
        ) and all(one.get(name) == wanted.get(name) for name in ("ref", "origine")):
            return one
    return wanted


def _iso(time: float | None) -> str:
    if time is None:
        return ""
    return datetime.fromtimestamp(time, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _uuid(text: str) -> str:
    try:
        return str(uuid.UUID(str(text)))
    except ValueError:
        return ""


def _set_id(landmarks: list) -> str:
    """The same for the same landmarks: sending again changes nothing."""
    written = sorted(
        (mark.id, mark.computed, mark.true) for mark in landmarks if mark.active
    )
    return hashlib.sha1(json.dumps(written).encode()).hexdigest()[:4]


def _degrees(position: tuple) -> list:
    return [round(position[0], 7), round(position[1], 7)]


def _mark(mark, shots: dict, set_id: str) -> dict:
    """Content of ``position:landmark``, as StreetCam2Panoramax writes it."""
    aimed = shots.get(mark.picture_id)
    content = {
        "v": 1,
        "id": mark.id,
        "photo": aimed.name if aimed else "",
        "heure": _iso(mark.time),
        "calcule": _degrees(mark.computed),
        "vrai": _degrees(mark.true),
        "ref": mark.reference[:200],
        "jeu": set_id,
    }
    if mark.pixel:
        content["pixel"] = [round(value, 4) for value in mark.pixel]
    if _uuid(mark.picture_id):
        content["picture"] = _uuid(mark.picture_id)
    return content


def _position(shot: Shot, marks: list, shots: dict, set_id: str) -> dict:
    """The position tags of a picture, from the landmarks of the campaign."""
    place = (shot.lon, shot.lat)
    shift = None if shot.rtk else shift_math.shift_at(marks, place, shot.time)
    if shift is not None and math.hypot(*shift) > tags.MAX_SHIFT_M:
        shift = None
    accuracies = _current(shot, tags.ACCURACY)
    said_by_fix = any(one.get("origine") == "recalage" for one in accuracies)
    if shift is None:
        wanted = {tags.SHIFT: [], tags.LANDMARK: []}
        if said_by_fix:
            wanted[tags.ACCURACY] = []
        return wanted
    by_id = {mark.id: mark for mark in marks}
    used = [
        by_id[name]
        for name in dict.fromkeys(
            mark.id for end in route.sources(marks, place, shot.time) for mark in end
        )
    ]
    here = any(
        mark.picture_id == shot.picture_id
        or (
            mark.time is not None
            and shot.time is not None
            and abs(mark.time - shot.time) < 1
        )
        for mark in used
    )
    content = {
        "v": 1,
        "e": round(shift[0], 2),
        "n": round(shift[1], 2),
        "ref": " ; ".join(
            dict.fromkeys(mark.reference for mark in used if mark.reference)
        )[:500],
        "origine": "repere" if here else "interpole",
        "jeu": set_id,
    }
    current = _current(shot, tags.LANDMARK)
    wanted = {
        tags.SHIFT: [_same_meters(_current(shot, tags.SHIFT), content, "e", "n")],
        tags.LANDMARK: [
            _same_but(current, _mark(mark, shots, set_id), "jeu", "photo", "heure")
            for mark in used
        ],
    }
    fixed = shift_math.fixed_accuracy(marks)
    if fixed is not None:
        accuracy = {
            "v": 1,
            "h_m": fixed[0],
            "origine": "recalage",
            "residu_m": fixed[1],
        }
        for one in accuracies:  # what the GPS said of itself stays
            accuracy.update({k: one[k] for k in ("dop", "fixe") if k in one})
        wanted[tags.ACCURACY] = [_same_meters(accuracies, accuracy, "h_m")]
    elif said_by_fix:
        wanted[tags.ACCURACY] = []
    return wanted


def wanted_tags(shot: Shot, values: Values, shots: dict, set_id: str = "") -> dict:
    """{key: [content]} of the keys to manage on a picture; an empty list removes.

    :param shots: every picture known of the campaign, by identifier
    """
    wanted: dict = {}
    if values.height is not None:
        wanted[tags.HEIGHT] = _height(shot, values.height)
    if shot.lens is not None:
        key, model = shot.lens
        wanted[key] = _lens(shot, key, model)
        wanted[WARP if key == LENS else LENS] = []
    if shot.tilt is not None:
        wanted[tags.ATTITUDE] = _attitude(shot)
    if values.landmarks is not None:
        wanted.update(_position(shot, values.landmarks, shots, set_id))
    accepted = values.passes.get(shot.picture_id)
    if accepted is not None:
        kept = _current(shot, tags.SKIPPED)
        content = {
            "v": 1,
            "photo": shot.name,
            "heure": _iso(shot.time),
            "picture": _uuid(shot.picture_id),
        }
        content = {key: value for key, value in content.items() if value != ""}
        wanted[tags.SKIPPED] = [kept[0] if kept else content] if accepted else []
    return wanted


def plan(shots: list, values: Values, owner: str = "") -> list:
    """The changes to send, one per picture which differs.

    :param shots: the pictures, as read on the instance just now
    :param owner: when given, only the pictures of this account are changed
    """
    by_id = {shot.picture_id: shot for shot in shots}
    set_id = _set_id(values.landmarks) if values.landmarks else ""
    changes = []
    for shot in shots:
        if owner and shot.owner != owner:
            continue
        semantics = tags.tag_changes(
            shot.semantics, wanted_tags(shot, values, by_id, set_id)
        )
        pitch = roll = None
        if shot.tilt is not None and not (
            _near(shot.pitch, shot.tilt[0], SAME_TILT_DEG)
            and _near(shot.roll, shot.tilt[1], SAME_TILT_DEG)
        ):
            pitch, roll = round(shot.tilt[0], 2), round(shot.tilt[1], 2)
        if semantics or pitch is not None:
            changes.append(
                Change(
                    shot.picture_id,
                    shot.collection_id,
                    shot.owner,
                    shot.name,
                    semantics,
                    pitch,
                    roll,
                )
            )
    return changes
