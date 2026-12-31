#! python3  # noqa: E265

"""Position fix of a campaign, for the pictures and the objects of QGIS.

The calculations are in ``shift_math.py``: this file hands them points and
pictures, and rewrites the aims kept with the objects.
"""

from __future__ import annotations

import json
import math
from dataclasses import replace

from qgis.core import QgsPointXY

from panoramax2vector.logic import shift_math
from panoramax2vector.logic.shift_math import (
    GROUND_MARK,
    NO_SHIFT,
    REACH_M,
    REACH_S,
    SAME_STOP_M,
    SAME_STOP_S,
    Landmark,
    active,
    check,
    dumps,
    loads,
    parse_time,
    references,
    stops,
    summary,
)

__all__ = [
    "FIXED",
    "GROUND_MARK",
    "METERS_FIELD",
    "NOT_FIXED",
    "NO_SHIFT",
    "PARTLY_FIXED",
    "PRECISE_M",
    "REACH_M",
    "REACH_S",
    "RTK",
    "SAME_STOP_M",
    "SAME_STOP_S",
    "STATE_FIELD",
    "Landmark",
    "active",
    "shift_math",
    "check",
    "dumps",
    "loads",
    "measure",
    "moved",
    "parse_time",
    "picture_position",
    "published",
    "references",
    "refit",
    "shift_at",
    "shift_for",
    "shot_time",
    "status",
    "stops",
    "summary",
    "tag_shift",
    "unreadable",
]

#: version of the ``visees`` text written here: each aim keeps its pixel
AIMS_VERSION = 2
#: shooting positions published as good as this need no fix, in meters
PRECISE_M = 0.5
#: fields of an object saying what a fix did to it
STATE_FIELD = "recalage"
METERS_FIELD = "recalage_m"
NOT_FIXED = "non recalé"
FIXED = "recalé"
PARTLY_FIXED = "recalé en partie"
RTK = "RTK"


def unreadable(text) -> bool:
    """Whether landmarks are kept which cannot be read.

    Their text is then left as it is: read as no landmark, it would take back the
    fix of the objects, or be replaced by a new list.
    """
    written = "" if text is None else str(text).strip()
    return written not in ("", "[]", "NULL") and not loads(written)


def _lonlat(point) -> tuple[float, float]:
    return point.x(), point.y()


def shot_time(picture) -> float | None:
    """When a picture was shot."""
    for name in ("date", "date_local"):
        found = parse_time(getattr(picture, name, None))
        if found is not None:
            return found
    return None


def _tagged(picture) -> tuple | None:
    """(east, north) read in the tags of a picture."""
    shift = getattr(getattr(picture, "calibration", None), "shift", None)
    return None if shift is None else (shift.east, shift.north)


def tag_shift(picture) -> tuple[float, float]:
    """(east, north) the tags of a picture ask for, none on an RTK position."""
    return shift_math.tag_shift(_tagged(picture), getattr(picture, "rtk_fix", False))


def picture_position(picture) -> QgsPointXY:
    """The published shooting position."""
    geom = getattr(picture, "geom", None)
    return QgsPointXY(picture.get_geom() if geom is None else geom)


def shift_for(picture, landmarks: list) -> tuple[float, float] | None:
    """Shift of the shooting position of a picture, None when not fixed here."""
    rtk = bool(getattr(picture, "rtk_fix", False))
    # the position is only read when the landmarks need it
    position = _lonlat(picture_position(picture)) if landmarks and not rtk else None
    return shift_math.shift_for(
        position, shot_time(picture), landmarks, _tagged(picture), rtk
    )


def moved(position: QgsPointXY, shift: tuple[float, float]) -> QgsPointXY:
    """A WGS84 position moved by meters to the east and to the north."""
    return QgsPointXY(*shift_math.moved(_lonlat(position), shift))


def measure(
    shot: QgsPointXY,
    computed: QgsPointXY,
    true: QgsPointXY,
    picture_id: str = "",
    time: float | None = None,
    reference: str = "",
    pixel: tuple | None = None,
) -> Landmark:
    """A landmark from where the picture put it and where it really is."""
    return shift_math.measure(
        _lonlat(shot),
        _lonlat(computed),
        _lonlat(true),
        picture_id,
        time,
        reference,
        pixel,
    )


