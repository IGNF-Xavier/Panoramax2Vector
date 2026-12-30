"""Scope of a heading calibration: same author, same day, or ask again."""

from panoramax2vector.logic.calibration import (
    CalibrationContext,
    CalibrationLibrary,
    context_from_picture,
    picture_day,
)


class FakePicture:
    """Just enough of a Picture to build a context."""

    def __init__(self, author="", date="", identifier="pic", camera_model="PULSAR"):
        self.author = author
        self.date = date
        self.id = identifier
        self.camera_model = camera_model

    def get_date(self):
        return self.date


def test_same_author_same_day_keeps_the_calibration():
    reference = context_from_picture(
        FakePicture("benoit", "2025-09-05T06:53:00+00:00"), -23.0
    )
    later_that_day = context_from_picture(
        FakePicture("benoit", "2025-09-05T18:11:00+00:00")
    )
    assert reference.matches(later_that_day)
    assert reference.differences(later_that_day) == []


def test_another_day_requires_a_check():
    reference = context_from_picture(
        FakePicture("benoit", "2025-09-05T06:53:00+00:00"), -23.0
    )
    next_day = context_from_picture(FakePicture("benoit", "2025-09-06T08:00:00+00:00"))
    assert not reference.matches(next_day)
    assert reference.differences(next_day) == ["shooting date"]
    assert reference.same_rig(next_day)


def test_another_author_requires_a_check():
    reference = context_from_picture(
        FakePicture("benoit", "2025-09-05T06:53:00+00:00"), -23.0
    )
    someone_else = context_from_picture(
        FakePicture("camille", "2025-09-05T09:00:00+00:00")
    )
    assert not reference.matches(someone_else)
    assert reference.differences(someone_else) == ["author"]


def test_both_differ():
    reference = context_from_picture(
        FakePicture("benoit", "2025-09-05T06:53:00+00:00"), -23.0
    )
    other = context_from_picture(FakePicture("camille", "2026-01-02T09:00:00+00:00"))
    assert reference.differences(other) == ["author", "shooting date"]


def test_an_empty_calibration_never_matches():
    assert not CalibrationContext().matches(
        context_from_picture(FakePicture("benoit", "2025-09-05T06:53:00+00:00"))
    )


def test_round_trip_through_settings():
    reference = context_from_picture(
        FakePicture("benoit", "2025-09-05T06:53:00+00:00"), -23.0
    )
    restored = CalibrationContext.from_json(reference.to_json())
    assert restored == reference
    assert restored.offset == -23.0


def test_corrupted_settings_are_ignored():
    assert CalibrationContext.from_json("not json") == CalibrationContext()
    assert CalibrationContext.from_json("") == CalibrationContext()
    assert CalibrationContext.from_json("[1, 2]") == CalibrationContext()


def test_day_is_read_from_the_iso_date_then_from_the_displayed_one():
    assert picture_day(FakePicture(date="2025-09-05T06:53:00+00:00")) == "2025-09-05"
    assert picture_day(FakePicture(date="05/09/2025 06:53")) == "05/09/2025"
    assert picture_day(FakePicture(date="")) == ""


def test_a_different_camera_is_a_different_rig():
    reference = context_from_picture(
        FakePicture("benoit", "2025-09-05T06:53:00+00:00", camera_model="PULSAR"),
        -23.0,
    )
    other_camera = context_from_picture(
        FakePicture("benoit", "2025-09-05T06:53:00+00:00", camera_model="GoPro Max")
    )
    assert not reference.same_rig(other_camera)
    assert not reference.matches(other_camera)
    assert reference.differences(other_camera) == ["camera model"]


def test_the_day_is_part_of_the_key():
    """A rig is dismounted between outings, so a day is a distinct session."""
    library = CalibrationLibrary()
    monday = context_from_picture(
        FakePicture("benoit", "2025-09-05T06:53:00+00:00"), -24.5
    )
    library.record(monday)
    tuesday = context_from_picture(FakePicture("benoit", "2025-09-06T08:00:00+00:00"))

    assert library.get(tuesday) is None, "another day is another session"
    assert monday.same_rig(tuesday), "but it is still the same equipment"
    assert library.latest_for_rig(tuesday) is monday


def test_the_latest_calibration_of_the_rig_is_offered():
    library = CalibrationLibrary()
    for day, offset in (("2025-09-05", -24.5), ("2025-09-12", -18.0)):
        library.record(
            context_from_picture(FakePicture("benoit", f"{day}T08:00:00+00:00"), offset)
        )
    today = context_from_picture(FakePicture("benoit", "2025-10-01T08:00:00+00:00"))
    assert library.latest_for_rig(today).offset == -18.0

    # a session that has its own calibration inherits nothing
    known = context_from_picture(FakePicture("benoit", "2025-09-05T09:00:00+00:00"))
    assert library.get(known).offset == -24.5


def test_nothing_is_inherited_from_another_rig():
    library = CalibrationLibrary()
    library.record(
        context_from_picture(
            FakePicture("benoit", "2025-09-05T08:00:00+00:00", camera_model="PULSAR"),
            -24.5,
        )
    )
    other = context_from_picture(
        FakePicture("benoit", "2025-09-06T08:00:00+00:00", camera_model="GoPro Max")
    )
    assert library.latest_for_rig(other) is None


def test_the_library_keeps_one_calibration_per_rig():
    library = CalibrationLibrary()
    pulsar = context_from_picture(
        FakePicture("benoit", "2025-09-05T06:53:00+00:00", camera_model="PULSAR"),
        -23.0,
    )
    gopro = context_from_picture(
        FakePicture("benoit", "2025-09-06T06:53:00+00:00", camera_model="GoPro Max"),
        7.5,
    )
    library.record(pulsar)
    library.record(gopro)

    assert library.get(pulsar).offset == -23.0
    assert library.get(gopro).offset == 7.5
    assert library.latest_for_rig(pulsar) is None, "no other PULSAR session yet"
    # coming back to a camera offers its own latest value, not the other one
    back_to_pulsar = context_from_picture(
        FakePicture("benoit", "2025-12-01T09:00:00+00:00", camera_model="PULSAR")
    )
    assert library.latest_for_rig(back_to_pulsar).offset == -23.0


def test_the_same_camera_used_by_someone_else_is_a_different_rig():
    library = CalibrationLibrary()
    library.record(
        context_from_picture(
            FakePicture("benoit", "2025-09-05T06:53:00+00:00", camera_model="PULSAR"),
            -23.0,
        )
    )
    someone_else = context_from_picture(
        FakePicture("camille", "2025-09-05T06:53:00+00:00", camera_model="PULSAR")
    )
    assert library.get(someone_else) is None


def test_the_library_survives_a_round_trip_and_bad_data():
    library = CalibrationLibrary()
    entry = context_from_picture(
        FakePicture("benoit", "2025-09-05T06:53:00+00:00"), -23.0
    )
    library.record(entry)
    restored = CalibrationLibrary.from_json(library.to_json())
    assert restored.get(entry).offset == -23.0
    assert CalibrationLibrary.from_json("not json").entries == {}
    assert CalibrationLibrary.from_json("[1, 2]").entries == {}


def test_an_unidentifiable_picture_is_never_recorded():
    library = CalibrationLibrary()
    library.record(CalibrationContext(offset=5.0))
    assert library.entries == {}
