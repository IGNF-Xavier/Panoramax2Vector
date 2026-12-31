"""What a picture says of how far it may be trusted, and what it changes."""

import json
import unittest

from qgis.core import QgsPointXY
from qgis.testing import start_app

from panoramax2vector.logic import (
    aims,
    calibration_tags,
    kept_tags,
    picture_checks,
)
from panoramax2vector.logic.detected import detections
from panoramax2vector.logic.ground import radial_accuracy
from panoramax2vector.logic.photogrammetry import (
    LocalFrame,
    Sighting,
    crossing_shots,
    triangulate_many,
)
from panoramax2vector.model.picture import Picture

start_app()

HERE = QgsPointXY(2.0, 48.0)


def picture(tags: dict | None = None, **properties) -> Picture:
    said = {"semantics": [], **properties}
    for key, content in (tags or {}).items():
        said["semantics"].append({"key": key, "value": json.dumps(content)})
    return Picture(
        {
            "id": "one",
            "collection": "c",
            "properties": said,
            "geometry": {"type": "Point", "coordinates": [2.0, 48.0]},
        }
    )


def exif(exposure: str, speed: str, unit: str = "K") -> dict:
    return {
        "Exif.Photo.ExposureTime": exposure,
        "Exif.GPSInfo.GPSSpeed": speed,
        "Exif.GPSInfo.GPSSpeedRef": unit,
    }


class TestBlur(unittest.TestCase):
    def test_a_fast_vehicle_and_a_long_exposure(self) -> None:
        moved, turned = picture(exif=exif("1/30", "108/5")).blur  # 21.6 km/h
        self.assertAlmostEqual(moved, 0.2)
        self.assertIsNone(turned)

    def test_day_light_is_sharp(self) -> None:
        self.assertIsNone(picture(exif=exif("1/200", "108/5")).blur)

    def test_nothing_said_nothing_claimed(self) -> None:
        for said in ({}, exif("1/30", "x"), exif("1/0", "20"), exif("1/30", "20", "?")):
            self.assertIsNone(picture(exif=said).blur, said)

    def test_a_camera_which_turned(self) -> None:
        motion = {"v": 1, "rotation_dps": 30.0, "flou_px": 16.0}
        self.assertEqual(picture({"camera:motion": motion}).blur, (None, 16.0))
        motion["flou_px"] = 0.5
        self.assertIsNone(picture({"camera:motion": motion}).blur)

    def test_the_serial_number_is_not_kept(self) -> None:
        said = {"Exif.Photo.BodySerialNumber": "not-a-serial", **exif("1/30", "20")}
        kept = picture(exif=said).properties["exif"]
        self.assertFalse([key for key in kept if "SerialNumber" in key])


class TestVideo(unittest.TestCase):
    MODEL = "GoPro HERO11 Black, vidéo 16:9, champ Large, HyperSmooth actif"

    def mismatch(self, field="Large", stabilisation="HyperSmooth", **changes) -> list:
        video = calibration_tags.Video(
            changes.get("width", 3840), 2160, 30.0, field, stabilisation, None
        )
        return picture_checks.video_mismatch(
            video, changes.get("model", self.MODEL), 16 / 9, False
        )

    def test_the_settings_of_the_model(self) -> None:
        self.assertEqual(self.mismatch(), [])

    def test_other_settings(self) -> None:
        self.assertEqual(self.mismatch(field="Linéaire"), [picture_checks.FIELD])
        self.assertEqual(self.mismatch(field="SuperView"), [picture_checks.FIELD])
        self.assertEqual(
            self.mismatch(stabilisation="non"), [picture_checks.STABILISATION]
        )
        self.assertEqual(self.mismatch(width=2880), [picture_checks.RATIO])

    def test_a_model_which_says_nothing_of_it(self) -> None:
        self.assertEqual(self.mismatch(model="GoPro HERO5 Black, photo"), [])


class TestAccuracy(unittest.TestCase):
    def accuracy(self, origin: str, replaced: bool = False, published=4.0):
        properties = {} if published is None else {"quality:horizontal_accuracy": 4.0}
        said = {"v": 1, "h_m": 0.5, "origine": origin}
        one = picture({"position:accuracy": said}, **properties)
        return picture_checks.position_accuracy(one, replaced)

    def test_the_tag_comes_first(self) -> None:
        self.assertEqual(self.accuracy("gps"), 0.5)
        self.assertEqual(self.accuracy("recalage"), 0.5)

    def test_it_holds_no_more_once_its_fix_is_replaced(self) -> None:
        self.assertEqual(self.accuracy("recalage", replaced=True), 4.0)
        self.assertIsNone(self.accuracy("recalage", replaced=True, published=None))
        self.assertEqual(self.accuracy("gps", replaced=True), 0.5)

    def test_else_what_the_instance_publishes(self) -> None:
        one = picture(**{"quality:horizontal_accuracy": 4.0})
        self.assertEqual(one.position_accuracy, 4.0)

    def test_a_declared_tilt_widens_the_aim(self) -> None:
        self.assertEqual(picture_checks.vertical_accuracy(1.5, None), 1.5)
        self.assertEqual(picture_checks.vertical_accuracy(1.5, 0.2), 1.5)
        self.assertAlmostEqual(picture_checks.vertical_accuracy(1.5, 2.0), 2.0616, 3)

    def test_a_measured_height_narrows_the_distance(self) -> None:
        steps = [float(step) for step in range(1, 60)]
        flat = [0.0] * len(steps)
        assumed = radial_accuracy(1.0, -6.0, steps, flat, 1.0)
        measured = radial_accuracy(1.0, -6.0, steps, flat, 1.0, 0.05)
        self.assertLess(measured, assumed)
        self.assertEqual(picture_checks.height_accuracy(0.02), 0.05)
        self.assertIsNone(picture_checks.height_accuracy(None))


