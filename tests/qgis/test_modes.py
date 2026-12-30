"""Two modes, points refined one by one, attributes filled and objects set aside."""

import math
import tempfile
import unittest
from pathlib import Path

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsEditFormConfig,
    QgsField,
    QgsPointXY,
    QgsProject,
)
from qgis.gui import QgsGui
from qgis.testing import start_app

from panoramax2vector.gui.wdg_points import PointsList
from panoramax2vector.logic import dismissed
from panoramax2vector.logic.capture_layers import available_models, set_target, stands
from panoramax2vector.logic.data_model import BUNDLED_MODELS, load_model
from panoramax2vector.logic.digitizing import DigitizingSession, SessionState, Sighting
from panoramax2vector.logic.field_types import DOUBLE
from panoramax2vector.logic.model_layers import create_layers
from panoramax2vector.logic.photogrammetry import LocalFrame
from panoramax2vector.model.picture import Picture
from tests.qgis import test_journey, test_objects

start_app()

ORIGIN = QgsPointXY(2.437, 48.861)


def stands_in(layer, label: str) -> bool:
    return stands(layer, label, available_models())


def _aim(picture: str, camera: tuple, target: tuple) -> Sighting:
    """An aim at the foot of a target, both in meters east and north."""
    east, north = target[0] - camera[0], target[1] - camera[1]
    return Sighting(
        picture_id=picture,
        origin=LocalFrame(ORIGIN).to_wgs84(*camera),
        azimuth=math.degrees(math.atan2(east, north)),
        elevation=-math.degrees(math.atan2(2.0, math.hypot(east, north))),
    )


class TestRefining(unittest.TestCase):
    def test_one_click_more_refines_a_point_object(self) -> None:
        session = DigitizingSession()
        session.single_point = True
        session.start()
        for name, camera in (("a", (0.0, 0.0)), ("b", (0.0, 8.0))):
            self.assertTrue(session.add_sighting(_aim(name, camera, (4.0, 10.0))))
        self.assertTrue(session.add_sighting(_aim("c", (0.0, 16.0), (4.0, 10.0))))
        self.assertEqual(len(session.vertices), 1)
        self.assertEqual(len(session.vertices[0].sightings), 3)

    def test_any_point_can_be_clicked_again(self) -> None:
        session = DigitizingSession()
        session.start()
        for target in ((4.0, 10.0), (6.0, 14.0)):
            for name, camera in (("a", (0.0, 0.0)), ("b", (0.0, 8.0))):
                session.add_sighting(_aim(name, camera, target))
        # the next point is begun, then the first one is aimed again
        session.add_sighting(_aim("a", (0.0, 0.0), (8.0, 18.0)))
        session.start_refinement(0)
        session.add_sighting(_aim("c", (0.0, 16.0), (4.0, 10.0)))
        self.assertEqual([len(v.sightings) for v in session.vertices], [3, 2])
        self.assertIs(session.state, SessionState.AWAIT_SECOND)  # back to it
        self.assertIsNotNone(session.pending)

    def test_the_list_offers_the_next_picture(self) -> None:
        points = PointsList()
        asked = []
        points.refineRequested.connect(asked.append)
        points.show_points([(2, 0.6, []), (3, 0.3, [])], started=1)
        self.assertEqual(
            [button.text() for button in points.buttons],
            ["Click on a 3rd picture", "Click on a 4th picture"],
        )
        self.assertEqual(len(points.lines), 3)  # and the one being placed
        points.buttons[1].click()
        self.assertEqual(asked, [1])


