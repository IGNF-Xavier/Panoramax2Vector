"""The whole path of an object: ready-made layer, aims, form, next one."""

import json
import math
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path
from types import SimpleNamespace

from qgis.PyQt.QtWidgets import QApplication
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsEditFormConfig,
    QgsFeature,
    QgsPointXY,
    QgsProject,
    QgsVectorLayer,
)
from qgis.gui import QgsGui, QgsMapCanvas
from qgis.PyQt.QtGui import QPixmap
from qgis.testing import start_app

from panoramax2vector.gui.digitizing_controller import DigitizingController
from panoramax2vector.gui.dlg_digitizing import DlgDigitizing
from panoramax2vector.gui.dlg_image_viewer import DlgImageViewer
from panoramax2vector.gui.dlg_second_view import DlgSecondView
from panoramax2vector.logic.photogrammetry import (
    LocalFrame,
    Sighting,
    suggest_second_shots,
)
from panoramax2vector.logic.data_model import BUNDLED_MODELS, load_model
from panoramax2vector.logic.model_layers import create_layers
from panoramax2vector.processing.geocode import GeocodeAlgorithm
from panoramax2vector.toolbelt import PlgOptionsManager


def picture(name: str, latitude: float):
    return SimpleNamespace(
        get_id=lambda: name,
        get_sequence_id=lambda: "sequence",
        get_rank_in_sequence=lambda: None,
        get_geom=lambda: QgsPointXY(2.0, latitude),
        get_next=lambda: None,
        get_next_geom=lambda: None,
        get_previous_geom=lambda: None,
        get_field_of_view=lambda: 360,
        get_date=lambda: "18/09/2024",
        heading=0.0,
    )


start_app()

ONE = picture("one", 48.0)
TWO = picture("two", 48.00005)


