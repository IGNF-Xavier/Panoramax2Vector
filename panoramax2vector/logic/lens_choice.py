#! python3  # noqa: E265

"""Which lens model a flat picture is read with.

The same answer for a click in a picture and for an object proposed from an
annotation: the model chosen by the operator for the campaign, on this computer
or else in the GeoPackage, else the one the picture carries.
"""

from __future__ import annotations

import json

from panoramax2vector.logic.aimed_pixel import lens_from, model_of
from panoramax2vector.logic.calibration import context_from_picture
from panoramax2vector.logic.lens import (
    RATIO_TOLERANCE,
    TAG,
    from_tag,
    from_warp_tag,
)
from panoramax2vector.logic.lens_math import LensError, Warp

#: the operator says the pictures are stretched, without the means to read them
DECLARED_STRETCHED = "stretched"


def declared_stretched(choice) -> bool:
    """Whether a choice is that declaration, with the field or without."""
    return str(choice or "").partition(":")[0] == DECLARED_STRETCHED


def lens_ratio(picture) -> float:
    sensor = picture.sensor or (0, 0)
    return round(sensor[0] / sensor[1], 2) if sensor[1] else 0


def lens_setting(picture) -> str:
    """Under which name the lens of these pictures is remembered.

    By campaign: the same camera may have been set to another mode on another
    day.
    """
    key = f"{context_from_picture(picture).key}|{lens_ratio(picture)}"
    # a model associated with pictures which have none does not override the
    # one others carry
    if getattr(picture, "stretched", False):
        return f"{key}|warp"
    return f"{key}|tag" if from_tag(getattr(picture, "lens_tag", "")) else key


def lens_record(picture, choices: dict, lens) -> str | None:
    """What the GeoPackage keeps of the choice made for these pictures.

    :param lens: the one they are read with
    :return: the model as data, ``null`` when no correction was asked for, empty
        when the one of the pictures is used; None when nothing was chosen
    """
    choice = choices.get(lens_setting(picture))
    if choice is None:
        return None
    if choice == TAG:
        return ""
    return json.dumps(model_of(lens), ensure_ascii=False, separators=(",", ":"))


def recorded_lens(text, picture) -> tuple:
    """What a GeoPackage says was chosen for the campaign of a picture.

    :param text: what :func:`lens_record` wrote
    :return: (whether it says something of this picture, the lens or None)
    """
    if not text:
        return False, None
    try:
        lens = lens_from(json.loads(str(text)))
    except (ValueError, LensError, AttributeError):
        return False, None
    if lens is None:
        return True, None
    # a warp may have been chosen for pictures which carry none; a plain lens
    # never stands for the warp a picture carries
    stretched = bool(getattr(picture, "stretched", False))
    ratio = lens_ratio(picture)
    fits = (isinstance(lens, Warp) or not stretched) and (
        not ratio or abs(ratio - lens.width / lens.height) <= RATIO_TOLERANCE
    )
    return (True, lens) if fits else (False, None)


def chosen_lens(picture, choices: dict, lenses: list, recorded: str = ""):
    """Lens model of a flat picture, None when it is read without correction.

    A model recognised from the camera is only proposed: nothing is applied to
    pictures without a model until it is chosen.

    :param choices: what the operator chose, by :func:`lens_setting`
    :param lenses: the models known here
    :param recorded: what the GeoPackage keeps of the choice for the campaign
    """
    choice = choices.get(lens_setting(picture))
    said, kept = recorded_lens(recorded, picture)
    if choice is None and said:
        return kept  # chosen on another computer, maybe unknown on this one
    if choice == "" or declared_stretched(choice):
        return None  # no correction was asked for, or none can be made
    known = lenses + ([kept] if kept else [])
    if getattr(picture, "stretched", False):
        # no lens model can stand for a warp: another warp, else the picture's
        own = from_warp_tag(getattr(picture, "warp_tag", ""))
        known = [item for item in known if isinstance(item, Warp)]
    else:
        own = from_tag(getattr(picture, "lens_tag", ""))
    if choice is None or choice == TAG:
        return own
    return next((item for item in known if item.key == choice), own)