def published(pictures: list) -> list:
    """The landmarks the tags of these pictures name, as those measured here.

    A tag names the picture aimed at by its time, the server not having given it
    a number yet: its shooting position is that of the picture shot then, else of
    the closest one in time.
    """
    timed = [(shot_time(p), p) for p in pictures]
    timed = [(time, p) for time, p in timed if time is not None]
    found: dict = {}
    for picture in pictures:
        calibration = getattr(picture, "calibration", None)
        for tag in getattr(calibration, "landmarks", ()):
            key = (tag.set_id, tag.id)
            time = parse_time(tag.time)
            aimed, shot_at = picture, shot_time(picture)
            if time is not None and timed:
                shot_at, aimed = min(timed, key=lambda one: abs(one[0] - time))
            exact = time is not None and shot_at is not None and abs(shot_at - time) < 1
            if key in found and not exact:
                continue
            shot = _lonlat(picture_position(aimed))
            east, north = shift_math.offset(tag.computed, tag.true)
            found[key] = Landmark(
                shot[0],
                shot[1],
                round(east, 3),
                round(north, 3),
                aimed.get_id() if exact else "",
                time,
                tag.reference,
                id=tag.id,
                computed=tag.computed,
                true=tag.true,
                pixel=tag.pixel,
            )
    marks = sorted(found.values(), key=lambda mark: (mark.time or 0, mark.id))
    # two sets may name theirs alike: the later one gets another name
    taken: set = set()
    for index, mark in enumerate(marks):
        name, number = mark.id, 1
        while not name or name in taken:
            name, number = f"r{number}", number + 1
        taken.add(name)
        if name != mark.id:
            marks[index] = replace(mark, id=name)
    return marks


def shift_at(
    landmarks: list, position: QgsPointXY, time: float | None = None
) -> tuple[float, float] | None:
    """Shift to apply to a shooting position, None when no landmark reaches it."""
    return shift_math.shift_at(landmarks, _lonlat(position), time)


def check_version(content) -> None:
    """Refuse aims written in a form unknown here, rather than rewrite them.

    :raises ValueError: when the version is not the one read here
    """
    version = content.get("version") if isinstance(content, dict) else None
    if version == 1:
        raise ValueError(
            "aims of version 1, without their pixels: they are not computed again"
        )
    if version != AIMS_VERSION:
        raise ValueError(f"unknown version of the aims: {version}")


def refit(
    text, landmarks: list, times: dict | None = None, campaign: str | None = None
) -> tuple[str, list]:
    """The kept aims of an object, with the shooting positions fixed anew.

    Whatever fix the aims already carry is taken back first, so that applying the
    same landmarks twice changes nothing. Without any landmark, the aims go back
    to the fix their picture carried in its tags, when it had one.

    :param text: content of the ``visees`` field
    :param times: {picture id: epoch seconds}, for aims which do not say when
    :param campaign: the landmarks belong to it, the aims of the others stay
    :return: the new text, and for each vertex the (east, north) its position
        moves by
    :raises ValueError: when the text holds no usable aims
    """
    try:
        content = json.loads(str(text))
        check_version(content)
        moves = []
        for point in content["points"]:
            deltas = []
            top = point.get("sommet")
            for aim in point["visees"] + ([top] if top else []):
                if campaign is not None and aim.get("campagne", campaign) != campaign:
                    if aim is not top:
                        deltas.append(NO_SHIFT)
                    continue
                old = tuple(aim.get("decalage") or NO_SHIFT)
                published = moved(
                    QgsPointXY(aim["lon"], aim["lat"]), (-old[0], -old[1])
                )
                time = parse_time(aim.get("heure"))
                if time is None:
                    time = (times or {}).get(aim.get("photo"))
                if active(landmarks):
                    new = shift_at(landmarks, published, time) or NO_SHIFT
                else:
                    new = tuple(aim.get("decalage_tag") or NO_SHIFT)
                where = moved(published, new)
                aim["lon"], aim["lat"] = round(where.x(), 7), round(where.y(), 7)
                if new == NO_SHIFT:
                    aim.pop("decalage", None)
                else:
                    aim["decalage"] = [round(new[0], 3), round(new[1], 3)]
                if aim is not top:
                    deltas.append((new[0] - old[0], new[1] - old[1]))
            move = (
                sum(d[0] for d in deltas) / len(deltas),
                sum(d[1] for d in deltas) / len(deltas),
            )
            moves.append(move)
            if "position" in point:  # the vertex follows its aims
                where = moved(QgsPointXY(*point["position"]), move)
                point["position"] = [round(where.x(), 8), round(where.y(), 8)]
    except (KeyError, TypeError, AttributeError, ZeroDivisionError) as error:
        raise ValueError(f"unusable aims: {error}") from error
    return json.dumps(content, ensure_ascii=False, separators=(",", ":")), moves


def status(text) -> tuple[str, float]:
    """What the position fix did to an object, from its kept aims.

    :return: the state, and the mean shift in meters of the aims moved
    """
    aims = [aim for point in json.loads(str(text))["points"] for aim in point["visees"]]
    if aims and all(aim.get("rtk") for aim in aims):
        return RTK, 0.0
    shifts = [math.hypot(*aim["decalage"]) for aim in aims if aim.get("decalage")]
    if not shifts:
        return NOT_FIXED, 0.0
    loose = any(not aim.get("decalage") and not aim.get("rtk") for aim in aims)
    meters = round(sum(shifts) / len(shifts), 2)
    return (PARTLY_FIXED if loose else FIXED), meters
