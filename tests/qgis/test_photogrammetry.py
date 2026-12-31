import math
import unittest

from qgis.core import QgsDistanceArea, QgsPointXY

from panoramax2vector.logic.photogrammetry import (
    Sighting,
    TriangulationError,
    azimuth_to_pano_x,
    camera_height_above_base,
    compute_height,
    elevation_to_pano_y,
    epipolar_samples,
    is_camera_height_plausible,
    pixel_to_angles,
    plausible_offset_range,
    position_error,
    spread_suggestions,
    suggest_second_shots,
    triangulate,
    triangulate_many,
)

#: A typical equirectangular Panoramax picture.
IMAGE_WIDTH = 4096
IMAGE_HEIGHT = 2048
FIELD_OF_VIEW = 360
HEADING = 47.0


def _distance_area() -> QgsDistanceArea:
    area = QgsDistanceArea()
    area.setEllipsoid("WGS84")
    return area


def _project(origin: QgsPointXY, distance: float, azimuth: float) -> QgsPointXY:
    return _distance_area().computeSpheroidProject(
        origin, distance, math.radians(azimuth)
    )


def _azimuth(origin: QgsPointXY, target: QgsPointXY) -> float:
    return math.degrees(_distance_area().bearing(origin, target)) % 360.0


class TestPixelConversion(unittest.TestCase):
    """Pixel to angle conversion inside the tripled panorama."""

    def test_center_matches_heading(self) -> None:
        azimuth, elevation = pixel_to_angles(
            1.5 * IMAGE_WIDTH,
            IMAGE_HEIGHT / 2,
            IMAGE_WIDTH,
            IMAGE_HEIGHT,
            FIELD_OF_VIEW,
            HEADING,
        )
        self.assertAlmostEqual(azimuth, HEADING, places=9)
        self.assertAlmostEqual(elevation, 0.0, places=9)

    def test_quarter_turn(self) -> None:
        azimuth, _ = pixel_to_angles(
            1.75 * IMAGE_WIDTH,
            IMAGE_HEIGHT / 2,
            IMAGE_WIDTH,
            IMAGE_HEIGHT,
            FIELD_OF_VIEW,
            0.0,
        )
        self.assertAlmostEqual(azimuth, 90.0, places=9)

    def test_round_trip(self) -> None:
        for pano_x, pano_y in ((6144, 1024), (6444, 1144), (3686, 700)):
            azimuth, elevation = pixel_to_angles(
                pano_x,
                pano_y,
                IMAGE_WIDTH,
                IMAGE_HEIGHT,
                FIELD_OF_VIEW,
                HEADING,
            )
            back_x = azimuth_to_pano_x(azimuth, IMAGE_WIDTH, FIELD_OF_VIEW, HEADING)
            back_y = elevation_to_pano_y(
                elevation, IMAGE_WIDTH, IMAGE_HEIGHT, FIELD_OF_VIEW
            )
            # the azimuth folds back into the middle copy of the panorama
            delta_x = ((back_x - pano_x + IMAGE_WIDTH / 2) % IMAGE_WIDTH) - (
                IMAGE_WIDTH / 2
            )
            self.assertAlmostEqual(delta_x, 0.0, places=6)
            self.assertAlmostEqual(back_y, pano_y, places=6)


