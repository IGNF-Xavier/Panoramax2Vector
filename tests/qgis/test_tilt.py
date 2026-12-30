"""Correction of the camera tilt, in the maths and in the picture widget."""

import math
import unittest

from qgis.PyQt.QtCore import QPoint
from qgis.PyQt.QtGui import QColor, QPixmap
from qgis.PyQt.QtWidgets import QApplication

from panoramax2vector.gui.panoramax_widget import PanoramaxWidget
from panoramax2vector.logic.tilt import camera_to_level, level_to_camera, normalize_tilt


class TestTilt(unittest.TestCase):
    def test_level_camera_changes_nothing(self) -> None:
        self.assertEqual(camera_to_level(30.0, -10.0, 0.0, 0.0), (30.0, -10.0))

    def test_pitched_down_camera_shows_the_horizon_above_the_centre(self) -> None:
        _, elevation = level_to_camera(0.0, 0.0, -5.0, 0.0)
        self.assertAlmostEqual(elevation, 5.0, places=6)
        # behind the camera, the same pitch acts the other way round
        _, elevation = level_to_camera(180.0, 0.0, -5.0, 0.0)
        self.assertAlmostEqual(elevation, -5.0, places=6)

    def test_rolled_right_camera_shows_the_right_horizon_higher(self) -> None:
        _, elevation = level_to_camera(90.0, 0.0, 0.0, 7.0)
        self.assertAlmostEqual(elevation, 7.0, places=6)

    def test_roll_bends_azimuths_away_from_the_horizon(self) -> None:
        azimuth, _ = camera_to_level(0.0, -17.0, 0.0, 7.0)
        self.assertAlmostEqual(
            abs(azimuth),
            math.degrees(
                math.atan(math.sin(math.radians(7.0)) * math.tan(math.radians(17.0)))
            ),
            places=1,
        )

    def test_round_trip(self) -> None:
        for azimuth, elevation in ((10.0, -20.0), (-135.0, 35.0), (90.0, 0.0)):
            seen = level_to_camera(azimuth, elevation, -4.9, 6.9)
            back = camera_to_level(*seen, -4.9, 6.9)
            self.assertAlmostEqual(back[0], azimuth, places=6)
            self.assertAlmostEqual(back[1], elevation, places=6)

    def test_values_published_between_0_and_360(self) -> None:
        pitch, roll = normalize_tilt(348.5, 357.9)
        self.assertAlmostEqual(pitch, -11.5)
        self.assertAlmostEqual(roll, -2.1)

    def test_missing_or_absurd_values_count_as_level(self) -> None:
        self.assertEqual(normalize_tilt(None, "n/a"), (0.0, 0.0))
        self.assertEqual(normalize_tilt(90.0, 180.0), (0.0, 0.0))

    def test_widget_aims_in_the_level_frame(self) -> None:
        if QApplication.instance() is None:
            self.app = QApplication([])
        widget = PanoramaxWidget()
        widget.resize(800, 400)
        pixmap = QPixmap(4096, 2048)
        pixmap.fill()
        widget.setPixmap(pixmap, 360)
        widget.initial_heading = 50.0
        widget.set_tilt(-5.0, 0.0)
        azimuth, elevation = widget.angles_at(
            QPoint(widget.width() // 2, widget.height() // 2)
        )
        self.assertAlmostEqual(azimuth, 50.0, places=1)
        self.assertAlmostEqual(elevation, -5.0, places=1)

    def test_the_distance_guide_is_painted(self) -> None:
        if QApplication.instance() is None:
            self.app = QApplication([])
        widget = PanoramaxWidget()
        widget.resize(800, 400)
        pixmap = QPixmap(4096, 2048)
        pixmap.fill(QColor(0, 0, 0))
        widget.setPixmap(pixmap, 360)
        widget.initial_heading = 0.0
        widget.set_epipolar_samples([(5.0, -8.0), (10.0, 0.0), (30.0, 8.0)])
        for pitch, roll in ((0.0, 0.0), (-4.9, 6.9)):
            widget.set_tilt(pitch, roll)
            image = widget.grab().toImage()
            shade = image.pixelColor(image.width() // 2 + 4, image.height() - 20)
            self.assertGreater(shade.red(), 0, f"no guide with tilt {pitch}/{roll}")
