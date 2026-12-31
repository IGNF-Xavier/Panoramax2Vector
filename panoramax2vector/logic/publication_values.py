#! python3  # noqa: E265

"""From what Panoramax2Vector holds of a campaign to what publication sends."""

from __future__ import annotations

from panoramax2vector.logic import calibration_tags, position_fix
from panoramax2vector.logic.aimed_pixel import model_of
from panoramax2vector.logic.lens_choice import recorded_lens
from panoramax2vector.logic.lens_math import TAG, WARP_TAG, Warp
from panoramax2vector.logic.publication import Shot, Values

#: longest value of a tag
MAX_VALUE = 2048


def lens_tag(picture, text: str) -> tuple | None:
    """(key, model) of the lens chosen for a picture, None when there is none
    to publish.

    :param text: what ``lens_choice.lens_record`` wrote: empty when the lens of
        the picture is used, ``null`` when no correction was asked for
    :raises ValueError: the model is too long for a tag
    """
    said, lens = recorded_lens(text, picture)
    if not said or lens is None:
        return None
    model = model_of(lens)
    for part in (model, model.get("camera") or {}):
        part.pop("cle", None)  # the name it has here
    if len(calibration_tags.written(model)) > MAX_VALUE:
        raise ValueError(lens.name)
    return (WARP_TAG if isinstance(lens, Warp) else TAG), model


def _angle(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def shot_of(picture, tilt=None, lens: tuple | None = None) -> Shot:
    """A picture as just read, with what was set for it here.

    :param tilt: the ``measured_tilt.Measure`` of the operator, if any
    :param lens: from :func:`lens_tag`
    """
    properties = picture.properties
    position = position_fix.picture_position(picture)
    return Shot(
        picture.get_id(),
        picture.get_sequence_id(),
        picture.owner,
        list(properties.get("semantics") or []),
        position.x(),
        position.y(),
        position_fix.shot_time(picture),
        bool(picture.rtk_fix),
        str(properties.get("original_file:name") or ""),
        _angle(properties.get("pers:pitch")),
        _angle(properties.get("pers:roll")),
        None if tilt is None else (tilt.pitch, tilt.roll, tilt.source),
        lens,
    )


def height_of(known) -> dict | None:
    """Content of ``camera:height`` from the height entered or calibrated.

    :param known: ``CalibrationContext`` of the campaign, or None
    """
    if known is None or not known.offset:
        return None
    calibrated = known.method == "calibrated"
    content = {
        "v": 1,
        "m": round(known.offset, 2),
        "methode": (known.kind or "bande_pietonne") if calibrated else "saisie",
        "statut": "etalonnee" if calibrated else "saisie",
    }
    if calibrated and known.measures:
        content["mesures"] = known.measures
        content["ecart"] = round(known.spread, 2)
    return content


def values_of(known, landmarks: list, passes: dict) -> Values:
    """What was set for a whole campaign.

    Without a landmark in use, the position was not fixed here: the tags of the
    pictures, which are then the ones applied, are left alone.
    """
    used = [mark for mark in landmarks if mark.active]
    return Values(
        height_of(known),
        list(landmarks) if used else None,
        {str(picture): bool(done) for picture, done in passes.items()},
    )


def removed_keys(changes: list) -> dict:
    """{picture: keys} which publishing removes."""
    found = {
        change.picture_id: {
            key for key, done in change.keys().items() if done == "removed"
        }
        for change in changes
    }
    return {picture: keys for picture, keys in found.items() if keys}
