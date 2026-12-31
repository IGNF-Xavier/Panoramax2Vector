"""Aim first, then say what it is, from everything the layers can hold."""

import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from qgis.core import QgsProject
from qgis.gui import QgsAttributeEditorContext, QgsAttributeForm
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import QApplication, QDialog, QLabel

from panoramax2vector.gui.picture_links import PictureLinks
from panoramax2vector.logic.catalogue import table_name, type_field, values_of
from panoramax2vector.service.api_client import parse_candidates
from tests.qgis import test_journey


class TestBySight(test_journey.TestJourney):
    def setUp(self) -> None:
        super().setUp()
        QgsProject.instance().removeAllMapLayers()
        path = str(Path(self.folder.name) / "mine.gpkg")
        self.added = self.controller.create_model(path)
        self.chooser = self.panel.chooser

    def kind(self, label: str):
        return next(
            item for item in self.controller.capture_kinds() if item.label == label
        )

    def locate(self, latitude: float = 48.00002, longitude: float = 2.00005):
        for shot in (test_journey.ONE, test_journey.TWO):
            self.aim_at(shot, longitude, latitude)

    def aim_at(self, shot, longitude: float, latitude: float) -> None:
        self.controller.map_tool.current_picture = shot
        frame = test_journey.LocalFrame(shot.get_geom())
        east, north = frame.to_enu(test_journey.QgsPointXY(longitude, latitude))
        azimuth = test_journey.math.degrees(test_journey.math.atan2(east, north))
        self.controller.handle_aim(azimuth % 360, -10.0, shot)

    def test_aiming_is_enough_to_start(self) -> None:
        self.assertTrue(self.panel.btn_start.isHidden())
        self.assertTrue(self.panel.cbo_layer.isHidden())
        self.assertTrue(self.chooser.isHidden())
        self.locate()
        self.assertFalse(self.chooser.isHidden())
        labels = [item.label for item in self.chooser.items()]
        for wanted in ("Banc", "Potelet", "Candélabre"):
            self.assertIn(wanted, labels)

    def test_no_layer_takes_the_object_before_it_is_named(self) -> None:
        # as in QGIS, where the layer box holds a layer before anything is said
        furniture = QgsProject.instance().mapLayersByName("Mobilier")[0]
        self.panel.cbo_layer.setLayer(furniture)
        self.panel.chk_autosave.setChecked(True)
        self.point()
        self.assertIsNone(self.controller.form)
        self.assertTrue(self.panel.btn_finish.isHidden())
        self.controller.finish_feature()
        self.assertIsNone(self.controller.form)
        self.assertEqual(furniture.featureCount(), 0)

    def test_every_picture_aimed_at_is_kept_with_its_time_and_a_link(self) -> None:
        self.locate()
        self.chooser.chosen.emit(self.kind("Potelet"))
        self.controller.save_form()
        layer = QgsProject.instance().mapLayersByName("Mobilier")[0]
        feature = next(layer.getFeatures())
        photos = json.loads(feature["photos_sources"])
        self.assertEqual(
            [photo["url"].split("pic=")[1] for photo in photos], ["one", "two"]
        )
        self.assertTrue(all(photo["prise_de_vue"] for photo in photos))
        form = QgsAttributeForm(layer, feature, QgsAttributeEditorContext())
        form.show()
        QApplication.processEvents()
        table = next(
            label for label in form.findChildren(QLabel) if "href" in label.text()
        )
        self.assertTrue(table.openExternalLinks())
        # each picture: one link for the plugin, one for the web
        self.assertEqual(table.text().count('<a href="panoramaxqgis:'), 2)
        self.assertEqual(table.text().count('<a href="https://'), 2)
        self.assertIn("18/09/2024", table.text())
        names = [action.name() for action in layer.actions().actions()]
        self.assertIn("Voir la photo 2 dans QGIS", names)
        form.close()

    def test_a_picture_link_is_given_to_the_plugin(self) -> None:
        asked = []
        links = PictureLinks(lambda *request: asked.append(request))
        self.addCleanup(links.unregister)
        QDesktopServices.openUrl(QUrl("panoramaxqgis:abc-12?azimut=70.5&site=-16"))
        QDesktopServices.openUrl(QUrl("panoramaxqgis:abc-12"))
        self.assertEqual(asked, [("abc-12", 70.5, -16.0), ("abc-12", None, None)])

    def test_the_hint_asks_what_it_is(self) -> None:
        self.locate()
        self.assertIn("Say what it is", self.controller.current_hint())

    def test_the_suggested_views_come_from_the_campaign_aimed_in(self) -> None:
        def feature(name, day):
            return {
                "id": name,
                "geometry": {"coordinates": [2.0, 48.0]},
                "properties": {
                    "datetime": f"{day}T10:00:00+00:00",
                    "geovisio:producer": "x",
                    "pers:interior_orientation": {"camera_model": "Max"},
                },
            }

        self.controller._candidates = parse_candidates(
            {"features": [feature("mine", "2025-10-13"), feature("old", "2024-08-18")]}
        )
        context = SimpleNamespace(day="2025-10-13", author="x", camera_model="Max")
        self.controller._aimed["first"] = {"context": context}
        pending = SimpleNamespace(picture_id="first")
        ranked = [SimpleNamespace(picture_id="old"), SimpleNamespace(picture_id="mine")]
        kept = self.controller.of_the_same_campaign(pending, ranked)
        self.assertEqual([item.picture_id for item in kept], ["mine"])
        # nothing of that campaign: better another than nothing
        kept = self.controller.of_the_same_campaign(pending, ranked[:1])
        self.assertEqual([item.picture_id for item in kept], ["old"])

    def test_a_view_of_another_campaign_says_so(self) -> None:
        self.start(self.memory_layer("Point"))
        self.controller.handle_aim(70.0, -16.0, test_journey.ONE)
        mine = self.controller.suggested_title(test_journey.ONE)
        self.assertEqual(mine.format(334), "Suggested: photo 334")
        elsewhere = SimpleNamespace(
            author="someone",
            camera_model="Max",
            get_id=lambda: "elsewhere",
            get_geom=lambda: test_journey.QgsPointXY(2.0, 48.0005),
        )
        title = self.controller.suggested_title(elsewhere).format(334)
        self.assertIn("Other campaign", title)
        self.assertIn("Max", title)
        self.assertNotIn("334", title)

    def test_a_panorama_past_the_object_is_turned_back_to_it(self) -> None:
        self.start(self.memory_layer("Point"))
        # aimed just above the horizon, to the north-east: the ground says nothing
        self.controller.handle_aim(68.0, 0.7, test_journey.ONE)
        origin = self.controller.session.pending.origin
        past = SimpleNamespace(
            get_id=lambda: "past",
            get_geom=lambda: test_journey.QgsPointXY(origin.x() + 0.0004, origin.y()),
        )
        turned = []
        widget = SimpleNamespace(center_on_direction=lambda *aim: turned.append(aim))
        self.controller.turn_to_work(widget, past)
        # that picture is 30 m east: the object is behind it, to the west
        self.assertGreater(turned[-1][0], 180.0)

    def test_the_second_picture_offers_the_campaigns_which_see_it(self) -> None:
        self.start(self.memory_layer("Point"))
        self.controller.handle_aim(70.0, -16.0, test_journey.ONE)
        pending = self.controller.session.pending
        context = self.controller._aimed[pending.picture_id]["context"]
        self.controller._candidates = SimpleNamespace(
            campaigns={
                "mine": (context.day, context.author, context.camera_model),
                "old": ("2025-06-18", "x", "iPhone SE"),
                "older": ("2025-06-18", "x", "iPhone SE"),
            }
        )
        self.controller._seeing = [
            SimpleNamespace(picture_id="old", baseline=6.2),
            SimpleNamespace(picture_id="older", baseline=12.0),
        ]
        viewer = self.controller.viewer
        self.controller._offer_campaigns()
        menu = viewer.cbo_second
        # one line for each campaign, mine said to have nothing
        self.assertEqual(
            [menu.itemText(i) for i in range(menu.count())],
            [
                "Same campaign: no good view of this object",
                "2025-06-18, iPhone SE, 6 m away",
            ],
        )
        self.assertFalse(viewer.second_box.isHidden())
        self.assertEqual(viewer.lbl_second.text(), "Second view:")
        asked = []
        self.controller.map_tool.request_picture_by_id = lambda *args: asked.append(
            args
        )
        viewer.secondCampaignChosen.emit("old")
        self.assertEqual(asked[0][0], "old")
        self.controller._offer_campaigns()
        self.assertEqual(viewer.lbl_second.text(), "Second view: another campaign")
        viewer.secondCampaignChosen.emit("")
        self.assertFalse(self.controller.pinned)
        self.controller.abort_feature()
        self.assertTrue(viewer.second_box.isHidden())

    def test_the_search_only_narrows_the_list(self) -> None:
        self.locate()
        total = len(self.chooser.items())
        self.chooser.search.setText("candela")
        self.assertEqual([i.label for i in self.chooser.items()], ["Candélabre"])
        self.chooser.search.clear()
        self.assertEqual(len(self.chooser.items()), total)

    def test_the_kind_chosen_opens_its_form(self) -> None:
        self.locate()
        self.chooser.chosen.emit(self.kind("Potelet"))
        self.assertIsNotNone(self.controller.form)
        self.assertEqual(self.controller.form_layer.name(), "Mobilier")
        self.assertEqual(self.controller.form.feature()["type"], "Potelet")
        self.controller.save_form()
        layer = QgsProject.instance().mapLayersByName("Mobilier")[0]
        self.assertEqual(layer.featureCount(), 1)
        self.locate(48.00003)
        self.assertEqual(self.chooser.items()[0].label, "Potelet")

    def test_a_form_closed_goes_back_to_the_list(self) -> None:
        self.locate()
        self.chooser.chosen.emit(self.kind("Banc"))
        self.controller.close_form()
        self.assertFalse(self.chooser.isHidden())
        self.chooser.chosen.emit(self.kind("Candélabre"))
        self.assertEqual(self.controller.form.feature()["type"], "Candélabre")

    def test_a_line_goes_on_being_aimed(self) -> None:
        self.locate()
        self.chooser.chosen.emit(self.kind("Barrière"))
        self.assertIsNone(self.controller.form)
        self.assertFalse(self.panel.btn_rechoose.isHidden())
        self.locate(48.00003, 2.00006)
        self.assertEqual(len(self.controller.session.vertices), 2)
        self.controller.finish_feature()
        self.assertEqual(self.controller.form.feature()["type"], "Barrière")

    def test_a_type_the_list_lacks_is_added_and_kept(self) -> None:
        self.locate()
        layer = QgsProject.instance().mapLayersByName("Mobilier")[0]
        self.controller.add_new_type(layer, "Entrée de conteneur")
        self.assertEqual(self.controller.form.feature()["type"], "Entrée de conteneur")
        again = test_journey.QgsVectorLayer(layer.source(), "again", "ogr")
        labels = [label for label, _ in values_of(again, type_field(again))]
        self.assertIn("Entrée de conteneur", labels)

    def test_a_layer_the_model_lacks_is_created(self) -> None:
        self.locate()
        layer = self.controller.add_new_layer("Bornes de recharge", "PointZ")
        self.assertIsNotNone(layer)
        self.assertIn("bornes_de_recharge", layer.source())
        self.assertEqual(self.controller.form_layer.id(), layer.id())

    def test_a_new_layer_does_not_wait_for_the_edits_to_be_saved(self) -> None:
        self.locate()
        self.chooser.chosen.emit(self.kind("Potelet"))
        self.controller.save_form()
        furniture = QgsProject.instance().mapLayersByName("Mobilier")[0]
        self.assertTrue(furniture.isModified())
        # completing the model again would rewrite that table: still refused
        self.assertFalse(
            self.controller.create_model(str(Path(self.folder.name) / "mine.gpkg"))
        )
        self.locate(48.00003)
        layer = self.controller.add_new_layer("Bornes de recharge", "PointZ")
        self.assertIsNotNone(layer, self.panel.lbl_state.text())
        self.controller.save_form()
        self.assertTrue(furniture.commitChanges(), furniture.commitErrors())
        self.assertTrue(layer.commitChanges(), layer.commitErrors())
        self.assertEqual((furniture.featureCount(), layer.featureCount()), (1, 1))

    def test_what_the_list_lacks_is_typed_in_the_panel(self) -> None:
        self.locate()
        windows = set(QApplication.topLevelWidgets())
        self.chooser.search.setText("Bac roulant")
        self.assertEqual(self.chooser.btn_new_type.text(), "Create 'Bac roulant'...")
        self.chooser.btn_new_type.click()
        self.assertEqual(self.chooser.asking(), "type")
        self.assertTrue(self.chooser.browse.isHidden())
        self.assertEqual(self.chooser.txt_name.text(), "Bac roulant")
        self.chooser.btn_form_cancel.click()
        self.assertEqual(self.chooser.asking(), "")
        self.assertFalse(self.chooser.browse.isHidden())
        self.chooser.btn_new_layer.click()
        self.chooser.txt_name.setText("")
        self.chooser.btn_form_create.click()
        self.assertFalse(self.chooser.lbl_new_error.isHidden())
        self.chooser.txt_name.setText("Bornes de recharge")
        self.chooser.btn_form_create.click()
        self.assertEqual(self.chooser.asking(), "")
        self.assertTrue(QgsProject.instance().mapLayersByName("Bornes de recharge"))
        opened = [
            widget
            for widget in set(QApplication.topLevelWidgets()) - windows
            if isinstance(widget, QDialog) and widget.isVisible()
        ]
        self.assertEqual(opened, [])

    def test_the_campaign_shows_with_a_picture(self) -> None:
        self.controller.refresh_camera_height()
        self.assertFalse(self.panel.context_box.isHidden())
        self.assertFalse(self.panel.spin_camera_height.isHidden())
        self.assertFalse(self.panel.btn_calibrate.isHidden())
        self.locate()
        self.assertTrue(self.panel.context_box.isHidden())  # the list is there
        self.chooser.chosen.emit(self.kind("Banc"))
        self.controller.save_form()
        self.assertFalse(self.panel.context_box.isHidden())

    def test_table_names(self) -> None:
        self.assertEqual(table_name("Bornes de recharge"), "bornes_de_recharge")
        self.assertEqual(table_name("Arbres", {"arbres"}), "arbres_2")


# the journey is tested in its own module: not once more here
for _name in dir(test_journey.TestJourney):
    if _name.startswith("test_") and _name not in TestBySight.__dict__:
        setattr(TestBySight, _name, None)

if __name__ == "__main__":
    unittest.main()
