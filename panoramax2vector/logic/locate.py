#! python3  # noqa: E265

"""From one or several aims to a position.

The single computation behind the interactive capture and the Processing
algorithm: one aim is intersected with the terrain, two or more with each other.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from qgis.PyQt.QtCore import QCoreApplication

from panoramax2vector.logic.ground import (
    MAX_GROUND_DISTANCE_M,
    MIN_DEPRESSION_DEG,
    WARNING_GROUND_DISTANCE_M,
    profile_distances,
    radial_accuracy,
    ray_ground_distance,
)
from panoramax2vector.logic.picture_checks import vertical_accuracy
from panoramax2vector.logic.photogrammetry import (
    LocalFrame,
    TriangulationError,
    TriangulationResult,
    camera_height_above_base,
    is_below_ground,
    triangulate_many,
)
from panoramax2vector.service.altimetry import AltimetryClient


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


#: two rays passing closer than this above one another are taken as agreeing
MIN_VERTICAL_GAP_M = 0.35
#: part of the accuracy of a position which two neighbour shots do not share
RELATIVE_POSITION_ERROR = 0.2
#: error on the angle of an aim whose picture does not declare the camera tilt
UNKNOWN_TILT_DEG = 2.0
#: slope between two shooting positions, assumed when there is no terrain model
ASSUMED_SLOPE = 0.03


def vertical_disagreement(
    sightings: list,
    distances: tuple,
    ground: list,
    angular_accuracy: float,
    position_accuracy: float,
) -> tuple[float, float]:
    """How far the rays pass above one another, and how far they may.

    Two rays always cross on the map, but each also says how high the aimed
    detail stands, counted from the camera: each aim adds its own height, as
    two campaigns may carry their camera differently. A difference then shows
    an aim which is not on the same detail, or a shooting position which is
    wrong.

    :param ground: terrain altitude under each shot, ``None`` where unknown
    :return: (gap, tolerance) in meters, of the pair farthest beyond it
    """
    flat = any(altitude is None for altitude in ground)
    # left out when one is unknown: it cancels between shots of one camera
    mounted = all(sighting.camera_height is not None for sighting in sightings)
    heights, errors = [], []
    for sighting, distance, altitude in zip(sightings, distances, ground):
        slope = math.tan(math.radians(sighting.elevation))
        angle = vertical_accuracy(angular_accuracy, sighting.tilt_accuracy) + (
            0.0 if sighting.tilt_known else UNKNOWN_TILT_DEG
        )
        height = sighting.camera_height if mounted else 0.0
        heights.append((0.0 if flat else altitude) + height + distance * slope)
        errors.append((slope, distance * math.radians(angle) * (1 + slope * slope)))

    shared = max(0.05, RELATIVE_POSITION_ERROR * position_accuracy)
    worst = (0.0, MIN_VERTICAL_GAP_M)
    for first in range(len(sightings)):
        for second in range(first + 1, len(sightings)):
            relief = 0.1
            if flat:
                east, north = LocalFrame(sightings[first].origin).to_enu(
                    sightings[second].origin
                )
                relief += ASSUMED_SLOPE * math.hypot(east, north)
            sigma = math.sqrt(
                errors[first][1] ** 2
                + errors[second][1] ** 2
                + (shared * (errors[first][0] - errors[second][0])) ** 2
                + relief**2
            )
            tolerance = max(MIN_VERTICAL_GAP_M, 2.0 * sigma)
            gap = abs(heights[first] - heights[second])
            if gap - tolerance > worst[0] - worst[1]:
                worst = (gap, tolerance)
    return worst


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
        which does not say its own
    :param position_accuracy: accuracy assumed for the shots which publish none
    :param terrain: callable returning (altitudes, source) for a list of points
    """
    published = [sighting.position_accuracy for sighting in sightings]
    if any(value is not None for value in published):
        # the least precise shot bounds the position
        position_accuracy = max(
            position_accuracy if value is None else value for value in published
        )
    if len(sightings) == 1:
        own = sightings[0].camera_height
        return _on_ground(
            sightings[0],
            angular_accuracy,
            position_accuracy,
            camera_height if own is None else own,
            terrain,
        )
    try:
        result = triangulate_many(
            sightings,
            angular_accuracy=angular_accuracy,
            position_accuracy=position_accuracy,
        )
    except TriangulationError as error:
        return Located(error=str(error))

    distances = result.distances
    closest = distances.index(min(distances))
    altitudes, source = _altitudes(
        terrain, [sighting.origin for sighting in sightings] + [result.point]
    )
    below_camera, below_object = altitudes[closest], altitudes[-1]

    gap, tolerance = vertical_disagreement(
        sightings, distances, altitudes[:-1], angular_accuracy, position_accuracy
    )
    if gap > tolerance:
        result.warnings.append(
            _tr(
                "The aims contradict each other: they cross on the map but pass "
                "{:.1f} m above one another. Check that they are on the same detail."
            ).format(gap)
        )

    located = Located(result=result, notes=list(result.warnings))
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
        if is_below_ground(height):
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
    if (not profile or profile[0] is None) and terrain and AltimetryClient.down():
        return Located(
            error=_tr(
                "The IGN altimetry does not answer: aim from two pictures, or "
                "choose a raster. It is asked again in a minute."
            )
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
        camera_height,
        sighting.elevation,
        steps,
        profile,
        vertical_accuracy(angular_accuracy, sighting.tilt_accuracy),
        sighting.height_accuracy,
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
