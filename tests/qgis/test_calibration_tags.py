"""The calibrations the tags of a picture carry, applied by the interface."""

import json
import unittest

from qgis.core import QgsEditFormConfig, QgsPointXY, QgsProject, QgsVectorLayer
from qgis.testing import start_app

from panoramax2vector.logic import aims, position_fix
from panoramax2vector.logic.calibration import context_from_picture
from panoramax2vector.model.picture import Picture
from panoramax2vector.processing.detect_objects import DetectObjectsAlgorithm
from tests.qgis import test_journey

start_app()


def tag(key: str, **value) -> dict:
    return {"key": key, "value": json.dumps({"v": 1, **value})}


HEIGHT = tag("camera:height", m=1.35, methode="ruban", statut="saisie")
SHIFT = tag("position:shift", e=1.5, n=-0.5, ref="PCRS", origine="repere", jeu="a1")
ATTITUDE = tag("camera:attitude", tangage=4.0, roulis=-1.0, source="gopro")


def picture(name: str, latitude: float, *tags, **properties) -> Picture:
    """A picture as the instance describes it."""
    return Picture(
        {
            "id": name,
            "collection": "sequence",
            "geometry": {"type": "Point", "coordinates": [2.0, latitude]},
            "links": [],
            "properties": {
                "view:azimuth": 0.0,
                "datetime": "2026-12-07T09:15:00+00:00",
                "geovisio:producer": "somebody",
                "pers:interior_orientation": {
                    "field_of_view": 360,
                    "camera_model": "Max",
                },
                "semantics": list(tags),
                **properties,
            },
        }
    )


class TestTaggedPictures(unittest.TestCase):
    def test_the_tag_comes_before_what_the_instance_publishes(self) -> None:
        found = picture("a", 48.0, ATTITUDE, **{"pers:pitch": 9.0, "pers:roll": 9.0})
        self.assertEqual((found.pitch, found.roll), (4.0, -1.0))
        self.assertEqual(picture("a", 48.0, **{"pers:pitch": 9.0}).pitch, 9.0)
        self.assertFalse(picture("a", 48.0).has_tilt())

    def test_without_landmarks_the_aims_keep_the_shift_of_the_tags(self) -> None:
        """Fixing then removing landmarks gives the fix of the tags back."""
        record = json.dumps(
            {
                "version": 2,
                "hauteur_camera_m": 1.2,
                "points": [
                    {
                        "visees": [
                            {
                                "photo": "a",
                                "lon": 2.0,
                                "lat": 48.0,
                                "azimut": 0.0,
                                "site": -10.0,
                                "decalage": [3.0, 1.0],
                                "decalage_tag": [1.5, -0.5],
                            }
                        ]
                    }
                ],
            }
        )
        text, moves = position_fix.refit(record, [])
        aim = json.loads(text)["points"][0]["visees"][0]
        self.assertEqual(aim["decalage"], [1.5, -0.5])
        self.assertEqual(moves, [(-1.5, -1.5)])
        self.assertEqual(aims.parse(text)["points"][0]["aims"][0].tag_shift, (1.5, -0.5))
        # once more: nothing moves
        self.assertEqual(position_fix.refit(text, [])[1], [(0.0, 0.0)])

    def test_a_checked_height_of_the_geopackage_comes_before_the_tag(self) -> None:
        settings = DetectObjectsAlgorithm._settings
        row = {"hauteur_camera_m": 2.1, "hauteur_origine": "étalonnée"}
        self.assertEqual(settings(row, 2.0, 1.35)[0], 2.1)
        row["hauteur_origine"] = "par défaut non vérifiée"
        self.assertEqual(settings(row, 2.0, 1.35)[0], 1.35)
        self.assertEqual(settings(row, 2.0)[0], 2.1)
        self.assertEqual(settings({}, 2.0, 1.35)[0], 1.35)


