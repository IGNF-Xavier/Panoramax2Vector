"""Two consecutive pictures side by side, in a panel that may be docked wide."""

import unittest
from types import SimpleNamespace
from unittest.mock import PropertyMock, patch

from qgis.core import QgsPointXY
from qgis.gui import QgsMapCanvas
from qgis.PyQt.QtCore import QEvent, QPoint, QPointF, Qt
from qgis.PyQt.QtGui import QKeyEvent, QPixmap

from panoramax2vector.logic.digitizing import SessionState
from panoramax2vector.service.api_client import Candidates
from panoramax2vector.gui.digitizing_controller import DigitizingController
from panoramax2vector.gui.dlg_digitizing import DlgDigitizing
from panoramax2vector.gui.dlg_image_viewer import DlgImageViewer
from panoramax2vector.gui.dlg_second_view import DlgSecondView
from panoramax2vector.gui.panoramax_widget import PanoramaxWidget
from panoramax2vector.logic.photogrammetry import (
    LocalFrame,
    Sighting,
    expected_direction,
)


def picture(name: str, latitude: float, next_name: str | None):
    """A picture of a sequence heading north."""
    return SimpleNamespace(
        get_id=lambda: name,
        get_sequence_id=lambda: "sequence",
        get_rank_in_sequence=lambda: None,
        get_geom=lambda: QgsPointXY(2.0, latitude),
        get_next=lambda: next_name,
        get_next_geom=lambda: None,
        get_previous_geom=lambda: None,
        get_field_of_view=lambda: 360,
        get_date=lambda: "",
        heading=0.0,
    )


PICTURES = {
    "one": picture("one", 48.0, "two"),
    "two": picture("two", 48.00005, "three"),
    "three": picture("three", 48.0001, None),
}


