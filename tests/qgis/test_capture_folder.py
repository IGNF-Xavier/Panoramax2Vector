"""One folder: its GeoPackages are what objects are captured into."""

import unittest
from pathlib import Path

from qgis.core import QgsProject

from panoramax.logic.capture_layers import titles_of
from panoramax.logic.data_model import BUNDLED_MODELS, load_model
from panoramax.toolbelt import PlgOptionsManager
from tests.qgis import test_journey


class TestCaptureFolder(test_journey.TestJourney):
    def setUp(self) -> None:
        super().setUp()
        PlgOptionsManager.set_value_from_key("capture_folder", "")
        self.addCleanup(PlgOptionsManager.set_value_from_key, "capture_folder", "")
        self.project = QgsProject.instance()
        self.project.removeAllMapLayers()
        self.controller.on_layers_changed()
        self.controller.refresh()
        self.data = Path(self.folder.name) / "releve"
        self.data.mkdir()

    def test_without_anything_one_button_leads_on(self) -> None:
        self.assertFalse(self.panel.btn_folder.isHidden())
        self.assertTrue(self.panel.cbo_layer.isHidden())
        self.assertTrue(self.panel.btn_start.isHidden())
        self.assertTrue(self.panel.folder_row.isHidden())

    def test_an_empty_folder_offers_to_create_its_layers(self) -> None:
        self.assertEqual(self.controller.set_folder(self.data), [])
        self.assertFalse(self.panel.folder_row.isHidden())
        self.assertIn("releve", self.panel.lbl_folder.text())
        self.assertEqual(self.panel.btn_model.text(), "Create layers in this folder")
        # no button to press is named while there is none
        self.assertNotIn("New object", self.panel.lbl_state.text())
        self.assertNotIn("New object", self.controller.idle_hint())
        self.controller.ask_model_path("mobilier")  # no file asked for
        self.assertTrue((self.data / "mobilier_urbain.gpkg").is_file())
        self.assertTrue(self.controller.capture_layers())
        self.assertTrue(self.panel.btn_start.isHidden())

    def test_the_folder_comes_back_in_a_new_project(self) -> None:
        self.controller.set_folder(self.data)
        self.controller.ask_model_path("mobilier")
        total = len(self.controller.capture_layers())
        self.project.removeAllMapLayers()
        self.controller.set_enabled(True)
        self.assertEqual(len(self.controller.capture_layers()), total)
        titles = [layer.name() for layer in self.controller.capture_layers()]
        self.assertIn("Mobilier", titles)
        self.controller.set_enabled(True)  # not twice
        self.assertEqual(len(self.project.mapLayers()), total)

    def test_nothing_outside_the_folder_is_a_target(self) -> None:
        other = self.memory_layer("Point")
        self.controller.set_folder(self.data)
        self.assertEqual(self.controller.capture_layers(), [])
        self.assertIn(other, self.panel.cbo_layer.exceptedLayerList())

    def test_titles_come_from_the_model(self) -> None:
        model = load_model(BUNDLED_MODELS["pcrs"])
        first = model.layers[0]
        self.assertEqual(titles_of({first.table})[first.table], first.title)
        self.assertEqual(titles_of({"something_else"}), {})


# the journey is tested in its own module: not once more here
for _name in dir(test_journey.TestJourney):
    if _name.startswith("test_") and _name not in TestCaptureFolder.__dict__:
        setattr(TestCaptureFolder, _name, None)

if __name__ == "__main__":
    unittest.main()
