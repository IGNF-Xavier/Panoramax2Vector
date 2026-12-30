#! python3  # noqa: E265

"""Tilt of a camera measured on the vertical edges of a picture.

An edge seen at two pixels lies in a plane through the optical centre. The
vertical of the scene belongs to the planes of all the vertical edges: two of
them give it, hence the pitch and the roll, in the convention of ``tilt.py``.

Directions here are in the frame of the camera: x to the right, y forward,
z up, read from the pixel through the lens and nothing else.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass

from panoramax2vector.logic.aimed_pixel import AimedPixel
from panoramax2vector.logic.tilt import MAX_TILT_DEG

#: sources of the contract: measured on the picture, or typed by the operator
ON_PICTURE, TYPED = "image", "saisie"
SOURCES = (ON_PICTURE, TYPED)

#: an edge seen shorter than this cannot say which way it goes
MIN_EDGE_DEG = 4.0
#: two edges closer to one another than this, seen from above, say too little
MIN_APART_DEG = 20.0
#: how well a point is clicked, to say what a measure is worth
POINTING_DEG = 0.2


class TiltError(ValueError):
    """Edges which give no tilt; ``reason`` says why."""

    #: too short, too close to one another, or not those of a level-ish camera
    SHORT, CLOSE, TILTED = "short", "close", "tilted"

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Measure:
    """Tilt of one picture given by the operator."""

    pitch: float
    roll: float
    source: str = ON_PICTURE


@dataclass(frozen=True)
class Solution:
    """What the edges give."""

    pitch: float
    roll: float
    #: how far off each may be, clicks being precise to POINTING_DEG
    uncertainty: float
    #: widest angle between an edge and the vertical found, telling with three
    #: edges or more that one of them is not upright
    misfit: float


def camera_ray(seen: AimedPixel, lens=None) -> tuple:
    """Direction of a pixel in the frame of the camera."""
    straight = AimedPixel(
        seen.x, seen.y, seen.width, seen.height, seen.field_of_view, heading=0.0
    )
    azimuth, elevation = straight.direction(lens)
    az, el = math.radians(azimuth), math.radians(elevation)
    return math.cos(el) * math.sin(az), math.cos(el) * math.cos(az), math.sin(el)


def _cross(a: tuple, b: tuple) -> tuple:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _normal(edge: tuple) -> tuple:
    """Unit normal of the plane of an edge.

    :raises TiltError: when its two ends are too close
    """
    normal = _cross(*edge)
    length = math.sqrt(sum(value * value for value in normal))
    if length < math.sin(math.radians(MIN_EDGE_DEG)):
        raise TiltError(TiltError.SHORT)
    return tuple(value / length for value in normal)


def _vertical(normals: list) -> tuple:
    """The unit vector, pointing up, closest to lying in all the planes."""
    # v = (a, b, 1) makes the sum of (n . v)^2 least: a camera is never far
    # from level, so the vertical always has some height
    xx = sum(n[0] * n[0] for n in normals)
    yy = sum(n[1] * n[1] for n in normals)
    xy = sum(n[0] * n[1] for n in normals)
    xz = sum(n[0] * n[2] for n in normals)
    yz = sum(n[1] * n[2] for n in normals)
    determinant = xx * yy - xy * xy
    if determinant < math.sin(math.radians(MIN_APART_DEG)) ** 2:
        raise TiltError(TiltError.CLOSE)
    a = (xy * yz - yy * xz) / determinant
    b = (xy * xz - xx * yz) / determinant
    length = math.sqrt(a * a + b * b + 1.0)
    return a / length, b / length, 1.0 / length


def _angles(edges: list) -> tuple:
    normals = [_normal(edge) for edge in edges]
    x, y, z = _vertical(normals)
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, y))))
    roll = math.degrees(math.atan2(-x, z))
    misfit = max(
        math.degrees(math.asin(min(1.0, abs(n[0] * x + n[1] * y + n[2] * z))))
        for n in normals
    )
    return pitch, roll, misfit


def _nudged(ray: tuple, first: bool) -> tuple:
    """A ray moved by the pointing accuracy, one way or across."""
    across = _cross(ray, (0.0, 0.0, 1.0))
    if not any(across):
        across = (1.0, 0.0, 0.0)
    if not first:
        across = _cross(ray, across)
    length = math.sqrt(sum(value * value for value in across))
    step = math.tan(math.radians(POINTING_DEG)) / length
    moved = tuple(r + step * a for r, a in zip(ray, across))
    norm = math.sqrt(sum(value * value for value in moved))
    return tuple(value / norm for value in moved)


def solve(edges: list) -> Solution:
    """Pitch and roll from two vertical edges or more.

    :param edges: (ray of one end, ray of the other end) of each, see
        :func:`camera_ray`
    :raises TiltError: when they cannot give it
    """
    if len(edges) < 2:
        raise TiltError(TiltError.CLOSE)
    pitch, roll, misfit = _angles(edges)
    if max(abs(pitch), abs(roll)) > MAX_TILT_DEG:
        raise TiltError(TiltError.TILTED)
    # what each clicked point can change, one after the other
    squares = [0.0, 0.0]
    for index, edge in enumerate(edges):
        for end in (0, 1):
            for first in (True, False):
                ends = list(edge)
                ends[end] = _nudged(ends[end], first)
                trial = list(edges)
                trial[index] = tuple(ends)
                other_pitch, other_roll, _ = _angles(trial)
                squares[0] += (other_pitch - pitch) ** 2
                squares[1] += (other_roll - roll) ** 2
    return Solution(pitch, roll, math.sqrt(max(squares)), misfit)


def load(text) -> dict:
    """{picture: measure} as kept in the settings, what is unreadable dropped."""
    try:
        content = json.loads(text or "{}")
        items = content.items()
    except (TypeError, ValueError, AttributeError):
        return {}
    found = {}
    for picture, value in items:
        try:
            pitch, roll, source = float(value[0]), float(value[1]), value[2]
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if source in SOURCES and max(abs(pitch), abs(roll)) <= MAX_TILT_DEG:
            found[picture] = Measure(pitch, roll, source)
    return found


def dump(measures: dict) -> str:
    return json.dumps(
        {
            picture: [round(m.pitch, 3), round(m.roll, 3), m.source]
            for picture, m in measures.items()
        }
    )
