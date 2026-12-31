"""What is surveyed: models and layers ticked, and where each kind comes from."""

import unittest
from pathlib import Path

from qgis.core import QgsProject, QgsVectorLayer
from qgis.PyQt.QtWidgets import QApplication

from panoramax2vector.logic.capture_layers import (
    available_models,
    is_target,
    set_target,
    titles_of,
)
from panoramax2vector.logic.catalogue import merged, plain
from tests.qgis import test_by_sight, test_journey


class TestSurvey(test_journey.TestJourney):
    def setUp(self) -> None:
        super().setUp()
        self.project = QgsProject.instance()
        self.project.removeAllMapLayers()
        self.data = Path(self.folder.name)
        self.controller.on_layers_changed()
        self.controller.set_enabled(True)
        self.controller.set_survey_file(self.data / "releve.gpkg")
        self.page = self.panel.survey
        self.chooser = self.panel.chooser

    def start(self, *keys, others=None) -> None:
        self.assertTrue(
            self.controller.apply_survey(list(keys), others or {}),
            self.page.lbl_error.text(),
        )

    def names(self) -> set:
        return {model.name for model in self.controller.survey_models()}

    def locate(self) -> None:
        for shot in (test_journey.ONE, test_journey.TWO):
            test_by_sight.TestBySight.aim_at(self, shot, 2.00005, 48.00002)

    def labels(self) -> list:
        return [kind.label for kind in self.chooser.items()]

    # -- the four starting cases -------------------------------------------

    def test_with_nothing_the_page_comes_with_the_default_model(self) -> None:
        self.assertTrue(self.panel.survey_open())
        self.assertFalse(self.panel.capture_box.isVisibleTo(self.panel))
        self.assertEqual(self.page.ticked(), ["mobilier"])
        self.page.btn_start.click()
        self.assertFalse(self.panel.survey_open())
        self.assertTrue((self.data / "releve.gpkg").is_file())
        self.assertEqual(self.names(), {"Mobilier urbain"})
        self.assertIn("Mobilier urbain", self.panel.lbl_survey.text())
        self.assertTrue(self.panel.btn_survey.isHidden())

    def test_the_campaign_is_asked_about_once_the_page_is_left(self) -> None:
        viewer = self.controller.viewer  # the question sits outside the panel
        viewer.set_digitizing_panel_visible(True)
        self.panel.ask_calibration("?")
        self.assertFalse(self.panel.campaign_box.isVisibleTo(viewer))
        self.page.btn_cancel.click()
        self.assertTrue(self.panel.campaign_box.isVisibleTo(viewer))

    def test_a_project_with_its_layers_asks_nothing(self) -> None:
        self.start("mobilier")
        self.controller.set_enabled(False)
        self.controller.set_enabled(True)
        self.assertFalse(self.panel.survey_open())

    def test_layers_arriving_put_the_page_away(self) -> None:
        self.assertTrue(self.panel.survey_open())
        self.controller.create_model(str(self.data / "mine.gpkg"))
        self.assertFalse(self.panel.survey_open())

    def test_missing_layers_are_added_beside_the_others(self) -> None:
        self.start("mobilier")
        total = len(self.controller.capture_layers())
        gone = self.project.mapLayersByName("Stationnement")[0]
        self.project.removeMapLayer(gone.id())
        self.assertIn("not in the project", self.panel.lbl_survey.text())
        self.controller.set_survey_file(self.data / "autre.gpkg")
        self.start("mobilier")
        self.assertEqual(len(self.controller.capture_layers()), total)
        self.assertFalse((self.data / "autre.gpkg").exists())

    def test_existing_files_are_opened_and_completed(self) -> None:
        self.start("pcrs")
        self.project.removeAllMapLayers()
        self.controller.set_survey_file(self.data / "new.gpkg")
        self.controller.show_survey()
        self.assertTrue(self.controller.open_files([str(self.data / "releve.gpkg")]))
        self.assertEqual(self.page.ticked(), ["pcrs"])
        self.page.model_boxes["mobilier"].setChecked(True)
        self.page.btn_start.click()
        self.assertEqual(self.names(), {"PCRS 2.0", "Mobilier urbain"})
        self.assertFalse((self.data / "new.gpkg").exists())  # in the opened file

    def test_the_survey_comes_back_in_a_new_project(self) -> None:
        self.start("mobilier")
        total = len(self.controller.capture_layers())
        self.project.removeAllMapLayers()
        self.controller.set_enabled(True)
        self.assertFalse(self.panel.survey_open())
        self.assertEqual(len(self.controller.capture_layers()), total)
        self.controller.set_enabled(True)  # not twice
        self.assertEqual(len(self.project.mapLayers()), total)

    # -- several models ----------------------------------------------------

    def test_unticking_keeps_the_data_and_stops_filling_it(self) -> None:
        self.start("pcrs", "mobilier")
        total = len(self.project.mapLayers())
        self.start("pcrs")
        self.assertEqual(len(self.project.mapLayers()), total)
        self.assertEqual(self.names(), {"PCRS 2.0"})
        bench = self.project.mapLayersByName("Stationnement")[0]
        self.assertFalse(is_target(bench))
        self.assertIn(bench, self.panel.cbo_layer.exceptedLayerList())
        self.start("pcrs", "mobilier")
        self.assertTrue(is_target(bench))

    def test_the_list_says_which_model_and_offers_twins_once(self) -> None:
        self.start("pcrs", "mobilier")
        self.locate()
        self.assertEqual(set(self.chooser.chips), {None, "pcrs", "mobilier"})
        walls = [k for k in self.chooser.items() if k.label == "Mur"]
        self.assertEqual([k.models for k in walls], [("pcrs",)])
        self.assertIn("Banc", self.labels())  # only the furniture has it
        headers = [
            self.chooser.tree.topLevelItem(n).text(0)
            for n in range(self.chooser.tree.topLevelItemCount())
        ]
        self.assertTrue(headers[0].startswith("PCRS 2.0 \u00b7 "), headers)
        self.assertTrue(any(h.startswith("Mobilier urbain") for h in headers))
        self.assertFalse(self.chooser.lbl_shared.isHidden())
        # the furniture alone shows its own version of the twins
        self.chooser.chips["mobilier"].click()
        walls = [k for k in self.chooser.items() if k.label == "Mur"]
        self.assertEqual([k.models for k in walls], [("mobilier",)])
        self.chooser.chosen.emit(walls[0])
        self.assertIn("layername=murs", self.panel.target_layer().source())

    def test_the_upper_model_wins(self) -> None:
        self.controller.show_survey()
        self.page.model_boxes["pcrs"].setChecked(True)
        self.page.model_boxes["mobilier"].setChecked(True)
        self.assertEqual(self.page.order()[:2], ["pcrs", "mobilier"])
        self.page.up_buttons["mobilier"].click()
        self.assertEqual(self.page.ticked()[:2], ["mobilier", "pcrs"])
        self.page.btn_start.click()
        self.locate()
        walls = [k for k in self.chooser.items() if k.label == "Mur"]
        self.assertEqual([k.models for k in walls], [("mobilier",)])

    def test_surveying_from_the_models_tab_keeps_the_priority(self) -> None:
        self.start("mobilier")
        self.controller.show_survey()
        self.page.model_boxes["pcrs"].setChecked(True)
        self.assertEqual(self.page.ticked(), ["pcrs", "mobilier"])
        self.page.btn_start.click()
        self.controller.show_models()
        self.assertEqual(self.panel.models.ticked(), ["pcrs", "mobilier"])
        self.panel.models.btn_create.click()
        models = [model.key for model in self.controller.survey_models()]
        self.assertEqual(models, ["pcrs", "mobilier"])

    def test_one_model_needs_no_filter(self) -> None:
        self.start("mobilier")
        self.locate()
        self.assertTrue(self.chooser.chip_row.isHidden())
        self.assertTrue(self.chooser.lbl_shared.isHidden())

    def test_the_form_names_the_model(self) -> None:
        self.start("pcrs", "mobilier")
        self.locate()
        self.chooser.chosen.emit(
            next(k for k in self.chooser.items() if k.label == "Banc")
        )
        self.assertIn("Mobilier urbain", self.panel.lbl_form.text())

    # -- the user's own layers ---------------------------------------------

    def test_a_layer_of_the_user_is_offered_but_not_ticked(self) -> None:
        mine = self.memory_layer("Point")
        self.assertFalse(is_target(mine))
        self.controller.show_survey()
        self.assertFalse(self.page.other_boxes[mine.id()].isChecked())
        self.page.other_boxes[mine.id()].setChecked(True)
        self.page.model_boxes["mobilier"].setChecked(False)
        self.page.btn_start.click()
        self.assertEqual(self.controller.capture_layers(), [mine])
        self.assertIn("Point", self.panel.lbl_survey.text())
        self.assertFalse((self.data / "releve.gpkg").exists())

    def test_own_layers_show_beside_the_models(self) -> None:
        mine = self.memory_layer("Point")
        self.start("mobilier", others={mine.id(): True})
        self.locate()
        self.assertIn("", self.chooser.chips)
        self.chooser.chips[""].click()
        self.assertEqual(self.labels(), ["Point"])

    def test_nothing_ticked_is_refused_on_the_page(self) -> None:
        windows = set(QApplication.topLevelWidgets())
        self.page.model_boxes["mobilier"].setChecked(False)
        self.page.btn_start.click()
        self.assertTrue(self.panel.survey_open())
        self.assertFalse(self.page.lbl_error.isHidden())
        self.assertEqual(set(QApplication.topLevelWidgets()) - windows, set())

    def test_cancel_changes_nothing(self) -> None:
        self.start("mobilier")
        self.controller.show_survey()
        self.page.model_boxes["pcrs"].setChecked(True)
        self.page.btn_cancel.click()
        self.assertEqual(self.names(), {"Mobilier urbain"})

    def test_a_layer_property_is_what_counts(self) -> None:
        layer = QgsVectorLayer("Point?field=url_photo:string", "old", "memory")
        self.assertTrue(is_target(layer))  # made for the capture
        set_target(layer, False)
        self.assertFalse(is_target(layer))

    def test_twins_are_compared_without_accents_nor_case(self) -> None:
        self.assertEqual(plain("Éclairage"), plain("eclairage"))
        self.assertEqual(merged([], []), [])

    def test_titles_come_from_the_models(self) -> None:
        pcrs = next(m for m in available_models() if m.key == "pcrs")
        first = pcrs.model.layers[0]
        self.assertEqual(titles_of({first.table})[first.table], first.title)
        self.assertEqual(titles_of({"something_else"}), {})


# the journey is tested in its own module: not once more here
for _name in dir(test_journey.TestJourney):
    if _name.startswith("test_") and _name not in TestSurvey.__dict__:
        setattr(TestSurvey, _name, None)

if __name__ == "__main__":
    unittest.main()
