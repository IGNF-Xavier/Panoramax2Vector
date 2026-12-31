"""The guided position fix: the route of a sequence, its milestones, its landmarks."""

import unittest
from types import SimpleNamespace

from qgis.core import QgsCoordinateReferenceSystem, QgsGeometry, QgsPointXY

from panoramax2vector.logic import calibration_tags, position_fix, shift_math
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
                author="somebody",
                camera_model="Max",
            )
        )
        place = shift_math.direct(place, SPACING, 0.0)
    return found


@only_own
class TestGuidedFix(test_position_fix.TestFixJourney):
    def setUp(self) -> None:
        super().setUp()
        # dated as the pictures of a server are, so that all make one campaign
        for second, shot in ((0, test_journey.ONE), (5, test_journey.TWO)):
            shot.date = f"2024-09-18T10:00:0{second}Z"
            self.addCleanup(delattr, shot, "date")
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

    def states(self) -> list:
        return [
            "cale" if one.done else "passe" if one.passed else "a_faire"
            for one in self.fix._milestones
        ]

    def publish(self, *true_shifts) -> None:
        """Give the pictures the tags of landmarks, on those of these places."""
        marks = []
        for number, (index, east) in enumerate(true_shifts, 1):
            picture = self.pictures[index]
            here = (picture.get_geom().x(), picture.get_geom().y())
            marks.append(
                calibration_tags.Landmark(
                    f"r{number}",
                    here,
                    shift_math.direct(here, east, 90.0),
                    f"img_{index:06d}.jpg",
                    picture.date,
                    "Orthophoto",
                    "",
                    (0.25, 0.75),
                )
            )
        for picture in self.pictures:
            picture.calibration = SimpleNamespace(
                landmarks=marks, shift=None, skipped=False, height=None
            )

    def rows(self) -> list:
        table = self.route.table
        return [
            [table.topLevelItem(row).text(column) for column in range(3)]
            for row in range(table.topLevelItemCount())
        ]

    def test_the_route_of_the_sequence_and_its_milestones(self) -> None:
        self.captured()
        self.fix.start()
        self.wait()
        self.assertIn(f"{LENGTH} m", self.route.lbl_covered.text())
        self.assertGreaterEqual(len(self.rows()), 3)
        self.assertEqual(len(self.rows()), len(self.route.bar.stops))
        self.assertEqual(self.states(), ["a_faire"] * len(self.rows()))
        self.assertEqual([row[0] for row in self.rows()][:3], ["1", "2", "3"])
        self.assertIsNotNone(self.fix._drawn)
        self.assertEqual(len(self.fix._drawn.milestones), len(self.rows()))
        self.assertIsNotNone(self.fix._drawn.ring)

    def test_a_line_the_bar_and_the_map_lead_to_a_milestone(self) -> None:
        self.fix.start()
        self.wait()
        self.route.stopRequested.emit(2, "")
        self.assertEqual(self.fix.stop_index, 2)
        self.assertEqual(self.opened[-1], self.fix._milestones[2].step.shot.id)
        self.route.bar.stopClicked.emit(1)
        self.assertEqual(self.fix.stop_index, 1)
        shot = self.fix._milestones[3].step.shot
        where = self.on_canvas(QgsPointXY(shot.lon, shot.lat))
        self.assertTrue(self.fix.clicked(where))
        self.assertEqual(self.fix.stop_index, 3)
        away = QgsPointXY(where.x() + 5000, where.y())
        self.assertFalse(self.fix.clicked(away))  # a picture is opened there
        self.assertEqual(self.controller.map_tool.hit, self.fix.clicked)
        self.fix.stop()
        self.assertNotEqual(self.controller.map_tool.hit, self.fix.clicked)

    def test_a_milestone_is_skipped_then_taken_back(self) -> None:
        self.fix.start()
        self.wait()
        self.route.stopRequested.emit(1, "")
        self.route.btn_skip.click()
        self.assertEqual(self.states()[1], "passe")
        self.assertIn("2", self.rows()[1][0])
        self.assertEqual(self.fix.stop_index, 2)  # on to the next one
        self.route.stopRequested.emit(1, "")
        self.route.btn_skip.click()
        self.assertEqual(self.states()[1], "a_faire")

    def test_the_next_one_to_do(self) -> None:
        self.fix.start()
        self.wait()
        self.assertTrue(self.route.btn_next.isEnabled())
        number = self.route.btn_next.text().split()[-1]
        self.route.btn_next.click()
        self.assertEqual(str(self.fix.stop_index + 1), number)

    def test_the_published_landmarks_are_the_list_to_start_from(self) -> None:
        self.publish((0, 3.0), (22, 3.0))
        self.fix.start()
        self.wait()
        listed = self.fix.listed(self.context)
        self.assertEqual([mark.id for mark in listed], ["r1", "r2"])
        self.assertEqual(self.marks(), [])  # nothing of one's own yet
        self.assertTrue(any("r1" in row[2] for row in self.rows()))
        self.assertEqual(len(self.fix._drawn.marks), 2)
        seen, _current = self.fix.sights("one")
        self.assertEqual(seen, [(0.25, 0.75, "r1")])
        # removing one makes a list of one's own, which replaces the tags
        self.route.stopRequested.emit(0, "r1")
        self.assertEqual(self.route.selected(), "r1")
        self.route.btn_remove.click()
        self.wait()
        self.assertEqual([mark.id for mark in self.marks()], ["r2"])

    def test_a_landmark_adds_to_the_published_ones(self) -> None:
        self.publish((40, 3.0))
        self.captured()
        self.fix.start()
        self.wait()
        self.set_landmark()
        self.assertEqual(sorted(mark.id for mark in self.marks()), ["r1", "r2"])

    def test_a_landmark_is_listed_drawn_and_removed(self) -> None:
        self.captured()
        self.fix.start()
        self.set_landmark()
        name = self.marks()[0].id
        self.assertEqual(self.fix.mark, name)
        self.assertEqual(self.route.selected(), name)
        self.assertTrue(any(name in row[2] for row in self.rows()))
        true, computed, label = self.fix._drawn.marks[0]
        self.assertEqual(label, name)
        self.assertGreater(true.distance(computed), 1.0)
        self.route.btn_remove.click()
        self.wait()
        self.assertEqual(self.marks(), [])
        self.assertEqual(self.fix._drawn.marks, [])

    def test_the_cross_of_the_aim_waits_for_the_map(self) -> None:
        self.captured()
        self.fix.start()
        self.aim_at_a_mark()
        self.assertTrue(self.route.btn_point.isVisibleTo(self.panel))
        self.assertTrue(self.panel.lbl_fix_step.text())
        self.controller.map_tool.pick = None  # another tool taken meanwhile
        self.route.btn_point.click()
        self.assertEqual(self.controller.map_tool.pick, self.fix.point)
        self.controller.map_tool.pick(self.on_canvas(self.fix.measured[1]))
        self.assertFalse(self.route.btn_point.isVisibleTo(self.panel))
        self.wait()

    def test_one_picture_needs_a_camera_height(self) -> None:
        self.fix.start()
        self.wait()
        self.controller.height_source = "default"
        self.controller.handle_aim(70.0, -16.0, test_journey.ONE)
        self.assertIsNone(self.fix.measured)
        self.assertIn("height", self.panel.lbl_fix_result.text().lower())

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
        self.fix.delete(self.marks()[0].id)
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