class TestTagsInTheInterface(test_journey.TestJourney):
    """A campaign whose pictures carry their calibrations."""

    def setUp(self) -> None:
        for key in ("position_fixes", "camera_height_calibration"):
            test_journey.PlgOptionsManager.set_value_from_key(key, "")
            self.addCleanup(
                test_journey.PlgOptionsManager.set_value_from_key, key, ""
            )
        super().setUp()

    def show(self, shot: Picture) -> None:
        self.controller.map_tool.current_picture = shot
        self.controller.on_picture_displayed(shot)

    def test_the_height_of_the_tag_is_used_and_said(self) -> None:
        self.show(picture("a", 48.0, HEIGHT))
        self.assertEqual(self.controller.height_source, "tag")
        self.assertAlmostEqual(self.controller.session.camera_height, 1.35)
        self.assertTrue(self.controller.height_is_checked())
        # a picture of the campaign without the tag keeps it
        self.show(picture("b", 48.00005))
        self.assertEqual(self.controller.height_source, "tag")
        self.assertAlmostEqual(self.controller.session.camera_height, 1.35)

    def test_a_height_nobody_measured_is_to_be_checked(self) -> None:
        self.show(picture("a", 48.0, tag("camera:height", m=1.4, statut="par_defaut")))
        self.assertEqual(self.controller.height_source, "tag_unchecked")
        self.assertFalse(self.controller.height_is_checked())

    def test_a_height_entered_here_is_kept_and_the_gap_is_shown(self) -> None:
        shot = picture("a", 48.0, HEIGHT)
        self.show(shot)
        self.panel.spin_camera_height.setValue(1.8)
        self.controller.record_height(1.8, context_from_picture(shot))
        self.show(shot)
        self.assertEqual(self.controller.height_source, "recorded")
        self.assertAlmostEqual(self.controller.session.camera_height, 1.8)
        said = self.panel.lbl_height.text()
        self.assertIn("1", said)
        self.assertIn("35", said)

    def test_the_shift_of_the_tag_moves_the_shooting_position(self) -> None:
        shot = picture("a", 48.0, SHIFT)
        where, shift = self.controller.fix.position_of(shot)
        self.assertEqual(shift, (1.5, -0.5))
        self.assertNotEqual(where, QgsPointXY(2.0, 48.0))
        self.show(shot)
        self.assertIn("1.6", self.panel.lbl_position.text().replace(",", "."))

    def test_landmarks_set_here_replace_the_tags(self) -> None:
        shot = picture("a", 48.0, SHIFT)
        context = context_from_picture(shot)
        self.controller.fix.context = context
        mark = position_fix.Landmark(
            2.0, 48.0, 3.0, 1.0, "a", position_fix.shot_time(shot)
        )
        self.controller.fix.store([mark])
        self.controller.fix.context = None
        self.assertEqual(self.controller.fix.position_of(shot)[1], (3.0, 1.0))

    def test_an_aim_keeps_the_shift_used_and_the_one_of_the_tag(self) -> None:
        layer = QgsVectorLayer(
            "Point?crs=EPSG:2154&field=visees:string(0)&field=recalage:string",
            "objects",
            "memory",
        )
        config = layer.editFormConfig()
        config.setSuppress(QgsEditFormConfig.FeatureFormSuppress.SuppressOn)
        layer.setEditFormConfig(config)
        QgsProject.instance().addMapLayer(layer)
        self.start(layer)
        for shot, azimuth in (
            (picture("a", 48.0, SHIFT), 70.0),
            (picture("b", 48.00005, SHIFT), 110.0),
        ):
            self.controller.map_tool.current_picture = shot
            self.controller.handle_aim(azimuth, -16.0, shot)
        feature = next(layer.getFeatures())
        kept = json.loads(feature["visees"])["points"][0]["visees"]
        self.assertEqual([aim["decalage"] for aim in kept], [[1.5, -0.5]] * 2)
        self.assertEqual([aim["decalage_tag"] for aim in kept], [[1.5, -0.5]] * 2)
        self.assertEqual(feature["recalage"], position_fix.FIXED)

    def test_an_unreadable_tag_is_said_and_ignored(self) -> None:
        shot = picture(
            "a",
            48.0,
            {"key": "camera:height", "value": "{"},
            tag("position:shift", e=80, n=0),
        )
        self.show(shot)
        said = self.panel.lbl_position.text()
        self.assertIn("camera:height", said)
        self.assertIn("position:shift", said)
        self.assertEqual(self.controller.height_source, "default")
        self.assertEqual(self.controller.fix.position_of(shot)[1], (0.0, 0.0))

    def test_a_picture_without_any_tag_behaves_as_before(self) -> None:
        shot = picture("a", 48.0)
        self.show(shot)
        self.assertEqual(self.controller.height_source, "default")
        self.assertEqual(self.controller.ignored_tags(shot), "")
        self.assertEqual(self.controller.fix.position_of(shot)[1], (0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
