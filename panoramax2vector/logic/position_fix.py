#! python3  # noqa: E265

"""Position fix of a campaign: what its GNSS is off by, measured on landmarks.

A landmark is a mark of the ground seen in a picture and found again on a map or
an orthophotograph. The gap between where it is and where the picture puts it
moves the shooting positions around.

A GNSS error drifts with time more than with place. A landmark only holds within
``REACH_M`` and ``REACH_S`` of the picture it was measured from, and between two
of them the shift goes from one to the other as the clock does: two passes in the
same street keep each its own. Pictures without a time fall back on distance,
the nearest landmarks weighing the most.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone

from qgis.core import QgsPointXY

from panoramax2vector.logic.photogrammetry import LocalFrame

#: how far from a landmark its shift still holds, in meters
REACH_M = 200.0
#: how long before or after its picture a landmark still holds, in seconds
REACH_S = 600.0
#: landmarks shot this close in time and place are one stop, checked together
SAME_STOP_S = 10.0
SAME_STOP_M = 30.0
#: shooting positions published as good as this need no fix, in meters
PRECISE_M = 0.5
#: fields of an object saying what a fix did to it
STATE_FIELD = "recalage"
METERS_FIELD = "recalage_m"
NOT_FIXED = "non recalé"
FIXED = "recalé"
PARTLY_FIXED = "recalé en partie"
RTK = "RTK"
NO_SHIFT = (0.0, 0.0)


@dataclass(frozen=True)
class Landmark:
    """A measure: the shift to apply around a shooting position."""

    lon: float  # shooting position, as published
    lat: float
    east: float  # shift, in meters
    north: float
    picture_id: str = ""
    time: float | None = None  # when the picture was shot, epoch seconds
    reference: str = ""  # name of the data the true position was pointed on


def parse_time(text) -> float | None:
    """Epoch seconds of an ISO date and time, None when it is not one."""
    value = str(text or "").replace("Z", "+00:00")
    if len(value) < 16 or "T" not in value and " " not in value:
        return None
    try:
        taken = datetime.fromisoformat(value)
    except ValueError:
        return None
    if taken.tzinfo is None:
        taken = taken.replace(tzinfo=timezone.utc)
    return taken.timestamp()


def shot_time(picture) -> float | None:
    """When a picture was shot."""
    for name in ("date", "date_local"):
        found = parse_time(getattr(picture, name, None))
        if found is not None:
            return found
    return None


def moved(position: QgsPointXY, shift: tuple[float, float]) -> QgsPointXY:
    """A WGS84 position moved by meters to the east and to the north."""
    if tuple(shift) == NO_SHIFT:
        return QgsPointXY(position)
    return QgsPointXY(LocalFrame(position).to_wgs84(*shift))


def measure(
    shot: QgsPointXY,
    computed: QgsPointXY,
    true: QgsPointXY,
    picture_id: str = "",
    time: float | None = None,
    reference: str = "",
) -> Landmark:
    """A landmark from where the picture put it and where it really is.

    :param shot: published shooting position of the picture
    :param computed: position computed from that published shooting position
    :param true: position pointed on the map
    :param time: when the picture was shot, epoch seconds
    """
    east, north = LocalFrame(computed).to_enu(true)
    return Landmark(shot.x(), shot.y(), east, north, picture_id, time, reference)


def references(landmarks: list) -> str:
    """What the landmarks of a campaign were pointed on."""
    return " ; ".join(dict.fromkeys(m.reference for m in landmarks if m.reference))


def _distance(mark: Landmark, frame: LocalFrame) -> float:
    return math.hypot(*frame.to_enu(QgsPointXY(mark.lon, mark.lat)))


def _mean(marks: list) -> tuple[float, float]:
    return (
        sum(m.east for m in marks) / len(marks),
        sum(m.north for m in marks) / len(marks),
    )


def shift_at(
    landmarks: list, position: QgsPointXY, time: float | None = None
) -> tuple[float, float] | None:
    """Shift to apply to a shooting position, None when no landmark reaches it.

    :param time: when the picture was shot, epoch seconds
    """
    frame = LocalFrame(position)
    if time is not None:
        timed = [
            m
            for m in landmarks
            if m.time is not None and abs(m.time - time) <= REACH_S
        ]
        if timed:
            return _in_time(timed, frame, time)
    total = east = north = 0.0
    for mark in landmarks:
        # a landmark of another moment says nothing of this one
        if time is not None and mark.time is not None:
            continue
        distance = _distance(mark, frame)
        if distance > REACH_M:
            continue
        weight = 1.0 / max(distance, 5.0) ** 2
        total += weight
        east += weight * mark.east
        north += weight * mark.north
    if not total:
        return None
    return east / total, north / total


def _in_time(
    landmarks: list, frame: LocalFrame, time: float
) -> tuple[float, float] | None:
    """From the landmarks before and after a moment, as the clock goes."""
    before = [m for m in landmarks if m.time <= time]
    after = [m for m in landmarks if m.time >= time]
    ends = []
    if before:
        last = max(m.time for m in before)
        ends.append([m for m in before if last - m.time <= SAME_STOP_S])
    if after:
        first = min(m.time for m in after)
        ends.append([m for m in after if m.time - first <= SAME_STOP_S])
    if all(_distance(m, frame) > REACH_M for end in ends for m in end):
        return None
    if len(ends) == 1:
        return _mean(ends[0])
    early, late = ends
    start = sum(m.time for m in early) / len(early)
    stop = sum(m.time for m in late) / len(late)
    part = 0.0 if stop <= start else min(max((time - start) / (stop - start), 0), 1)
    (e0, n0), (e1, n1) = _mean(early), _mean(late)
    return e0 + (e1 - e0) * part, n0 + (n1 - n0) * part


def stops(landmarks: list) -> list:
    """Landmarks grouped by where and when they were measured from."""
    groups: list = []
    for mark in sorted(landmarks, key=lambda m: (m.time is None, m.time or 0.0)):
        frame = LocalFrame(QgsPointXY(mark.lon, mark.lat))
        for group in groups:
            first = group[0]
            together = (first.time is None) == (mark.time is None) and (
                mark.time is None or abs(mark.time - first.time) <= SAME_STOP_S
            )
            if together and _distance(first, frame) <= SAME_STOP_M:
                group.append(mark)
                break
        else:
            groups.append([mark])
    return groups


def check(landmarks: list) -> tuple[list, int]:
    """How well each stop is found again from the others.

    Each in turn is left out and its shift predicted by the rest, which says
    how good the fix is between the landmarks. It takes three stops.

    :return: (gap in meters, stop) for those the others reach, and the number of
        those they do not
    """
    groups = stops(landmarks)
    if len(groups) < 3:
        return [], 0
    found, alone = [], 0
    for index, group in enumerate(groups):
        others = [m for i, g in enumerate(groups) if i != index for m in g]
        where = QgsPointXY(group[0].lon, group[0].lat)
        predicted = shift_at(others, where, group[0].time)
        if predicted is None:
            alone += 1
            continue
        east, north = _mean(group)
        found.append((math.hypot(predicted[0] - east, predicted[1] - north), group[0]))
    return found, alone


def summary(landmarks: list) -> tuple[float, float, float]:
    """(mean east, mean north, largest departure from the mean), in meters."""
    if not landmarks:
        return 0.0, 0.0, 0.0
    east = sum(mark.east for mark in landmarks) / len(landmarks)
    north = sum(mark.north for mark in landmarks) / len(landmarks)
    spread = max(math.hypot(m.east - east, m.north - north) for m in landmarks)
    return east, north, spread


def dumps(landmarks: list) -> str:
    """Landmarks as the text kept in the table of campaigns."""
    return json.dumps(
        [
            [
                round(m.lon, 7),
                round(m.lat, 7),
                round(m.east, 3),
                round(m.north, 3),
                m.picture_id,
                None if m.time is None else round(m.time, 1),
                m.reference,
            ]
            for m in landmarks
        ],
        separators=(",", ":"),
    )


def loads(text) -> list:
    """Landmarks from their text, an empty list when it holds none."""
    try:
        return [
            Landmark(
                float(a),
                float(b),
                float(c),
                float(d),
                str(e),
                None if not rest or rest[0] is None else float(rest[0]),
                str(rest[1]) if len(rest) > 1 else "",
            )
            for a, b, c, d, e, *rest in json.loads(str(text))
        ]
    except (ValueError, TypeError):
        return []


def refit(text, landmarks: list, times: dict | None = None) -> tuple[str, list]:
    """The kept aims of an object, with the shooting positions fixed anew.

    Whatever fix the aims already carry is taken back first, so that applying the
    same landmarks twice changes nothing.

    :param text: content of the ``visees`` field
    :param times: {picture id: epoch seconds}, for aims which do not say when
    :return: the new text, and for each vertex the (east, north) its position
        moves by
    :raises ValueError: when the text holds no usable aims
    """
    try:
        content = json.loads(str(text))
        moves = []
        for point in content["points"]:
            deltas = []
            top = point.get("sommet")
            for aim in point["visees"] + ([top] if top else []):
                old = tuple(aim.get("decalage") or NO_SHIFT)
                published = moved(
                    QgsPointXY(aim["lon"], aim["lat"]), (-old[0], -old[1])
                )
                time = parse_time(aim.get("heure"))
                if time is None:
                    time = (times or {}).get(aim.get("photo"))
                new = shift_at(landmarks, published, time) or NO_SHIFT
                where = moved(published, new)
                aim["lon"], aim["lat"] = round(where.x(), 7), round(where.y(), 7)
                if new == NO_SHIFT:
                    aim.pop("decalage", None)
                else:
                    aim["decalage"] = [round(new[0], 3), round(new[1], 3)]
                if aim is not top:
                    deltas.append((new[0] - old[0], new[1] - old[1]))
            moves.append(
                (
                    sum(d[0] for d in deltas) / len(deltas),
                    sum(d[1] for d in deltas) / len(deltas),
                )
            )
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
