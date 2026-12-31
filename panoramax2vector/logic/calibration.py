#! python3  # noqa: E265

"""Scope of a heading calibration.

The heading correction compensates a camera mounted at an angle from the
direction published in ``view:azimuth``. That angle belongs to the *rig*, not
to the picture, so a calibration is identified by what defines a rig:

* the **camera model**, which also governs the projection, and
* the **author**, since two operators with the same camera mount it their own
  way.

The **shooting day** completes the key, because a rig is taken apart and put
back between outings: the same operator with the same camera can mount it
differently from one day to the next, and nothing in the metadata records it.
A calibration therefore describes one *session*: one camera, one operator, one
day.

Calibrations are kept in a library instead of a single value. Moving between
sessions never carries one offset over as if it were verified, and coming back
to a session restores its own value. When a session has no calibration of its
own, the most recent one for the same camera and operator is offered as a
starting point - applied, but flagged as unverified, since the mounting has
probably not changed but nothing guarantees it.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass


@dataclass
class CalibrationContext:
    """Who took the pictures the correction was calibrated on, and when."""

    author: str = ""
    day: str = ""
    offset: float = 0.0
    picture_id: str = ""
    camera_model: str = ""
    #: how a camera height was obtained: "calibrated", or empty when typed
    method: str = ""
    measures: int = 0
    spread: float = 0.0
    #: the calibrated camera height, kept when somebody types another one
    measured: float = 0.0
    #: what the camera height was calibrated on, in words
    reference: str = ""
    #: and in the terms of the contract: "bande_pietonne" or "objet_connu"
    kind: str = ""

    @property
    def is_defined(self) -> bool:
        """Whether the context identifies a rig at all."""
        return bool(self.author or self.camera_model)

    @property
    def rig_key(self) -> str:
        """Identity of the equipment: a camera model and the operator."""
        return f"{self.camera_model}|{self.author}"

    @property
    def key(self) -> str:
        """Identity of a session: the equipment, on a given day.

        The day belongs to the key because a rig is dismounted between
        outings, so an angle measured yesterday is not evidence about today.
        """
        return f"{self.rig_key}|{self.day}"

    @property
    def rig_label(self) -> str:
        """Readable name of the rig, for messages."""
        parts = [part for part in (self.camera_model, self.author) if part]
        return " / ".join(parts) if parts else "unknown camera"

    def same_rig(self, other: "CalibrationContext") -> bool:
        """Whether two pictures come from the same camera and operator."""
        return self.is_defined and other.is_defined and self.rig_key == other.rig_key

    def matches(self, other: "CalibrationContext") -> bool:
        """Whether a picture belongs to the very session this was measured on.

        Same equipment *and* same day: the mounting cannot have changed in
        between, so the correction is evidence rather than a guess.
        """
        return self.same_rig(other) and self.day == other.day

    def differences(self, other: "CalibrationContext") -> list[str]:
        """What differs between two contexts, as readable labels."""
        changed = []
        if self.camera_model != other.camera_model:
            changed.append("camera model")
        if self.author != other.author:
            changed.append("author")
        if self.day != other.day:
            changed.append("shooting date")
        return changed

    def to_json(self) -> str:
        """Serialise for QgsSettings."""
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, payload: str) -> "CalibrationContext":
        """Rebuild from QgsSettings, tolerating anything unexpected."""
        try:
            data = json.loads(payload) if payload else {}
        except (TypeError, ValueError):
            return cls()
        if not isinstance(data, dict):
            return cls()
        return cls(
            author=str(data.get("author") or ""),
            day=str(data.get("day") or ""),
            offset=float(data.get("offset") or 0.0),
            picture_id=str(data.get("picture_id") or ""),
            camera_model=str(data.get("camera_model") or ""),
            method=str(data.get("method") or ""),
            measures=int(data.get("measures") or 0),
            spread=float(data.get("spread") or 0.0),
            measured=float(data.get("measured") or 0.0),
            reference=str(data.get("reference") or ""),
        )


def picture_day(picture) -> str:
    """Shooting day of a picture, as ``YYYY-MM-DD`` when possible.

    Uses the raw ISO datetime when the API provided one, and falls back on the
    localised string shown to the user, keeping only its date part.
    """
    raw = str(getattr(picture, "date", "") or "")
    if len(raw) >= 10 and raw[4] == "-" and raw[7] == "-":
        return raw[:10]
    try:
        formatted = str(picture.get_date() or "")
    except Exception:  # noqa: BLE001 - never break on a malformed date
        formatted = raw
    return formatted.split(" ")[0] if formatted else ""


def context_from_picture(picture, offset: float = 0.0) -> CalibrationContext:
    """Build the calibration context a picture belongs to."""
    if picture is None:
        return CalibrationContext(offset=offset)
    return CalibrationContext(
        author=str(getattr(picture, "author", "") or ""),
        day=picture_day(picture),
        offset=offset,
        picture_id=str(getattr(picture, "id", "") or ""),
        camera_model=str(getattr(picture, "camera_model", "") or ""),
    )


class CalibrationLibrary:
    """Every heading calibration recorded so far, one per rig."""

    def __init__(self, entries=None) -> None:
        self.entries: dict[str, CalibrationContext] = dict(entries or {})

    def get(self, context: CalibrationContext):
        """Calibration measured on the very session of a picture, if any."""
        if not context.is_defined:
            return None
        return self.entries.get(context.key)

    def latest_for_rig(self, context: CalibrationContext):
        """Most recent calibration of the same camera and operator.

        Used as a starting point when the current session has none of its own:
        the mounting has probably not moved, but that has to be checked.
        """
        if not context.is_defined:
            return None
        candidates = [
            entry
            for entry in self.entries.values()
            if entry.same_rig(context) and entry.day != context.day
        ]
        if not candidates:
            return None
        return sorted(candidates, key=lambda entry: entry.day)[-1]

    def record(self, context: CalibrationContext) -> None:
        """Store, or replace, the calibration of a rig."""
        if not context.is_defined:
            return
        self.entries[context.key] = context

    def to_json(self) -> str:
        return json.dumps({key: asdict(value) for key, value in self.entries.items()})

    @classmethod
    def from_json(cls, payload: str) -> "CalibrationLibrary":
        try:
            data = json.loads(payload) if payload else {}
        except (TypeError, ValueError):
            return cls()
        if not isinstance(data, dict):
            return cls()
        entries = {}
        for key, value in data.items():
            if isinstance(value, dict):
                entries[str(key)] = CalibrationContext.from_json(json.dumps(value))
        return cls(entries)
