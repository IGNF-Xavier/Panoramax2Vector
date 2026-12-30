#! python3  # noqa: E265

"""The fourth corner of a surface of which only three corners can be aimed at.

The three corners A, B, C are given in turn, going round. A parallelogram gets
D = A + C - B. A rectangle keeps the side AB, the first one aimed at, takes its
width from how far C is from that side, and moves C to the right angle.
"""

from __future__ import annotations

import math

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsPoint,
    QgsPointXY,
    QgsProject,
)

from panoramax2vector.logic.photogrammetry import WGS84, LocalFrame

RECTANGLE = "rectangle"
PARALLELOGRAM = "parallelogramme"
#: in the order of the parameter of the Processing algorithm
SHAPES = (RECTANGLE, PARALLELOGRAM)
#: a side or a width shorter than this makes no surface, in meters
FLAT_M = 0.05


def fourth_corner(a: tuple, b: tuple, c: tuple, shape: str) -> tuple:
    """The last two corners of a quadrilateral, in meters.

    :param a: (east, north) of the first corner, likewise ``b`` and ``c``
    :return: the third corner, moved for a rectangle, and the fourth one
    :raises ValueError: when the three corners are on a line
    """
    side = (b[0] - a[0], b[1] - a[1])
    length = math.hypot(*side)
    if length < FLAT_M:
        raise ValueError("flat")
    normal = (-side[1] / length, side[0] / length)
    width = (c[0] - b[0]) * normal[0] + (c[1] - b[1]) * normal[1]
    if abs(width) < FLAT_M:
        raise ValueError("flat")
    if shape == RECTANGLE:
        across = (normal[0] * width, normal[1] * width)
        return (
            (b[0] + across[0], b[1] + across[1]),
            (a[0] + across[0], a[1] + across[1]),
        )
    return (c[0], c[1]), (a[0] + c[0] - b[0], a[1] + c[1] - b[1])


def complete_ring(
    points: list, crs: QgsCoordinateReferenceSystem, shape: str
) -> list:
    """Four corners from three, in the coordinate system they are given in.

    The altitude of the fourth corner follows the plane of the other three.

    :param points: three QgsPoint, going round the surface
    :raises ValueError: when the three corners are on a line
    """
    to_wgs84 = QgsCoordinateTransform(
        crs, QgsCoordinateReferenceSystem(WGS84), QgsProject.instance()
    )
    where = [to_wgs84.transform(QgsPointXY(point.x(), point.y())) for point in points]
    frame = LocalFrame(where[0])
    a, b, c = (frame.to_enu(point) for point in where)
    third, fourth = fourth_corner(a, b, c, shape)

    def back(east_north: tuple, altitude: float | None) -> QgsPoint:
        there = to_wgs84.transform(
            frame.to_wgs84(*east_north),
            QgsCoordinateTransform.TransformDirection.ReverseTransform,
        )
        if altitude is None:
            return QgsPoint(there.x(), there.y())
        return QgsPoint(there.x(), there.y(), altitude)

    first = points[0]
    heights = [point.z() for point in points] if first.is3D() else None
    return [
        first.clone(),
        points[1].clone(),
        back(third, heights[2] if heights else None),
        back(fourth, heights[0] + heights[2] - heights[1] if heights else None),
    ]
