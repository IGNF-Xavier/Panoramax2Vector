#! python3  # noqa: E265

"""Objects of the street, from the boxes Panoramax publishes with its pictures.

A box carries tags, mostly those of OpenStreetMap: a road sign an instance
detected, or anything somebody framed before sending the picture. The tags are
read as they are published: whoever drew the box chose them, no list of objects
is assumed. Nothing is detected here: each box
gives one aim, and plain geometry says which boxes show the same object and where
it stands.

Boxes of one campaign are the same object when their aims meet in one place, at
one height, with one physical size. Positions of different campaigns disagree by
meters: campaigns are solved one by one, then their results are brought together.

An object framed by a person in a single picture is proposed too: its foot gives
an approximate position, a second aim makes it exact.
"""

from __future__ import annotations

import heapq
import math
import statistics
from dataclasses import dataclass, field

from qgis.core import QgsPointXY

from panoramax2vector.logic import picture_checks, position_fix
from panoramax2vector.logic.aimed_pixel import (
    AimedPixel,
    declared_tilt_accuracy,
    heading_established,
    attitude_source,
    model_of,
)
from panoramax2vector.logic.calibration_tags import annotation_role
from panoramax2vector.logic.lens_choice import chosen_lens
from panoramax2vector.logic.photogrammetry import (
    MIN_INTERSECTION_ANGLE_DEG,
    Sighting,
    is_panoramic,
    pixel_to_angles,
)
from panoramax2vector.logic.tilt import camera_to_level, normalize_tilt

SIGN_KEY = "osm|traffic_sign"
#: Every road sign, whatever its code: the only objects which do not stand on
#: the ground.
SIGN_TAG = "osm|traffic_sign=*"
#: Keys of OpenStreetMap which say what an object is, the others describing it.
MAIN_KEYS = (
    "advertising amenity barrier building emergency entrance highway historic "
    "information landuse leisure man_made natural office power public_transport "
    "railway shop tourism traffic_calming vending waterway"
).split()
#: Farthest an object is looked at from, in meters: boxes get too small beyond.
MAX_RANGE_M = 40.0
MIN_RANGE_M = 1.5
#: Two aims closer to parallel than this do not propose a position.
MIN_SEED_ANGLE_DEG = 8.0
#: Longest distance between the two shots proposing a position.
MAX_SEED_BASELINE_M = 30.0
MIN_SEED_BASELINE_M = 1.5
#: How far an aim may pass from the object it belongs to.
AIM_TOLERANCE_DEG = 2.5
AIM_TOLERANCE_M = 0.4
#: Difference of height allowed: at least this, or this part of the distance.
HEIGHT_TOLERANCE_M = 0.5
HEIGHT_TOLERANCE_SLOPE = 0.04
#: Height of an aim relative to the camera: no lower than the ground under a
#: camera on a roof, no higher than a gantry.
PLAUSIBLE_ABOVE_CAMERA_M = (-2.5, 6.0)
#: A sign is seen from its front: shots spread over less than this around it.
FACING_SPREAD_DEG = 100.0
#: One aim locates a foot only when it looks down by this much.
MIN_DEPRESSION_DEG = 2.0
#: Beyond this, one aim says too little about the distance.
MAX_SINGLE_M = 30.0
#: Where an object seen once and not standing on the ground is drawn.
UNPLACED_M = 10.0


@dataclass(frozen=True)
class Rules:
    """What tells two boxes of one kind of object apart."""

    #: plausible sizes of the box, meters
    sizes: tuple
    #: largest ratio between the sizes read from two boxes of one object
    size_ratio: float
    #: it shows one face only
    faced: bool
    #: results closer than this are one object when a picture shows both
    together: float
    #: the same when no picture does: a wrong heading moves a result far
    apart: float
    #: across campaigns, whose positions disagree
    campaigns: float


SIGN_RULES = Rules((0.25, 1.4), 1.7, True, 2.5, 20.0, 8.0)
#: posts and bins stand in rows: only results on top of each other are one
GROUND_RULES = Rules((0.1, 20.0), 1.8, False, 0.8, 1.5, 3.0)


def rules_of(tag: str) -> Rules:
    return SIGN_RULES if tag == SIGN_TAG else GROUND_RULES