class TestTriangulation(unittest.TestCase):
    """Intersection of two sightings taken from two shooting positions."""

    def setUp(self) -> None:
        self.camera_first = QgsPointXY(3.8767, 43.6108)
        self.camera_second = _project(self.camera_first, 12.0, 90.0)
        self.target = _project(self.camera_first, 18.0, 55.0)

    def _sightings(self) -> tuple[Sighting, Sighting]:
        return (
            Sighting(
                "picture-a",
                self.camera_first,
                _azimuth(self.camera_first, self.target),
                -6.34,
            ),
            Sighting(
                "picture-b",
                self.camera_second,
                _azimuth(self.camera_second, self.target),
                -7.10,
            ),
        )

    def test_recovers_the_target(self) -> None:
        result = triangulate(*self._sightings())
        error = _distance_area().measureLine(result.point, self.target)
        self.assertLess(error, 0.05)
        self.assertAlmostEqual(result.distances[0], 18.0, delta=0.05)
        self.assertGreater(result.intersection_angle, 30.0)

    def test_rejects_same_picture(self) -> None:
        first, second = self._sightings()
        second.picture_id = first.picture_id
        with self.assertRaises(TriangulationError):
            triangulate(first, second)

    def test_rejects_near_parallel_sightings(self) -> None:
        with self.assertRaises(TriangulationError):
            triangulate(
                Sighting("picture-a", self.camera_first, 55.0, 0.0),
                Sighting("picture-b", self.camera_second, 55.4, 0.0),
            )

    def test_rejects_diverging_sightings(self) -> None:
        with self.assertRaises(TriangulationError):
            triangulate(
                Sighting("picture-a", self.camera_first, 315.0, 0.0),
                Sighting("picture-b", self.camera_second, 45.0, 0.0),
            )

    def test_rejects_too_close_shots(self) -> None:
        twin = _project(self.camera_first, 0.2, 90.0)
        with self.assertRaises(TriangulationError):
            triangulate(
                Sighting("picture-a", self.camera_first, 50.0, 0.0),
                Sighting("picture-b", twin, 60.0, 0.0),
            )

    def test_rejects_a_target_too_far_for_the_baseline(self) -> None:
        target = _project(self.camera_first, 90.0, 55.0)
        with self.assertRaises(TriangulationError):
            triangulate(
                Sighting(
                    "picture-a",
                    self.camera_first,
                    _azimuth(self.camera_first, target),
                    0.0,
                ),
                Sighting(
                    "picture-b",
                    self.camera_second,
                    _azimuth(self.camera_second, target),
                    0.0,
                ),
            )

    def test_accuracy_degrades_with_a_weak_geometry(self) -> None:
        first, second = self._sightings()
        good = triangulate(first, second)
        far_target = _project(self.camera_first, 30.0, 55.0)
        weak = triangulate(
            Sighting(
                "picture-a",
                self.camera_first,
                _azimuth(self.camera_first, far_target),
                -1.2,
            ),
            Sighting(
                "picture-b",
                self.camera_second,
                _azimuth(self.camera_second, far_target),
                -1.3,
            ),
        )
        self.assertGreater(weak.horizontal_accuracy, good.horizontal_accuracy)
        self.assertTrue(weak.warnings)


class TestPositionError(unittest.TestCase):
    """What the shooting positions add, within a campaign and between two."""

    def _ray(self, azimuth: float, campaign: str, accuracy=None) -> Sighting:
        return Sighting(
            f"{campaign}-{azimuth}",
            QgsPointXY(3.8767, 43.6108),
            azimuth,
            0.0,
            campaign=campaign,
            position_accuracy=accuracy,
        )

    def test_one_campaign_counts_its_error_once(self) -> None:
        rays = [self._ray(0.0, "a"), self._ray(30.0, "a")]
        self.assertEqual(position_error(rays, 4.0), 4.0)

    def test_two_campaigns_crossing_square_add_nothing(self) -> None:
        rays = [self._ray(0.0, "a"), self._ray(90.0, "b")]
        self.assertAlmostEqual(position_error(rays, 4.0), 4.0)

    def test_two_campaigns_crossing_closely_amplify_the_error(self) -> None:
        rays = [self._ray(0.0, "a"), self._ray(30.0, "b")]
        # 4 m / sin(30 degrees)
        self.assertAlmostEqual(position_error(rays, 4.0), 8.0)

    def test_a_precise_campaign_never_lowers_what_is_announced(self) -> None:
        rays = [self._ray(0.0, "a", 0.02), self._ray(90.0, "b", 4.0)]
        self.assertEqual(position_error(rays, 4.0), 4.0)

    def test_each_campaign_brings_its_own_accuracy(self) -> None:
        rays = [self._ray(0.0, "a", 2.0), self._ray(30.0, "b", 4.0)]
        # sqrt((2^2 + 4^2) / 2) / sin(30 degrees)
        self.assertAlmostEqual(position_error(rays, 4.0), math.sqrt(10.0) * 2.0)

    def test_the_accuracy_of_an_intersection_says_it(self) -> None:
        camera = QgsPointXY(3.8767, 43.6108)
        other = _project(camera, 12.0, 90.0)
        target = _project(camera, 30.0, 55.0)

        def aimed(campaign: str):
            return triangulate(
                Sighting("a", camera, _azimuth(camera, target), 0.0, campaign="one"),
                Sighting("b", other, _azimuth(other, target), 0.0, campaign=campaign),
            )

        self.assertGreater(
            aimed("two").horizontal_accuracy, aimed("one").horizontal_accuracy + 1.0
        )

    def test_three_aims_of_two_campaigns(self) -> None:
        camera = QgsPointXY(3.8767, 43.6108)
        target = _project(camera, 30.0, 55.0)
        shots = [camera, _project(camera, 6.0, 90.0), _project(camera, 12.0, 90.0)]

        def aimed(last: str):
            return triangulate_many(
                [
                    Sighting(
                        str(number),
                        shot,
                        _azimuth(shot, target),
                        0.0,
                        campaign=last if number == 2 else "one",
                    )
                    for number, shot in enumerate(shots)
                ]
            )

        self.assertGreater(
            aimed("two").horizontal_accuracy, aimed("one").horizontal_accuracy
        )


