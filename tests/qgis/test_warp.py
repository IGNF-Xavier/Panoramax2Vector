"""Stretched pictures: the ``camera:warp`` tag."""

import json
import math
import unittest

from panoramax2vector.logic.lens import from_warp_tag

# the SuperView example of StreetCam2Panoramax
SUPERVIEW = {
    "type": "polynomial",
    "width": 1920,
    "height": 1080,
    "x": [[1, 0, 1.2100393], [3, 0, -1.2758402], [5, 0, 1.7751845]],
    "y": [
        [0, 1, 0.9364505],
        [0, 3, 0.4465308],
        [0, 5, -0.7683315],
        [2, 1, -0.3574087],
        [2, 3, 1.1584653],
        [4, 1, 0.3529348],
    ],
    "camera": {
        "projection_type": "fisheye_opencv",
        "width": 1440,
        "height": 1080,
        "focal_x": 0.6,
        "focal_y": 0.6,
        "k1": 0.03,
        "k2": 0.05,
        "k3": -0.05,
        "k4": 0.01,
    },
    "name": "HERO11 SuperView",
}


class TestWarp(unittest.TestCase):
    def setUp(self) -> None:
        self.warp = from_warp_tag(json.dumps(SUPERVIEW))

    def test_a_pixel_follows_the_published_formula(self) -> None:
        u, v = 1500.0, 300.0
        x, y = u / 1920 - 0.5, v / 1080 - 0.5
        straight_x = sum(c * x**i * y**j for i, j, c in SUPERVIEW["x"])
        straight_y = sum(c * x**i * y**j for i, j, c in SUPERVIEW["y"])
        expected = self.warp.camera.ray(
            straight_x * 1440, -straight_y * 1080, 1440, 1080
        )
        # the plugin counts from the centre, y upwards
        seen = self.warp.ray(u - 960, 540 - v, 1920, 1080)
        for one, other in zip(seen, expected):
            self.assertAlmostEqual(one, other)

    def test_a_direction_comes_back_to_its_pixel(self) -> None:
        for dx, dy in ((0, 0), (500, -200), (-900, 500), (950, 530)):
            ray = self.warp.ray(dx, dy, 1920, 1080)
            back = self.warp.pixel(*ray, 1920, 1080)
            self.assertLess(math.hypot(back[0] - dx, back[1] - dy), 0.05)

    def test_only_the_shape_of_the_picture_matters(self) -> None:
        small = self.warp.ray(250, 125, 960, 540)
        large = self.warp.ray(500, 250, 1920, 1080)
        for one, other in zip(small, large):
            self.assertAlmostEqual(one, other)

    def test_what_cannot_be_read_is_ignored(self) -> None:
        for wrong in (
            "",
            "nonsense",
            "[]",
            dict(SUPERVIEW, type="grid"),
            dict(SUPERVIEW, x=[[1, 0]]),
            dict(SUPERVIEW, x=[[99, 0, 1.0]]),
            dict(SUPERVIEW, x=[[1, 0, 0.0]]),
            dict(SUPERVIEW, camera=None),
            dict(SUPERVIEW, width=0),
        ):
            value = wrong if isinstance(wrong, str) else json.dumps(wrong)
            self.assertIsNone(from_warp_tag(value), value[:60])


if __name__ == "__main__":
    unittest.main()