@dataclass
class Detection:
    """One box of one picture, as an aim."""

    sighting: Sighting
    tag: str
    #: national code of a sign, empty when there is none
    code: str
    confidence: float
    #: vertical angle covered by the box, radians: unlike the width, it does not
    #: shrink when the object is seen sideways
    angle: float
    campaign: str = ""
    #: (left, top, right, bottom) of the box, as parts of the picture
    box: tuple = ()
    #: framed by a person: no machine scored it
    drawn: bool = False
    #: every tag of the box, as published
    tags: str = ""


@dataclass
class Found:
    tag: str
    code: str
    point: QgsPointXY
    #: detections whose aims locate it, one per picture
    detections: list
    #: height of the aimed point above the camera, meters
    above_camera: float
    size: float
    #: azimuth it faces, degrees from north
    facing: float
    #: spread of the aims around the position, meters
    residual: float
    campaign: str = ""
    #: every campaign which saw it
    campaigns: list = field(default_factory=list)
    #: one aim only: the position is approximate
    single: bool = False
    #: one aim which does not reach the ground: the position is unknown
    unplaced: bool = False
    #: detections showing it which locate nothing, for their frames
    framed: list = field(default_factory=list)

    @property
    def confidence(self) -> float:
        return statistics.median(d.confidence for d in self.detections)

    def pictures(self) -> set:
        return {d.sighting.picture_id for d in self.detections + self.framed}


def pairs_of(annotation: dict) -> list:
    """(key, value) of a box, without what a machine says of its own work."""
    return [
        (str(item.get("key", "")), str(item.get("value", "")))
        for item in annotation.get("semantics") or []
        if not str(item.get("key", "")).startswith(("detection_", "classification_"))
    ]


def is_crossing(annotation: dict) -> bool:
    """Whether a box frames a pedestrian crossing."""
    return ("osm|highway", "crossing") in pairs_of(annotation)


def tags_text(annotation: dict) -> str:
    """The tags of a box, as published, without the ``osm|`` prefix."""
    return "; ".join(
        f"{key.removeprefix('osm|')}={value}" for key, value in pairs_of(annotation)
    )


def _listed(pair: tuple, tags) -> bool:
    return f"{pair[0]}={pair[1]}" in tags or f"{pair[0]}=*" in tags


def _what(pairs: list) -> tuple:
    """The tag which says what a box frames: a box has others describing it."""
    osm = [pair for pair in pairs if pair[0].startswith("osm|")]
    for wanted in (
        (pair for pair in osm if pair[0].removeprefix("osm|") in MAIN_KEYS),
        iter(osm),
        iter(pairs),
    ):
        pair = next(wanted, None)
        if pair is not None:
            return pair
    return ()


def read_box(annotation: dict, skipped=()) -> tuple[str, str, float, bool]:
    """(tag, sign code, confidence, drawn by a person) of a box.

    A box of a sign carries several values: ``yes``, a generic name such as
    ``no_entry`` and the national code such as ``FR:B1``. Only the latter names
    the sign, and it may come long after the box.

    :param skipped: tags of what is not to be proposed, ``key=value`` or ``key=*``
    :return: an empty tag for a box without tags, or skipped
    """
    pairs, scores = pairs_of(annotation), {}
    for item in annotation.get("semantics") or []:
        key, value = str(item.get("key", "")), str(item.get("value", ""))
        if key.startswith(("detection_confidence[", "classification_confidence[")):
            kind = key.split("[", 1)[0]
            tagged = key.split("=", 1)[-1].rstrip("]")
            try:
                scores[(kind, tagged)] = float(value)
            except ValueError:
                pass
    signs = [value for key, value in pairs if key == SIGN_KEY]
    if signs:
        # a national code is written country:code
        tag = SIGN_TAG
        code = next((value for value in signs if ":" in value), "")
        wanted = [("classification_confidence", code), ("detection_confidence", "yes")]
    else:
        pair = _what(pairs)
        if not pair or _listed(pair, skipped):
            return "", "", 0.0, False
        tag, code = f"{pair[0]}={pair[1]}", ""
        wanted = [
            ("classification_confidence", pair[1]),
            ("detection_confidence", pair[1]),
        ]
    if not scores:
        return tag, code, 1.0, True
    known_scores = [scores[name] for name in wanted if name in scores]
    return tag, code, min(known_scores) if known_scores else 0.0, False