class TestHeights(unittest.TestCase):
    """Heights deduced from an extra aim at the top of an object."""

    def test_height_is_independent_from_the_camera_altitude(self) -> None:
        distance = 18.0
        camera_height = 2.0
        object_height = 4.5
        base = math.degrees(math.atan2(-camera_height, distance))
        apex = math.degrees(math.atan2(object_height - camera_height, distance))
        self.assertAlmostEqual(
            compute_height(distance, base, apex), object_height, places=6
        )

    def test_camera_height_is_a_plausibility_check(self) -> None:
        distance = 18.0
        base = math.degrees(math.atan2(-2.0, distance))
        height = camera_height_above_base(distance, base)
        self.assertAlmostEqual(height, 2.0, places=6)
        self.assertTrue(is_camera_height_plausible(height))
        self.assertFalse(is_camera_height_plausible(11.0))


class TestEpipolarGuide(unittest.TestCase):
    """The graduated guide has to bracket the real position of the object."""

    def test_guide_brackets_the_target(self) -> None:
        camera_first = QgsPointXY(3.8767, 43.6108)
        camera_second = _project(camera_first, 12.0, 90.0)
        target = _project(camera_first, 18.0, 55.0)
        sighting = Sighting(
            "picture-a", camera_first, _azimuth(camera_first, target), -6.34
        )

        samples = epipolar_samples(sighting, camera_second)
        self.assertGreater(len(samples), 3)

        reference = samples[0][1]
        offsets = [
            ((azimuth - reference + 180.0) % 360.0) - 180.0 for _, azimuth in samples
        ]
        target_offset = (
            (_azimuth(camera_second, target) - reference + 180.0) % 360.0
        ) - 180.0
        self.assertLessEqual(min(offsets), target_offset)
        self.assertGreaterEqual(max(offsets), target_offset)


class TestSecondShotSuggestions(unittest.TestCase):
    """Suggesting good counterparts for a pending sighting, before it exists."""

    def setUp(self) -> None:
        self.camera_first = QgsPointXY(3.8767, 43.6108)
        # heading north, aiming due east: a clean 90 degree case
        self.sighting = Sighting("picture-a", self.camera_first, 90.0, 0.0)
        self.trajectory_bearing = 0.0

    def test_offset_range_of_a_perpendicular_aim(self) -> None:
        near, far = plausible_offset_range(self.sighting, self.trajectory_bearing)
        self.assertAlmostEqual(near, 5.0, places=6)
        self.assertAlmostEqual(far, 30.0, places=6)

    def test_offset_range_is_undefined_along_the_trajectory(self) -> None:
        aligned = Sighting("picture-a", self.camera_first, 0.0, 0.0)
        self.assertIsNone(plausible_offset_range(aligned, self.trajectory_bearing))

        nearly_aligned = Sighting("picture-a", self.camera_first, 5.0, 0.0)
        self.assertIsNone(
            plausible_offset_range(nearly_aligned, self.trajectory_bearing)
        )

    def test_ranks_a_well_placed_shot_further_along_the_trajectory(self) -> None:
        good = _project(self.camera_first, 20.0, 0.0)
        suggestions = suggest_second_shots(
            self.sighting,
            self.trajectory_bearing,
            [("picture-good", good)],
        )
        self.assertEqual(len(suggestions), 1)
        self.assertEqual(suggestions[0].picture_id, "picture-good")
        self.assertTrue(suggestions[0].is_reliable)

    def test_discards_a_shot_too_close_to_be_a_useful_counterpart(self) -> None:
        close = _project(self.camera_first, 1.0, 0.0)
        suggestions = suggest_second_shots(
            self.sighting,
            self.trajectory_bearing,
            [("picture-close", close)],
        )
        self.assertEqual(suggestions, [])

    def test_discards_a_shot_aligned_with_the_ray(self) -> None:
        # far along the same azimuth as the aim: any target on the ray is
        # seen from directly behind or in front of it, not sideways
        aligned = _project(self.camera_first, 50.0, 90.0)
        suggestions = suggest_second_shots(
            self.sighting,
            self.trajectory_bearing,
            [("picture-aligned", aligned)],
        )
        self.assertEqual(suggestions, [])

    def test_overlapping_shots_give_a_single_marker(self) -> None:
        candidates = [
            ("picture-1", _project(self.camera_first, 20.0, 0.0)),
            ("picture-2", _project(self.camera_first, 21.0, 0.0)),
            ("picture-3", _project(self.camera_first, 20.0, 180.0)),
        ]
        suggestions = suggest_second_shots(
            self.sighting, self.trajectory_bearing, candidates
        )
        self.assertEqual(len(suggestions), 3)
        self.assertEqual(len(spread_suggestions(suggestions, 8)), 2)

    def test_a_flat_picture_must_have_the_object_in_its_frame(self) -> None:
        # the aim goes east: a shot 20 m further north, heading north, has the
        # object behind its right shoulder; one looking back south-east sees it
        ahead = _project(self.camera_first, 20.0, 0.0)
        views = {"picture-ahead": (0.0, 90.0)}
        found = suggest_second_shots(
            self.sighting,
            self.trajectory_bearing,
            [("picture-ahead", ahead)],
            views=views,
        )
        self.assertEqual(found, [])
        views = {"picture-ahead": (135.0, 90.0)}
        found = suggest_second_shots(
            self.sighting,
            self.trajectory_bearing,
            [("picture-ahead", ahead)],
            views=views,
        )
        self.assertEqual([item.picture_id for item in found], ["picture-ahead"])

    def test_a_panorama_shows_the_object_whatever_its_heading(self) -> None:
        ahead = _project(self.camera_first, 20.0, 0.0)
        found = suggest_second_shots(
            self.sighting,
            self.trajectory_bearing,
            [("picture-ahead", ahead)],
            views={"picture-ahead": (0.0, 360.0)},
        )
        self.assertEqual(len(found), 1)

    def test_a_shot_far_up_the_street_is_not_offered(self) -> None:
        # 54 m away, as was offered in Montreuil: the object is hardly seen
        found = suggest_second_shots(
            self.sighting,
            self.trajectory_bearing,
            [("picture-far", _project(self.camera_first, 54.0, 0.0))],
            views={"picture-far": (0.0, 360.0)},
        )
        self.assertEqual(found, [])

    def test_an_aim_above_the_horizon_still_finds_a_view(self) -> None:
        # the ground says nothing: the usual 5 to 30 m are looked at, not 80
        slight = Sighting("picture-a", self.camera_first, 68.5, 0.7)
        found = suggest_second_shots(
            slight,
            90.0,
            [("picture-ahead", _project(self.camera_first, 16.0, 0.0))],
        )
        self.assertEqual([item.picture_id for item in found], ["picture-ahead"])

    def test_excludes_the_pending_picture_itself(self) -> None:
        suggestions = suggest_second_shots(
            self.sighting,
            self.trajectory_bearing,
            [("picture-a", _project(self.camera_first, 20.0, 0.0))],
        )
        self.assertEqual(suggestions, [])


