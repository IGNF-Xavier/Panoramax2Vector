"""Two aims always cross on the map: their heights show whether they agree."""

import math
import unittest

from qgis.core import QgsPointXY

from panoramax2vector.logic.locate import locate
from panoramax2vector.logic.photogrammetry import LocalFrame, Sighting

CAMERA = 1.7
FRAME = LocalFrame(QgsPointXY(2.4, 48.85))


def aim(picture, shot, target, height=0.0, ground=(0.0, 0.0), tilt_known=True):
    """An exact aim from a shot (east, north) at a target (east, north).

    :param height: height of the aimed detail above its ground
    :param ground: terrain altitude under the shot and under the target
    """
    east, north = target[0] - shot[0], target[1] - shot[1]
    distance = math.hypot(east, north)
    rise = ground[1] + height - (ground[0] + CAMERA)
    return Sighting(
        picture_id=picture,
        origin=FRAME.to_wgs84(*shot),
        azimuth=math.degrees(math.atan2(east, north)) % 360,
        elevation=math.degrees(math.atan2(rise, distance)),
        tilt_known=tilt_known,
    )


def warned(sightings, position_accuracy=4.0, terrain=None) -> bool:
    located = locate(sightings, 0.5, position_accuracy, CAMERA, terrain)
    assert located.result is not None, located.error
    return any("contradict" in note for note in located.notes)


class TestDisagreement(unittest.TestCase):
    A, B, TARGET = (0.0, 0.0), (0.0, 10.0), (4.0, 4.0)

    def test_same_detail(self):
        for height in (0.0, 1.0, 3.0):
            pair = [
                aim("a", self.A, self.TARGET, height),
                aim("b", self.B, self.TARGET, height),
            ]
            self.assertFalse(warned(pair), height)
            self.assertFalse(warned(pair, position_accuracy=0.03), height)

    def test_a_detail_above_the_ground(self):
        """A sign panel, higher than the camera: nothing is wrong with that."""
        pair = [
            aim("a", self.A, self.TARGET, 2.6),
            aim("b", self.B, self.TARGET, 2.6),
        ]
        located = locate(pair, 0.5, 4.0, CAMERA)
        self.assertEqual(located.notes, [])

    def test_a_point_under_the_ground(self):
        pair = [
            aim("a", self.A, self.TARGET, -4.0),
            aim("b", self.B, self.TARGET, -4.0),
        ]
        located = locate(pair, 0.5, 4.0, CAMERA)
        self.assertTrue(any("camera height" in note for note in located.notes))

    def test_two_details(self):
        pair = [
            aim("a", self.A, self.TARGET, 0.0),
            aim("b", self.B, self.TARGET, 1.5),
        ]
        self.assertTrue(warned(pair))
        located = locate(pair, 0.5, 4.0, CAMERA)
        self.assertFalse(located.result.is_reliable)

    def test_precise_positions_are_held_to_more(self):
        """A shot close by and one far off: a position error shifts their heights."""
        close = (1.5, 1.5)
        pair = [
            aim("a", self.A, close, 0.0),
            aim("b", self.B, close, 0.6),
        ]

        def level(points):
            return [0.0] * len(points), "test"

        self.assertFalse(warned(pair, position_accuracy=4.0, terrain=level))
        self.assertTrue(warned(pair, position_accuracy=0.03, terrain=level))

    def test_terrain_explains_a_slope(self):
        """Shots 1 m apart in altitude: no contradiction once the ground is known."""
        ground = {0: 0.0, 1: 1.0}
        pair = [
            aim("a", self.A, self.TARGET, 0.0, (ground[0], 0.5)),
            aim("b", self.B, self.TARGET, 0.0, (ground[1], 0.5)),
        ]

        def terrain(points):
            altitudes = [ground[0], ground[1], 0.5]
            return altitudes[: len(points)], "test"

        self.assertFalse(warned(pair, position_accuracy=0.03, terrain=terrain))
        self.assertTrue(warned(pair, position_accuracy=0.03))

    def test_two_campaigns_carry_their_camera_differently(self):
        """The same foot seen from a phone low down and a mast high up."""
        east, north = self.TARGET
        pair = []
        for name, shot, camera in (("low", self.A, 0.86), ("high", self.B, 2.3)):
            sighting = aim(name, shot, self.TARGET, CAMERA - camera)
            distance = math.hypot(east - shot[0], north - shot[1])
            sighting.elevation = math.degrees(math.atan2(-camera, distance))
            sighting.camera_height = camera
            pair.append(sighting)
        self.assertFalse(warned(pair))

    def test_three_aims(self):
        pair = [
            aim("a", self.A, self.TARGET),
            aim("b", self.B, self.TARGET),
            aim("c", (-3.0, 5.0), self.TARGET, 2.0),
        ]
        self.assertTrue(warned(pair))


if __name__ == "__main__":
    unittest.main()