class TestJourney(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        QgsGui.editorWidgetRegistry().initEditors()

    def setUp(self) -> None:
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.folder.cleanup)
        canvas = QgsMapCanvas()
        self.canvas = canvas
        viewer = DlgImageViewer()
        self.panel = DlgDigitizing()
        second = DlgSecondView()
        viewer.embed_digitizing(panel=self.panel, second_view=second)
        map_tool = SimpleNamespace(
            current_picture=ONE,
            current_pixmap=QPixmap(2048, 1024),
            compute_bearing=lambda first, second: 0.0,
            heading_of=lambda shown: 0.0,
            request_neighbour=lambda *args: None,
            api_client=SimpleNamespace(
                base_url="https://example.invalid",
                request_seeing=lambda *args: None,
                request_candidates=lambda *args: None,
            ),
        )
        self.controller = DigitizingController(
            iface=SimpleNamespace(mapCanvas=lambda: canvas),
            viewer=viewer,
            panel=self.panel,
            map_tool=map_tool,
            second_view=second,
        )
        self.panel.chk_terrain.setChecked(False)  # no network
        self.panel.chk_single.setChecked(False)
        self.panel.chk_height.setChecked(False)
        self.panel.chk_autosave.setChecked(True)
        self.panel.chk_geocode.setChecked(True)
        found = {"adresse": "6 Rue Cart", "code_insee": "94067"}
        geocoder = mock.patch.object(
            GeocodeAlgorithm,
            "geocoder_class",
            mock.Mock(
                return_value=SimpleNamespace(locate=lambda point: found)
            ),
        )
        geocoder.start()
        self.addCleanup(geocoder.stop)
        # nothing surveyed before: one test does not bring back another's file
        for key in ("survey_file", "survey_models", "recent_kinds"):
            PlgOptionsManager.set_value_from_key(key, "")
            self.addCleanup(PlgOptionsManager.set_value_from_key, key, "")
        self.controller.set_enabled(True)
        self.addCleanup(QgsProject.instance().removeAllMapLayers)
        self.addCleanup(self.controller.cleanup)

    def wait(self) -> None:
        """Let what runs in the background finish."""
        end = time.monotonic() + 60
        while self.controller.busy and time.monotonic() < end:
            QApplication.processEvents()
            time.sleep(0.01)
        self.assertFalse(self.controller.busy)

    def memory_layer(self, kind: str) -> QgsVectorLayer:
        layer = QgsVectorLayer(f"{kind}?crs=EPSG:2154", kind, "memory")
        config = layer.editFormConfig()
        config.setSuppress(QgsEditFormConfig.FeatureFormSuppress.SuppressOn)
        layer.setEditFormConfig(config)
        QgsProject.instance().addMapLayer(layer)
        return layer

    def start(self, layer) -> None:
        self.panel.cbo_layer.setLayer(layer)
        self.controller.start_feature()

    def point(self, offset: float = 0.0) -> None:
        """Two aims crossing about 8 m east of the two shots."""
        self.controller.handle_aim(70.0 + offset, -16.0, ONE)
        self.controller.handle_aim(110.0 + offset, -16.0, TWO)

    def test_a_point_is_stored_at_once_and_the_next_one_can_follow(self) -> None:
        layer = self.memory_layer("Point")
        self.start(layer)
        self.point()
        self.assertEqual(layer.featureCount(), 1)
        self.assertTrue(self.controller.session.is_active)
        self.assertEqual(self.controller.session.vertices, [])
        self.point(2.0)
        self.assertEqual(layer.featureCount(), 2)

    def test_a_closed_controller_ignores_the_layers(self) -> None:
        """The panel may outlive it: answering then crashed QGIS 4.4."""
        self.start(self.memory_layer("Point"))
        self.controller.cleanup()
        with mock.patch.object(self.controller, "refresh_camera_height") as asked:
            QgsProject.instance().removeAllMapLayers()
        asked.assert_not_called()

    def test_the_object_is_marked_where_the_second_view_should_see_it(self) -> None:
        self.start(self.memory_layer("Point"))
        self.controller.handle_aim(70.0, -16.0, ONE)
        azimuth, elevation = self.controller.expected_aim(TWO)
        self.assertGreater(azimuth, 90.0)  # south-east of the second shot
        self.assertLess(elevation, 0.0)

    def test_a_suggested_view_is_shown_then_given_back(self) -> None:
        asked = []
        self.controller.map_tool.request_picture_by_id = lambda *args: asked.append(
            args
        )
        self.start(self.memory_layer("Point"))
        self.controller.handle_aim(70.0, -16.0, ONE)
        self.controller.suggested = [SimpleNamespace(picture_id="two")]
        self.controller.show_suggested_view()
        self.assertEqual(asked[0][0], "two")
        self.assertTrue(self.controller.pinned)
        self.controller.drop_suggested_view()
        self.assertFalse(self.controller.pinned)

    def test_a_known_distance_keeps_the_suggestions_near_the_object(self) -> None:
        aim = Sighting("one", QgsPointXY(2.0, 48.0), 90.0, -20.0)
        frame = LocalFrame(aim.origin)
        shots = [("near", frame.to_wgs84(4, 6)), ("far", frame.to_wgs84(4, 55))]
        found = suggest_second_shots(
            aim, 0.0, shots, distance_range=(3.5, 5.5), reach=20.0
        )
        self.assertEqual([item.picture_id for item in found], ["near"])

    def test_a_point_layer_takes_no_second_vertex(self) -> None:
        layer = self.memory_layer("Point")
        self.panel.chk_autosave.setChecked(False)
        self.start(layer)
        self.point()
        self.controller.handle_aim(80.0, -16.0, ONE)
        self.assertEqual(len(self.controller.session.vertices), 1)
        self.assertIsNone(self.controller.session.pending)
        self.controller.on_command("finish")
        self.assertEqual(layer.featureCount(), 1)

    def test_a_multipoint_keeps_every_vertex(self) -> None:
        layer = self.memory_layer("MultiPoint")
        self.start(layer)
        self.point()
        self.point(5.0)
        self.controller.finish_feature()
        feature = next(layer.getFeatures())
        self.assertEqual(len(feature.geometry().asMultiPoint()), 2)

    def test_a_line_needs_two_vertices(self) -> None:
        layer = self.memory_layer("LineString")
        self.start(layer)
        self.point()
        self.assertFalse(self.panel.btn_finish.isEnabled())
        self.point(5.0)
        self.panel.btn_finish.click()
        feature = next(layer.getFeatures())
        self.assertEqual(len(feature.geometry().asPolyline()), 2)

    def third(self, offset: float = 0.0):
        """A third shot, south of the two others, aiming at the same place."""
        shot = picture("three", 47.99995)
        self.controller.map_tool.current_picture = shot
        self.controller.handle_aim(53.0 + offset, -13.0, shot)
        self.controller.map_tool.current_picture = ONE

    def test_the_same_point_can_be_aimed_at_again_from_its_form(self) -> None:
        layer = self.model()["mobilier"]
        self.start(layer)
        self.point()
        before = self.controller.session.last_vertex.point
        self.controller.form.changeAttribute("type", "Potelet")
        self.controller.aim_again()
        self.third()
        vertex = self.controller.session.last_vertex
        self.assertEqual((len(vertex.sightings), vertex.checks), (3, 1))
        self.assertNotEqual(vertex.point, before)
        self.assertIsNotNone(self.controller.form)
        self.controller.save_form()
        feature = next(layer.getFeatures())
        # what was typed is kept, what was measured follows the new position
        self.assertEqual(feature["type"], "Potelet")
        self.assertEqual(feature["methode"], "3 aims")
        self.assertIn("three", feature["source"])
        stored = feature.geometry().constGet()
        to_layer = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem("EPSG:4326"), layer.crs(), QgsProject.instance()
        )
        expected = to_layer.transform(vertex.point)
        self.assertAlmostEqual(stored.x(), expected.x(), 2)
        self.assertAlmostEqual(stored.y(), expected.y(), 2)

    def test_a_checking_aim_can_be_taken_back(self) -> None:
        self.start(self.model()["mobilier"])
        self.point()
        first = self.controller.session.last_vertex.point
        self.controller.aim_again()
        self.third(10.0)
        self.controller.remove_last_aim()
        vertex = self.controller.session.last_vertex
        self.assertEqual((len(vertex.sightings), vertex.checks), (2, 0))
        self.assertAlmostEqual(vertex.point.x(), first.x(), 7)

    def test_three_aims_can_be_asked_for_every_point(self) -> None:
        self.panel.chk_third.setChecked(True)
        self.addCleanup(self.panel.chk_third.setChecked, False)
        self.start(self.model()["mobilier"])
        self.point()
        self.assertIsNone(self.controller.form)  # one aim is still expected
        self.third()
        self.assertEqual(len(self.controller.session.last_vertex.sightings), 3)
        self.assertIsNotNone(self.controller.form)
        self.controller.apply_settings()

    def model(self) -> dict:
        path = str(Path(self.folder.name) / "mobilier.gpkg")
        layers = self.controller.create_model(path)
        model = load_model(BUNDLED_MODELS["mobilier"])
        return {item.table: layer for item, layer in zip(model.layers, layers)}

    def test_the_form_opens_beside_the_pictures_and_is_reused(self) -> None:
        layer = self.model()["mobilier"]
        self.assertEqual(self.panel.source_field(), "source")
        self.start(layer)
        self.point()
        self.assertIsNotNone(self.controller.form)

        self.controller.save_form()  # no type yet
        self.assertEqual(layer.featureCount(), 0)
        self.assertIsNotNone(self.controller.form)

        self.controller.form.changeAttribute("type", "Potelet")
        self.controller.form.changeAttribute("commentaire", "près du 6")
        self.controller.save_form()
        self.assertEqual(layer.featureCount(), 1)
        self.assertIsNone(self.controller.form)
        feature = next(layer.getFeatures())
        self.assertEqual(feature["type"], "Potelet")
        self.assertEqual(feature["methode"], "2 aims")
        self.assertIn("pic=one", feature["url_photo"])
        self.assertIn("two", feature["source"])
        self.assertGreater(feature["precision_m"], 0)
        self.wait()  # the address comes after the object
        feature = next(layer.getFeatures())
        self.assertEqual(feature["adresse"], "6 Rue Cart")
        self.assertEqual(feature["code_insee"], "94067")

        self.point(2.0)
        proposed = self.controller.form.feature()
        self.assertEqual(proposed["type"], "Potelet")
        self.assertNotEqual(proposed["commentaire"], "près du 6")

    def test_leaving_the_form_keeps_the_point(self) -> None:
        layer = self.model()["mobilier"]
        self.start(layer)
        self.point()
        self.controller.on_command("cancel")
        self.assertIsNone(self.controller.form)
        self.assertEqual(len(self.controller.session.vertices), 1)
        self.assertEqual(layer.featureCount(), 0)

    def test_removing_the_layer_closes_the_form(self) -> None:
        layer = self.model()["mobilier"]
        self.start(layer)
        self.point()
        QgsProject.instance().removeMapLayer(layer.id())
        self.assertIsNone(self.controller.form)

    def test_an_obstacle_gets_its_picture_in_the_standard_field(self) -> None:
        layer = self.model()["obstacles"]
        self.start(layer)
        self.point()
        self.controller.form.changeAttribute("typeObstacle", "potelet")
        self.controller.save_form()
        feature = next(layer.getFeatures())
        self.assertEqual(feature["typeObstacle"], "potelet")
        self.assertIn("pic=one", feature["urlMedia"])

    def test_the_height_is_aimed_at_from_the_form(self) -> None:
        layer = self.model()["mobilier"]
        self.start(layer)
        self.controller.handle_aim(70.0, -16.0, ONE)
        self.controller.handle_aim(110.0, -16.0, TWO)
        self.assertIsNotNone(self.controller.form)
        self.assertFalse(self.panel.btn_top.isHidden())
        distance = self.controller.session.last_vertex.result.distances[0]
        foot = self.controller.session.last_vertex.z

        self.controller.handle_aim(70.0, 10.0, ONE)  # not asked for: ignored
        self.assertIsNone(self.controller.session.last_vertex.height)
        self.panel.btn_top.click()
        self.controller.handle_aim(70.0, 10.0, ONE)

        expected = distance * (math.tan(math.radians(10)) + math.tan(math.radians(16)))
        vertex = self.controller.session.last_vertex
        self.assertAlmostEqual(vertex.height, expected, places=6)
        self.assertEqual(vertex.z, foot)
        self.assertFalse(self.controller.measuring_top)
        self.controller.form.changeAttribute("type", "Banc")
        self.controller.save_form()
        saved = next(layer.getFeatures())
        self.assertAlmostEqual(saved["hauteur"], expected, places=2)

    def test_the_model_is_never_overwritten(self) -> None:
        path = Path(self.folder.name) / "model.gpkg"
        crs = QgsCoordinateReferenceSystem("EPSG:2154")
        model = load_model(BUNDLED_MODELS["mobilier"])
        layers = create_layers(path, crs, model)
        self.assertEqual(len(layers), len(model.layers))
        covers = layers[1]
        covers.startEditing()
        feature = QgsFeature(covers.fields())
        feature["nature"] = "03"
        covers.addFeature(feature)
        self.assertTrue(covers.commitChanges())

        again = create_layers(path, crs, model)[1]
        self.assertEqual(again.featureCount(), 1)
        index = again.fields().lookupField("nature")
        self.assertEqual(again.editorWidgetSetup(index).type(), "ValueMap")
        self.assertIn(
            {"Tampon, plaque, chambre": "03"},
            again.editorWidgetSetup(index).config()["map"],
        )

    def test_a_newer_model_completes_the_file(self) -> None:
        path = Path(self.folder.name) / "model.gpkg"
        crs = QgsCoordinateReferenceSystem("EPSG:2154")
        older = {
            "name": "essai",
            "layers": [
                {
                    "table": "poteaux",
                    "title": "Poteaux",
                    "geometry": "PointZ",
                    "symbology": "nature",
                    "fields": [
                        {
                            "name": "nature",
                            "type": "string",
                            "values": [["Bois", "01"]],
                        }
                    ],
                }
            ],
        }
        file = Path(self.folder.name) / "model.json"
        file.write_text(json.dumps(older), encoding="utf-8")
        layer = create_layers(path, crs, load_model(file))[0]
        layer.startEditing()
        feature = QgsFeature(layer.fields())
        feature["nature"] = "01"
        layer.addFeature(feature)
        self.assertTrue(layer.commitChanges())

        older["layers"][0]["fields"][0]["values"] = [["Métal", "02"]]
        older["layers"][0]["fields"].append({"name": "hauteur_max", "type": "number"})
        file.write_text(json.dumps(older), encoding="utf-8")
        newer = create_layers(path, crs, load_model(file))[0]

        self.assertGreaterEqual(newer.fields().lookupField("hauteur_max"), 0)
        self.assertEqual(next(newer.getFeatures())["nature"], "01")
        index = newer.fields().lookupField("nature")
        self.assertEqual(
            newer.editorWidgetSetup(index).config()["map"],
            [{"Bois": "01"}, {"Métal": "02"}],
        )
        self.assertEqual(len(newer.renderer().categories()), 2)

    def test_the_pcrs_codes_are_those_of_the_schema(self) -> None:
        model = load_model(BUNDLED_MODELS["pcrs"])
        fields = {
            (layer.table, field.name): {code for _label, code in field.values}
            for layer in model.layers
            for field in layer.fields
        }
        self.assertEqual(
            fields["affleurant", "nature"], {f"0{n}" for n in range(1, 8)}
        )
        self.assertEqual(len(fields["affleurant", "reseau"]), 18)
        self.assertEqual(fields["mur", "typeMur"], {f"0{n}" for n in range(1, 7)})
        self.assertEqual(
            fields["mur", "precisionPlanimetrique"],
            {"002", "005", "010", "040", "150", "999"},
        )

    def test_a_pcrs_object_gets_its_coded_values(self) -> None:
        path = str(Path(self.folder.name) / "pcrs.gpkg")
        layers = self.controller.create_model(path, str(BUNDLED_MODELS["pcrs"]))
        self.start(layers[0])
        self.point()
        self.controller.form.changeAttribute("nature", "03")
        self.controller.save_form()
        feature = next(layers[0].getFeatures())
        self.assertEqual(feature["nature"], "03")
        self.assertEqual(feature["thematique"], "10")
        self.assertEqual(feature["precisionPlanimetrique"], "999")
        self.assertEqual(feature["dateLeve"].toString("yyyy-MM-dd"), "2024-09-18")
        self.assertTrue(feature["idObjet"])
