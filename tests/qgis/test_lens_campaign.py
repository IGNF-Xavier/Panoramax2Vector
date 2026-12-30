"""Which lens took the pictures of a campaign: proposed, then confirmed."""

import json
import unittest
from types import SimpleNamespace

from qgis.core import QgsEditFormConfig, QgsProject, QgsVectorLayer

from panoramax2vector.logic.lens import LENSES_DIR, load_lenses
from panoramax2vector.toolbelt import PlgOptionsManager
from tests.qgis import test_journey
from tests.qgis.test_warp import SUPERVIEW


def flat(day: str = "2026-05-01", **more) -> SimpleNamespace:
    """A HERO11 frame, without a lens model unless given."""
    values = {
        "get_field_of_view": lambda: 102,
        "get_camera_model": lambda: "HERO11 Black",
        "camera_model": "HERO11 Black",
        "author": "someone",
        "date": f"{day}T10:00:00+00:00",
        "sensor": (1920, 1080),
        "lens_tag": "",
        "focal_length": 3.0,
    }
    values.update(more)
    return SimpleNamespace(**{**vars(test_journey.ONE), **values})


class TestLensOfACampaign(test_journey.TestJourney):
    def setUp(self) -> None:
        super().setUp()
        PlgOptionsManager.set_value_from_key("lens_choices", "")
        self.addCleanup(PlgOptionsManager.set_value_from_key, "lens_choices", "")
        (self.hero,) = load_lenses(LENSES_DIR / "gopro_hero11_16x9_large.json")
        self.controller.lenses = [self.hero]

    def show(self, picture) -> None:
        self.controller.map_tool.current_picture = picture
        self.controller.show_lens()

    def test_a_recognised_model_waits_for_the_answer(self) -> None:
        picture = flat()
        self.show(picture)
        self.assertFalse(self.panel.lens_box.isHidden())
        self.assertIn("HERO11 Black", self.panel.lbl_lens_question.text())
        self.assertIsNone(self.controller.lens_of(picture))
        self.start(self.memory_layer("Point"))
        self.controller.handle_aim(70.0, -16.0, picture)
        self.assertIsNone(self.controller.session.pending)

        self.panel.btn_lens_use.click()
        self.assertEqual(self.controller.lens_of(picture), self.hero)
        self.assertTrue(self.panel.lens_box.isHidden())
        self.controller.handle_aim(70.0, -16.0, picture)
        self.assertIsNotNone(self.controller.session.pending)

    def test_each_campaign_is_asked_and_keeps_its_answer(self) -> None:
        may, june = flat("2026-05-01"), flat("2026-06-01")
        self.show(may)
        self.panel.btn_lens_use.click()
        self.show(june)
        # the same camera: proposed again, not applied
        self.assertTrue(self.controller.lens_pending(june))
        self.assertFalse(self.panel.lens_box.isHidden())
        self.panel.btn_lens_none.click()
        self.assertFalse(self.controller.lens_pending(june))
        self.assertIsNone(self.controller.lens_of(june))
        self.assertEqual(self.controller.lens_of(may), self.hero)

    def test_a_picture_with_its_model_asks_nothing(self) -> None:
        camera = {"width": 1920, "height": 1080, "focal": 0.5, "name": "Sent"}
        picture = flat(lens_tag=json.dumps(camera))
        self.show(picture)
        self.assertTrue(self.panel.lens_box.isHidden())
        self.assertEqual(self.controller.lens_of(picture).name, "Sent")

    def test_an_unknown_camera_does_not_hold_the_work_back(self) -> None:
        picture = flat(get_camera_model=lambda: "Other", camera_model="Other")
        self.show(picture)
        self.assertFalse(self.panel.lens_box.isHidden())
        self.assertTrue(self.panel.btn_lens_use.isHidden())
        self.assertFalse(self.panel.btn_lens_import.isHidden())
        self.start(self.memory_layer("Point"))
        self.controller.handle_aim(70.0, -16.0, picture)
        self.assertIsNotNone(self.controller.session.pending)
        self.assertEqual(
            self.controller.lens_label(picture), "No lens model recognised"
        )

    def test_one_question_at_a_time(self) -> None:
        self.show(flat())
        self.panel.ask_calibration("height?")
        self.assertTrue(self.panel.campaign_box.isHidden())
        self.panel.btn_lens_use.click()
        self.panel.ask_calibration("height?")
        self.assertFalse(self.panel.campaign_box.isHidden())
        # a mere note about an unknown camera does not delay the other question
        self.show(flat(get_camera_model=lambda: "Other", camera_model="Other"))
        self.panel.ask_calibration("height?")
        self.assertFalse(self.panel.campaign_box.isHidden())
        self.assertFalse(self.panel.lens_box.isHidden())

    def test_a_stretched_picture_uses_the_warp_it_carries(self) -> None:
        picture = flat(stretched=True, warp_tag=json.dumps(SUPERVIEW))
        self.show(picture)
        self.assertTrue(self.panel.lens_box.isHidden())
        self.assertEqual(self.controller.lens_of(picture).name, "HERO11 SuperView")
        self.assertEqual(self.controller.lens_label(picture), "HERO11 SuperView")
        self.start(self.memory_layer("Point"))
        self.controller.handle_aim(70.0, -16.0, picture)
        self.assertIsNotNone(self.controller.session.pending)
        # the operator may still do without
        self.controller.choose_lens("", picture)
        self.assertIsNone(self.controller.lens_of(picture))
        self.assertEqual(
            self.controller.lens_label(picture), "No correction (ideal lens)"
        )

    def test_a_stretched_picture_never_gets_a_lens_model(self) -> None:
        picture = flat(stretched=True, warp_tag="nonsense")
        self.show(picture)
        self.assertTrue(self.panel.lens_box.isHidden())
        self.assertIsNone(self.controller.lens_of(picture))
        self.assertEqual(
            self.controller.lens_label(picture), "Stretched picture, not corrected"
        )

    def test_the_object_says_which_lens_was_applied(self) -> None:
        layer = QgsVectorLayer(
            "Point?crs=EPSG:2154&field=objectif:string(200)", "p", "memory"
        )
        config = layer.editFormConfig()
        config.setSuppress(QgsEditFormConfig.FeatureFormSuppress.SuppressOn)
        layer.setEditFormConfig(config)
        QgsProject.instance().addMapLayer(layer)
        other = dict(get_camera_model=lambda: "Other", camera_model="Other")
        one = flat(**other)
        two = flat(**other, get_id=lambda: "two", get_geom=test_journey.TWO.get_geom)
        self.show(one)
        self.start(layer)
        self.controller.handle_aim(70.0, -16.0, one)
        self.controller.handle_aim(110.0, -16.0, two)
        self.assertEqual(
            next(layer.getFeatures())["objectif"], "No lens model recognised"
        )

    def test_a_panorama_asks_nothing(self) -> None:
        self.show(test_journey.ONE)
        self.assertTrue(self.panel.lens_box.isHidden())
        self.assertEqual(
            self.controller.picture_optics(flat(digital_zoom=2.0)).count("zoom"), 1
        )


if __name__ == "__main__":
    unittest.main()
