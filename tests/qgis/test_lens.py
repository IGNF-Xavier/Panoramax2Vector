"""Lens models of flat pictures: OpenSfM cameras, picture tag, import."""

import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from panoramax2vector.logic import lens as lens_module
from panoramax2vector.logic.lens import (
    LENSES_DIR,
    TAG,
    LensError,
    all_lenses,
    from_tag,
    import_lens,
    load_lenses,
    parse_cameras,
    parse_lens,
)
from panoramax2vector.logic.photogrammetry import pixel_to_angles, project
from panoramax2vector.model.picture import _tag_value

WIDTH, HEIGHT = 1920, 1080
HEADING = 47.0

SIZE = {"width": 4000, "height": 2250}
CAMERAS = {
    "brown": {
        **SIZE,
        "projection_type": "brown",
        "focal_x": 0.62,
        "focal_y": 0.62,
        "c_x": 0.004,
        "c_y": -0.003,
        "k1": -0.12,
        "k2": 0.015,
        "p1": 0.001,
        "p2": -0.0008,
    },
    "perspective": {**SIZE, "focal": 0.7, "k1": -0.05, "k2": 0.004},
    "fisheye": {
        **SIZE,
        "projection_type": "fisheye",
        "focal": 0.5,
        "k1": 0.01,
        "k2": -0.002,
    },
}


def hero11():
    (lens,) = load_lenses(LENSES_DIR / "gopro_hero11_16x9_large.json")
    return lens


def every_lens():
    return [hero11()] + parse_cameras(CAMERAS)


