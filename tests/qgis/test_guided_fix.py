"""The guided position fix: the route of a sequence, its milestones, its landmarks."""

import unittest
from types import SimpleNamespace

from qgis.core import QgsCoordinateReferenceSystem, QgsGeometry, QgsPointXY

from panoramax2vector.logic import position_fix, shift_math
from panoramax2vector.logic.calibration import context_from_picture
from tests.qgis import test_journey, test_position_fix
from tests.qgis.test_campaign_tab import only_own

#: length of the street, meters, and the distance between two pictures
LENGTH, SPACING = 640, 8


def street() -> list:
    """The pictures of a sequence going north from the first one of the journey."""
    found, place = [], (2.0, 48.0)
    for index in range(LENGTH // SPACING + 1):
        name = "one" if index == 0 else f"p{index}"
        found.append(
            SimpleNamespace(
                get_id=lambda name=name: name,
                get_geom=lambda place=place: QgsPointXY(*place),
                date=f"2024-09-18T10:{index * 5 // 60:02d}:{index * 5 % 60:02d}Z",
            )
        )
        place = shift_math.direct(place, SPACING, 0.0)
    return found


@only_own
class TestGuidedFix(test_position_fix.TestFixJourney):
    def setUp(self) -> None:
        super().setUp()
        self.canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:2154"))
        self.pictures, self.opened = street(), []
        map_tool = self.controller.map_tool
        map_tool.api_client.request_items = lambda sequence, done: done(self.pictures)
        map_tool.open_picture = self.opened.append
        self.fix = self.controller.fix
        self.route = self.panel.route
        self.context = context_from_picture(test_journey.ONE)

    def set_landmark(self, east: float = 1.5, north: float = -0.5) -> None:
        """Aim at a mark from the two pictures, then click where it really is."""
        self.aim_at_a_mark()
        computed = self.fix.measured[1]
        true = position_fix.moved(computed, (east, north))
        self.controller.map_tool.pick(self.on_canvas(true))
        self.wait()

    def marks(self) -> list:
        return self.fix.landmarks(self.context)

    def place(self, layer) -> QgsPointXY:
        return QgsPointXY(next(layer.getFeatures()).geometry().asPoint())

    def test_the_route_of_the_sequence_and_its_milestones(self) -> None:
        self.captured()
        self.fix.start()
        self.wait()
        self.assertIn(str(LENGTH), self.route.lbl_route.text())
        self.assertIn(str(len(self.pictures)), self.route.lbl_route.text())
        self.assertGreaterEqual(self.route.list_milestones.count(), 3)
        self.assertIsNotNone(self.fix._drawn)
        # the button leads to the picture of the milestone
        last = self.route.list_milestones.count() - 1
        self.route.list_milestones.setCurrentRow(last)  # away from this picture
        number = self.route.milestone()
        self.fix.go_to_milestone(number)
        self.assertEqual(len(self.opened), 1)
        self.assertIn(self.opened[0], [one.get_id() for one in self.pictures])

    def test_a_landmark_is_listed_disabled_and_deleted(self) -> None:
        self.captured()
        self.fix.start()
        self.set_landmark()
        self.assertEqual(self.route.list_marks.count(), 1)
        name = self.marks()[0].id
        self.fix.toggle(name)
        self.wait()
        self.assertFalse(self.marks()[0].active)
        self.fix.toggle(name)
        self.wait()
        self.assertTrue(self.marks()[0].active)
        self.fix.delete(name)
        self.wait()
        self.assertEqual(self.marks(), [])
        self.assertEqual(self.route.list_marks.count(), 0)

    def test_pointing_again_replaces_the_landmark(self) -> None:
        self.captured()
        self.fix.start()
        self.set_landmark()
        first = self.marks()[0]
        self.fix.repoint(first.id)
        self.assertIn(first.id, self.fix.hint())
        self.set_landmark(3.0, 0.0)
        marks = self.marks()
        self.assertEqual([mark.id for mark in marks], [first.id])
        self.assertNotAlmostEqual(marks[0].true[0], first.true[0], 6)
        self.assertEqual(self.fix.replacing, "")

    def test_the_recompute_is_seen_before_it_is_applied(self) -> None:
        layer = self.captured()
        before = self.place(layer)
        self.fix.start()
        self.set_landmark()
        self.route.btn_preview.setChecked(True)
        self.assertEqual(len(self.fix._drawn.preview), 1)
        self.assertAlmostEqual(self.place(layer).distance(before), 0.0, 3)

    def test_applied_twice_then_removed_gives_the_exact_geometry(self) -> None:
        layer = self.captured()
        before = self.place(layer)
        self.fix.start()
        self.set_landmark()
        self.apply()
        once = self.place(layer)
        self.assertGreater(once.distance(before), 1.0)
        self.apply()
        self.assertAlmostEqual(self.place(layer).distance(once), 0.0, 6)
        self.fix.remove()
        self.wait()
        self.apply()
        self.assertAlmostEqual(self.place(layer).distance(before), 0.0, 3)

    def test_a_geometry_retouched_by_hand_is_left_as_it_is(self) -> None:
        layer = self.captured()
        feature = next(layer.getFeatures())
        point = self.place(layer)
        hand = QgsPointXY(point.x() + 0.8, point.y())
        self.assertTrue(layer.isEditable() or layer.startEditing())
        self.assertTrue(
            layer.changeGeometry(feature.id(), QgsGeometry.fromPointXY(hand))
        )
        self.assertTrue(layer.commitChanges())
        self.fix.start()
        self.set_landmark()
        self.assertEqual(self.fix.edited_count, 1)
        self.assertEqual(self.fix.movable_count, 0)
        self.assertAlmostEqual(self.place(layer).distance(hand), 0.0, 6)


if __name__ == "__main__":
    unittest.main()