class TestPairView(unittest.TestCase):
    def setUp(self) -> None:
        self.requests = []
        canvas = QgsMapCanvas()
        self.canvas = canvas
        self.viewer = DlgImageViewer()
        panel = DlgDigitizing()
        second = DlgSecondView()
        self.viewer.embed_digitizing(panel=panel, second_view=second)
        self.map_tool = SimpleNamespace(
            current_picture=PICTURES["one"],
            current_pixmap=QPixmap(2048, 1024),
            compute_bearing=lambda first, second: 0.0,
            heading_of=lambda shown: 0.0,
            request_neighbour=lambda *args: self.requests.append(args),
            api_client=SimpleNamespace(
                base_url="https://example.invalid",
                request_seeing=lambda *args: None,
                request_candidates=lambda *args: None,
            ),
        )
        self.controller = DigitizingController(
            iface=SimpleNamespace(mapCanvas=lambda: canvas),
            viewer=self.viewer,
            panel=panel,
            map_tool=self.map_tool,
            second_view=second,
        )
        panel.chk_pair.setChecked(True)
        self.controller.set_enabled(True)
        self.second = second
        self.addCleanup(self.controller.cleanup)

    def display(self, name: str) -> None:
        self.map_tool.current_picture = PICTURES[name]
        self.viewer.pano_widget.setPixmap(QPixmap(2048, 1024), 360)
        self.controller.on_picture_displayed()

    def deliver(self) -> None:
        picture_id, _, callback = self.requests[-1]
        callback(PICTURES[picture_id], QPixmap(2048, 1024))

    def shown(self):
        return self.second.picture.get_id() if self.second.picture else None

    def test_the_window_slides_along_the_sequence(self) -> None:
        self.display("one")
        self.deliver()
        self.assertEqual(self.shown(), "two")
        self.display("two")
        self.deliver()
        self.assertEqual(self.shown(), "three")
        self.display("three")
        self.assertIsNone(self.shown())
        self.display("one")
        self.deliver()
        self.assertEqual(self.shown(), "two")

    def test_more_crossings_are_offered_for_a_located_point(self) -> None:
        frame = LocalFrame(QgsPointXY(2.0, 48.0))
        asked = []
        self.map_tool.api_client.request_seeing = lambda *args: asked.append(args)
        self.controller.session.start()
        vertex = SimpleNamespace(
            point=frame.to_wgs84(0.0, 10.0),
            sightings=[
                Sighting("a", frame.to_wgs84(0.0, 0.0), 0.0, -5.0),
                Sighting("b", frame.to_wgs84(-10.0, 10.0), 90.0, -5.0),
            ],
        )
        with patch.object(
            type(self.controller.session),
            "refined_vertex",
            new_callable=PropertyMock,
            return_value=vertex,
        ):
            self.controller.session.state = SessionState.AWAIT_REFINE
            self.controller.refresh_suggestions()
            self.controller.refresh_suggestions()
            self.assertEqual(len(asked), 1)  # asked once
            found = Candidates([("c", frame.to_wgs84(5.0, 15.0))])
            asked[0][1](found)
            self.assertEqual(
                [one.picture_id for one in self.controller.suggested], ["c"]
            )
            self.assertFalse(self.controller.panel.btn_suggested.isHidden())
            self.controller.session.state = SessionState.IDLE

    def test_an_annotated_crossing_is_shown_then_the_next(self) -> None:
        asked, opened = [], []
        self.map_tool.api_client.request_crossings = lambda *args: asked.append(args)
        self.map_tool.open_picture = lambda *args: opened.append(args)
        self.display("one")
        self.map_tool.current_picture.sequence_id = "sequence"
        self.controller.panel.crossingRequested.emit()

        def crossing(name: str, lat: float) -> SimpleNamespace:
            return SimpleNamespace(
                get_id=lambda: name,
                get_geom=lambda: QgsPointXY(2.0, lat),
                properties={},
                sensor=None,
                field_of_view=360,
                heading=0.0,
            )

        here = self.map_tool.current_picture.get_geom().y()
        asked[0][1]([crossing("far", here + 0.01), crossing("near", here + 0.001)])
        for _ in range(2):
            self.controller.panel.crossingRequested.emit()
        self.assertEqual(len(asked), 1)
        self.assertEqual([one[0] for one in opened], ["near", "far", "near"])

    def test_a_late_answer_is_ignored(self) -> None:
        self.display("one")
        late = self.requests[-1]
        self.display("two")
        late[2](PICTURES["two"], QPixmap(2048, 1024))
        self.assertIsNone(self.shown())

    def test_a_pinned_picture_stays_until_unpinned(self) -> None:
        self.display("one")
        self.deliver()
        self.controller.pin_current_picture()
        self.display("three")
        self.assertEqual(self.shown(), "one")
        self.controller.unpin()
        self.assertIsNone(self.shown())

    def test_unchecking_hides_the_second_view(self) -> None:
        self.display("one")
        self.deliver()
        self.controller.panel.chk_pair.setChecked(False)
        self.assertIsNone(self.shown())
        self.assertFalse(self.second.isVisibleTo(self.viewer))
        self.controller.panel.chk_pair.setChecked(True)

    def test_docked_under_the_map_the_panel_spreads_in_width(self) -> None:
        self.viewer.apply_dock_area(Qt.DockWidgetArea.BottomDockWidgetArea)
        self.assertEqual(
            self.viewer.main_splitter.orientation(), Qt.Orientation.Horizontal
        )
        self.viewer.apply_dock_area(Qt.DockWidgetArea.RightDockWidgetArea)
        self.assertEqual(
            self.viewer.main_splitter.orientation(), Qt.Orientation.Vertical
        )


class TestExpectedDirection(unittest.TestCase):
    def test_a_ground_object_is_looked_for_where_it_lies(self) -> None:
        origin = QgsPointXY(2.0, 48.0)
        # due east, 2 m below the camera at about 5.5 m
        aim = Sighting("one", origin, 90.0, -20.0)
        azimuth, elevation = expected_direction(aim, QgsPointXY(2.0, 48.00005), 2.0)
        self.assertGreater(azimuth, 90.0)
        self.assertLess(azimuth, 180.0)
        self.assertLess(elevation, 0.0)

    def test_above_the_horizon_only_the_azimuth_is_guessed(self) -> None:
        aim = Sighting("one", QgsPointXY(2.0, 48.0), 90.0, 5.0)
        _, elevation = expected_direction(aim, QgsPointXY(2.0, 48.00005), 2.0)
        self.assertIsNone(elevation)


