#! python3  # noqa: E265

"""What a picture says of how far it may be trusted.

Whether it is probably blurred, whether its video settings are those of the
lens model, how accurate its position and its attitude are. Needs neither QGIS
nor Qt.
"""

from __future__ import annotations

import math
import re

#: The vehicle moved this far while the shutter was open: probably blurred.
BLUR_MOVE_M = 0.05
#: The camera turned enough to move the picture by this many pixels: the same.
BLUR_ROTATION_PX = 4.0
#: Accuracy of the operator's click on a detail, degrees.
POINTING_DEG = 0.5
#: A measured camera height is never taken for surer than this, meters.
MIN_HEIGHT_ACCURACY_M = 0.05

#: ``Exif.GPSInfo.GPSSpeedRef``: kilometers per hour, miles per hour, knots.
_SPEED_UNITS = {"K": 1 / 3.6, "M": 0.44704, "N": 0.514444}

#: Why the video of a picture does not fit its lens model.
RATIO = "ratio"
FIELD = "field"
STABILISATION = "stabilisation"


def _fraction(value) -> float | None:
    """A positive number of the metadata, written as such or as a fraction."""
    try:
        top, _, bottom = str(value).partition("/")
        number = float(top) / float(bottom or 1)
    except (ValueError, ZeroDivisionError):
        return None
    return number if math.isfinite(number) and number >= 0 else None


def moved_while_exposed(exif: dict) -> float | None:
    """Meters the vehicle covered while the shutter was open, None if unknown."""
    exposure = _fraction(exif.get("Exif.Photo.ExposureTime"))
    speed = _fraction(exif.get("Exif.GPSInfo.GPSSpeed"))
    if exposure is None or speed is None:
        return None
    unit = str(exif.get("Exif.GPSInfo.GPSSpeedRef") or "K").strip().upper()
    if unit not in _SPEED_UNITS:
        return None
    return speed * _SPEED_UNITS[unit] * exposure


def blur(exif: dict, motion) -> tuple | None:
    """(meters moved, pixels of rotation) of a probably blurred picture, else None.

    :param motion: what ``camera:motion`` says, or None
    """
    moved = moved_while_exposed(exif)
    turned = None if motion is None else motion.blur_px
    if (moved or 0.0) < BLUR_MOVE_M and (turned or 0.0) < BLUR_ROTATION_PX:
        return None
    return moved, turned


def _stabilised_model(name: str) -> bool | None:
    """Whether a lens model was measured with stabilisation, None if unsaid."""
    name = name.casefold()
    if "hypersmooth" not in name:
        return None
    return not any(word in name for word in ("sans hypersmooth", "coupé", "inactif"))


def video_mismatch(video, model_name: str, ratio: float, stretched: bool) -> list:
    """Why the video a picture comes from does not fit the lens model.

    :param video: what ``camera:video`` says, or None
    :param model_name: of the lens or the warp in use
    :param ratio: width over height of that model, 0 when unknown
    :param stretched: whether the model undoes a stretched picture
    """
    if video is None or not model_name:
        return []
    found = []
    if ratio and abs(video.width / video.height - ratio) > 0.02:
        found.append(RATIO)
    field = video.field.casefold().strip()
    if field:
        wide = "superview" in field or "hyperview" in field
        named = re.search(r"champ ([^,]+)", model_name.casefold())
        if wide != stretched or (named and named.group(1).strip() != field):
            found.append(FIELD)
    stabilisation = video.stabilisation.casefold().strip()
    if stabilisation:
        used = stabilisation != "non"
        measured = _stabilised_model(model_name)
        if measured is not None and used != measured:
            found.append(STABILISATION)
    return found


def position_accuracy(picture, replaced: bool = False) -> float | None:
    """Horizontal accuracy of a shooting position, in meters.

    ``position:accuracy``, else what the instance publishes.

    :param replaced: landmarks placed here replace the tags: an accuracy which
        holds after their fix says nothing of this one
    """
    calibration = getattr(picture, "calibration", None)
    said = getattr(calibration, "accuracy", None)
    if said is not None and not (replaced and said.origin == "recalage"):
        return said.meters
    published = getattr(picture, "published_accuracy", None)
    if published is None and said is None:
        return getattr(picture, "position_accuracy", None)
    return published


def vertical_accuracy(angular_accuracy: float, tilt_accuracy) -> float:
    """Uncertainty of the elevation of an aim, in degrees.

    Never better than the one assumed: an attitude which declares more than
    that widens it.
    """
    if tilt_accuracy is None:
        return angular_accuracy
    return max(angular_accuracy, math.hypot(POINTING_DEG, tilt_accuracy))


def height_accuracy(spread) -> float | None:
    """Uncertainty of a measured camera height, in meters, None if unmeasured."""
    if not isinstance(spread, (int, float)) or not 0 <= spread < math.inf:
        return None
    return max(MIN_HEIGHT_ACCURACY_M, float(spread))
