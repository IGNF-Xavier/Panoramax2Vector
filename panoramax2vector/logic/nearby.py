#! python3  # noqa: E265

"""Several campaigns at the same place: which picture to show.

The latest one by default, since the ground changes; the older ones stay at hand
to see what has gone since. And when a sequence stops, or leaves the street,
the walk goes on in another one.
"""

import math

from panoramax2vector.logic.photogrammetry import LocalFrame

#: How far around a picture others are looked for, metres.
AROUND_M = 25.0
#: Half angle of "straight ahead", degrees.
AHEAD_DEG = 45.0
#: Closer than this is the same spot, not a step forward.
STEP_M = 1.5


def day_of(picture) -> str:
    """Day of the shot, ISO so that it sorts."""
    return str(getattr(picture, "date", "") or "")[:10]


def campaign_of(picture) -> tuple:
    return (
        day_of(picture),
        str(getattr(picture, "author", "") or ""),
        str(getattr(picture, "camera_model", "") or ""),
    )


def towards(start, end) -> tuple:
    """(metres, bearing in degrees) from a WGS84 point to another."""
    east, north = LocalFrame(start).to_enu(end)[:2]
    return math.hypot(east, north), math.degrees(math.atan2(east, north)) % 360


def angle_between(first: float, second: float) -> float:
    return abs((first - second + 180) % 360 - 180)


def newest(pictures: list, point):
    """The latest picture, the nearest to the point among those of that day."""
    if not pictures:
        return None
    latest = max(day_of(picture) for picture in pictures)
    return min(
        (picture for picture in pictures if day_of(picture) == latest),
        key=lambda picture: towards(point, picture.get_geom())[0],
    )


def per_campaign(pictures: list, current) -> list:
    """The nearest picture of each other campaign, the latest campaign first."""
    best: dict = {}
    for picture in pictures:
        key = campaign_of(picture)
        if key == campaign_of(current):
            continue
        distance = towards(current.get_geom(), picture.get_geom())[0]
        if key not in best or distance < best[key][0]:
            best[key] = (distance, picture)
    return [best[key][1] for key in sorted(best, reverse=True)]


def ahead(pictures: list, current, bearing: float):
    """A picture of another sequence further on: latest first, then nearest."""
    found = []
    for picture in pictures:
        if picture.get_sequence_id() == current.get_sequence_id():
            continue
        distance, direction = towards(current.get_geom(), picture.get_geom())
        if not STEP_M <= distance <= AROUND_M:
            continue
        if angle_between(direction, bearing) <= AHEAD_DEG:
            found.append((distance, picture))
    if not found:
        return None
    latest = max(day_of(picture) for _distance, picture in found)
    return min(
        (item for item in found if day_of(item[1]) == latest),
        key=lambda item: item[0],
    )[1]