class TestLens(unittest.TestCase):
    def setUp(self):
        # what is installed on this computer does not count
        self.streetcam = tempfile.TemporaryDirectory()
        self.addCleanup(self.streetcam.cleanup)
        patched = patch.object(
            lens_module,
            "streetcam_lenses_dir",
            return_value=Path(self.streetcam.name),
        )
        patched.start()
        self.addCleanup(patched.stop)

    def test_the_models_of_streetcam_are_offered(self):
        path = Path(self.streetcam.name) / "cameras.json"
        path.write_text(json.dumps({"from streetcam": CAMERAS["fisheye"]}))
        self.assertIn("from streetcam", [lens.key for lens in all_lenses()])

    def test_the_cameras_of_lensfun_are_read(self):
        lenses = load_lenses(LENSES_DIR / "lensfun_cameras.json")
        self.assertEqual(len(lenses), 6)
        self.assertTrue(
            any(lens.fits("HERO10 Black", 4000, 3000) for lens in lenses)
        )

    def test_a_stretched_field_or_an_old_tag_is_left_aside(self):
        for name in ("GoPro HERO11, champ SuperView", "x, champ HyperView"):
            tag = json.dumps({**CAMERAS["brown"], "name": name})
            self.assertIsNone(from_tag(tag), name)
        old = {"format": "panoramax-lens", "name": "x", "model": "brown"}
        self.assertIsNone(from_tag(json.dumps(old)))

    def test_bundled_lenses_are_usable(self):
        files = list(LENSES_DIR.glob("*.json"))
        self.assertTrue(files)
        for path in files:
            load_lenses(path)

    def test_camera_angles_at_the_edges(self):
        """The corner looks at half the diagonal field the camera announces."""
        lens = hero11()
        corner = lens.ray(WIDTH / 2, HEIGHT / 2, WIDTH, HEIGHT)
        self.assertAlmostEqual(math.degrees(math.acos(corner[2])), 123.6 / 2, delta=0.15)
        side = lens.ray(WIDTH / 2, 0, WIDTH, HEIGHT)
        self.assertAlmostEqual(math.degrees(math.asin(side[0])), 54.7, delta=0.15)

    def test_the_conventions_of_opensfm(self):
        """Lengths count on the largest side, y goes down."""
        lens = parse_lens({"width": 200, "height": 100, "focal": 0.5})
        right = lens.ray(100, 0, 200, 100)
        self.assertAlmostEqual(math.degrees(math.atan2(right[0], right[2])), 45)
        up = lens.ray(0, 100, 200, 100)
        self.assertGreater(up[1], 0)
        # a principal point below the middle: the middle looks upwards
        low = parse_lens(
            {
                "width": 200,
                "height": 100,
                "projection_type": "brown",
                "focal_x": 0.5,
                "focal_y": 0.5,
                "c_y": 0.05,
            }
        )
        self.assertGreater(low.ray(0, 0, 200, 100)[1], 0)

    def test_fits_camera_and_shape(self):
        lens = hero11()
        self.assertTrue(lens.fits("HERO11 Black", 1920, 1080))
        self.assertTrue(lens.fits("GoPro hero11 black", 3840, 2160))
        self.assertFalse(lens.fits("HERO11 Black", 5568, 4872))  # 8:7 photo
        self.assertFalse(lens.fits("HERO9 Black", 1920, 1080))
        self.assertFalse(lens.fits("", 1920, 1080))

    def test_there_and_back(self):
        for lens in every_lens():
            for x, y in ((960, 540), (1500, 200), (100, 900), (1900, 1060)):
                azimuth, elevation = pixel_to_angles(
                    WIDTH + x, y, WIDTH, HEIGHT, 92, HEADING, lens
                )
                back = project(azimuth, elevation, WIDTH, HEIGHT, 92, HEADING, lens)
                self.assertAlmostEqual(
                    back[0], WIDTH + x, delta=0.05, msg=lens.projection
                )
                self.assertAlmostEqual(back[1], y, delta=0.05, msg=lens.projection)

    def test_behind_is_not_shown(self):
        for lens in every_lens():
            self.assertIsNone(
                project(HEADING + 180, 0, WIDTH, HEIGHT, 92, HEADING, lens)
            )

    def test_panorama_ignores_the_lens(self):
        angles = pixel_to_angles(5000, 700, 4096, 2048, 360, HEADING)
        self.assertEqual(
            pixel_to_angles(5000, 700, 4096, 2048, 360, HEADING, hero11()), angles
        )
        back = project(*angles, 4096, 2048, 360, HEADING, hero11())
        self.assertAlmostEqual(back[0], 5000, places=6)

    def test_refused_cameras(self):
        good = CAMERAS["brown"]
        for change in (
            {"projection_type": "spherical"},
            {"focal_x": 0},
            {"focal_x": 500},
            {"focal_x": "0.6"},
            {"width": None},
            {"k1": -3.0},  # folds back before the corner
        ):
            with self.assertRaises(LensError, msg=change):
                parse_lens({**good, **change})
        for content in ({}, [], {"a": 1}):
            with self.assertRaises(LensError, msg=content):
                parse_cameras(content)

    def test_the_tag_of_a_picture(self):
        value = json.dumps({**CAMERAS["brown"], "name": "Sent with the picture"})
        properties = {
            "semantics": [
                {"key": "camera:other", "value": "x"},
                {"key": TAG, "value": value},
            ]
        }
        self.assertEqual(from_tag(_tag_value(properties, TAG)).name, "Sent with the picture")
        self.assertEqual(_tag_value({}, TAG), "")
        self.assertIsNone(from_tag(""))
        self.assertIsNone(from_tag("not json"))
        self.assertIsNone(from_tag('{"projection_type": "brown"}'))

    def test_import_and_user_files_first(self):
        with tempfile.TemporaryDirectory() as folder:
            user = Path(folder) / "lenses"
            with patch.object(lens_module, "user_lenses_dir", return_value=user):
                source = Path(folder) / "cameras.json"
                source.write_text(
                    json.dumps({"v2 mine brown": CAMERAS["brown"]}), encoding="utf-8"
                )
                stored = import_lens(source)
                self.assertEqual(stored.parent, user)
                self.assertIn("v2 mine brown", [lens.key for lens in all_lenses()])
                self.assertEqual(import_lens(source), stored)

                # another camera under the same file name does not erase it
                source.write_text(
                    json.dumps({"other": CAMERAS["fisheye"]}), encoding="utf-8"
                )
                self.assertNotEqual(import_lens(source), stored)
                keys = [lens.key for lens in all_lenses()]
                self.assertIn("v2 mine brown", keys)
                self.assertIn("other", keys)

                # the same key replaces the bundled camera
                mine = {**CAMERAS["brown"], "name": "Mine"}
                source.write_text(json.dumps({hero11().key: mine}), encoding="utf-8")
                import_lens(source)
                names = [lens.name for lens in all_lenses()]
                self.assertIn("Mine", names)
                self.assertNotIn(hero11().name, names)

                source.write_text("{", encoding="utf-8")
                with self.assertRaises(LensError):
                    import_lens(source)
                self.assertEqual(len(list(user.glob("*.json"))), 3)


if __name__ == "__main__":
    unittest.main()
