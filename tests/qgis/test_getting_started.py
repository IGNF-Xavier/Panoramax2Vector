"""Camera height calibration, the user's models and the first screen."""

import json
import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from qgis.core import QgsProject, QgsVectorLayer
from qgis.testing import start_app

from panoramax2vector.gui.wdg_model_editor import ModelEditor
from panoramax2vector.gui.wdg_models import ModelsPage, read_content
from panoramax2vector.gui.wdg_settings import has_ortho
from panoramax2vector.logic import data_model
from panoramax2vector.logic.calibration import CalibrationLibrary, context_from_picture
from panoramax2vector.logic.campaigns import (
    CALIBRATED,
    campaign_code,
    geopackage_of,
    read_campaign,
    table_source,
)
from panoramax2vector.logic.data_model import BUNDLED_MODELS, ModelError, load_model
from panoramax2vector.logic.height_calibration import (
    CalibrationError,
    camera_height,
    camera_height_from_object,
)
from panoramax2vector.model.picture import _camera_height
from panoramax2vector.processing.runner import run_algorithm
from tests.qgis.test_journey import ONE, TWO, TestJourney

start_app()


def aim(east: float, north: float, height: float) -> tuple:
    """(azimuth, elevation) of a point of a flat road, seen from ``height``."""
    return (
        math.degrees(math.atan2(east, north)) % 360.0,
        -math.degrees(math.atan2(height, math.hypot(east, north))),
    )


def stripe(height: float, width: float = 0.5) -> list:
    """Two aims on one edge of a stripe, one on the other."""
    return [
        aim(3.0, 2.0, height),
        aim(3.0, 4.0, height),
        aim(3.0 + width, 3.1, height),
    ]


class TestCameraHeight(unittest.TestCase):
    def test_a_known_width_gives_the_height(self) -> None:
        for height in (1.2, 1.72, 2.4):
            self.assertAlmostEqual(camera_height(*stripe(height), 0.5), height, 6)

    def test_unusable_aims_say_why(self) -> None:
        low, high = aim(3.0, 2.0, 1.7), (90.0, -1.0)
        for aims, reason in (
            ([low, low, aim(3.5, 2.0, 1.7)], "edge_too_short"),
            ([low, aim(3.0, 4.0, 1.7), aim(3.0, 3.0, 1.7)], "same_edge"),
            ([high, low, low], "too_high"),
        ):
            with self.assertRaises(CalibrationError) as raised:
                camera_height(*aims, 0.5)
            self.assertEqual(raised.exception.reason, reason)

    def test_height_recorded_by_the_acquisition(self) -> None:
        self.assertEqual(
            _camera_height({"Xmp.Camera.AboveGroundAltitude": "19/10"}), 1.9
        )
        for exif in ({}, {"Xmp.Camera.AboveGroundAltitude": "120/1"}):
            self.assertIsNone(_camera_height(exif))


class TestCalibrationJourney(TestJourney):
    """Calibrating from the panel, then capturing with the result."""

    def measure(self, height: float) -> None:
        for azimuth, elevation in stripe(height):
            self.controller.handle_aim(azimuth, elevation, ONE)

    def test_the_panel_calibrates_on_stripes(self) -> None:
        self.controller.start_calibration()
        self.assertTrue(self.panel.calibration_box.isVisibleTo(self.panel))
        self.assertFalse(self.panel.btn_apply_height.isEnabled())
        for height in (1.70, 1.74, 1.72):
            self.measure(height)
        self.controller.apply_calibration()
        self.assertAlmostEqual(self.panel.camera_height(), 1.72, 2)
        self.assertAlmostEqual(self.controller.session.camera_height, 1.72, 2)
        self.assertIsNone(self.controller.calibrating)
        self.assertEqual(self.controller.height_source, "recorded")

    def test_a_bad_measure_is_refused_and_can_be_retried(self) -> None:
        self.controller.start_calibration()
        for _ in range(3):
            self.controller.handle_aim(90.0, -20.0, ONE)
        self.assertEqual(self.controller.measures_heights, [])
        self.measure(1.8)
        self.assertEqual(len(self.controller.measures_heights), 1)
        self.controller.stop_calibration()


