#! python3  # noqa: E265

"""Which lens model a flat picture is read with.

The same answer for a click in a picture and for an object proposed from an
annotation: the model chosen by the operator for the campaign, else the one the
picture carries.
"""

from __future__ import annotations

from panoramax2vector.logic.calibration import context_from_picture
from panoramax2vector.logic.lens import TAG, from_tag, from_warp_tag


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


def chosen_lens(picture, choices: dict, lenses: list):
    """Lens model of a flat picture, None when it is read without correction.

    A model recognised from the camera is only proposed: nothing is applied to
    pictures without a model until it is chosen.

    :param choices: what the operator chose, by :func:`lens_setting`
    :param lenses: the models known here
    """
    choice = choices.get(lens_setting(picture))
    if getattr(picture, "stretched", False):
        # no lens model can stand for the warp the picture carries
        return None if choice == "" else from_warp_tag(getattr(picture, "warp_tag", ""))
    own = from_tag(getattr(picture, "lens_tag", ""))
    if choice is None or choice == TAG:
        return own
    if not choice:
        return None  # no correction was asked for
    return next((item for item in lenses if item.key == choice), own)
