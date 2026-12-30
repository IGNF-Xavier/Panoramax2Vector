#! python3  # noqa: E265

"""Locate a point lying on the ground from a single aim.

The camera stands at a known height above the terrain. A ray going down from it
meets the ground at one distance: that is the object foot.
"""

from __future__ import annotations

import math

from panoramax2vector.logic.photogrammetry import LocalFrame

#: A flatter ray meets the ground too far away, too uncertainly.
MIN_DEPRESSION_DEG: float = 2.0

#: Furthest point searched along the ray, and sampling step, in meters.
MAX_GROUND_DISTANCE_M: float = 40.0
PROFILE_STEP_M: float = 0.5

#: Beyond this distance a single aim is flagged as weak.
WARNING_GROUND_DISTANCE_M: float = 15.0

#: Assumed uncertainty of the camera height, in meters.
CAMERA_HEIGHT_ACCURACY_M: float = 0.2


def profile_distances() -> list[float]:
    """Distances at which the terrain is sampled along a ray."""
    count = int(round(MAX_GROUND_DISTANCE_M / PROFILE_STEP_M))
    return [index * PROFILE_STEP_M for index in range(count + 1)]


def ray_ground_distance(
    camera_height: float,
    elevation: float,
    distances: list[float],
    ground: list,
) -> float | None:
    """Horizontal distance at which a ray first reaches the terrain.

    :param camera_height: height of the camera above the ground, in meters
    :param elevation: vertical angle of the ray, in degrees, negative downwards
    :param distances: increasing distances along the ray, starting at 0
    :param ground: terrain altitude at each distance, ``None`` where unknown
    :return: the distance, or ``None`` when the ray does not reach the ground
    """
    if not ground or ground[0] is None:
        return None
    camera_altitude = ground[0] + camera_height
    slope = math.tan(math.radians(elevation))
    previous_distance, previous_gap = 0.0, camera_height
    for distance, altitude in zip(distances[1:], ground[1:]):
        if altitude is None:
            return None
        gap = camera_altitude + distance * slope - altitude
        if gap <= 0:
            share = previous_gap / (previous_gap - gap)
            return previous_distance + share * (distance - previous_distance)
        previous_distance, previous_gap = distance, gap
    return None


def radial_accuracy(
    camera_height: float,
    elevation: float,
    distances: list[float],
    ground: list,
    angular_accuracy: float,
) -> float:
    """Uncertainty along the ray, from the aim and the camera height.

    The intersection is computed again with the extreme values of both. A ray
    that then misses the ground counts as the longest distance searched.
    """
    nominal = ray_ground_distance(camera_height, elevation, distances, ground)
    if nominal is None:
        return MAX_GROUND_DISTANCE_M
    worst = 0.0
    for height_shift, angle_shift in (
        (CAMERA_HEIGHT_ACCURACY_M, angular_accuracy),
        (-CAMERA_HEIGHT_ACCURACY_M, -angular_accuracy),
    ):
        other = ray_ground_distance(
            camera_height + height_shift,
            elevation + angle_shift,
            distances,
            ground,
        )
        if other is None:
            other = distances[-1]
        worst = max(worst, abs(other - nominal))
    return worst


def ground_point(sighting, camera_height: float, terrain):
    """Where an aim below the horizon most likely meets the ground.

    The terrain model is followed when it answers; flat ground is assumed
    otherwise. This only guides the eye towards the second aim.

    :param terrain: callable returning (altitudes, source) for a list of points
    :return: (WGS84 point, ground altitude or ``None``), or ``None``
    """
    if sighting.elevation > -MIN_DEPRESSION_DEG:
        return None
    if sighting.camera_height is not None:
        camera_height = sighting.camera_height
    frame = LocalFrame(sighting.origin)
    east, north = sighting.direction
    steps = profile_distances()
    profile, _ = terrain([frame.to_wgs84(step * east, step * north) for step in steps])
    distance = ray_ground_distance(camera_height, sighting.elevation, steps, profile)
    if distance is None:
        flat = camera_height / math.tan(math.radians(-sighting.elevation))
        distance = min(flat, MAX_GROUND_DISTANCE_M)
    point = frame.to_wgs84(distance * east, distance * north)
    (altitude,), _ = terrain([point])
    return point, altitude