class TestViewsFollowTheWork(unittest.TestCase):
    def test_a_view_turns_to_the_aim_it_holds(self) -> None:
        widget = PanoramaxWidget()
        widget.resize(400, 300)
        widget.setPixmap(QPixmap(4096, 2048), 360)
        widget.initial_heading = 0.0
        widget.center_on_direction(135.0, -25.0)
        azimuth, elevation = widget.angles_at(
            QPoint(widget.width() // 2, widget.height() // 2)
        )
        self.assertAlmostEqual(azimuth, 135.0, delta=0.5)
        self.assertAlmostEqual(elevation, -25.0, delta=0.5)


class TestZoomAndKeys(unittest.TestCase):
    def widget(self) -> PanoramaxWidget:
        widget = PanoramaxWidget()
        widget.resize(400, 300)
        widget.setPixmap(QPixmap(4096, 2048), 360)
        return widget

    def test_the_wheel_keeps_the_aimed_point_under_the_cursor(self) -> None:
        widget = self.widget()
        anchor = QPointF(300.0, 200.0)
        before = widget.angles_at(anchor.toPoint())
        for factor in (2.0, 0.5, 1.5):
            widget.zoom_by(factor, anchor)
            after = widget.angles_at(anchor.toPoint())
            self.assertAlmostEqual(after[0], before[0], delta=0.6)
            self.assertAlmostEqual(after[1], before[1], delta=0.6)

    def test_a_view_opens_wide_and_stays_inside_one_picture(self) -> None:
        widget = self.widget()
        field = widget.sourceRect.width() / 4096 * 360
        self.assertAlmostEqual(field, 70.0, delta=1.0)
        widget.zoom_by(0.01)
        self.assertLessEqual(widget.sourceRect.width(), 4096)
        self.assertLessEqual(widget.sourceRect.height(), 2048)
        widget.zoom_by(1000.0)
        self.assertGreaterEqual(widget.zoom, 2.9)
        self.assertLessEqual(widget.zoom, 3.0)

    def assert_filled(self, widget) -> None:
        """A flat picture is the middle third of what is drawn: nothing beside."""
        width, height = widget.source.width(), widget.source.height()
        shown = widget.sourceRect
        self.assertGreaterEqual(shown.left(), width)
        self.assertLessEqual(shown.left() + shown.width(), 2 * width)
        self.assertGreaterEqual(shown.top(), 0)
        self.assertLessEqual(shown.top() + shown.height(), height)

    def test_a_flat_picture_turned_to_its_edge_leaves_no_band(self) -> None:
        for width, height in ((4000, 3000), (1920, 1080), (641, 481)):
            widget = PanoramaxWidget()
            widget.resize(400, 300)
            widget.setPixmap(QPixmap(width, height), 90)
            for azimuth, elevation in ((44.0, -30.0), (316.0, 30.0), (20.0, None)):
                widget.center_on_direction(azimuth, elevation)
                self.assert_filled(widget)
            for heading in (44.0, 316.0, 180.0):
                widget.center_on_heading(heading)
                self.assert_filled(widget)
            widget.zoom_by(0.01)
            self.assert_filled(widget)
            widget.zoom_by(4.0)
            widget.moveCenter(10000, 10000)
            self.assert_filled(widget)
            widget.resize(900, 300)
            widget._apply_zoom()
            self.assert_filled(widget)

    def test_a_drag_back_from_the_edge_answers_at_once(self) -> None:
        widget = PanoramaxWidget()
        widget.resize(400, 300)
        widget.setPixmap(QPixmap(4000, 3000), 90)
        widget.center_on_direction(44.0, None)
        at_edge = widget.sourceRect.left()
        widget.moveCenter(-50, 0)
        self.assertEqual(widget.sourceRect.left(), at_edge - 50)

    def test_keys_become_commands(self) -> None:
        widget = self.widget()
        received = []
        widget.command.connect(received.append)
        for key in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Escape):
            widget.keyPressEvent(
                QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier)
            )
        self.assertEqual(received, ["previous", "next", "cancel"])
