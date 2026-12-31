#! python3  # noqa: E265

"""The pixel aimed at, and what turns it into a direction.

An azimuth and an elevation are the result of a pixel read with a lens, a tilt
and a heading. Keeping the pixel with them allows each of these to be changed
later and the direction to be computed again: pixel, then lens, then tilt, then
heading of the picture and its correction.
"""

from __future__ import annotations

from dataclasses import dataclass

from panoramax2vector.logic.calibration_tags import PERS
from panoramax2vector.logic.lens_math import Warp, parse_lens, parse_warp
from panoramax2vector.logic.photogrammetry import pixel_to_angles
from panoramax2vector.logic.tilt import camera_to_level

#: the tilt applied came from nowhere: none was
NO_ATTITUDE = "aucune"


@dataclass(frozen=True)
class AimedPixel:
    """A pixel of a picture, with what reads it besides the lens."""

    #: share of the width from the left, of the height from the top
    x: float
    y: float
    width: int
    height: int
    field_of_view: float
    #: azimuth of the centre of the picture, before any correction
    heading: float
    pitch: float = 0.0
    roll: float = 0.0
    attitude_source: str = NO_ATTITUDE

    def direction(self, lens=None, correction: float = 0.0) -> tuple[float, float]:
        """(azimuth, elevation) in degrees.

        :param lens: of a flat picture, None for an ideal one
        :param correction: added to the heading of the picture
        """
        heading = self.heading + correction
        azimuth, elevation = pixel_to_angles(
            (1.0 + self.x) * self.width,
            self.y * self.height,
            self.width,
            self.height,
            self.field_of_view,
            heading,
            lens,
        )
        offset, elevation = camera_to_level(
            azimuth - heading, elevation, self.pitch, self.roll
        )
        return (heading + offset) % 360.0, elevation


def heading_established(picture) -> bool:
    """Whether its heading was set before it was sent: nothing is to be added."""
    calibration = getattr(picture, "calibration", None)
    return bool(getattr(calibration, "heading_source", ""))


def declared_tilt_accuracy(picture) -> float | None:
    """Uncertainty of the attitude its metadata declare, in degrees."""
    calibration = getattr(picture, "calibration", None)
    return getattr(getattr(calibration, "attitude", None), "uncertainty", None)


def attitude_source(picture, pitch: float, roll: float) -> str:
    """What established the tilt applied to a picture."""
    if not (pitch or roll):
        return NO_ATTITUDE
    attitude = getattr(getattr(picture, "calibration", None), "attitude", None)
    if attitude is None:
        return NO_ATTITUDE
    if attitude.source:
        return attitude.source
    if attitude.origin == PERS:
        return PERS
    return "exif" if attitude.origin.startswith("Xmp.") else "tag"


def model_of(lens) -> dict | None:
    """A lens or a warp as data, to be kept with the aims which used it.

    A camera is written as in ``cameras.json``, so that it is read back by the
    same checks; ``cle`` is the name it had.
    """
    if lens is None:
        return None
    if isinstance(lens, Warp):
        return {
            "cle": lens.key,
            "type": "polynomial",
            "name": lens.name,
            "width": lens.width,
            "height": lens.height,
            "x": [list(term) for term in lens.x],
            "y": [list(term) for term in lens.y],
            "camera": model_of(lens.camera),
        }
    model = {
        "cle": lens.key,
        "name": lens.name,
        "projection_type": lens.projection,
        "width": lens.width,
        "height": lens.height,
    }
    if lens.projection in ("perspective", "fisheye"):
        model["focal"] = lens.focal[0]
    else:
        model["focal_x"], model["focal_y"] = lens.focal
        model["c_x"], model["c_y"] = lens.centre
    model["k1"], model["k2"] = lens.k[0], lens.k[1]
    if lens.projection == "brown":
        model["k3"] = lens.k[2]
        model["p1"], model["p2"] = lens.p
    elif lens.projection == "fisheye_opencv":
        model["k3"], model["k4"] = lens.k[2], lens.k[3]
    if lens.camera_model:
        model["camera_model"] = lens.camera_model
    if lens.source:
        model["source"] = lens.source
    return model


def lens_from(model: dict | None):
    """The lens or warp of :func:`model_of`, None for none.

    :raises LensError: when the data is not a usable camera
    """
    if model is None:
        return None
    key = str(model.get("cle") or "")
    if model.get("type") == "polynomial":
        return parse_warp(model, key)
    return parse_lens(model, key)
