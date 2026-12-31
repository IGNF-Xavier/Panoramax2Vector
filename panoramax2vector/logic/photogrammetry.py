#! python3  # noqa: E265

"""Photogrammetric helpers used to locate an object seen in Panoramax pictures.

The plugin displays equirectangular (or limited field of view) pictures whose
exterior orientation is partially known: the shooting position comes from the
STAC item geometry (WGS84) and the heading comes from ``view:azimuth`` (or is
derived from the sequence bearing).

The altitude of the camera is **not** published by the API, therefore the
planimetric position of a target is obtained by intersecting the *horizontal*
directions (azimuths) of two sightings taken from two different pictures. This
intersection does not require any assumption on the camera height nor on the
terrain slope, which makes it far more robust than a single ray projected on a
horizontal plane.

Heights are obtained afterwards, from an extra sighting aimed at the top of the
object: once the horizontal distance between a camera and the target is known,
the vertical angles give the elevation differences directly.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from qgis.PyQt.QtCore import QCoreApplication, QLocale
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsDistanceArea,
    QgsPointXY,
    QgsProject,
)

# the limits of a crossing are shared with StreetCam2Panoramax
from panoramax2vector.logic.ground_math import (
    MAX_DISTANCE_M,
    MIN_BASELINE_M,
    MIN_INTERSECTION_ANGLE_DEG,
)

# ############################################################################
# ########## Globals ###############
# ##################################

#: Default angular accuracy of a sighting, in degrees. It aggregates the
#: pointing accuracy of the operator and the uncertainty of the picture heading.
DEFAULT_ANGULAR_ACCURACY_DEG: float = 1.5

#: Default planimetric accuracy of the shooting positions, in meters.
DEFAULT_POSITION_ACCURACY_M: float = 4.0

#: Intersection angle below which the result is flagged as poorly conditioned.
WEAK_INTERSECTION_ANGLE_DEG: float = 20.0

#: Distance beyond which a target is flagged as unreliable, in meters.
WARNING_DISTANCE_M: float = 60.0

#: Plausible range for the height of a camera above the ground, in meters.
PLAUSIBLE_CAMERA_HEIGHT_M: tuple[float, float] = (0.8, 4.5)

#: Plausible distance of a digitized object from the capture trajectory, in
#: meters. Street furniture, signs and facades overwhelmingly fall in this
#: band; it is what lets a second shot be suggested before its counterpart
#: sighting even exists.
PLAUSIBLE_OFFSET_FROM_TRAJECTORY_M: tuple[float, float] = (5.0, 30.0)

#: Below this angle between the pending ray and the local trajectory, the
#: object is effectively in the axis of travel: its distance cannot be
#: bounded from the offset-from-trajectory heuristic alone (see
#: ``MIN_INTERSECTION_ANGLE_DEG``, the same pathological case).
MIN_RAY_TO_TRAJECTORY_ANGLE_DEG: float = 10.0

#: A candidate shot closer than this to the pending one is discarded from
#: suggestions even though it may still be usable by hand: it is redundant
#: with the pending sighting rather than a genuinely different viewpoint.
MIN_SUGGESTED_BASELINE_M: float = 3.0

#: A shot further than this from the first one is no counterpart: it stands up
#: the street, where the object is hardly seen.
MAX_SUGGESTION_DISTANCE_M: float = 30.0

#: Intersection angle above which suggestions are ranked by distance instead.
GOOD_INTERSECTION_ANGLE_DEG: float = 45.0

#: Minimal distance between two suggested places, in meters.
MIN_SUGGESTION_SPACING_M: float = 6.0

WGS84 = "EPSG:4326"


# ############################################################################
# ########## Exceptions ############
# ##################################


class TriangulationError(Exception):
    """Raised when two sightings cannot produce a usable intersection."""


# ############################################################################
# ########## Data classes ##########
# ##################################


@dataclass
class Sighting:
    """A single aim performed by the operator inside a picture.

    :param picture_id: identifier of the picture the aim was made in
    :param origin: shooting position, in WGS84 (lon, lat)
    :param azimuth: absolute azimuth of the aim, in degrees from north, clockwise
    :param elevation: vertical angle of the aim, in degrees (positive upwards)
    :param picture_date: shooting date of the picture, as displayed to the user
    """

    picture_id: str
    origin: QgsPointXY
    azimuth: float
    elevation: float
    picture_date: str = ""
    #: whether the picture declares how the camera was tilted
    tilt_known: bool = True
    #: what that declaration says of its own uncertainty, in degrees
    tilt_accuracy: float | None = None
    #: uncertainty of ``camera_height`` when it was measured, in meters
    height_accuracy: float | None = None
    #: accuracy published for the shooting position, in meters
    position_accuracy: float | None = None
    #: (east, north) in meters by which a position fix moved ``origin``
    shift: tuple = (0.0, 0.0)
    #: the one the tags of the picture ask for, whether used or replaced
    tag_shift: tuple = (0.0, 0.0)
    #: when the picture was shot, epoch seconds
    time: float | None = None
    #: whether its position came from a fixed RTK
    rtk: bool = False
    #: height of its camera above the ground, None for the one of the object
    camera_height: float | None = None
    #: code of the campaign of its picture, and model of the camera
    campaign: str = ""
    camera: str = ""
    #: heading correction its azimuth was read with, None for the object's one
    heading_offset: float | None = None
    #: lens model its picture was read with, empty for none
    lens: str = ""
    #: the pixel clicked, :class:`~panoramax2vector.logic.aimed_pixel.AimedPixel`
    pixel: object = None
    #: the lens or warp as data, None for a panorama or an ideal lens
    model: dict | None = None

    @property
    def direction(self) -> tuple[float, float]:
        """Unit direction vector in the local (east, north) frame."""
        rad = math.radians(self.azimuth)
        return math.sin(rad), math.cos(rad)


@dataclass
class TriangulationResult:
    """Outcome of the intersection of two sightings."""

    point: QgsPointXY
    distances: tuple[float, ...]
    #: ``None`` for a point located from a single aim on the ground
    intersection_angle: float | None
    horizontal_accuracy: float
    warnings: list[str] = field(default_factory=list)

    @property
    def is_reliable(self) -> bool:
        return not self.warnings


# ############################################################################
# ########## Angles ################
# ##################################


def degrees_per_pixel(image_width: int, field_of_view: float) -> float:
    """Angular size of a pixel of the source picture, in degrees.

    Panoramax pictures are equirectangular: the angular scale is constant and
    identical along both axes, which is what makes the conversion trivial.

    :param image_width: width of the source picture, in pixels
    :param field_of_view: horizontal field of view of the picture, in degrees
    :return: degrees per pixel
    """
    if not image_width or not field_of_view:
        raise ValueError("Image width and field of view must be non zero")
    return float(field_of_view) / float(image_width)


def focal_length(image_width: int, field_of_view: float) -> float:
    """Focal length of a rectilinear picture, in pixels."""
    half = math.radians(max(1.0, min(179.0, field_of_view)) / 2.0)
    return (image_width / 2.0) / math.tan(half)


def is_panoramic(field_of_view: float) -> bool:
    """Whether a picture is an equirectangular panorama.

    Panoramax hosts both: 360 cameras produce equirectangular panoramas, where
    the angle varies linearly with the pixel; phones and flat cameras produce
    rectilinear pictures, where it does not. Using the panoramic formula on a
    flat picture stretches the angles towards the edges, which is invisible in
    the centre and badly wrong in the corners.
    """
    return field_of_view is not None and field_of_view >= 350


def pixel_to_angles(
    pano_x: float,
    pano_y: float,
    image_width: int,
    image_height: int,
    field_of_view: float,
    initial_heading: float,
    lens=None,
) -> tuple[float, float]:
    """Convert a position in the *tripled* pixmap into absolute angles.

    The viewer widget paints the source picture three times side by side so the
    user can pan seamlessly across the 360°; the middle copy is centered on
    ``1.5 * image_width`` and corresponds to ``initial_heading``.

    :param pano_x: horizontal position in the tripled pixmap, in pixels
    :param pano_y: vertical position in the tripled pixmap, in pixels
    :param image_width: width of the source picture, in pixels
    :param image_height: height of the source picture, in pixels
    :param field_of_view: horizontal field of view of the picture, in degrees
    :param initial_heading: azimuth of the center of the picture, in degrees
    :param lens: :class:`~panoramax2vector.logic.lens.Lens` of a flat picture
    :return: (azimuth, elevation) in degrees
    """
    offset_x = pano_x - 1.5 * image_width
    offset_y = image_height / 2.0 - pano_y

    if is_panoramic(field_of_view):
        scale = degrees_per_pixel(image_width, field_of_view)
        azimuth = (initial_heading + offset_x * scale) % 360.0
        elevation = offset_y * scale
    elif lens is not None:
        x, y, z = lens.ray(offset_x, offset_y, image_width, image_height)
        azimuth = (initial_heading + math.degrees(math.atan2(x, z))) % 360.0
        elevation = math.degrees(math.atan2(y, math.hypot(x, z)))
    else:
        # pinhole model: the tangent of the angle is linear in the pixel, not
        # the angle itself
        focal = focal_length(image_width, field_of_view)
        azimuth = (initial_heading + math.degrees(math.atan2(offset_x, focal))) % 360.0
        elevation = math.degrees(math.atan2(offset_y, math.hypot(focal, offset_x)))

    # guard against the poles where tan() diverges
    elevation = max(-89.5, min(89.5, elevation))
    return azimuth, elevation


def azimuth_to_pano_x(
    azimuth: float,
    image_width: int,
    field_of_view: float,
    initial_heading: float,
) -> float:
    """Inverse of :func:`pixel_to_angles` for the horizontal axis."""
    delta = (azimuth - initial_heading + 180.0) % 360.0 - 180.0
    if is_panoramic(field_of_view):
        return 1.5 * image_width + delta / degrees_per_pixel(image_width, field_of_view)
    focal = focal_length(image_width, field_of_view)
    delta = max(-89.0, min(89.0, delta))
    return 1.5 * image_width + focal * math.tan(math.radians(delta))


def elevation_to_pano_y(
    elevation: float,
    image_width: int,
    image_height: int,
    field_of_view: float,
    pano_x: float | None = None,
) -> float:
    """Inverse of :func:`pixel_to_angles` for the vertical axis.

    :param pano_x: horizontal position, needed for rectilinear pictures where
        the vertical scale depends on the distance from the centre
    """
    if is_panoramic(field_of_view):
        scale = degrees_per_pixel(image_width, field_of_view)
        return image_height / 2.0 - elevation / scale
    focal = focal_length(image_width, field_of_view)
    offset_x = 0.0 if pano_x is None else pano_x - 1.5 * image_width
    radius = math.hypot(focal, offset_x)
    elevation = max(-89.0, min(89.0, elevation))
    return image_height / 2.0 - radius * math.tan(math.radians(elevation))


def project(
    azimuth: float,
    elevation: float,
    image_width: int,
    image_height: int,
    field_of_view: float,
    initial_heading: float,
    lens=None,
) -> tuple[float, float] | None:
    """Where a direction shows up in the tripled pixmap, the inverse of
    :func:`pixel_to_angles`.

    :return: (pano_x, pano_y), ``None`` when the lens cannot show the direction
    """
    if lens is None or is_panoramic(field_of_view):
        pano_x = azimuth_to_pano_x(azimuth, image_width, field_of_view, initial_heading)
        pano_y = elevation_to_pano_y(
            elevation, image_width, image_height, field_of_view, pano_x
        )
        return pano_x, pano_y

    bearing = math.radians(azimuth - initial_heading)
    height = math.radians(elevation)
    offset = lens.pixel(
        math.cos(height) * math.sin(bearing),
        math.sin(height),
        math.cos(height) * math.cos(bearing),
        image_width,
        image_height,
    )
    if offset is None:
        return None
    return 1.5 * image_width + offset[0], image_height / 2.0 - offset[1]


def expected_direction(
    sighting: Sighting,
    viewpoint: QgsPointXY,
    camera_height: float,
    default_distance: float = 10.0,
) -> tuple[float, float | None]:
    """Where another shot is likely to see what a sighting aimed at.

    An aim below the horizon is assumed to point at the ground, which fixes a
    likely distance; otherwise only the azimuth can be guessed.

    :param viewpoint: position of the other shot, in WGS84
    :return: (azimuth, elevation) from that shot, elevation ``None`` when unknown
    """
    on_ground = sighting.elevation < -2.0
    distance = default_distance
    if on_ground:
        slope = math.tan(math.radians(-sighting.elevation))
        distance = min(camera_height / slope, 30.0)

    frame = LocalFrame(sighting.origin)
    east, north = sighting.direction
    view_east, view_north = frame.to_enu(viewpoint)
    delta_east = distance * east - view_east
    delta_north = distance * north - view_north
    azimuth = math.degrees(math.atan2(delta_east, delta_north)) % 360.0
    if not on_ground:
        return azimuth, None
    ground = max(math.hypot(delta_east, delta_north), 0.5)
    return azimuth, -math.degrees(math.atan2(camera_height, ground))


# ############################################################################
# ########## Local frame ###########
# ##################################


class LocalFrame:
    """Local east/north tangent plane centered on a WGS84 origin.

    Distances and bearings are computed on the project ellipsoid, so the frame
    stays accurate over the few hundred meters involved here without depending
    on any projected CRS being defined in the project.
    """

    def __init__(self, origin: QgsPointXY) -> None:
        self.origin = QgsPointXY(origin)
        self._distance_area = QgsDistanceArea()
        self._distance_area.setSourceCrs(
            QgsCoordinateReferenceSystem(WGS84),
            QgsProject.instance().transformContext(),
        )
        ellipsoid = QgsProject.instance().ellipsoid()
        if not ellipsoid or ellipsoid.upper() in ("", "NONE"):
            ellipsoid = "WGS84"
        self._distance_area.setEllipsoid(ellipsoid)

    def to_enu(self, point: QgsPointXY) -> tuple[float, float]:
        """Project a WGS84 point into the local (east, north) frame, in meters."""
        distance = self._distance_area.measureLine(self.origin, point)
        bearing = self._distance_area.bearing(self.origin, point)
        return distance * math.sin(bearing), distance * math.cos(bearing)

    def to_wgs84(self, east: float, north: float) -> QgsPointXY:
        """Convert local (east, north) meters back to a WGS84 point."""
        distance = math.hypot(east, north)
        if distance == 0:
            return QgsPointXY(self.origin)
        bearing = math.atan2(east, north)
        return self._distance_area.computeSpheroidProject(
            self.origin, distance, bearing
        )

    def distance(self, first: QgsPointXY, second: QgsPointXY) -> float:
        """Ellipsoidal distance between two WGS84 points, in meters."""
        return self._distance_area.measureLine(first, second)


# ############################################################################
# ########## Triangulation #########
# ##################################


def _cross(first: tuple[float, float], second: tuple[float, float]) -> float:
    """2D cross product."""
    return first[0] * second[1] - first[1] * second[0]


def _angle_between_directions(
    first: tuple[float, float], second: tuple[float, float]
) -> float:
    """Angle between two unit direction vectors, folded into [0, 90] degrees.

    Folding into a right angle is what makes the value usable as an
    intersection quality indicator: a pair of rays crossing at 100° is exactly
    as well conditioned as one crossing at 80°.
    """
    dot = first[0] * second[0] + first[1] * second[1]
    angle = math.degrees(math.acos(max(-1.0, min(1.0, dot))))
    return min(angle, 180.0 - angle)


def triangulate(
    first: Sighting,
    second: Sighting,
    angular_accuracy: float = DEFAULT_ANGULAR_ACCURACY_DEG,
    position_accuracy: float = DEFAULT_POSITION_ACCURACY_M,
) -> TriangulationResult:
    """Intersect the horizontal directions of two sightings.

    :param first: sighting made in the first picture
    :param second: sighting made in another picture
    :param angular_accuracy: assumed accuracy of a sighting, in degrees
    :param position_accuracy: assumed accuracy of shooting positions, in meters
    :raise TriangulationError: when the configuration cannot yield a position
    :return: the intersection and its quality indicators
    """
    if first.picture_id == second.picture_id:
        raise TriangulationError(
            QCoreApplication.translate(
                "Photogrammetry",
                "The two aims must come from two different pictures.",
            )
        )

    frame = LocalFrame(first.origin)
    origin_second = frame.to_enu(second.origin)
    baseline = math.hypot(*origin_second)
    if baseline < MIN_BASELINE_M:
        raise TriangulationError(
            QCoreApplication.translate(
                "Photogrammetry",
                "The two shots are too close to each other ({:.1f} m) to intersect.",
            ).format(baseline)
        )

    direction_first = first.direction
    direction_second = second.direction

    intersection_angle = _angle_between_directions(direction_first, direction_second)

    denominator = _cross(direction_first, direction_second)
    if intersection_angle < MIN_INTERSECTION_ANGLE_DEG or denominator == 0:
        raise TriangulationError(
            QCoreApplication.translate(
                "Photogrammetry",
                "Aims too parallel ({}°): aim from a picture offset to the side, "
                "or from two pictures on either side of the object.",
            ).format(QLocale().toString(float(intersection_angle), "f", 1))
        )

    delta = (origin_second[0], origin_second[1])
    distance_first = _cross(delta, direction_second) / denominator
    distance_second = _cross(delta, direction_first) / denominator

    if distance_first <= 0 or distance_second <= 0:
        raise TriangulationError(
            QCoreApplication.translate(
                "Photogrammetry",
                "The two aims diverge: they cross behind one of the shots. Check that both "
                "are on the same object, and that the orange ray on the map points at it.",
            )
        )

    if max(distance_first, distance_second) > MAX_DISTANCE_M:
        raise TriangulationError(
            QCoreApplication.translate(
                "Photogrammetry",
                "The computed point is more than {:.0f} m from one of the shots: the result "
                "cannot be used.",
            ).format(MAX_DISTANCE_M)
        )

    east = distance_first * direction_first[0]
    north = distance_first * direction_first[1]
    point = frame.to_wgs84(east, north)

    # error propagation: angular uncertainty on both rays, amplified by the
    # conditioning of the intersection, then combined with the GNSS uncertainty
    sigma_angle = math.radians(angular_accuracy)
    # sin(theta) == sin(180 - theta): the fold into [0, 90] does not change it
    sin_angle = abs(math.sin(math.radians(intersection_angle)))
    sigma_rays = (
        math.hypot(distance_first * sigma_angle, distance_second * sigma_angle)
        / sin_angle
    )
    accuracy = math.hypot(
        sigma_rays, position_error((first, second), position_accuracy)
    )

    warnings: list[str] = []
    if intersection_angle < WEAK_INTERSECTION_ANGLE_DEG:
        warnings.append(
            QCoreApplication.translate(
                "Photogrammetry",
                "Weak intersection angle ({:.0f}°): the position is poorly conditioned.",
            ).format(intersection_angle)
        )
    if max(distance_first, distance_second) > WARNING_DISTANCE_M:
        warnings.append(
            QCoreApplication.translate(
                "Photogrammetry",
                "Far object ({:.0f} m): accuracy drops quickly with distance.",
            ).format(max(distance_first, distance_second))
        )

    return TriangulationResult(
        point=point,
        distances=(distance_first, distance_second),
        intersection_angle=intersection_angle,
        horizontal_accuracy=accuracy,
        warnings=warnings,
    )


# ############################################################################
# ########## Heights ###############
# ##################################


def elevation_offset(distance: float, elevation: float) -> float:
    """Vertical offset from the camera to an aimed point, in meters.

    :param distance: horizontal distance between the camera and the target
    :param elevation: vertical angle of the aim, in degrees
    """
    return distance * math.tan(math.radians(elevation))


def compute_height(
    distance: float, base_elevation: float, apex_elevation: float
) -> float:
    """Height of an object from two aims taken in the same picture.

    The camera altitude cancels out, so no assumption is required.

    :param distance: horizontal distance between the camera and the object
    :param base_elevation: vertical angle aimed at the base of the object
    :param apex_elevation: vertical angle aimed at the top of the object
    :return: height, in meters
    """
    return elevation_offset(distance, apex_elevation) - elevation_offset(
        distance, base_elevation
    )


def camera_height_above_base(distance: float, base_elevation: float) -> float:
    """Height of the camera above the base of the object, in meters.

    This is a free plausibility check: a Panoramax camera is usually mounted
    between 1 and 3 meters above the ground, so a wildly different value means
    the aim or the intersection is wrong.
    """
    return -elevation_offset(distance, base_elevation)


def is_camera_height_plausible(height: float) -> bool:
    """Whether a computed camera height falls in a realistic range."""
    return PLAUSIBLE_CAMERA_HEIGHT_M[0] <= height <= PLAUSIBLE_CAMERA_HEIGHT_M[1]


def is_below_ground(camera_height: float) -> bool:
    """Whether aims taken for a ground point would put it under the ground.

    A height under the range only says that the detail stands above the ground,
    as a sign does.
    """
    return camera_height > PLAUSIBLE_CAMERA_HEIGHT_M[1]


# ############################################################################
# ########## Epipolar aid ##########
# ##################################


#: Distances, in meters, sampled along a ray to build the epipolar guide.
EPIPOLAR_DISTANCES: tuple[float, ...] = (
    3.0,
    5.0,
    7.5,
    10.0,
    15.0,
    20.0,
    30.0,
    40.0,
    60.0,
    80.0,
    120.0,
)


def epipolar_samples(
    sighting: Sighting,
    viewpoint: QgsPointXY,
    distances: tuple[float, ...] = EPIPOLAR_DISTANCES,
) -> list[tuple[float, float]]:
    """Where a sighting ray projects into another picture, distance by distance.

    The object aimed at during the first sighting lies somewhere along the ray;
    seen from another shooting position, that ray spans an arc. Sampling it at
    known distances lets the viewer draw a graduated guide instead of a plain
    band, so the operator can tell at a glance which part of the second picture
    corresponds to which distance.

    :param sighting: the first sighting
    :param viewpoint: shooting position of the picture currently displayed
    :param distances: distances sampled along the ray, in meters
    :return: list of (distance, azimuth in degrees) pairs
    """
    frame = LocalFrame(sighting.origin)
    viewpoint_east, viewpoint_north = frame.to_enu(viewpoint)
    direction = sighting.direction

    samples: list[tuple[float, float]] = []
    for distance in distances:
        east = distance * direction[0] - viewpoint_east
        north = distance * direction[1] - viewpoint_north
        if abs(east) < 1e-9 and abs(north) < 1e-9:
            continue
        samples.append((distance, math.degrees(math.atan2(east, north)) % 360.0))
    return samples


# ############################################################################
# ########## Second-shot suggestions ###
# ##################################


def plausible_offset_range(
    sighting: Sighting,
    trajectory_bearing: float,
    offset_range: tuple[float, float] = PLAUSIBLE_OFFSET_FROM_TRAJECTORY_M,
) -> tuple[float, float] | None:
    """Bound where along a pending ray the object plausibly sits.

    The camera itself sits on the capture trajectory, so a point at distance
    ``d`` along the ray is offset from that trajectory by roughly
    ``d * sin(angle)``, ``angle`` being how much the ray departs from the
    trajectory's own direction. Inverting it against ``offset_range`` - the
    band street furniture and facades usually fall in - brackets the distance
    without needing the counterpart sighting.

    :param sighting: the pending sighting
    :param trajectory_bearing: local heading of the capture trajectory, in
        degrees from north, at the sighting's shooting position
    :param offset_range: plausible (near, far) distance to the trajectory, in
        meters
    :return: (near, far) distance along the ray, in meters, or ``None`` when
        the ray is too close to the trajectory's own direction to bracket
        anything - the classic case of an object ahead of or behind the
        vehicle, where geometry cannot help (see ``MIN_INTERSECTION_ANGLE_DEG``)
    """
    trajectory_rad = math.radians(trajectory_bearing)
    trajectory_direction = (math.sin(trajectory_rad), math.cos(trajectory_rad))
    angle = _angle_between_directions(sighting.direction, trajectory_direction)
    if angle < MIN_RAY_TO_TRAJECTORY_ANGLE_DEG:
        return None
    sin_angle = math.sin(math.radians(angle))
    near, far = offset_range
    return near / sin_angle, far / sin_angle


@dataclass
class SecondShotSuggestion:
    """A nearby shot evaluated as a possible counterpart for a pending sighting."""

    picture_id: str
    origin: QgsPointXY
    baseline: float
    min_intersection_angle: float
    max_distance: float
    warnings: list[str] = field(default_factory=list)

    @property
    def is_reliable(self) -> bool:
        return not self.warnings


#: How the plausible segment is sampled to bracket the intersection angle a
#: candidate would yield: the true target distance is unknown until the
#: second aim is actually taken, so both ends and the middle are checked.
_SUGGESTION_SAMPLE_FRACTIONS: tuple[float, ...] = (0.0, 0.5, 1.0)


def suggest_second_shots(
    sighting: Sighting,
    trajectory_bearing: float,
    candidates: list[tuple[str, QgsPointXY]],
    offset_range: tuple[float, float] = PLAUSIBLE_OFFSET_FROM_TRAJECTORY_M,
    distance_range: tuple[float, float] | None = None,
    reach: float = MAX_DISTANCE_M,
    views: dict | None = None,
) -> list[SecondShotSuggestion]:
    """Rank nearby shots by how good a counterpart they would make.

    Evaluated before the second aim exists, so the target position is not
    known: the ray is only bracketed to the segment where the object
    plausibly lies (:func:`plausible_offset_range`), and each candidate is
    scored by the *worst* intersection angle sampled across that segment, so a
    suggestion stays trustworthy whatever the real distance turns out to be.

    :param sighting: the pending sighting
    :param trajectory_bearing: local heading of the capture trajectory at the
        pending sighting's shooting position
    :param candidates: ``(picture_id, origin)`` pairs of nearby shots
    :param distance_range: (near, far) distance along the ray when known, from
        the terrain for instance; it then replaces the guess from the trajectory
    :param reach: furthest a shot may stand from the object and still show it
    :param offset_range: plausible (near, far) distance to the trajectory
    :param views: ``picture_id -> (heading, field of view)``; a flat picture is
        only offered when the object falls within its frame
    :return: suggestions sorted best first, reliable ones before weak ones
    """
    plausible = distance_range
    if plausible is None:
        guessed = plausible_offset_range(sighting, trajectory_bearing, offset_range)
        if guessed is None:
            return []
        # nothing is looked for beyond the reach of a second view
        far = min(guessed[1], MAX_SUGGESTION_DISTANCE_M)
        plausible = (min(guessed[0], far / 2.0), far)

    frame = LocalFrame(sighting.origin)
    direction = sighting.direction
    near, far = plausible
    sample_points = [
        (
            (near + fraction * (far - near)) * direction[0],
            (near + fraction * (far - near)) * direction[1],
        )
        for fraction in _SUGGESTION_SAMPLE_FRACTIONS
    ]

    suggestions: list[SecondShotSuggestion] = []
    for picture_id, origin in candidates:
        if picture_id == sighting.picture_id:
            continue
        candidate_east, candidate_north = frame.to_enu(origin)
        baseline = math.hypot(candidate_east, candidate_north)
        if baseline > MAX_SUGGESTION_DISTANCE_M:
            continue
        if baseline < MIN_SUGGESTED_BASELINE_M:
            # too close to the pending shot to be a genuinely different
            # viewpoint, even though it may still triangulate on paper
            continue

        view = (views or {}).get(picture_id)
        if view is not None and not is_panoramic(view[1]):
            east, north = sample_points[len(sample_points) // 2]
            bearing = math.degrees(
                math.atan2(east - candidate_east, north - candidate_north)
            )
            if abs((bearing - view[0] + 180.0) % 360.0 - 180.0) > view[1] / 2.0:
                continue  # behind the camera, or beside its frame

        angles: list[float] = []
        distances: list[float] = []
        for east, north in sample_points:
            to_target = (east - candidate_east, north - candidate_north)
            target_distance = math.hypot(*to_target)
            if target_distance < 1e-6:
                continue
            candidate_direction = (
                to_target[0] / target_distance,
                to_target[1] / target_distance,
            )
            angles.append(_angle_between_directions(direction, candidate_direction))
            distances.append(target_distance)
        if not angles:
            continue

        min_angle = min(angles)
        max_distance = max(distances)
        if min_angle < MIN_INTERSECTION_ANGLE_DEG or max_distance > reach:
            # unusable whatever the real target distance turns out to be
            continue

        warnings: list[str] = []
        if min_angle < WEAK_INTERSECTION_ANGLE_DEG:
            warnings.append(
                QCoreApplication.translate(
                    "Photogrammetry",
                    "Uncertain intersection angle (down to {:.0f}°).",
                ).format(min_angle)
            )
        if max_distance > WARNING_DISTANCE_M:
            warnings.append(
                QCoreApplication.translate(
                    "Photogrammetry",
                    "Long distance (up to {:.0f} m).",
                ).format(max_distance)
            )

        suggestions.append(
            SecondShotSuggestion(
                picture_id=picture_id,
                origin=QgsPointXY(origin),
                baseline=baseline,
                min_intersection_angle=min_angle,
                max_distance=max_distance,
                warnings=warnings,
            )
        )

    # beyond GOOD_INTERSECTION_ANGLE_DEG a wider angle brings little, while a
    # closer shot shows the object much better
    suggestions.sort(
        key=lambda suggestion: (
            not suggestion.is_reliable,
            -min(suggestion.min_intersection_angle, GOOD_INTERSECTION_ANGLE_DEG),
            suggestion.max_distance,
        )
    )
    return suggestions


def crossing_shots(
    point: QgsPointXY,
    sightings: list,
    candidates: list,
    views: dict | None = None,
) -> list:
    """Shots to aim once more from at a point already located, best first.

    The best ones cross every aim already taken widely, from close by.

    :param candidates: ``(picture_id, origin)`` pairs of shots which see it
    :param views: ``picture_id -> (heading, field of view)``; a flat picture is
        only offered when the point falls within its frame
    """
    frame = LocalFrame(point)
    used = {sighting.picture_id for sighting in sightings}
    found = []
    for picture_id, origin in candidates:
        if picture_id in used:
            continue
        east, north = frame.to_enu(origin)
        distance = math.hypot(east, north)
        if not MIN_SUGGESTED_BASELINE_M <= distance <= MAX_SUGGESTION_DISTANCE_M:
            continue
        towards = (-east / distance, -north / distance)
        heading, field_of_view = (views or {}).get(picture_id, (0.0, 360.0))
        bearing = math.degrees(math.atan2(*towards))
        if abs((bearing - heading + 180.0) % 360.0 - 180.0) > field_of_view / 2.0:
            continue
        angle = min(
            _angle_between_directions(sighting.direction, towards)
            for sighting in sightings
        )
        if angle < WEAK_INTERSECTION_ANGLE_DEG:
            continue
        score = math.sin(math.radians(angle)) / (1.0 + distance / 10.0)
        found.append(
            (score, SecondShotSuggestion(picture_id, origin, distance, angle, distance))
        )
    found.sort(key=lambda item: item[0], reverse=True)
    return [suggestion for _score, suggestion in found]


def spread_suggestions(
    suggestions: list[SecondShotSuggestion],
    limit: int,
    min_spacing: float = MIN_SUGGESTION_SPACING_M,
) -> list[SecondShotSuggestion]:
    """Keep the best suggestions that are distinct places on the ground.

    Sequences overlap: without this, every marker could sit on the same spot.
    """
    kept: list[SecondShotSuggestion] = []
    for suggestion in suggestions:
        if len(kept) >= limit:
            break
        frame = LocalFrame(suggestion.origin)
        if all(
            frame.distance(suggestion.origin, other.origin) >= min_spacing
            for other in kept
        ):
            kept.append(suggestion)
    return kept


def position_error(
    sightings: list, position_accuracy: float, weights: list | None = None
) -> float:
    """What the shooting positions add to the accuracy of an intersection.

    The shots of one campaign share their error, which carries the point along
    with them: it counts once. Two campaigns are wrong independently of one
    another: each shifts its own rays, and the crossing amplifies the
    difference all the more as the rays are close to parallel.

    :param sightings: the aims which are intersected
    :param position_accuracy: of the least precise shot, and of those which
        publish none
    :param weights: of the aims in the intersection, all equal when None
    :return: meters, never less than ``position_accuracy``; with weights, each
        shot counts for its weight and a vague one no longer bounds the others
    """
    if weights:
        shared = _weighted_accuracies(sightings, position_accuracy, weights)
        position_accuracy = min(shared.values())
    if len({sighting.campaign for sighting in sightings}) < 2:
        return position_accuracy
    # per campaign: sum of the projectors across its rays, and its worst shot
    across: dict = {}
    worst: dict = {}
    for sighting, weight in zip(sightings, weights or [1.0] * len(sightings)):
        east, north = sighting.direction
        sums = across.setdefault(sighting.campaign, [0.0, 0.0, 0.0])
        sums[0] += weight * (1.0 - east * east)
        sums[1] -= weight * east * north
        sums[2] += weight * (1.0 - north * north)
        own = sighting.position_accuracy
        worst[sighting.campaign] = max(
            worst.get(sighting.campaign, 0.0),
            position_accuracy if own is None else own,
        )
    a11, a12, a22 = (sum(sums[index] for sums in across.values()) for index in range(3))
    determinant = a11 * a22 - a12 * a12
    if abs(determinant) < 1e-9:  # parallel rays: no point to speak of
        return position_accuracy
    variance = 0.0
    for campaign, (b11, b12, b22) in across.items():
        # how far the point follows a move of this campaign: inverse x its part
        moves = (
            a22 * b11 - a12 * b12,
            a22 * b12 - a12 * b22,
            a11 * b12 - a12 * b11,
            a11 * b22 - a12 * b12,
        )
        gain = sum((value / determinant) ** 2 for value in moves)
        # half of it along each axis
        own = shared[campaign] if weights else worst[campaign]
        variance += own**2 / 2.0 * gain
    return max(position_accuracy, math.sqrt(variance))


def _weighted_accuracies(
    sightings: list, position_accuracy: float, weights: list
) -> dict:
    """Accuracy of the positions of each campaign, its vague shots counting less."""
    sums: dict = {}
    for sighting, weight in zip(sightings, weights):
        own = sighting.position_accuracy
        own = position_accuracy if own is None else own
        total = sums.setdefault(sighting.campaign, [0.0, 0.0])
        total[0] += weight * own**2
        total[1] += weight
    return {key: math.sqrt(value / weight) for key, (value, weight) in sums.items()}


def _weights(
    sightings: list, origins: list, point: tuple, angular: float, position: float
) -> list:
    """Weight of each aim: the inverse of its variance across the ray."""
    sigma_angle = math.radians(angular)
    found = []
    for sighting, (east, north) in zip(sightings, origins):
        own = sighting.position_accuracy
        distance = math.hypot(point[0] - east, point[1] - north)
        spread = math.hypot(position if own is None else own, distance * sigma_angle)
        found.append(1.0 / max(spread, 0.01) ** 2)
    largest = max(found)
    return [weight / largest for weight in found]


def triangulate_many(
    sightings: list,
    angular_accuracy: float = DEFAULT_ANGULAR_ACCURACY_DEG,
    position_accuracy: float = DEFAULT_POSITION_ACCURACY_M,
) -> TriangulationResult:
    """Least squares intersection of any number of sightings.

    Two rays always intersect somewhere, so a pair can never disagree with
    itself: a wrong aim produces a wrong point with no warning. Three or more
    rays over-determine the position, which averages out the pointing noise and
    - more importantly - leaves a **residual**, the distance from the solution
    to each ray. A large residual is the only evidence available that one of
    the aims does not belong with the others.

    The point minimising the sum of squared distances to the rays solves
    ``(sum of Ai) p = sum of (Ai oi)`` where ``Ai = I - ui.uiT`` projects onto
    the direction perpendicular to ray *i*.

    :param sightings: at least two sightings, from at least two pictures
    :param angular_accuracy: assumed accuracy of a sighting, in degrees
    :param position_accuracy: assumed accuracy of shooting positions, in meters
    :raise TriangulationError: when the rays cannot yield a position
    :return: the adjusted position and its quality indicators
    """
    if len(sightings) < 2:
        raise TriangulationError(
            QCoreApplication.translate(
                "Photogrammetry",
                "At least two aims are needed.",
            )
        )
    if len({sighting.picture_id for sighting in sightings}) < 2:
        raise TriangulationError(
            QCoreApplication.translate(
                "Photogrammetry",
                "The aims must come from at least two different pictures.",
            )
        )
    if len(sightings) == 2:
        return triangulate(
            sightings[0], sightings[1], angular_accuracy, position_accuracy
        )

    frame = LocalFrame(sightings[0].origin)
    origins = [frame.to_enu(sighting.origin) for sighting in sightings]
    directions = [sighting.direction for sighting in sightings]

    # normal equations of the least squares intersection
    a11 = a12 = a22 = b1 = b2 = 0.0
    for (east, north), (ue, un) in zip(origins, directions):
        p11, p12, p22 = 1.0 - ue * ue, -ue * un, 1.0 - un * un
        a11 += p11
        a12 += p12
        a22 += p22
        b1 += p11 * east + p12 * north
        b2 += p12 * east + p22 * north

    determinant = a11 * a22 - a12 * a12
    if abs(determinant) < 1e-9:
        raise TriangulationError(
            QCoreApplication.translate(
                "Photogrammetry",
                "Aims too parallel: they do not define a point.",
            )
        )
    solution = (
        (a22 * b1 - a12 * b2) / determinant,
        (a11 * b2 - a12 * b1) / determinant,
    )

    # a near shot of an accurate position says more than a far or a vague one
    weights = _weights(
        sightings, origins, solution, angular_accuracy, position_accuracy
    )
    a11 = a12 = a22 = b1 = b2 = 0.0
    for (east, north), (ue, un), weight in zip(origins, directions, weights):
        p11, p12, p22 = 1.0 - ue * ue, -ue * un, 1.0 - un * un
        a11 += weight * p11
        a12 += weight * p12
        a22 += weight * p22
        b1 += weight * (p11 * east + p12 * north)
        b2 += weight * (p12 * east + p22 * north)
    determinant = a11 * a22 - a12 * a12
    solution = (
        (a22 * b1 - a12 * b2) / determinant,
        (a11 * b2 - a12 * b1) / determinant,
    )

    # residuals: distance from the solution to each ray, and distances along it
    residuals = []
    distances = []
    for (east, north), (ue, un) in zip(origins, directions):
        delta = (solution[0] - east, solution[1] - north)
        along = delta[0] * ue + delta[1] * un
        distances.append(along)
        residuals.append(abs(delta[0] * un - delta[1] * ue))

    if min(distances) <= 0:
        raise TriangulationError(
            QCoreApplication.translate(
                "Photogrammetry",
                "Some aims point away from the computed point: check that they are all on "
                "the same object.",
            )
        )
    if max(distances) > MAX_DISTANCE_M:
        raise TriangulationError(
            QCoreApplication.translate(
                "Photogrammetry",
                "The computed point is more than {:.0f} m from one of the shots: the result "
                "cannot be used.",
            ).format(MAX_DISTANCE_M)
        )

    # the best conditioned pair drives the reported geometry
    best_angle = 0.0
    for first in range(len(directions)):
        for second in range(first + 1, len(directions)):
            dot = (
                directions[first][0] * directions[second][0]
                + directions[first][1] * directions[second][1]
            )
            angle = math.degrees(math.acos(max(-1.0, min(1.0, dot))))
            best_angle = max(best_angle, min(angle, 180.0 - angle))

    sigma_angle = math.radians(angular_accuracy)
    sin_angle = max(0.05, math.sin(math.radians(best_angle)))
    mean_distance = sum(distances) / len(distances)
    sigma_rays = mean_distance * sigma_angle / (sin_angle * math.sqrt(len(sightings)))
    accuracy = math.hypot(
        sigma_rays, position_error(sightings, position_accuracy, weights)
    )

    rms = math.sqrt(sum(value * value for value in residuals) / len(residuals))
    warnings: list[str] = []
    if best_angle < WEAK_INTERSECTION_ANGLE_DEG:
        warnings.append(
            QCoreApplication.translate(
                "Photogrammetry",
                "Weak intersection angle ({:.0f}°): the position is poorly conditioned.",
            ).format(best_angle)
        )
    if rms > 1.0 + 0.02 * mean_distance:
        warnings.append(
            QCoreApplication.translate(
                "Photogrammetry",
                "The aims disagree (mean gap {:.1f} m): one of them is probably not on the "
                "same point.",
            ).format(rms)
        )
    if max(distances) > WARNING_DISTANCE_M:
        warnings.append(
            QCoreApplication.translate(
                "Photogrammetry",
                "Far object ({:.0f} m): accuracy drops quickly with distance.",
            ).format(max(distances))
        )

    return TriangulationResult(
        point=frame.to_wgs84(*solution),
        distances=tuple(distances),
        intersection_angle=best_angle,
        horizontal_accuracy=math.hypot(accuracy, rms),
        warnings=warnings,
    )
