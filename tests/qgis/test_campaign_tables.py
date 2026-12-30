"""Metadata of campaigns: named landmarks, kept pictures, priorities."""

import json
import tempfile
import unittest
from pathlib import Path

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsEditFormConfig,
    QgsPointXY,
    QgsProject,
    QgsVectorLayer,
)
from qgis.PyQt.QtGui import QPixmap
from qgis.testing import start_app

from panoramax2vector.logic import position_fix
from panoramax2vector.logic.aimed_pixel import model_of
from panoramax2vector.logic.calibration import context_from_picture
from panoramax2vector.logic.campaigns import (
    SHOTS_TABLE,
    campaign_code,
    read_campaign,
    read_shots,
    table_source,
    write_campaign,
    write_shots,
)
from panoramax2vector.logic.data_model import BUNDLED_MODELS, load_model
from panoramax2vector.logic.lens_choice import (
    chosen_lens,
    lens_record,
    lens_setting,
    recorded_lens,
)
from panoramax2vector.logic.model_layers import create_layers
from panoramax2vector.logic.photogrammetry import LocalFrame
from panoramax2vector.processing.runner import run_algorithm
from panoramax2vector.toolbelt import PlgOptionsManager
from tests.qgis import test_journey
from tests.qgis.test_calibration_tags import ATTITUDE, HEIGHT, SHIFT, picture
from tests.qgis.test_pixel import hero

start_app()

FRAME = LocalFrame(QgsPointXY(2.0, 48.0))


def mark(north: float, east_gap: float, active: bool = True, time=None):
    """A landmark measured that far north, which shifts to the east."""
    shot = FRAME.to_wgs84(0.0, north)
    computed = FRAME.to_wgs84(5.0, north)
    true = FRAME.to_wgs84(5.0 + east_gap, north)
    found = position_fix.measure(shot, computed, true, "a", time, "PCRS")
    return found if active else _set_aside(found)


def _set_aside(landmark):
    record = json.loads(position_fix.dumps([landmark]))
    record[0]["actif"] = False
    return position_fix.loads(json.dumps(record))[0]


class TestNamedLandmarks(unittest.TestCase):
    def test_each_is_a_named_object(self) -> None:
        text = position_fix.dumps([mark(0, 1.0, time=60.0), mark(100, 2.0)])
        first, second = json.loads(text)
        self.assertEqual(
            sorted(first),
            sorted("id type publie calcule vrai photo heure ref actif".split()),
        )
        self.assertEqual((first["id"], second["id"]), ("r1", "r2"))
        self.assertEqual(first["type"], position_fix.GROUND_MARK)
        self.assertEqual(first["heure"], "1970-01-01T00:01:00.000Z")
        again = position_fix.loads(text)
        self.assertAlmostEqual(again[0].east, 1.0, 2)
        self.assertEqual((again[0].time, again[1].time), (60.0, None))
        self.assertEqual(position_fix.dumps(again), text)

    def test_a_name_once_given_is_kept(self) -> None:
        kept = position_fix.loads(position_fix.dumps([mark(0, 1.0), mark(9, 1.0)]))
        added = json.loads(position_fix.dumps(kept[1:] + [mark(20, 1.0)]))
        self.assertEqual([one["id"] for one in added], ["r2", "r1"])

    def test_the_positional_list_of_before_cannot_be_read(self) -> None:
        old = '[[2.0,48.0,1.0,0.5,"a",null,""]]'
        self.assertEqual(position_fix.loads(old), [])
        self.assertTrue(position_fix.unreadable(old))


class TestLandmarkSetAside(unittest.TestCase):
    """It is kept, and counts for nothing."""

    def test_it_shifts_nothing(self) -> None:
        here = FRAME.to_wgs84(0.0, 0.0)
        landmarks = [mark(0, 1.0), mark(10, 9.0, active=False)]
        east, _north = position_fix.shift_at(landmarks, here)
        self.assertAlmostEqual(east, 1.0, 2)
        self.assertEqual(position_fix.summary(landmarks)[2], 0.0)
        self.assertEqual(len(position_fix.stops(landmarks)), 1)

    def test_alone_it_leaves_the_tags_in_charge(self) -> None:
        shot = picture("a", 48.0, SHIFT)
        self.assertEqual(
            position_fix.shift_for(shot, [mark(0, 9.0, active=False)]), (1.5, -0.5)
        )

    def test_objects_go_back_to_the_fix_of_their_tags(self) -> None:
        aim = {"photo": "a", "lon": 2.0, "lat": 48.0, "decalage_tag": [1.5, -0.5]}
        text = json.dumps({"version": 2, "points": [{"visees": [aim]}]})
        aside, _moves = position_fix.refit(text, [mark(0, 9.0, active=False)])
        self.assertEqual(
            json.loads(aside)["points"][0]["visees"][0]["decalage"], [1.5, -0.5]
        )


