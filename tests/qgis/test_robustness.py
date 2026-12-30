"""What an operator may do at the wrong moment: nothing must break."""

import tempfile
import time
import unittest
from pathlib import Path


from qgis.core import (
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsFeature,
    QgsProcessingException,
    QgsProcessingUtils,
    QgsProject,
    QgsRectangle,
    QgsVectorLayer,
)
from qgis.PyQt.QtWidgets import QApplication, QPushButton, QWidget
from qgis.testing import start_app

from panoramax2vector.gui.wdg_actions import ActionBar
from panoramax2vector.logic import shapes
from panoramax2vector.logic.digitizing import SessionState
from panoramax2vector.processing.runner import run_algorithm, start_algorithm
from tests.qgis import test_journey

start_app()


class TestRobustness(unittest.TestCase):
    setUpClass = classmethod(test_journey.TestJourney.setUpClass.__func__)
    setUp = test_journey.TestJourney.setUp
    wait = test_journey.TestJourney.wait
    memory_layer = test_journey.TestJourney.memory_layer
    start = test_journey.TestJourney.start
    point = test_journey.TestJourney.point

    def line(self) -> QgsVectorLayer:
        self.panel.show_tab("capture")
        layer = self.memory_layer("LineString")
        self.start(layer)
        return layer

    def two_points(self) -> None:
        self.point()
        self.wait()
        self.point(5.0)
        self.wait()

    def test_the_target_layer_is_removed_before_finishing(self) -> None:
        layer = self.line()
        self.two_points()
        QgsProject.instance().removeMapLayer(layer.id())
        self.controller.finish_feature()
        self.panel.btn_cancel.click()
        self.wait()

    def test_the_layer_is_removed_while_an_aim_waits(self) -> None:
        layer = self.line()
        self.controller.handle_aim(70.0, -16.0, test_journey.ONE)
        self.wait()
        QgsProject.instance().removeMapLayer(layer.id())
        self.controller.handle_aim(110.0, -16.0, test_journey.TWO)
        self.wait()
        self.controller.finish_feature()

    def test_the_project_is_cleared_with_a_form_open(self) -> None:
        self.panel.chk_autosave.setChecked(False)
        layer = self.line()
        layer.editFormConfig()
        self.two_points()
        self.controller.finish_feature()
        QgsProject.instance().clear()
        QApplication.processEvents()
        self.assertIsNone(self.controller.form)
        self.controller.save_form()
        self.controller.refresh()

    def test_saving_twice_adds_one_object(self) -> None:
        layer = self.line()
        self.two_points()
        self.controller.finish_feature()
        self.controller.save_form()
        self.controller.save_form()
        self.assertEqual(layer.featureCount(), 1)

    def test_finishing_twice_adds_one_object(self) -> None:
        layer = self.line()
        self.two_points()
        self.controller.finish_feature()
        self.controller.finish_feature()
        self.wait()
        self.controller.save_form()
        self.assertEqual(layer.featureCount(), 1)

    def test_the_capture_is_left_while_the_ground_is_read(self) -> None:
        self.line()
        self.two_points()
        self.controller.cleanup()
        for _ in range(50):
            QApplication.processEvents()

    def test_a_shape_asked_after_the_layer_left(self) -> None:
        self.panel.show_tab("capture")
        layer = self.memory_layer("Polygon")
        self.start(layer)
        self.two_points()
        self.point(10.0)
        self.wait()
        QgsProject.instance().removeMapLayer(layer.id())
        self.controller.close_shape(shapes.RECTANGLE)
        self.wait()

    def test_the_same_picture_twice_is_refused(self) -> None:
        self.line()
        self.controller.handle_aim(70.0, -16.0, test_journey.ONE)
        self.wait()
        self.controller.handle_aim(75.0, -16.0, test_journey.ONE)
        self.wait()
        self.assertEqual(self.controller.session.state, SessionState.AWAIT_SECOND)

    def test_aims_which_never_cross_are_refused(self) -> None:
        self.line()
        self.controller.handle_aim(270.0, -16.0, test_journey.ONE)
        self.wait()
        self.controller.handle_aim(90.0, -16.0, test_journey.TWO)
        self.wait()
        self.assertEqual(len(self.controller.session.vertices), 0)

    def test_a_view_of_the_world_gives_no_coordinate_system(self) -> None:
        self.controller.map_tool.current_picture = None
        QgsProject.instance().setCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
        self.canvas.setDestinationCrs(QgsProject.instance().crs())
        self.canvas.setExtent(QgsRectangle(-2e7, -1e7, 2e7, 1e7))
        self.assertFalse(self.controller.capture_crs().isValid())
        before = len(QgsProject.instance().mapLayers())
        self.assertEqual(self.controller.create_model("unused.gpkg"), [])
        self.assertEqual(len(QgsProject.instance().mapLayers()), before)
        self.canvas.setExtent(QgsRectangle(269000, 6250000, 271000, 6252000))
        self.assertEqual(self.controller.capture_crs().authid(), "EPSG:2154")

    def test_a_survey_started_nowhere_waits_for_a_place(self) -> None:
        project = QgsProject.instance()
        project.clear()
        project.setCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
        self.canvas.setDestinationCrs(project.crs())
        self.canvas.setExtent(QgsRectangle(-2e7, -1e7, 2e7, 1e7))
        self.controller.map_tool.current_picture = None
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            self.controller.set_survey_file(Path(folder) / "releve.gpkg")
            self.assertTrue(self.controller.apply_survey(["mobilier"], {}))
            self.assertEqual(self.controller.capture_layers(), [])
            # the first picture, or a view of the street, says where
            self.canvas.setExtent(QgsRectangle(269000, 6250000, 271000, 6252000))
            self.canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:2154"))
            self.controller.on_picture_displayed()
            layers = self.controller.capture_layers()
            self.assertTrue(layers)
            self.assertEqual({layer.crs().authid() for layer in layers}, {"EPSG:2154"})
            project.clear()

    def test_algorithms_refuse_what_they_cannot_read(self) -> None:
        points = QgsVectorLayer("Point?crs=EPSG:2154", "points", "memory")
        kept = QgsVectorLayer(
            "Point?crs=EPSG:2154&field=campagne:string", "kept", "memory"
        )
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            broken = Path(folder) / "broken.gpkg"
            broken.write_text("not a database", encoding="utf-8")
            cases = (
                ("complete_surfaces", {"INPUT": points, "SHAPE": 0}),
                (
                    "apply_position_fix",
                    {"INPUT": kept, "CAMPAIGN": "x", "LANDMARKS": "{oops"},
                ),
                ("check_position_fix", {"LANDMARKS": "{oops"}),
                ("check_position_fix", {"CAMPAIGNS": str(broken), "CAMPAIGN": "x"}),
            )
            for name, parameters in cases:
                parameters["OUTPUT"] = "TEMPORARY_OUTPUT"
                with self.subTest(name=name, parameters=str(parameters)):
                    with self.assertRaises(QgsProcessingException) as raised:
                        run_algorithm(name, parameters)
                    self.assertNotIn("Traceback", str(raised.exception))

    def test_an_object_without_a_place_keeps_no_altitude(self) -> None:
        points = QgsVectorLayer("Point?crs=EPSG:2154", "points", "memory")
        points.dataProvider().addFeature(QgsFeature(points.fields()))
        results, context = run_algorithm(
            "terrain_altitude", {"INPUT": points, "OUTPUT": "TEMPORARY_OUTPUT"}
        )
        output = QgsProcessingUtils.mapLayerFromString(results["OUTPUT"], context)
        self.assertEqual(output.featureCount(), 1)

    def test_extreme_aims_break_nothing(self) -> None:
        self.line()
        for azimuth, elevation in ((0.0, 90.0), (359.999, -90.0), (720.0, 0.0)):
            self.controller.handle_aim(azimuth, elevation, test_journey.ONE)
            self.wait()
            self.controller.handle_aim(azimuth, elevation, test_journey.TWO)
            self.wait()

    def test_a_longer_label_moves_to_a_second_line(self) -> None:
        host = QWidget()  # the panel: its width is given, not taken
        bar = ActionBar(host)
        buttons = [QPushButton(text) for text in ("Drop", "Undo", "View", "Here")]
        for button in buttons:
            bar.add(button)
        # room for the four of them in one line, and some to spare
        width = sum(button.sizeHint().width() for button in buttons) + 280
        host.setFixedSize(width, 120)
        bar.setGeometry(0, 0, width, 100)
        host.show()
        QApplication.processEvents()
        buttons[3].setText("Seen on this picture only")
        for _ in range(5):
            QApplication.processEvents()
        for button in buttons:
            self.assertGreaterEqual(button.width(), button.sizeHint().width())
        host.close()

    def test_a_failed_background_run_says_why_in_the_plugin_log(self) -> None:
        said, done = [], []

        def hear(message, tag, level) -> None:
            if tag == "Panoramax2Vector":
                said.append(message)

        log = QgsApplication.messageLog()
        log.messageReceived.connect(hear)
        self.addCleanup(log.messageReceived.disconnect, hear)
        start_algorithm(
            "detect_objects",
            {
                "EXTENT": "2.425,2.427,48.854,48.855 [EPSG:4326]",
                "INSTANCE": "http://127.0.0.1:9",  # nothing listens there
                "CAMPAIGNS": "",
                "OUTPUT": "TEMPORARY_OUTPUT",
            },
            lambda succeeded, results, context: done.append(succeeded),
        )
        limit = time.monotonic() + 60
        while not done and time.monotonic() < limit:
            QApplication.processEvents()
            time.sleep(0.05)
        for _ in range(5):
            QApplication.processEvents()
        self.assertEqual(done, [False])
        self.assertIn("API request error", " ".join(said))

    def test_one_measure_claims_no_accuracy(self) -> None:
        self.controller.calibrating = []
        self.controller.measures_heights = [2.01]
        self.controller.measures_references = [None]
        self.controller.show_calibration()
        self.assertNotIn("±", self.panel.lbl_measures.text())
        self.controller.measures_heights = [2.01, 2.07]
        self.controller.measures_references = [None, None]
        self.controller.show_calibration()
        self.assertIn("±", self.panel.lbl_measures.text())

    def test_a_read_only_layer_takes_nothing(self) -> None:
        self.panel.show_tab("capture")
        layer = self.memory_layer("LineString")
        layer.setReadOnly(True)
        self.start(layer)
        self.two_points()
        self.controller.finish_feature()
        self.controller.save_form()
        self.assertEqual(layer.featureCount(), 0)


if __name__ == "__main__":
    unittest.main()