def detections(
    picture,
    annotations: list,
    heading_offset: float = 0.0,
    origin: QgsPointXY | None = None,
    shift: tuple = (0.0, 0.0),
    time: float | None = None,
    campaign: str = "",
    skipped=(),
    lens_of=None,
    tilt_of=None,
    replaced: bool = False,
) -> list:
    """Aims at the objects boxed in a picture.

    A sign is aimed at in its middle, anything else at its foot: the middle of the
    bottom of its box.

    Pictures whose pixels cannot be turned into angles give none: no size, no
    heading, or a stretched picture.

    :param picture: :class:`~panoramax2vector.model.picture.Picture`
    :param origin: shooting position to aim from, the published one by default
    :param lens_of: the lens of a flat picture, the one it carries by default
    :param tilt_of: the tilt the operator measured on a picture, None by default
    :param replaced: landmarks of the campaign replace the fix of the tags
    """
    sensor = picture.sensor or []
    field_of_view = picture.field_of_view
    if len(sensor) != 2 or not field_of_view or picture.heading is None:
        return []
    width, height = float(sensor[0]), float(sensor[1])
    flat = not is_panoramic(field_of_view)
    lens = None
    if flat:
        lens = lens_of(picture) if lens_of else chosen_lens(picture, {}, [])
        if picture.stretched and lens is None:
            return []
    if heading_established(picture):
        heading_offset = 0.0
    heading = float(picture.heading) + heading_offset
    given = tilt_of(picture) if tilt_of else None
    tilt = (
        (given.pitch, given.roll)
        if given
        else normalize_tilt(picture.pitch, picture.roll)
    )
    source = given.source if given else attitude_source(picture, *tilt)
    model = model_of(lens)

    def angles(x: float, y: float) -> tuple[float, float]:
        # the centre copy of the tripled pixmap the viewer paints
        azimuth, elevation = pixel_to_angles(
            width + x, y, width, height, field_of_view, heading, lens
        )
        offset, elevation = camera_to_level(azimuth - heading, elevation, *tilt)
        return (heading + offset) % 360.0, elevation

    found = []
    for annotation in annotations or []:
        if annotation_role(annotation):  # it frames a measure, not an object
            continue
        tag, code, confidence, drawn = read_box(annotation, skipped)
        if not tag:
            continue
        try:
            ring = annotation["shape"]["coordinates"][0]
            xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        except (KeyError, IndexError, TypeError):
            continue
        x = (min(xs) + max(xs)) / 2.0
        aimed_at = (min(ys) + max(ys)) / 2.0 if tag == SIGN_TAG else max(ys)
        azimuth, elevation = angles(x, aimed_at)
        span = abs(angles(x, min(ys))[1] - angles(x, max(ys))[1])
        if span <= 0:
            continue
        sighting = Sighting(
            pixel=AimedPixel(
                x / width,
                aimed_at / height,
                int(width),
                int(height),
                field_of_view,
                float(picture.heading),
                *tilt,
                source,
            ),
            model=model,
            campaign=campaign,
            camera=str(picture.camera_model or ""),
            heading_offset=heading_offset,
            picture_id=picture.id,
            origin=QgsPointXY(picture.geom if origin is None else origin),
            azimuth=azimuth,
            elevation=elevation,
            picture_date=str(picture.date or "")[:10],
            tilt_known=picture.has_tilt() or given is not None,
            position_accuracy=picture_checks.position_accuracy(picture, replaced),
            tilt_accuracy=None if given else declared_tilt_accuracy(picture),
            shift=shift,
            tag_shift=position_fix.tag_shift(picture),
            time=time,
            rtk=picture.rtk_fix,
        )
        box = (min(xs) / width, min(ys) / height, max(xs) / width, max(ys) / height)
        found.append(
            Detection(
                sighting,
                tag,
                code,
                confidence,
                math.radians(span),
                campaign,
                box,
                drawn,
                tags_text(annotation),
            )
        )
    return found


