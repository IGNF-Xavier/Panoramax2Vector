#! python3  # noqa: E265

"""From one or several aims to a position.

The single computation behind the interactive capture and the Processing
algorithm: one aim is intersected with the terrain, two or more with each other.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from qgis.PyQt.QtCore import QCoreApplication

from panoramax.logic.ground import (
    MAX_GROUND_DISTANCE_M,
    MIN_DEPRESSION_DEG,
    WARNING_GROUND_DISTANCE_M,
    profile_distances,
    radial_accuracy,
    ray_ground_distance,
)
from panoramax.logic.photogrammetry import (
    LocalFrame,
    TriangulationError,
    TriangulationResult,
    camera_height_above_base,
    is_camera_height_plausible,
    triangulate_many,
)


@dataclass
class Located:
    """What the aims say, or why they say nothing."""

    result: TriangulationResult | None = None
    error: str = ""
    camera_height: float | None = None
    ground_elevation: float | None = None
    ground_source: str = ""
    notes: list = field(default_factory=list)
    #: uncertainty along the ray of a single aim, in meters
    radial: float | None = None


def _tr(message: str) -> str:
    # the context these strings have always had in the translation files
    return QCoreApplication.translate("DigitizingSession", message)


def _altitudes(terrain, points: list) -> tuple[list, str]:
    """Terrain altitude of points, never raising."""
    unknown = [None] * len(points), ""
    if terrain is None:
        return unknown
    try:
        return terrain(points)
    except Exception:  # noqa: BLE001 - a capture survives a failed request
        return unknown


def locate(
    sightings: list,
    angular_accuracy: float,
    position_accuracy: float,
    camera_height: float,
    terrain=None,
) -> Located:
    """Position of what the sightings point at.

    :param sightings: one or more aims at the same point
    :param camera_height: height of the camera above the ground, for one aim
    :param terrain: callable returning (altitudes, source) for a list of points
    """
    if len(sightings) == 1:
        return _on_ground(
            sightings[0], angular_accuracy, position_accuracy, camera_height, terrain
        )
    try:
        result = triangulate_many(
            sightings,
            angular_accuracy=angular_accuracy,
            position_accuracy=position_accuracy,
        )
    except TriangulationError as error:
        return Located(error=str(error))

    located = Located(result=result, notes=list(result.warnings))
    distances = result.distances
    closest = distances.index(min(distances))
    (below_camera, below_object), source = _altitudes(
        terrain, [sightings[closest].origin, result.point]
    )
    located.ground_elevation = below_object
    located.ground_source = source if below_object is not None else ""

    # free plausibility check on the camera mounting height, corrected by the
    # slope of the ground when a terrain model is at hand
    if len(sightings) == 2:
        height = camera_height_above_base(
            distances[closest], sightings[closest].elevation
        )
        if below_camera is not None and below_object is not None:
            height += below_object - below_camera
        located.camera_height = height
        if not is_camera_height_plausible(height):
            located.notes.append(
                _tr(
                    "Unusual camera height deduced ({:.1f} m): the two aims may not be on "
                    "the same point."
                ).format(height)
            )
    return located


def _on_ground(
    sighting, angular_accuracy, position_accuracy, camera_height, terrain
) -> Located:
    """The foot of an object, where the aim meets the terrain."""
    if sighting.elevation > -MIN_DEPRESSION_DEG:
        return Located(
            error=_tr(
                "Single aim: point at the foot of the object, where it meets the ground."
            )
        )

    frame = LocalFrame(sighting.origin)
    east, north = sighting.direction
    steps = profile_distances()
    profile, source = _altitudes(
        terrain, [frame.to_wgs84(step * east, step * north) for step in steps]
    )
    if not profile or profile[0] is None:
        return Located(
            error=_tr(
                "No altitude here: tick the IGN terrain (France) or choose a raster, "
                "otherwise use two aims."
            )
        )

    distance = ray_ground_distance(camera_height, sighting.elevation, steps, profile)
    if distance is None:
        return Located(
            error=_tr(
                "The aim does not reach the ground within {:.0f} m: use two aims."
            ).format(MAX_GROUND_DISTANCE_M)
        )

    radial = radial_accuracy(
        camera_height, sighting.elevation, steps, profile, angular_accuracy
    )
    lateral = distance * math.radians(angular_accuracy)
    accuracy = math.hypot(radial, lateral, position_accuracy)

    warnings = []
    if distance > WARNING_GROUND_DISTANCE_M:
        warnings.append(
            _tr(
                "Object at {:.0f} m: too far for a single aim, confirm it with a second one."
            ).format(distance)
        )
    if not sighting.tilt_known:
        warnings.append(
            _tr(
                "The picture does not declare the camera tilt: the distance is uncertain."
            )
        )

    point = frame.to_wgs84(distance * east, distance * north)
    (ground,), _ = _altitudes(terrain, [point])
    return Located(
        result=TriangulationResult(
            point=point,
            distances=(distance,),
            intersection_angle=None,
            horizontal_accuracy=accuracy,
            warnings=warnings,
        ),
        camera_height=camera_height,
        ground_elevation=ground,
        ground_source=source if ground is not None else "",
        notes=list(warnings),
        radial=radial,
    )
