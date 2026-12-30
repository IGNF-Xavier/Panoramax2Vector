"""Locating the foot of an object from one aim and a terrain model."""

import math
import unittest

from qgis.core import QgsPointXY

from panoramax2vector.logic.digitizing import DigitizingSession
from panoramax2vector.logic.ground import profile_distances, ray_ground_distance
from panoramax2vector.logic.photogrammetry import LocalFrame, Sighting
from panoramax2vector.service.altimetry import parse_elevations

CAMERA = QgsPointXY(2.3522, 48.8566)


def _down(distance: float, height: float = 2.0) -> float:
    """Elevation under which the ground is seen at a distance, on flat ground."""
    return -math.degrees(math.atan(height / distance))


def _flat(points):
    return [50.0] * len(points), "test"


class TestRayGround(unittest.TestCase):
    def test_flat_ground(self) -> None:
        steps = profile_distances()
        distance = ray_ground_distance(2.0, _down(10.0), steps, [50.0] * len(steps))
        self.assertAlmostEqual(distance, 10.0, places=2)

    def test_rising_ground_is_reached_sooner(self) -> None:
        steps = profile_distances()
        ground = [50.0 + 0.1 * step for step in steps]
        distance = ray_ground_distance(2.0, _down(10.0), steps, ground)
        self.assertAlmostEqual(distance, 2.0 / (0.2 + 0.1), places=2)

    def test_ray_that_never_lands(self) -> None:
        steps = profile_distances()
        self.assertIsNone(ray_ground_distance(2.0, 1.0, steps, [50.0] * len(steps)))

    def test_unknown_terrain(self) -> None:
        steps = profile_distances()
        self.assertIsNone(ray_ground_distance(2.0, -10.0, steps, [None] * len(steps)))

    def test_no_data_of_the_service(self) -> None:
        self.assertEqual(
            parse_elevations('{"elevations": [51.8, -99999.0]}', 2), [51.8, None]
        )
        with self.assertRaises(ValueError):
            parse_elevations('{"elevations": [51.8]}', 2)


class TestSingleAimSession(unittest.TestCase):
    def setUp(self) -> None:
        self.session = DigitizingSession()
        self.session.single_aim = True
        self.session.terrain = _flat
        self.session.start()

    def _aim(self, elevation: float, **kwargs) -> bool:
        return self.session.add_sighting(
            Sighting("picture-a", CAMERA, 90.0, elevation, **kwargs)
        )

    def test_one_aim_gives_a_vertex_on_the_ground(self) -> None:
        self.assertTrue(self._aim(_down(8.0)))
        vertex = self.session.last_vertex
        self.assertAlmostEqual(
            LocalFrame(CAMERA).distance(CAMERA, vertex.point), 8.0, places=1
        )
        self.assertIsNone(vertex.result.intersection_angle)
        self.assertEqual(vertex.z, 50.0)
        self.assertEqual(vertex.notes, [])

    def test_far_or_untilted_aims_are_flagged(self) -> None:
        self._aim(_down(25.0))
        self.assertTrue(self.session.last_vertex.notes)
        self._aim(_down(8.0), tilt_known=False)
        self.assertTrue(self.session.last_vertex.notes)

    def test_aim_above_the_ground_is_refused(self) -> None:
        self.assertFalse(self._aim(3.0))
        self.assertEqual(self.session.vertices, [])

    def test_no_terrain_no_vertex(self) -> None:
        self.session.terrain = lambda points: ([None] * len(points), "")
        self.assertFalse(self._aim(_down(8.0)))

    def test_failing_service_is_not_fatal(self) -> None:
        def broken(points):
            raise ConnectionError("offline")

        self.session.terrain = broken
        self.assertFalse(self._aim(_down(8.0)))

    def test_a_second_aim_upgrades_the_vertex(self) -> None:
        self._aim(_down(8.0))
        frame = LocalFrame(CAMERA)
        other = frame.to_wgs84(8.0, 8.0)
        self.session.start_refinement()
        self.assertTrue(
            self.session.add_sighting(Sighting("picture-b", other, 180.0, -14.0))
        )
        self.assertAlmostEqual(
            self.session.last_vertex.result.intersection_angle, 90.0, places=0
        )


class TestTwoAimsOnTerrain(unittest.TestCase):
    def test_slope_is_taken_out_of_the_camera_height(self) -> None:
        session = DigitizingSession()
        frame = LocalFrame(CAMERA)
        target = frame.to_wgs84(10.0, 0.0)
        # the ground rises 1 m towards the object
        session.terrain = lambda points: (
            [50.0 + (1.0 if point == points[-1] else 0.0) for point in points],
            "test",
        )
        session.start()
        # camera 2 m above its ground, object foot 1 m higher: 1 m below
        session.add_sighting(Sighting("picture-a", CAMERA, 90.0, _down(10.0, 1.0)))
        other = frame.to_wgs84(10.0, 10.0)
        session.add_sighting(Sighting("picture-b", other, 180.0, _down(10.0, 1.0)))
        vertex = session.last_vertex
        self.assertAlmostEqual(frame.distance(target, vertex.point), 0.0, places=2)
        self.assertAlmostEqual(vertex.camera_height, 2.0, places=2)