class _Plane:
    """East and north in meters around a point, good over a few kilometers.

    Kept free of the project so that it can run in the background.
    """

    def __init__(self, origin: QgsPointXY) -> None:
        self.lon, self.lat = origin.x(), origin.y()
        latitude = math.radians(self.lat)
        self.per_lat = 111132.92 - 559.82 * math.cos(2 * latitude)
        self.per_lon = 111412.84 * math.cos(latitude) - 93.5 * math.cos(3 * latitude)

    def to(self, point: QgsPointXY) -> tuple[float, float]:
        return (
            (point.x() - self.lon) * self.per_lon,
            (point.y() - self.lat) * self.per_lat,
        )

    def back(self, east: float, north: float) -> QgsPointXY:
        return QgsPointXY(
            self.lon + east / self.per_lon, self.lat + north / self.per_lat
        )

    def distance(self, first: QgsPointXY, second: QgsPointXY) -> float:
        (e1, n1), (e2, n2) = self.to(first), self.to(second)
        return math.hypot(e2 - e1, n2 - n1)


@dataclass
class _Ray:
    detection: Detection
    east: float
    north: float
    ue: float
    un: float
    slope: float

    def along(self, east: float, north: float) -> tuple[float, float]:
        """(distance along the ray, distance beside it) of a place."""
        de, dn = east - self.east, north - self.north
        return de * self.ue + dn * self.un, abs(de * self.un - dn * self.ue)

    def size(self, distance: float) -> float:
        return 2.0 * distance * math.tan(self.detection.angle / 2.0)


def _bearing(east: float, north: float) -> float:
    return math.degrees(math.atan2(east, north)) % 360.0


def _turn(first: float, second: float) -> float:
    return abs((first - second + 180.0) % 360.0 - 180.0)


def _mean_bearing(bearings: list) -> float:
    return _bearing(
        sum(math.sin(math.radians(b)) for b in bearings),
        sum(math.cos(math.radians(b)) for b in bearings),
    )


def _angle(first: _Ray, second: _Ray) -> float:
    """Angle at which two rays cross, degrees."""
    cross = first.ue * second.un - first.un * second.ue
    return math.degrees(math.asin(min(1.0, abs(cross))))


def _height_tolerance(distance: float) -> float:
    return max(HEIGHT_TOLERANCE_M, HEIGHT_TOLERANCE_SLOPE * distance)


def _seed(first: _Ray, second: _Ray, rules: Rules):
    """Where two rays propose an object: (east, north, height, size, facing)."""
    baseline = math.hypot(second.east - first.east, second.north - first.north)
    if not MIN_SEED_BASELINE_M <= baseline <= MAX_SEED_BASELINE_M:
        return None
    cross = first.ue * second.un - first.un * second.ue
    if abs(cross) < math.sin(math.radians(MIN_SEED_ANGLE_DEG)):
        return None
    de, dn = second.east - first.east, second.north - first.north
    d1 = (de * second.un - dn * second.ue) / cross
    d2 = (de * first.un - dn * first.ue) / cross
    if not all(MIN_RANGE_M <= d <= MAX_RANGE_M for d in (d1, d2)):
        return None
    z1, z2 = d1 * first.slope, d2 * second.slope
    if abs(z1 - z2) > _height_tolerance(max(d1, d2)):
        return None
    if not all(
        PLAUSIBLE_ABOVE_CAMERA_M[0] <= z <= PLAUSIBLE_ABOVE_CAMERA_M[1]
        for z in (z1, z2)
    ):
        return None
    s1, s2 = first.size(d1), second.size(d2)
    if max(s1, s2) > rules.size_ratio * min(s1, s2):
        return None
    low, high = rules.sizes
    if not low <= math.sqrt(s1 * s2) <= high:
        return None
    east = first.east + d1 * first.ue
    north = first.north + d1 * first.un
    facing = _mean_bearing(
        [_bearing(ray.east - east, ray.north - north) for ray in (first, second)]
    )
    return east, north, (z1 + z2) / 2.0, math.sqrt(s1 * s2), facing