class TestModels(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        patch = mock.patch.object(
            data_model, "user_models_dir", lambda: self.folder / "models"
        )
        patch.start()
        self.addCleanup(patch.stop)

    def test_editing_a_bundled_model_keeps_all_of_it(self) -> None:
        for path in BUNDLED_MODELS.values():
            editor = ModelEditor(read_content(path))
            for row in range(editor.lst_layers.count()):
                editor.lst_layers.setCurrentRow(row)
            for row in range(editor.lst_lists.count()):
                editor.lst_lists.setCurrentRow(row)
            editor.save()
            self.assertEqual(load_model(editor.saved_path), load_model(path))

    def test_adding_a_list_and_a_field(self) -> None:
        editor = ModelEditor(read_content(BUNDLED_MODELS["pcrs"]))
        editor.add_list("avis")
        editor.add_value()
        editor.tbl_values.item(0, 0).setText("Bon")
        editor.tbl_values.item(0, 1).setText("1")
        editor.lst_layers.setCurrentRow(0)
        editor.fields.add()
        row = editor.fields.table.rowCount() - 1
        editor.fields.table.item(row, 0).setText("avis")
        editor._reload_lists_in_fields()
        editor.fields.table.cellWidget(row, 3).setCurrentText("avis")
        editor.save()
        field = load_model(editor.saved_path).layers[0].fields
        added = next(f for f in field if f.name == "avis")
        self.assertEqual(added.values, (("Bon", "1"),))

    def test_an_unusable_model_is_not_written(self) -> None:
        with self.assertRaises(ModelError):
            data_model.save_model({"name": "vide", "layers": []})
        self.assertEqual(list((self.folder / "models").iterdir()), [])

    def test_import_and_listing(self) -> None:
        source = self.folder / "mine.json"
        content = json.loads(BUNDLED_MODELS["mobilier"].read_text(encoding="utf-8"))
        content["name"] = "Mon inventaire"
        source.write_text(json.dumps(content), encoding="utf-8")
        window = ModelsPage()
        first = window.import_model(source)
        second = window.import_model(source)
        self.assertNotEqual(first, second)
        self.assertEqual(
            [name for name, _ in data_model.user_models()],
            ["Mon inventaire", "Mon inventaire"],
        )
        self.assertEqual(len(window.boxes), len(BUNDLED_MODELS) + 2)

    def test_edit_and_delete_in_the_same_tab(self) -> None:
        window = ModelsPage()
        window.duplicate("mobilier")
        editor = window.stack.currentWidget()
        self.assertIsInstance(editor, ModelEditor)
        self.assertFalse(editor.isWindow())
        self.assertIs(window.editor(), editor)
        editor.txt_name.setText("")
        editor.save()  # refused, said in the tab
        self.assertFalse(editor.lbl_error.isHidden())
        editor.txt_name.setText("Le mien")
        editor.txt_list.setText("Etats")
        editor.ask_list()
        self.assertIn("etats", editor.list_names())
        editor.save()
        self.assertEqual(window.stack.currentIndex(), 0)
        key = next(key for key in window.boxes if Path(key).stem == "Le_mien")
        self.assertIn(key, window.ticked())  # the new one is ticked
        kept = len(window.boxes)
        window.delete(key)  # asked
        self.assertEqual(len(window.boxes), kept)
        self.assertEqual(window.links[key, "delete"].text(), "Confirm the deletion")
        window.delete(key)  # confirmed
        self.assertEqual(len(window.boxes), kept - 1)


def shot(day: str) -> SimpleNamespace:
    """A picture of the operator's campaign of one day.

    A whole picture: the panels of earlier tests stay connected to the project
    and draw on it, and an exception in a Qt slot ends the process.
    """
    return SimpleNamespace(
        **{
            **vars(ONE),
            "author": "tdelmas",
            "camera_model": "Max",
            "date": f"{day}T10:00:00+00:00",
        }
    )


class TestCampaigns(TestJourney):
    """Each campaign is asked about, and recorded beside its objects."""

    def setUp(self) -> None:
        super().setUp()
        # the settings outlive a test: start from a plugin which knows nothing
        self.controller.height_library = CalibrationLibrary()
        # the capture controls, not the choice of what is surveyed
        self.controller.close_survey()

    def show(self, day: str) -> None:
        self.controller.map_tool.current_picture = shot(day)
        self.controller.refresh_camera_height()

    def asked(self) -> bool:
        # the band has left the panel for the top of the pictures
        return not self.panel.campaign_box.isHidden()

    def test_a_new_campaign_asks_to_calibrate(self) -> None:
        self.show("2024-08-18")
        self.assertTrue(self.asked())
        self.controller.postpone_calibration()
        self.assertFalse(self.asked())
        self.show("2026-02-14")
        self.assertTrue(self.asked())
        # back to the campaign put off: not asked twice
        self.show("2024-08-18")
        self.assertFalse(self.asked())

    def test_a_checked_height_is_not_asked_again(self) -> None:
        self.show("2024-08-18")
        self.controller.record_height(1.72, method="calibrated", measures=3)
        self.assertFalse(self.asked())
        self.show("2026-02-14")
        self.assertTrue(self.asked())
        self.show("2024-08-18")
        self.assertFalse(self.asked())
        self.assertAlmostEqual(self.panel.camera_height(), 1.72, 2)

    def test_the_table_of_a_geopackage_remembers_a_campaign(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            path = Path(folder) / "saisie.gpkg"
            context = context_from_picture(shot("2024-08-18"))
            parameters = {
                "DATABASE": str(path),
                "CAMPAIGN": campaign_code(context),
                "HEIGHT": 1.68,
                "HEIGHT_ORIGIN": CALIBRATED,
                "MEASURES": 4,
            }
            run_algorithm("register_campaign", parameters)
            run_algorithm("register_campaign", {**parameters, "HEIGHT": 1.71})
            row = read_campaign(path, campaign_code(context))
            self.assertEqual(
                (row["hauteur_camera_m"], row["hauteur_mesures"]), (1.71, 4)
            )
            layer = QgsVectorLayer(table_source(path), "t", "ogr")
            self.assertEqual(layer.featureCount(), 1)
            del layer

    def test_each_object_says_its_campaign(self) -> None:
        layer = self.model()["mobilier"]
        self.start(layer)
        self.panel.chk_autosave.setChecked(True)
        author = shot("2024-08-18")
        self.controller.map_tool.current_picture = author
        second = SimpleNamespace(
            **{
                **vars(TWO),
                "author": author.author,
                "camera_model": author.camera_model,
                "date": author.date,
            }
        )
        self.controller.handle_aim(70.0, -16.0, author)
        self.controller.handle_aim(110.0, -16.0, second)
        self.controller.form.changeAttribute("type", "Potelet")
        self.controller.save_form()
        layer.commitChanges()
        code = campaign_code(context_from_picture(author))
        feature = next(layer.getFeatures())
        self.assertEqual(feature["campagne"], code)
        row = read_campaign(geopackage_of(layer), code)
        self.assertEqual(row["auteur"], "tdelmas")

    def test_two_campaigns_on_one_point_are_pointed_out(self) -> None:
        layer = self.model()["mobilier"]
        self.start(layer)
        self.panel.chk_autosave.setChecked(True)
        first = shot("2024-08-18")
        self.controller.map_tool.current_picture = first
        self.controller.handle_aim(70.0, -16.0, first)
        self.controller.handle_aim(110.0, -16.0, TWO)
        # not stored unasked, and the operator may still do it
        self.assertIsNone(self.controller.form)
        self.assertIn("campaigns", self.panel.lbl_state.text())
        self.assertFalse(self.panel.btn_finish.isHidden())
        self.assertTrue(self.panel.btn_finish.isEnabled())


class TestKnownHeight(TestJourney):
    """An object measured on site calibrates the camera height."""

    def setUp(self) -> None:
        super().setUp()
        self.controller.height_library = CalibrationLibrary()
        self.controller.ground_elevations = lambda points: ([None] * len(points), "")
        self.controller.map_tool.current_picture = shot("2024-08-18")
        self.controller.refresh_camera_height()

    def aim_at_object(self, camera: float, height: float, distance: float) -> None:
        """Foot and top of an object, as a camera at this height sees them."""
        picture = self.controller.map_tool.current_picture
        for above in (0.0, height):
            elevation = math.degrees(math.atan2(above - camera, distance))
            self.controller.handle_aim(70.0, elevation, picture)

    def test_the_geometry_gives_the_camera_height_back(self) -> None:
        for camera, height, distance in ((1.7, 1.0, 4.0), (2.2, 3.0, 8.0)):
            foot, top = (
                (10.0, math.degrees(math.atan2(above - camera, distance)))
                for above in (0.0, height)
            )
            self.assertAlmostEqual(
                camera_height_from_object(foot, top, height), camera, 6
            )
        # a pavement 0.15 m above the road brings the foot closer to the camera
        foot = (10.0, math.degrees(math.atan2(0.15 - 1.7, 4.0)))
        top = (10.0, math.degrees(math.atan2(1.15 - 1.7, 4.0)))
        self.assertAlmostEqual(camera_height_from_object(foot, top, 1.0, 0.15), 1.7, 6)

    def test_aims_which_cannot_be_used_say_why(self) -> None:
        for foot, top, reason in (
            ((0.0, -2.0), (0.0, 5.0), "too_high"),
            ((0.0, -20.0), (30.0, -5.0), "not_above"),
            ((0.0, -20.0), (0.0, -25.0), "too_small"),
        ):
            with self.assertRaises(CalibrationError) as caught:
                camera_height_from_object(foot, top, 1.0)
            self.assertEqual(caught.exception.reason, reason)

    def test_an_object_calibrates_the_campaign(self) -> None:
        self.controller.start_calibration()
        self.panel.cbo_reference.setCurrentIndex(1)
        self.assertFalse(self.panel.btn_add_object.isEnabled())
        self.aim_at_object(1.72, 1.1, 5.0)
        self.assertTrue(self.panel.btn_add_object.isEnabled())
        self.panel.spin_object_height.setValue(1.1)
        self.panel.btn_add_object.click()
        self.assertEqual(len(self.controller.measures_heights), 1)
        self.assertAlmostEqual(self.controller.measures_heights[0], 1.72, 2)
        self.controller.apply_calibration()
        self.assertAlmostEqual(self.panel.camera_height(), 1.72, 2)
        known = self.controller.known_height(
            context_from_picture(self.controller.map_tool.current_picture)
        )
        self.assertEqual(known.method, "calibrated")
        self.assertIn("1.10", known.reference)
        self.panel.cbo_reference.setCurrentIndex(0)


class TestTabs(TestJourney):
    """Everything is a tab of the panel, never a window."""

    def visible(self, widget) -> bool:
        return widget.isVisibleTo(self.panel)

    def test_the_settings_tab_holds_the_options(self) -> None:
        self.panel.tabs.setCurrentIndex(4)
        self.assertEqual(self.panel.tab(), "settings")
        self.assertTrue(self.visible(self.panel.chk_single))
        self.assertIn("\u25cb", self.panel.settings.status["ortho"].text())
        self.assertFalse(has_ortho(QgsProject.instance()))
        self.assertTrue(self.panel.settings.status["instance"].text())

    def test_models_are_managed_in_their_tab(self) -> None:
        self.controller.show_models()
        self.assertEqual(self.panel.tab(), "models")
        self.assertFalse(self.panel.models.isWindow())
        self.assertEqual(len(self.panel.models.boxes), len(BUNDLED_MODELS))
        self.panel.models.links["mobilier", "adapt"].click()
        self.assertTrue(self.visible(self.panel.models.editor()))
        # another tab and back: the model being edited is still there
        self.panel.tabs.setCurrentIndex(0)
        self.panel.tabs.setCurrentIndex(3)
        self.assertIsNotNone(self.panel.models.editor())
        self.panel.models.editor().done.emit(False)
        self.assertIsNone(self.panel.models.editor())

    def test_surveying_with_a_model_from_its_tab(self) -> None:
        QgsProject.instance().removeAllMapLayers()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            self.controller.set_survey_file(Path(folder) / "releve.gpkg")
            self.controller.show_models()
            self.panel.models.btn_create.click()
            self.assertEqual(self.panel.tab(), "capture")
            names = [model.name for model in self.controller.survey_models()]
            self.assertEqual(names, ["Mobilier urbain"])
            QgsProject.instance().removeAllMapLayers()

    def test_several_models_are_ticked_and_ordered(self) -> None:
        self.controller.show_models()
        page = self.panel.models
        self.assertEqual(page.ticked(), ["mobilier"])
        self.assertIn("this model", page.btn_create.text())
        page.boxes["pcrs"].setChecked(True)
        self.assertEqual(page.ticked(), ["pcrs", "mobilier"])  # default priority
        self.assertIn("2 models", page.btn_create.text())
        self.assertFalse(page.up_buttons["mobilier"].isHidden())
        self.assertTrue(page.up_buttons["pcrs"].isHidden())
        page.up_buttons["mobilier"].click()
        self.assertEqual(page.ticked(), ["mobilier", "pcrs"])
        # another tab and back: what was ticked is kept
        self.panel.tabs.setCurrentIndex(0)
        self.panel.tabs.setCurrentIndex(3)
        self.assertEqual(page.ticked(), ["mobilier", "pcrs"])
        for key in ("pcrs", "mobilier"):
            page.boxes[key].setChecked(False)
        self.assertFalse(page.btn_create.isEnabled())

    def test_a_model_of_the_user_is_ticked_then_deleted(self) -> None:
        self.controller.show_models()
        page = self.panel.models
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            source = Path(folder) / "velo.json"
            content = json.loads(BUNDLED_MODELS["mobilier"].read_text(encoding="utf-8"))
            content["name"] = "Inventaire velo de test"
            source.write_text(json.dumps(content), encoding="utf-8")
            path = page.import_model(source)
        self.addCleanup(path.unlink, missing_ok=True)
        key = str(path)
        self.assertIn(key, page.ticked())
        self.assertIn((key, "edit"), page.links)
        self.assertIn((key, "export"), page.links)
        self.assertNotIn(("mobilier", "delete"), page.links)
        page.links[key, "delete"].click()
        self.assertTrue(path.is_file())  # asked twice, without a window
        page.links[key, "delete"].click()
        self.assertFalse(path.is_file())
        self.assertNotIn(key, page.boxes)

    def marked(self) -> bool:
        return not self.panel.tabs.tabIcon(0).isNull()

    def test_a_new_question_brings_the_capture_back(self) -> None:
        for ask in (self.panel.ask_calibration, self.panel.ask_lens):
            self.panel.show_tab("settings")
            ask("A new campaign")
            self.assertEqual(self.panel.tab(), "capture")
            self.assertTrue(self.marked())
            # asked again by a refresh: the user stays where they went
            self.panel.tabs.setCurrentIndex(4)
            ask("A new campaign")
            self.assertEqual(self.panel.tab(), "settings")
            ask("")
            self.assertFalse(self.marked())

    def test_a_question_waits_for_an_edit_or_a_choice_to_end(self) -> None:
        self.controller.show_models()
        self.panel.models.duplicate("mobilier")
        self.panel.ask_calibration("A new campaign")
        self.assertEqual(self.panel.tab(), "models")
        self.assertTrue(self.marked())
        self.panel.ask_calibration("")
        self.panel.models.editor().done.emit(False)
        self.controller.show_survey()
        self.panel.ask_lens("A new lens")
        self.assertEqual(self.panel.tab(), "survey")
        self.assertTrue(self.marked())
        self.panel.ask_lens("")

    def test_links_lead_to_the_other_tabs(self) -> None:
        self.panel.lbl_state.linkActivated.emit("survey")
        self.assertEqual(self.panel.tab(), "survey")
        self.panel.go_to("capture")
        self.panel.btn_options.click()
        self.assertEqual(self.panel.tab(), "settings")
        self.panel.settings.tabRequested.emit("capture")
        self.assertEqual(self.panel.tab(), "capture")

    def test_a_question_stays_in_sight_from_the_other_tabs(self) -> None:
        self.controller.show_models()
        self.panel.models.duplicate("mobilier")
        self.panel.ask_calibration("A new campaign")
        # above the pictures, outside the tabs: the edit of a model keeps its own
        self.assertFalse(self.panel.tabs.isAncestorOf(self.panel.campaign_box))
        self.assertFalse(self.panel.campaign_box.isHidden())
        self.assertEqual(self.panel.tab(), "models")
        self.assertIsNotNone(self.panel.models.editor())
        self.panel.models.editor().done.emit(False)
        self.panel.ask_calibration("")

    def test_the_capture_tab_says_how_objects_are_aimed_at(self) -> None:
        two = self.panel.btn_options.text()
        self.panel.chk_single.setChecked(True)
        self.assertNotEqual(self.panel.btn_options.text(), two)
        self.panel.chk_single.setChecked(False)
        self.assertEqual(self.panel.btn_options.text(), two)

    def test_an_aim_brings_the_capture_back(self) -> None:
        self.controller.show_settings()
        self.controller.on_aimed_main(10.0, -20.0)
        self.assertEqual(self.panel.tab(), "capture")


# the journey tests themselves run in their own module
for base in (TestCalibrationJourney, TestCampaigns, TestTabs):
    for name in dir(TestJourney):
        if name.startswith("test_") and name not in base.__dict__:
            setattr(base, name, None)
del TestJourney
