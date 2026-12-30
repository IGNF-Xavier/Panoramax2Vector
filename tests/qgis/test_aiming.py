"""A click in the picture must produce an aim, even when it drifts a little."""

import unittest

from qgis.PyQt.QtCore import QEvent, QPoint, QPointF, Qt
from qgis.PyQt.QtGui import QMouseEvent, QPixmap
from qgis.PyQt.QtWidgets import QApplication

from panoramax2vector.gui.panoramax_widget import PanoramaxWidget

IMAGE_WIDTH = 4096
IMAGE_HEIGHT = 2048
HEADING = 47.0


class TestAiming(unittest.TestCase):
    """Clicking, panning and the boundary between the two."""

    def setUp(self) -> None:
        if QApplication.instance() is None:
            self.app = QApplication([])
        self.widget = PanoramaxWidget()
        self.widget.resize(800, 400)
        self.widget.show()
        pixmap = QPixmap(IMAGE_WIDTH, IMAGE_HEIGHT)
        pixmap.fill()
        self.widget.setPixmap(pixmap, 360)
        self.widget.initial_heading = HEADING
        self.widget.set_aiming_enabled(True)
        self.aims = []
        self.widget.aimed.connect(lambda az, el: self.aims.append((az, el)))

    def test_a_flat_picture_stays_in_sight_when_turned_slightly_left(self) -> None:
        pixmap = QPixmap(IMAGE_WIDTH, IMAGE_HEIGHT)
        pixmap.fill()
        self.widget.setPixmap(pixmap, 90)
        self.widget.initial_heading = 359.0
        self.widget.center_on_heading(358.0)
        # just left of the middle of the picture, not in the black beside it
        self.assertAlmostEqual(
            self.widget.center.x(), IMAGE_WIDTH * (1.5 - 1.0 / 90), delta=1
        )
        self.widget.center_on_heading(179.0)  # behind: kept on the picture
        self.assertTrue(IMAGE_WIDTH <= self.widget.center.x() <= 2 * IMAGE_WIDTH)

    def _click(self, drift: int) -> None:
        """Press, drift by a few pixels, release."""
        start = QPoint(self.widget.width() // 2, self.widget.height() // 2)
        self.widget.mousePressEvent(
            QMouseEvent(
                QEvent.Type.MouseButtonPress,
                QPointF(start),
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
        )
        for step in range(1, drift + 1):
            self.widget.mouseMoveEvent(
                QMouseEvent(
                    QEvent.Type.MouseMove,
                    QPointF(start.x() + step, start.y()),
                    Qt.MouseButton.NoButton,
                    Qt.MouseButton.LeftButton,
                    Qt.KeyboardModifier.NoModifier,
                )
            )
        self.widget.mouseReleaseEvent(
            QMouseEvent(
                QEvent.Type.MouseButtonRelease,
                QPointF(start.x() + drift, start.y()),
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
            )
        )

    def test_a_steady_click_aims(self) -> None:
        self._click(0)
        self.assertEqual(len(self.aims), 1)
        self.assertAlmostEqual(self.aims[0][0], HEADING, places=6)
        self.assertAlmostEqual(self.aims[0][1], 0.0, places=6)

    def test_a_drifting_click_still_aims_at_the_same_point(self) -> None:
        """Regression: clicks drifting by a few pixels used to be swallowed."""
        for drift in range(0, self.widget.drag_threshold() - 1):
            with self.subTest(drift=drift):
                self.aims.clear()
                self.setUp()
                self._click(drift)
                self.assertEqual(len(self.aims), 1)
                # the aim follows the press position, so it never drifts
                self.assertAlmostEqual(self.aims[0][0], HEADING, places=6)

    def test_a_real_drag_pans_instead_of_aiming(self) -> None:
        self._click(self.widget.drag_threshold() + 20)
        self.assertEqual(self.aims, [])

    def test_no_aim_when_the_mode_is_off(self) -> None:
        self.widget.set_aiming_enabled(False)
        self._click(0)
        self.assertEqual(self.aims, [])


if __name__ == "__main__":
    unittest.main()