def _agreeing(rays: list, seed: tuple, rules: Rules) -> dict:
    """Index of the best ray of each picture which agrees with a seed."""
    east, north, height, size, facing = seed
    best: dict = {}
    for index, ray in enumerate(rays):
        distance, beside = ray.along(east, north)
        if not MIN_RANGE_M <= distance <= MAX_RANGE_M:
            continue
        allowed = max(
            AIM_TOLERANCE_M, distance * math.tan(math.radians(AIM_TOLERANCE_DEG))
        )
        if beside > allowed:
            continue
        if abs(distance * ray.slope - height) > _height_tolerance(distance):
            continue
        own = ray.size(distance)
        if max(own, size) > rules.size_ratio * min(own, size):
            continue
        side = _bearing(ray.east - east, ray.north - north)
        if rules.faced and _turn(side, facing) > FACING_SPREAD_DEG:
            continue
        picture = ray.detection.sighting.picture_id
        score = beside / allowed
        if picture not in best or score < best[picture][0]:
            best[picture] = (score, index)
    return {index: score for score, index in best.values()}


def _refit(rays: list, start: tuple) -> tuple[float, float]:
    """Point closest to the rays, the near ones counting more."""
    east, north = start
    a11 = a12 = a22 = b1 = b2 = 0.0
    for ray in rays:
        weight = 1.0 / max(ray.along(east, north)[0], 5.0) ** 2
        p11, p12, p22 = 1 - ray.ue**2, -ray.ue * ray.un, 1 - ray.un**2
        a11 += weight * p11
        a12 += weight * p12
        a22 += weight * p22
        b1 += weight * (p11 * ray.east + p12 * ray.north)
        b2 += weight * (p12 * ray.east + p22 * ray.north)
    determinant = a11 * a22 - a12 * a12
    if abs(determinant) < 1e-12:
        return start
    return (
        (a22 * b1 - a12 * b2) / determinant,
        (a11 * b2 - a12 * b1) / determinant,
    )


def _crossed(rays: list, min_views: int, plane: _Plane) -> list:
    """Objects of one kind in one campaign, best supported first."""
    rules = rules_of(rays[0].detection.tag)
    seeds = []
    for first in range(len(rays)):
        for second in range(first + 1, len(rays)):
            a, b = rays[first], rays[second]
            if a.detection.sighting.picture_id == b.detection.sighting.picture_id:
                continue
            seed = _seed(a, b, rules)
            if seed is not None:
                seeds.append((seed, _agreeing(rays, seed, rules)))

    queue = [
        (-len(inliers), sum(inliers.values()), number)
        for number, (_seed_, inliers) in enumerate(seeds)
        if len(inliers) >= min_views
    ]
    heapq.heapify(queue)
    used: set = set()
    found = []
    while queue:
        count, _residual, number = heapq.heappop(queue)
        seed, inliers = seeds[number]
        left = {i: score for i, score in inliers.items() if i not in used}
        if len(left) < min_views:
            continue
        if len(left) < -count:  # some were taken: back in the queue
            heapq.heappush(queue, (-len(left), sum(left.values()), number))
            continue
        chosen = [rays[i] for i in sorted(left)]
        # the capture refuses two aims this close to parallel
        if len(chosen) == 2 and _angle(*chosen) < MIN_INTERSECTION_ANGLE_DEG:
            continue
        used.update(left)
        east, north = _refit(chosen, seed[:2])
        reach = [ray.along(east, north) for ray in chosen]
        first = chosen[0].detection
        found.append(
            Found(
                tag=first.tag,
                code=first.code,
                point=plane.back(east, north),
                detections=[ray.detection for ray in chosen],
                above_camera=statistics.median(
                    d * ray.slope for (d, _), ray in zip(reach, chosen)
                ),
                size=statistics.median(
                    ray.size(d) for (d, _), ray in zip(reach, chosen)
                ),
                facing=_mean_bearing(
                    [_bearing(r.east - east, r.north - north) for r in chosen]
                ),
                residual=math.sqrt(sum(b * b for _, b in reach) / len(reach)),
                campaign=first.campaign,
                campaigns=[first.campaign],
            )
        )
    return found


