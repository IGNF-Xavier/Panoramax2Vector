"""The latest campaign first, the others at hand, and the way on."""

import unittest
from types import SimpleNamespace

from qgis.core import QgsPointXY
from qgis.testing import start_app

from panoramax2vector.gui.dlg_image_viewer import DlgImageViewer
from panoramax2vector.gui.panoramax_map_tool import PanoramaxMapTool
from panoramax2vector.logic.nearby import ahead, newest, per_campaign

start_app()


def picture(name, latitude, day, sequence="s1", longitude=2.0, **more):
    point = QgsPointXY(longitude, latitude)
    return SimpleNamespace(
        date=f"{day}T10:00:00+00:00",
        author="x",
        camera_model="m",
        previous_geom=more.get("previous"),
        next_geom=more.get("following"),
        get_id=lambda: name,
        get_sequence_id=lambda: sequence,
        get_geom=lambda: point,
        get_next=lambda: more.get("next_id"),
        get_previous=lambda: None,
        get_date=lambda: day,
        get_author=lambda: "x",
    )


BEFORE = QgsPointXY(2.0, 47.99995)
HERE = picture("here", 48.0, "2024-05-01", previous=BEFORE)
OLD = picture("old", 48.00008, "2023-01-01", "s2")
RECENT = picture("recent", 48.00012, "2026-03-12", "s3")
BEHIND = picture("behind", 47.99990, "2026-03-12", "s3")
ASIDE = picture("aside", 48.0, "2026-03-12", "s3", longitude=2.0002)


class TestNearby(unittest.TestCase):
    def test_the_latest_first(self) -> None:
        self.assertEqual(newest([OLD, RECENT, HERE], HERE.get_geom()), RECENT)
        self.assertEqual(newest([BEHIND, RECENT], HERE.get_geom()), BEHIND)
        self.assertIsNone(newest([], HERE.get_geom()))

    def test_one_picture_per_other_campaign(self) -> None:
        found = per_campaign([HERE, OLD, RECENT, BEHIND], HERE)
        self.assertEqual([item.get_id() for item in found], ["behind", "old"])

    def test_the_way_on_is_ahead_and_the_latest(self) -> None:
        self.assertEqual(ahead([BEHIND, ASIDE, OLD, RECENT], HERE, 0.0), RECENT)
        self.assertEqual(ahead([BEHIND, ASIDE, OLD], HERE, 0.0), OLD)
        self.assertIsNone(ahead([BEHIND, ASIDE], HERE, 0.0))


class TestViewer(unittest.TestCase):
    def test_the_row_only_shows_with_a_choice(self) -> None:
        viewer = DlgImageViewer()
        viewer.set_surroundings([("a", "1")], "1")
        self.assertTrue(viewer.around_row.isHidden())
        viewer.set_surroundings([("a", "1"), ("b", "2")], "2")
        self.assertFalse(viewer.around_row.isHidden())
        self.assertEqual(viewer.cbo_dates.currentData(), "2")
        self.assertTrue(viewer.btn_straight.isHidden())


class TestContinuity(unittest.TestCase):
    def tool(self, current):
        shown = []
        tool = SimpleNamespace(
            current_picture=current,
            nearby=[OLD, RECENT, BEHIND],
            compute_bearing=lambda a, b: (
                None if a is None or b is None else 0.0 if b.y() > a.y() else 180.0
            ),
            jump=shown.append,
        )
        tool.travel_bearing = lambda: PanoramaxMapTool.travel_bearing(tool)
        return tool, shown

    def test_the_arrow_goes_on_when_the_sequence_stops(self) -> None:
        tool, shown = self.tool(HERE)
        PanoramaxMapTool.nav_to(tool, DlgImageViewer.Direction.NEXT)
        self.assertEqual(shown, [RECENT])
        self.assertEqual(PanoramaxMapTool.straight_ahead(tool), RECENT)

    def test_a_sequence_going_on_offers_no_other_way(self) -> None:
        following = picture(
            "going",
            48.0,
            "2024-05-01",
            previous=BEFORE,
            following=QgsPointXY(2.0, 48.00005),
            next_id="next",
        )
        tool, _shown = self.tool(following)
        self.assertIsNone(PanoramaxMapTool.straight_ahead(tool))


if __name__ == "__main__":
    unittest.main()