if __name__ == "__main__":
    unittest.main()


class TestFlatPictures(unittest.TestCase):
    """Phone pictures are rectilinear, not equirectangular."""

    WIDTH = 4000
    HEIGHT = 3000
    FIELD_OF_VIEW = 70.0

    def test_a_flat_picture_is_not_treated_as_a_panorama(self) -> None:
        from panoramax2vector.logic.photogrammetry import is_panoramic

        self.assertTrue(is_panoramic(360))
        self.assertFalse(is_panoramic(self.FIELD_OF_VIEW))

    def test_the_edge_of_the_frame_is_exactly_half_the_field_of_view(self) -> None:
        azimuth, _ = pixel_to_angles(
            2.0 * self.WIDTH,
            self.HEIGHT / 2,
            self.WIDTH,
            self.HEIGHT,
            self.FIELD_OF_VIEW,
            0.0,
        )
        self.assertAlmostEqual(azimuth, self.FIELD_OF_VIEW / 2, places=6)

    def test_the_angle_is_not_linear_in_the_pixel(self) -> None:
        """The linear model used for panoramas is wrong away from the centre."""
        position = 1.5 * self.WIDTH + self.WIDTH / 4
        azimuth, _ = pixel_to_angles(
            position,
            self.HEIGHT / 2,
            self.WIDTH,
            self.HEIGHT,
            self.FIELD_OF_VIEW,
            0.0,
        )
        linear = (position - 1.5 * self.WIDTH) * self.FIELD_OF_VIEW / self.WIDTH
        self.assertGreater(abs(azimuth - linear), 1.0)

    def test_round_trip(self) -> None:
        for pano_x, pano_y in (
            (1.5 * self.WIDTH + 700, self.HEIGHT / 2 - 400),
            (1.5 * self.WIDTH - 1200, self.HEIGHT / 2 + 300),
        ):
            azimuth, elevation = pixel_to_angles(
                pano_x,
                pano_y,
                self.WIDTH,
                self.HEIGHT,
                self.FIELD_OF_VIEW,
                47.0,
            )
            back_x = azimuth_to_pano_x(azimuth, self.WIDTH, self.FIELD_OF_VIEW, 47.0)
            back_y = elevation_to_pano_y(
                elevation, self.WIDTH, self.HEIGHT, self.FIELD_OF_VIEW, back_x
            )
            self.assertAlmostEqual(back_x, pano_x, places=6)
            self.assertAlmostEqual(back_y, pano_y, places=6)