def _merged(found: list, plane: _Plane) -> list:
    """One object per place: the latest campaign first, then the best seen.

    Two objects of one kind standing together end up in one picture: results which
    no picture shows together are one object placed twice.
    """

    def rank(one):
        day = max(d.sighting.picture_date for d in one.detections)
        near = statistics.median(d.angle for d in one.detections)
        return (day, len(one.detections), near)

    kept: list = []
    for one in sorted(found, key=rank, reverse=True):
        rules = rules_of(one.tag)
        for other in kept:
            if (other.tag, other.code) != (one.tag, one.code):
                continue
            if rules.faced and _turn(other.facing, one.facing) > 60:
                continue
            if other.campaign != one.campaign:
                reach = rules.campaigns
            elif one.pictures() & other.pictures():
                reach = rules.together
            else:
                reach = rules.apart
            if plane.distance(one.point, other.point) <= reach:
                if one.campaign not in other.campaigns:
                    other.campaigns.append(one.campaign)
                break
        else:
            kept.append(one)
    return kept


def _alone(detection: Detection, height: float) -> tuple[float, bool]:
    """(distance, reached) of the foot one aim gives."""
    elevation = detection.sighting.elevation
    if detection.tag != SIGN_TAG and elevation < -MIN_DEPRESSION_DEG:
        distance = height / math.tan(math.radians(-elevation))
        if distance <= MAX_SINGLE_M:
            return distance, True
    return UNPLACED_M, False


def _singles(
    left: list, found: list, plane: _Plane, heights: dict, default_height: float
) -> list:
    """The boxes no crossing explains: frames of known objects, or new ones.

    A new one is only proposed for a box a person drew: a lone detection of a
    machine is too often wrong.
    """
    placed = [
        (detection, *_alone(detection, heights.get(detection.campaign, default_height)))
        for detection in left
    ]
    for detection, distance, reached in sorted(placed, key=lambda item: item[1]):
        sighting = detection.sighting
        ue, un = sighting.direction
        east, north = plane.to(sighting.origin)
        point = plane.back(east + distance * ue, north + distance * un)
        near = [
            one
            for one in found
            if (one.tag, one.code) == (detection.tag, detection.code)
            and not one.unplaced
            and sighting.picture_id not in one.pictures()
            and plane.distance(one.point, point)
            <= max(1.5, 0.25 * distance)
            + (
                0
                if detection.campaign in one.campaigns
                else rules_of(one.tag).campaigns
            )
        ]
        if reached and near:
            min(near, key=lambda one: plane.distance(one.point, point)).framed.append(
                detection
            )
            continue
        if not detection.drawn:
            continue
        found.append(
            Found(
                tag=detection.tag,
                code=detection.code,
                point=point,
                detections=[detection],
                above_camera=distance * math.tan(math.radians(sighting.elevation)),
                size=2.0 * distance * math.tan(detection.angle / 2.0),
                facing=_bearing(east - plane.to(point)[0], north - plane.to(point)[1]),
                residual=0.2 * distance,
                campaign=detection.campaign,
                campaigns=[detection.campaign],
                single=True,
                unplaced=not reached,
            )
        )
    return found


def find_objects(
    detected: list,
    min_views: int = 2,
    heights: dict | None = None,
    default_height: float = 1.6,
    progress=None,
    cancelled=None,
) -> list:
    """Objects standing where the aims of several pictures agree, then those a
    person framed once.

    :param detected: :class:`Detection` of every picture
    :param min_views: pictures needed to say a detected object is there
    :param heights: {campaign: camera height}, for the objects framed once
    :param progress: called with a percentage
    :param cancelled: called to know whether to stop
    """
    if not detected:
        return []
    plane = _Plane(detected[0].sighting.origin)
    groups: dict = {}
    for detection in detected:
        sighting = detection.sighting
        east, north = plane.to(sighting.origin)
        ue, un = sighting.direction
        key = (detection.campaign, detection.tag, detection.code)
        groups.setdefault(key, []).append(
            _Ray(
                detection,
                east,
                north,
                ue,
                un,
                math.tan(math.radians(sighting.elevation)),
            )
        )

    found: list = []
    for number, (_key, rays) in enumerate(sorted(groups.items())):
        if cancelled is not None and cancelled():
            return []
        if progress is not None:
            progress(100.0 * number / len(groups))
        found.extend(_crossed(rays, min_views, plane))
    used = {id(d) for one in found for d in one.detections}
    found = _merged(found, plane)
    left = [d for d in detected if id(d) not in used]
    return _singles(left, found, plane, heights or {}, default_height)