def sighting(east: float, north: float, azimuth: float, **said) -> Sighting:
    frame = LocalFrame(HERE)
    return Sighting(
        said.pop("name", "a"), frame.to_wgs84(east, north), azimuth, -5.0, **said
    )


class TestWeights(unittest.TestCase):
    def crossing(self, third_accuracy: float) -> tuple:
        """Two good aims at (0, 10), a third one a meter beside."""
        result = triangulate_many(
            [
                sighting(0.0, 0.0, 0.0, position_accuracy=0.2, name="a"),
                sighting(-10.0, 10.0, 90.0, position_accuracy=0.2, name="b"),
                sighting(9.0, 0.0, 318.01, position_accuracy=third_accuracy, name="c"),
            ]
        )
        east, north = LocalFrame(HERE).to_enu(result.point)
        return ((east**2 + (north - 10.0) ** 2) ** 0.5, result.horizontal_accuracy)

    def test_a_vague_aim_pulls_less(self) -> None:
        self.assertLess(self.crossing(5.0)[0], self.crossing(0.2)[0])

    def test_a_vague_aim_does_not_spoil_the_accuracy(self) -> None:
        self.assertLess(self.crossing(5.0)[1], 2.0)


class TestCrossingShots(unittest.TestCase):
    """A point at (0, 10) aimed at from the south and from the west."""

    def best(self, views=None, **shots) -> list:
        frame = LocalFrame(HERE)
        aimed = [sighting(0.0, 0.0, 0.0, name="a"), sighting(-10.0, 10.0, 90.0)]
        aimed[1].picture_id = "b"
        candidates = [(name, frame.to_wgs84(*at)) for name, at in shots.items()]
        point = frame.to_wgs84(0.0, 10.0)
        found = crossing_shots(point, aimed, candidates, views)
        return [one.picture_id for one in found]

    def test_the_widest_and_nearest_crossing_first(self) -> None:
        found = self.best(far=(14.0, 24.0), near=(5.0, 15.0))
        self.assertEqual(found, ["near", "far"])

    def test_left_aside(self) -> None:
        self.assertEqual(
            self.best(
                a=(5.0, 15.0),  # aimed in already
                along=(0.5, -5.0),  # on the line of an aim
                on_it=(0.0, 11.0),  # too close
                away=(60.0, 60.0),
            ),
            [],
        )

    def test_a_flat_picture_turned_elsewhere(self) -> None:
        towards = {"near": (225.0, 80.0)}
        elsewhere = {"near": (45.0, 80.0)}
        self.assertEqual(self.best(towards, near=(5.0, 15.0)), ["near"])
        self.assertEqual(self.best(elsewhere, near=(5.0, 15.0)), [])


class TestMeasureBoxes(unittest.TestCase):
    """An annotation framing a measure is no object of the street."""

    def boxes(self, *tags) -> list:
        annotation = {
            "semantics": [{"key": key, "value": value} for key, value in tags],
            "shape": {
                "type": "Polygon",
                "coordinates": [[[100, 500], [200, 500], [200, 700], [100, 500]]],
            },
        }
        seen = picture(
            **{
                "view:azimuth": 0,
                "pers:interior_orientation": {
                    "field_of_view": 360,
                    "sensor_array_dimensions": [2000, 1000],
                },
            }
        )
        return detections(seen, [annotation])

    def test_left_out(self) -> None:
        self.assertEqual(len(self.boxes(("osm|highway", "crossing"))), 1)
        role = ("photogrammetry:role", "height_reference")
        self.assertEqual(self.boxes(role, ("osm|highway", "crossing")), [])


class TestKept(unittest.TestCase):
    def test_the_uncertainties_stay_with_the_aims(self) -> None:
        one = sighting(0.0, 0.0, 0.0, tilt_accuracy=2.0, height_accuracy=0.05)
        kept = aims._sighting(aims._aim(one, 1.0, 0.0, {}), {})
        self.assertEqual((kept.tilt_accuracy, kept.height_accuracy), (2.0, 0.05))


class TestKeptTags(unittest.TestCase):
    HEIGHT = {"v": 1, "m": 0.9, "statut": "etalonnee"}

    def test_a_deleted_tag_comes_back_from_the_campaign(self) -> None:
        seen = picture({"camera:height": self.HEIGHT, "pers:roll": 1})
        self.assertEqual(
            [key for key, _value in kept_tags.pairs(seen.properties)], ["camera:height"]
        )
        stored = kept_tags.merged("", {"one": kept_tags.pairs(seen.properties)})
        bare = picture()
        self.assertTrue(kept_tags.restore(bare, kept_tags.loads(stored)))
        self.assertEqual(bare.calibration.height.meters, 0.9)

    def test_a_published_value_replaces_the_kept_one(self) -> None:
        old = picture({"camera:height": self.HEIGHT})
        new = picture({"camera:height": {**self.HEIGHT, "m": 1.1}})
        stored = kept_tags.merged("", {"one": kept_tags.pairs(old.properties)})
        self.assertFalse(kept_tags.restore(new, kept_tags.loads(stored)))
        stored = kept_tags.merged(stored, {"one": kept_tags.pairs(new.properties)})
        bare = picture()
        kept_tags.restore(bare, kept_tags.loads(stored))
        self.assertEqual(bare.calibration.height.meters, 1.1)

    def test_nothing_read_erases_nothing(self) -> None:
        stored = kept_tags.merged("", {"one": [["camera:height", "{}"]]})
        self.assertEqual(kept_tags.merged(stored, {"one": [], "two": []}), stored)
        self.assertEqual(kept_tags.loads("not json"), {})


if __name__ == "__main__":
    unittest.main()
