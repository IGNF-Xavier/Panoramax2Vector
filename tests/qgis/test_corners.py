"""A surface of which a corner is seen once, and another not at all."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsField,
    QgsGeometry,
    QgsPointXY,
    QgsProcessingContext,
    QgsProcessingFeedback,
    QgsVectorLayer,
    QgsVectorLayerUtils,
)
from qgis.testing import start_app

from panoramax2vector.logic import shapes
from panoramax2vector.logic.data_model import DataModel, ModelLayer
from panoramax2vector.logic.digitizing import SessionState
from panoramax2vector.logic.field_types import STRING
from panoramax2vector.logic.model_layers import create_layers, ensure_capture_fields
from panoramax2vector.processing.locate_from_aims import LocateFromAimsAlgorithm
from panoramax2vector.processing.recompute_from_aims import RecomputeFromAimsAlgorithm
from tests.qgis import test_by_sight, test_journey

start_app()

#: three corners going round, east of the two shots
CORNERS = ((2.00006, 48.0), (2.00012, 48.0), (2.000125, 48.00004))


class TestShapes(unittest.TestCase):
    def test_a_rectangle_keeps_the_first_side(self) -> None:
        third, fourth = shapes.fourth_corner(
            (0.0, 0.0), (4.0, 0.0), (4.5, 3.0), shapes.RECTANGLE
        )
        self.assertEqual(third, (4.0, 3.0))  # moved to the right angle
        self.assertEqual(fourth, (0.0, 3.0))

    def test_a_parallelogram_keeps_the_three_corners(self) -> None:
        third, fourth = shapes.fourth_corner(
            (0.0, 0.0), (4.0, 0.0), (5.0, 3.0), shapes.PARALLELOGRAM
        )
        self.assertEqual(third, (5.0, 3.0))
        self.assertEqual(fourth, (1.0, 3.0))

    def test_corners_on_a_line_make_nothing(self) -> None:
        for shape in shapes.SHAPES:
            with self.assertRaises(ValueError):
                shapes.fourth_corner((0.0, 0.0), (4.0, 0.0), (8.0, 0.0), shape)


class TestCorners(unittest.TestCase):
    setUpClass = classmethod(test_journey.TestJourney.setUpClass.__func__)
    setUp = test_journey.TestJourney.setUp
    wait = test_journey.TestJourney.wait
    memory_layer = test_journey.TestJourney.memory_layer
    aim_at = test_by_sight.TestBySight.aim_at

    def surface(self) -> QgsVectorLayer:
        layer = self.memory_layer("Polygon")
        layer.dataProvider().addAttributes(
            [QgsField("methode", STRING), QgsField("visees", STRING)]
        )
        layer.updateFields()
        self.panel.show_tab("capture")  # past the choice of what is surveyed
        self.panel.cbo_layer.setLayer(layer)
        self.controller.start_feature()
        return layer

    def corner(self, rank: int) -> None:
        for shot in (test_journey.ONE, test_journey.TWO):
            self.aim_at(shot, *CORNERS[rank])
        self.wait()

    def three_corners(self) -> None:
        for rank in range(3):
            self.corner(rank)

    def closed(self, layer) -> list:
        self.wait()
        self.assertEqual(layer.featureCount(), 1)
        ring = next(layer.getFeatures()).geometry().asPolygon()[0]
        self.assertEqual(len(ring), 5)
        return ring[:4]

    def test_a_corner_seen_once_is_placed_on_the_ground(self) -> None:
        ground = SimpleNamespace(
            elevations=lambda points: ([50.0] * len(points), "test")
        )
        terrain = mock.patch.object(
            LocateFromAimsAlgorithm,
            "altimetry_class",
            mock.Mock(return_value=ground),
        )
        terrain.start()
        self.addCleanup(terrain.stop)
        self.surface()
        self.panel.chk_terrain.setChecked(True)
        self.assertTrue(self.panel.btn_ground.isHidden())
        self.aim_at(test_journey.ONE, *CORNERS[0])
        self.wait()
        self.assertFalse(self.panel.btn_ground.isHidden())
        self.panel.btn_ground.click()
        self.wait()
        session = self.controller.session
        self.assertEqual(session.state, SessionState.AWAIT_FIRST)
        self.assertEqual([len(v.sightings) for v in session.vertices], [1])
        self.assertFalse(session.single_aim)  # the setting is left alone
        self.assertTrue(self.panel.btn_ground.isHidden())

    def test_three_corners_close_a_rectangle(self) -> None:
        layer = self.surface()
        self.assertTrue(self.panel.btn_rectangle.isHidden())
        self.three_corners()
        self.assertFalse(self.panel.btn_rectangle.isHidden())
        self.assertEqual(self.panel.btn_finish.text(), "Keep three corners")
        self.panel.btn_rectangle.click()
        a, b, c, d = self.closed(layer)
        for first, corner, last in ((a, b, c), (b, c, d), (c, d, a)):
            one = (first.x() - corner.x(), first.y() - corner.y())
            two = (last.x() - corner.x(), last.y() - corner.y())
            cosine = (one[0] * two[0] + one[1] * two[1]) / (
                (one[0] ** 2 + one[1] ** 2) ** 0.5 * (two[0] ** 2 + two[1] ** 2) ** 0.5
            )
            self.assertAlmostEqual(cosine, 0.0, places=2)
        feature = next(layer.getFeatures())
        self.assertIn("4th corner deduced", feature["methode"])
        self.assertEqual(json.loads(feature["visees"])["forme"], shapes.RECTANGLE)
        self.assertEqual(len(json.loads(feature["visees"])["points"]), 3)

    def test_three_corners_close_a_parallelogram(self) -> None:
        layer = self.surface()
        self.three_corners()
        self.panel.btn_parallelogram.click()
        a, b, c, d = self.closed(layer)
        self.assertAlmostEqual(d.x(), a.x() + c.x() - b.x(), delta=0.05)
        self.assertAlmostEqual(d.y(), a.y() + c.y() - b.y(), delta=0.05)

        algorithm = RecomputeFromAimsAlgorithm().create()
        context = QgsProcessingContext()
        results, ok = algorithm.run(
            {"INPUT": layer, "USE_IGN": False, "OUTPUT": "TEMPORARY_OUTPUT"},
            context,
            QgsProcessingFeedback(),
        )
        self.assertTrue(ok)
        again = next(context.getMapLayer(results["OUTPUT"]).getFeatures())
        ring = again.geometry().asPolygon()[0]
        self.assertEqual(len(ring), 5)
        self.assertAlmostEqual(ring[3].x(), d.x(), delta=0.05)
        self.assertAlmostEqual(ring[3].y(), d.y(), delta=0.05)

    def test_three_corners_are_placed_from_the_picture_showing_them(self) -> None:
        ground = SimpleNamespace(
            elevations=lambda points: ([50.0] * len(points), "test")
        )
        terrain = mock.patch.object(
            LocateFromAimsAlgorithm,
            "altimetry_class",
            mock.Mock(return_value=ground),
        )
        terrain.start()
        self.addCleanup(terrain.stop)
        self.surface()
        self.controller.altimetry = ground  # flat ground, read at once
        self.panel.chk_terrain.setChecked(True)
        self.three_corners()
        session = self.controller.session
        aimed = [vertex.point for vertex in session.vertices]
        self.assertTrue(session.close_shape(shapes.RECTANGLE))
        pictures = {s.picture_id for v in session.vertices for s in v.sightings}
        self.assertEqual([len(v.sightings) for v in session.vertices], [1, 1, 1])
        self.assertEqual(len(pictures), 1)
        self.assertIn("3 corners from one picture", self.controller.capture_method())
        session.remove_last_vertex()  # the shape: the aims come back
        self.assertEqual([len(v.sightings) for v in session.vertices], [2, 2, 2])
        self.assertEqual([v.point for v in session.vertices], aimed)

    def test_a_surface_keeps_its_area(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        item = ModelLayer("essai", "Essai", "Polygon", "#43a047", ())
        layer = create_layers(
            Path(folder.name, "essai.gpkg"),
            QgsCoordinateReferenceSystem("EPSG:2154"),
            DataModel("essai", "Essai", (item,)),
        )[0]
        ring = [QgsPointXY(x, y) for x, y in ((0, 0), (4, 0), (4, 3), (0, 3), (0, 0))]
        square = QgsGeometry.fromPolygonXY([ring])
        layer.startEditing()
        self.assertTrue(layer.addFeature(QgsVectorLayerUtils.createFeature(layer, square)))
        saved = next(layer.getFeatures())
        self.assertEqual(saved["surface_m2"], 12.0)
        square.translate(1, 0)
        ring[2] = ring[3] = QgsPointXY(0, 3)
        layer.changeGeometry(saved.id(), QgsGeometry.fromPolygonXY([ring]))
        self.assertEqual(next(layer.getFeatures())["surface_m2"], 6.0)
        layer.rollBack()

    def test_a_layer_left_in_edit_mode_gets_the_new_field(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        item = ModelLayer("essai", "Essai", "Polygon", "#43a047", ())
        layer = create_layers(
            Path(folder.name, "essai.gpkg"),
            QgsCoordinateReferenceSystem("EPSG:2154"),
            DataModel("essai", "Essai", (item,)),
        )[0]
        index = layer.fields().lookupField("surface_m2")
        config = layer.editFormConfig()
        root = config.invisibleRootContainer()
        kept = [e.clone(root) for e in root.children() if e.name() != "surface_m2"]
        root.clear()
        for element in kept:
            root.addChildElement(element)
        layer.setEditFormConfig(config)
        layer.dataProvider().deleteAttributes([index])  # as made before
        layer.updateFields()
        layer.startEditing()
        self.assertTrue(ensure_capture_fields(layer))
        self.assertGreaterEqual(layer.fields().lookupField("surface_m2"), 0)
        root = layer.editFormConfig().invisibleRootContainer()
        shown = [element.name() for element in root.children()]
        if "Photos sources" in shown:  # a form laid out field by field
            self.assertEqual(shown[-2:], ["surface_m2", "Photos sources"])

    def test_the_deduced_corner_is_taken_back_first(self) -> None:
        self.surface()
        self.three_corners()
        session = self.controller.session
        session.close_shape(shapes.RECTANGLE)
        session.remove_last_vertex()
        self.assertEqual((session.shape, len(session.vertices)), ("", 3))
        session.remove_last_vertex()
        self.assertEqual(len(session.vertices), 2)


if __name__ == "__main__":
    unittest.main()
