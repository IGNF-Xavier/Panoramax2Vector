#! python3  # noqa: E265

"""Locate a point lying on the ground from a single aim.

The camera stands at a known height above the terrain. A ray going down from it
meets the ground at one distance: that is the object foot.
"""

from __future__ import annotations

import math

# the distance to the ground is shared with StreetCam2Panoramax
from panoramax2vector.logic.ground_math import (
    MAX_GROUND_DISTANCE_M,
    MIN_DEPRESSION_DEG,
    profile_distances,
    ray_ground_distance,
)
from panoramax2vector.logic.photogrammetry import LocalFrame

#: Beyond this distance a single aim is flagged as weak.
WARNING_GROUND_DISTANCE_M: float = 15.0

#: Assumed uncertainty of the camera height, in meters.
CAMERA_HEIGHT_ACCURACY_M: float = 0.2


def radial_accuracy(
    camera_height: float,
    elevation: float,
    distances: list[float],
    ground: list,
    angular_accuracy: float,
    height_accuracy: float | None = None,
) -> float:
    """Uncertainty along the ray, from the aim and the camera height.

    The intersection is computed again with the extreme values of both. A ray
    that then misses the ground counts as the longest distance searched.
    """
    nominal = ray_ground_distance(camera_height, elevation, distances, ground)
    if nominal is None:
        return MAX_GROUND_DISTANCE_M
    worst = 0.0
    if height_accuracy is None:
        height_accuracy = CAMERA_HEIGHT_ACCURACY_M
    for height_shift, angle_shift in (
        (height_accuracy, angular_accuracy),
        (-height_accuracy, -angular_accuracy),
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