class TestAnnotations(unittest.TestCase):
    setUpClass = test_journey.TestJourney.__dict__["setUpClass"]
    setUp = test_objects.TestReview.setUp
    layer = test_objects.TestReview.layer
    search = test_objects.TestReview.search
    answered = test_objects.TestReview.answered
    two_signs = test_objects.TestReview.two_signs
    serve = test_objects.TestReview.serve
    click_foot = test_objects.TestReview.click_foot
    capture_on_ground = test_objects.TestReview.capture_on_ground

    def test_the_mode_says_what_the_bar_holds(self) -> None:
        self.layer()
        panel, page = self.panel, self.page
        self.assertEqual(panel.mode, "new")
        self.assertTrue(page.isHidden())
        self.search()
        self.assertEqual(panel.mode, "found")
        self.assertFalse(page.btn_validate.isHidden())
        groups = panel.action_bar.groups
        self.assertFalse(groups["found"].isHidden())
        page.btn_dismiss.click()
        self.assertFalse(groups["why"].isHidden())
        page.btn_keep.click()
        self.assertFalse(groups["found"].isHidden())
        panel.btn_mode_new.click()
        self.assertTrue(page.isHidden())
        self.assertTrue(groups["found"].isHidden())

    def test_an_annotation_is_clicked_at_its_foot_then_at_its_top(self) -> None:
        layer = self.layer()
        layer.dataProvider().addAttributes([QgsField("hauteur", DOUBLE)])
        layer.updateFields()
        self.two_signs()
        self.panel.chk_height.setChecked(True)
        self.search()
        self.assertEqual(self.page.btn_validate.text(), "Click foot and top \u00b7 Enter")
        self.page.btn_validate.click()
        self.answered()
        self.click_foot(0)
        self.click_foot(3)
        controller = self.controller
        self.assertEqual(controller.session.state, SessionState.AWAIT_APEX)
        self.assertIsNone(controller.form)
        self.assertEqual(self.panel.btn_finish.text(), "Finish without the height")
        self.click_top(3, 2.3)
        # the top clicked, the object goes on by itself
        controller.save_form()
        self.answered()
        self.assertAlmostEqual(next(layer.getFeatures())["hauteur"], 2.3, delta=0.1)

    def test_the_top_can_be_left_out(self) -> None:
        layer = self.layer()
        self.two_signs()
        self.panel.chk_height.setChecked(True)
        self.search()
        self.page.btn_validate.click()
        self.answered()
        self.click_foot(0)
        self.click_foot(3)
        self.panel.btn_finish.click()
        self.answered()
        self.controller.save_form()
        self.answered()
        self.assertEqual(layer.featureCount(), 1)

    def test_a_fence_gets_one_height_and_a_crossing_none(self) -> None:
        self.panel.chk_height.setChecked(True)
        model = load_model(BUNDLED_MODELS["mobilier"])
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        layers = create_layers(
            Path(folder.name) / "m.gpkg",
            QgsCoordinateReferenceSystem("EPSG:2154"),
            model,
        )
        for layer in layers:
            index = layer.fields().lookupField("hauteur")
            self.assertGreaterEqual(index, 0, layer.name())
            self.assertFalse(layer.editFormConfig().readOnly(index), layer.name())
        by_table = {
            item.table: layer for item, layer in zip(model.layers, layers)
        }
        QgsProject.instance().addMapLayers(layers)
        controller = self.controller
        for table, height in (("barrieres", True), ("passages_pietons", False)):
            self.panel.cbo_layer.setLayer(by_table[table])
            self.assertEqual(controller.top_expected(), height, table)
        furniture = by_table["mobilier"]
        self.panel.cbo_layer.setLayer(furniture)
        self.assertTrue(controller.top_expected())
        covers = by_table["affleurants"]
        self.assertFalse(stands_in(covers, "Tampon, plaque, chambre"))
        self.assertTrue(stands_in(covers, "Boîte, coffret, armoire"))

    def test_the_top_of_a_line_is_offered_once_traced(self) -> None:
        self.panel.chk_height.setChecked(True)
        layer = test_journey.TestJourney.memory_layer(self, "LineString")
        layer.dataProvider().addAttributes([QgsField("hauteur", DOUBLE)])
        layer.updateFields()
        set_target(layer, True)
        # the form is what offers the top: not suppressed here
        config = layer.editFormConfig()
        config.setSuppress(QgsEditFormConfig.FeatureFormSuppress.SuppressOff)
        layer.setEditFormConfig(config)
        controller = self.controller
        self.panel.show_tab("capture")  # past the choice of what is surveyed
        self.panel.cbo_layer.setLayer(layer)
        controller.start_feature()
        controller.handle_aim(70.0, -16.0, test_journey.ONE)
        controller.handle_aim(110.0, -16.0, test_journey.TWO)
        controller.handle_aim(60.0, -10.0, test_journey.ONE)
        controller.handle_aim(90.0, -10.0, test_journey.TWO)
        # no top asked between the points of the line
        self.assertEqual(controller.session.state, SessionState.AWAIT_FIRST)
        self.assertEqual(len(controller.session.vertices), 2)
        controller.finish_feature()
        self.answered()
        self.assertTrue(controller.measuring_top)
        controller.handle_aim(70.0, -3.0, test_journey.ONE)
        self.assertIsNotNone(controller.session.vertices[0].height)
        self.assertFalse(controller.measuring_top)
        controller.save_form()
        self.answered()
        self.assertGreater(next(layer.getFeatures())["hauteur"], 0)

    def click_top(self, index: int, height: float) -> None:
        picture = Picture(self.pictures[index])
        where = self.controller.fix.position_of(picture)[0]
        vertex = self.controller.session.last_vertex
        east, north = LocalFrame(where).to_enu(vertex.point)
        self.controller.handle_aim(
            math.degrees(math.atan2(east, north)),
            math.degrees(
                math.atan2(height - test_objects.CAMERA_HEIGHT, math.hypot(east, north))
            ),
            picture,
        )
        self.answered()

    def test_an_attribute_is_filled_before_validating(self) -> None:
        QgsGui.editorWidgetRegistry().initEditors(self.canvas)
        layer = self.layer()
        self.search()
        editor = self.page.fields.editors["commentaire"]
        self.assertNotIn("type", self.page.fields.editors)  # chosen above
        self.assertNotIn("visees", self.page.fields.editors)  # filled by the aims
        editor.setValues("vu de près", [])
        self.capture_on_ground()
        self.assertEqual(next(layer.getFeatures())["commentaire"], "vu de près")

    def test_what_is_set_aside_stays_aside(self) -> None:
        self.layer()
        # the table stays open in the provider pool until QGIS leaves
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "releve.gpkg"
        self.controller.found._store_path = lambda: path
        self.search()
        self.page.btn_dismiss.click()
        self.page.reasons[0].click()
        self.assertEqual([one["motif"] for one in dismissed.read(path)], ["gone"])
        self.search()
        self.assertEqual(self.page.tree.topLevelItemCount(), 0)
        self.assertFalse(self.page.btn_restore.isHidden())
        self.page.btn_restore.click()
        self.assertEqual(self.page.tree.topLevelItemCount(), 1)
        self.assertEqual(dismissed.read(path), [])


if __name__ == "__main__":
    unittest.main()