class TestKeptPictures(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "releve.gpkg"

    def record(self, **values) -> None:
        run_algorithm(
            "register_campaign",
            {"DATABASE": str(self.path), "CAMPAIGN": "c", **values},
        )

    def shot(self, name: str, **values) -> dict:
        here = FRAME.to_wgs84(0.0, 0.0)
        return {
            "photo": name,
            "prise_de_vue": "2026-12-07T09:15:00+00:00",
            "lon": here.x(),
            "lat": here.y(),
            "tangage": 4.0,
            "roulis": -1.0,
            "source_attitude": "gopro",
            "rtk": 0,
            "decalage_tag_est_m": 1.5,
            "decalage_tag_nord_m": -0.5,
            **values,
        }

    def fixes(self) -> dict:
        return {
            row["photo"]: (row["decalage_est_m"], row["decalage_origine"])
            for row in read_shots(self.path, "c")
        }

    def test_the_fix_of_each_follows_the_landmarks(self) -> None:
        self.record(PICTURES=json.dumps([self.shot("a"), self.shot("b", rtk=1)]))
        self.assertEqual(self.fixes(), {"a": (1.5, "tag"), "b": (0.0, "")})
        landmarks = position_fix.dumps([mark(0, 3.0)])
        self.record(LANDMARKS=landmarks)
        self.assertEqual(self.fixes()["a"], (3.0, "repere"))
        self.record(LANDMARKS="[]")
        self.assertEqual(self.fixes()["a"], (1.5, "tag"))

    def test_a_picture_aimed_at_again_has_one_row(self) -> None:
        self.record(PICTURES=json.dumps([self.shot("a")]))
        self.record(PICTURES=json.dumps([self.shot("a", tangage=2.0)]))
        (row,) = read_shots(self.path, "c")
        self.assertEqual((row["tangage"], row["source_attitude"]), (2.0, "gopro"))

    def test_landmarks_which_cannot_be_read_leave_the_fixes(self) -> None:
        write_campaign(self.path, {"campagne": "c", "recalage_reperes": "{oops"})
        write_shots(self.path, "c", [self.shot("a")], None)
        (row,) = read_shots(self.path, "c")
        self.assertIsNone(row["decalage_est_m"])


class TestKeptLens(unittest.TestCase):
    """What the GeoPackage keeps of the lens, for another computer."""

    def shot(self, *tags) -> object:
        return picture(
            "flat",
            48.0,
            *tags,
            **{
                "pers:interior_orientation": {
                    "field_of_view": 102,
                    "camera_model": "HERO11 Black",
                    "sensor_array_dimensions": [1920, 1080],
                }
            },
        )

    def test_priorities(self) -> None:
        shot, model = self.shot(), hero()
        kept = json.dumps(model_of(model))
        # nothing chosen: nothing applied
        self.assertIsNone(chosen_lens(shot, {}, []))
        # the GeoPackage, even for a lens unknown on this computer
        self.assertEqual(chosen_lens(shot, {}, [], kept).focal, model.focal)
        # the choice made here comes first
        here = {lens_setting(shot): ""}
        self.assertIsNone(chosen_lens(shot, here, [model], kept))
        self.assertIsNone(chosen_lens(shot, {}, [model], "null"))

    def test_what_is_written(self) -> None:
        shot = self.shot()
        self.assertIsNone(lens_record(shot, {}, None))
        choice = {lens_setting(shot): hero().key}
        self.assertEqual(
            json.loads(lens_record(shot, choice, hero()))["cle"], hero().key
        )
        self.assertEqual(lens_record(shot, {lens_setting(shot): ""}, None), "null")

    def test_a_model_of_another_shape_is_not_applied(self) -> None:
        square = {**model_of(hero()), "width": 4, "height": 3}
        self.assertEqual(recorded_lens(json.dumps(square), self.shot()), (False, None))
        self.assertEqual(recorded_lens("{oops", self.shot()), (False, None))


class TestPanel(test_journey.TestJourney):
    """Settings first, then the GeoPackage, then what the pictures say."""

    def setUp(self) -> None:
        # read by the controller as it starts: nothing known on this computer
        for key in (
            "camera_height_calibration",
            "heading_calibration",
            "position_fixes",
            "lens_choices",
        ):
            before = PlgOptionsManager.get_value_from_key(key, "", str)
            PlgOptionsManager.set_value_from_key(key, "")
            self.addCleanup(PlgOptionsManager.set_value_from_key, key, before)
        super().setUp()
        self.one = picture("one", 48.0, ATTITUDE, HEIGHT, SHIFT)
        self.two = picture("two", 48.00005, ATTITUDE, HEIGHT, SHIFT)
        self.code = campaign_code(context_from_picture(self.one))
        self.path = Path(self.folder.name) / "releve.gpkg"
        self.layer = create_layers(
            self.path,
            QgsCoordinateReferenceSystem("EPSG:2154"),
            load_model(BUNDLED_MODELS["mobilier"]),
        )[0]
        config = self.layer.editFormConfig()
        config.setSuppress(QgsEditFormConfig.FeatureFormSuppress.SuppressOn)
        self.layer.setEditFormConfig(config)
        QgsProject.instance().addMapLayer(self.layer)
        self.controller.map_tool.current_picture = self.one
        self.controller.map_tool.current_pixmap = QPixmap(2048, 1024)

    def test_a_capture_keeps_the_pictures_aimed_at(self) -> None:
        self.start(self.layer)
        self.controller.handle_aim(70.0, -16.0, self.one)
        self.controller.handle_aim(110.0, -16.0, self.two)
        self.wait()
        self.assertEqual(self.layer.featureCount(), 1)
        rows = {row["photo"]: row for row in read_shots(self.path, self.code)}
        self.assertEqual(sorted(rows), ["one", "two"])
        self.assertEqual((rows["one"]["tangage"], rows["one"]["roulis"]), (4.0, -1.0))
        self.assertEqual(rows["one"]["source_attitude"], "gopro")
        self.assertEqual(
            (rows["one"]["decalage_est_m"], rows["one"]["decalage_origine"]),
            (1.5, "tag"),
        )
        self.assertTrue(self.panel.lbl_storage.isHidden())

    def test_the_table_of_pictures_is_never_a_capture_layer(self) -> None:
        write_shots(self.path, self.code, [{"photo": "a"}], None)
        source = table_source(self.path, SHOTS_TABLE)
        # even added to the project by hand
        QgsProject.instance().addMapLayer(QgsVectorLayer(source, "t", "ogr"))
        found = self.controller.load_tables(str(self.path))
        self.assertNotIn(source, [layer.source() for layer in found])

    def test_a_layer_outside_a_geopackage_is_said(self) -> None:
        self.start(self.memory_layer("Point"))
        self.controller.show_campaign()
        self.assertFalse(self.panel.lbl_storage.isHidden())

    def test_height(self) -> None:
        self.panel.cbo_layer.setLayer(self.layer)
        self.assertEqual(self.controller.height_of(self.one)[0], 1.35)  # the tag
        write_campaign(
            self.path,
            {
                "campagne": self.code,
                "hauteur_camera_m": 1.62,
                "hauteur_origine": "saisie",
            },
        )
        self.controller.campaign = ""
        self.assertEqual(self.controller.height_of(self.one)[0], 1.62)
        self.controller.record_height(1.8, context_from_picture(self.one))
        self.assertEqual(self.controller.height_of(self.one)[0], 1.8)

    def test_heading(self) -> None:
        write_campaign(self.path, {"campagne": self.code, "correction_cap_deg": 3.0})
        self.panel.cbo_layer.setLayer(self.layer)
        # the layer was chosen as it was added, before this row was written
        self.controller._on_layer_chosen(self.layer)
        self.assertEqual(self.controller.heading_offset, 3.0)
        context = context_from_picture(self.one)
        context.offset = -2.0
        self.controller.calibration_library.record(context)
        self.controller.calibration_key = None
        self.controller.refresh_calibration_status()
        self.assertEqual(self.controller.heading_offset, -2.0)

    def test_position(self) -> None:
        context = context_from_picture(self.one)
        self.panel.cbo_layer.setLayer(self.layer)
        fix = self.controller.fix
        self.assertEqual(fix.position_of(self.one)[1], (1.5, -0.5))  # the tag
        write_campaign(
            self.path,
            {
                "campagne": self.code,
                "recalage_reperes": position_fix.dumps([mark(0, 3.0)]),
            },
        )
        fix._read.clear()
        self.assertEqual(len(fix.landmarks(context)), 1)
        fix._fixes[self.code] = position_fix.dumps([mark(0, 1.0), mark(1, 1.0)])
        self.assertEqual(len(fix.landmarks(context)), 2)

    def test_lens_of_another_computer(self) -> None:
        flat = TestKeptLens().shot()
        code = campaign_code(context_from_picture(flat))
        self.panel.cbo_layer.setLayer(self.layer)
        self.assertTrue(self.controller.lens_unanswered(flat))
        write_campaign(
            self.path,
            {"campagne": code, "objectif_modele": json.dumps(model_of(hero()))},
        )
        self.controller._records.clear()
        self.assertEqual(self.controller.lens_of(flat).focal, hero().focal)
        self.assertFalse(self.controller.lens_unanswered(flat))
        self.assertEqual(
            read_campaign(self.path, code)["objectif_modele"][:7], '{"cle":'
        )


if __name__ == "__main__":
    unittest.main()
