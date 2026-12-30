"""What is missing, chosen or unreadable: worked around, said, and left as it is."""

import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from qgis.core import (
    QgsEditFormConfig,
    QgsFeature,
    QgsField,
    QgsGeometry,
    QgsPointXY,
    QgsProcessingContext,
    QgsProcessingException,
    QgsProcessingFeedback,
    QgsProcessingUtils,
    QgsProject,
    QgsVectorLayer,
)
from qgis.PyQt.QtGui import QImage, QPixmap
from qgis.testing import start_app

from panoramax2vector.gui import position_fix_flow
from panoramax2vector.logic import aims, lens, position_fix
from panoramax2vector.logic.calibration import context_from_picture
from panoramax2vector.logic.campaigns import read_campaign, write_campaign
from panoramax2vector.logic.detected import detections
from panoramax2vector.logic.field_types import STRING
from panoramax2vector.logic.lens_choice import chosen_lens, lens_setting
from panoramax2vector.logic.locate import locate
from panoramax2vector.logic.photogrammetry import (
    LocalFrame,
    Sighting,
    pixel_to_angles,
)
from panoramax2vector.model.picture import Picture
from panoramax2vector.processing import detect_objects
from panoramax2vector.processing.recompute_from_aims import (
    RecomputeFromAimsAlgorithm,
)
from panoramax2vector.processing.runner import run_algorithm
from panoramax2vector.service.api_client import ApiClient
from panoramax2vector.toolbelt import PlgOptionsManager
from tests.qgis import test_journey
from tests.qgis.test_aims import Flat, aim, objects, recompute, vertex
from tests.qgis.test_calibration_tags import picture
from tests.qgis.test_warp import SUPERVIEW

start_app()

CAMERA = {
    "projection_type": "perspective",
    "width": 1920,
    "height": 1080,
    "focal": 0.6,
    "k1": -0.1,
    "k2": 0.01,
}


def bare(name: str = "bare", **properties) -> Picture:
    """A picture which says nothing of its optics."""
    return Picture(
        {
            "id": name,
            "collection": "sequence",
            "geometry": {"type": "Point", "coordinates": [2.0, 48.0]},
            "links": [],
            "properties": {
                "view:azimuth": 0.0,
                "datetime": "2026-12-07T09:15:00+00:00",
                "exif": None,
                **properties,
            },
        }
    )


def flat_shot(**properties) -> Picture:
    return picture(
        "flat",
        48.0,
        **{
            "pers:interior_orientation": {
                "field_of_view": 102,
                "camera_model": "HERO11 Black",
                "sensor_array_dimensions": [1920, 1080],
            },
            **properties,
        },
    )


class TestPictureWithoutOptics(unittest.TestCase):
    def test_it_is_loaded(self) -> None:
        shot = bare()
        self.assertIsNone(shot.get_field_of_view())
        self.assertEqual(detections(shot, []), [])

    def test_its_shape_says_whether_it_is_a_panorama(self) -> None:
        shot = bare()
        shot.settle_field(4000, 3000)
        self.assertIsNone(shot.get_field_of_view())
        shot.settle_field(4000, 2000)
        self.assertEqual(shot.get_field_of_view(), 360)
        given = flat_shot()
        given.settle_field(4000, 2000)
        self.assertEqual(given.get_field_of_view(), 102)


class TestSharedLenses(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        environment = {k: v for k, v in os.environ.items() if k != "APPDATA"}
        environment["XDG_CONFIG_HOME"] = folder.name
        patched = mock.patch.dict(os.environ, environment, clear=True)
        patched.start()
        self.addCleanup(patched.stop)
        empty = mock.patch.object(
            lens, "user_lenses_dir", lambda: self.root / "nothing"
        )
        empty.start()
        self.addCleanup(empty.stop)
        self.shared = self.root / "streetcam2panoramax" / "objectifs"
        self.shared.mkdir(parents=True)

    def write(self, name: str, content: dict) -> None:
        (self.shared / name).write_text(json.dumps(content), encoding="utf-8")

    def test_the_folder_follows_xdg_config_home(self) -> None:
        self.assertEqual(lens.streetcam_lenses_dir(), self.shared)

    def test_a_stretched_entry_is_read_as_a_warp(self) -> None:
        self.write(
            "warp.json",
            {"Stretched one": SUPERVIEW, "Wide": {"field": "S", "images": []}},
        )
        self.write("cameras.json", {"Shared one": CAMERA})
        self.write("broken.json", {"Broken one": {**CAMERA, "focal": -1}})
        self.write("bad.json", {"Bad warp": {"type": "polynomial", "camera": CAMERA}})
        problems = []
        found = {item.key: item for item in lens.all_lenses(problems)}
        self.assertIn("Shared one", found)
        self.assertIsInstance(found["Stretched one"], lens.Warp)
        self.assertNotIn("Wide", found)
        self.assertNotIn("Bad warp", found)
        said = " ".join(problems)
        self.assertIn(f"Wide: {lens.STRETCHED}", said)
        self.assertIn("broken.json", said)
        self.assertIn("Broken one", said)
        self.assertIn("Bad warp", said)


class TestChosenLensOfProposedObjects(unittest.TestCase):
    def setUp(self) -> None:
        PlgOptionsManager.set_value_from_key("lens_choices", "")
        self.addCleanup(PlgOptionsManager.set_value_from_key, "lens_choices", "")
        (self.hero,) = lens.load_lenses(
            lens.LENSES_DIR / "gopro_hero11_16x9_large.json"
        )

    def test_the_direction_is_the_one_of_a_click(self) -> None:
        shot = flat_shot()
        ring = [[1500, 700], [1560, 700], [1560, 900], [1500, 900], [1500, 700]]
        box = {
            "shape": {"type": "Polygon", "coordinates": [ring]},
            "semantics": [{"key": "osm|barrier", "value": "bollard"}],
        }
        PlgOptionsManager.set_value_from_key(
            "lens_choices", json.dumps({lens_setting(shot): self.hero.key})
        )
        with mock.patch.object(detect_objects, "all_lenses", lambda: [self.hero]):
            reader = detect_objects._lens_reader({})
        self.assertEqual(reader(shot), self.hero)
        (found,) = detections(shot, [box], lens_of=reader)
        clicked = pixel_to_angles(1920 + 1530, 900, 1920, 1080, 102, 0.0, self.hero)
        self.assertAlmostEqual(found.sighting.azimuth, clicked[0])
        self.assertAlmostEqual(found.sighting.elevation, clicked[1])
        (ideal,) = detections(shot, [box])
        self.assertNotAlmostEqual(found.sighting.azimuth, ideal.sighting.azimuth, 1)

    def test_no_choice_leaves_the_lens_of_the_picture(self) -> None:
        self.assertIsNone(chosen_lens(flat_shot(), {}, [self.hero]))


class TestUnreadableData(unittest.TestCase):
    def test_what_counts_as_unreadable(self) -> None:
        for text in (None, "", "[]", "NULL"):
            self.assertFalse(position_fix.unreadable(text), text)
        self.assertTrue(position_fix.unreadable("{oops"))

    def test_aims_of_an_unknown_version_are_not_rewritten(self) -> None:
        text = aims.record([vertex(aim())], 1.7)
        later = text.replace('"version":2', '"version":9')
        with self.assertRaises(ValueError):
            aims.parse(later)
        with self.assertRaises(ValueError):
            position_fix.refit(later, [])
        for broken in (later, "{oops"):
            feature = recompute(objects(broken), CAMERA_HEIGHT=3.0)
            self.assertEqual(feature["visees"], broken)
            self.assertEqual(feature.geometry().asPoint(), QgsPointXY(2.4, 48.85))

    def test_the_campaign_record_keeps_unreadable_landmarks(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            path = str(Path(folder) / "survey.gpkg")
            write_campaign(path, {"campagne": "c", "recalage_reperes": "{oops"})
            run_algorithm(
                "register_campaign",
                {
                    "DATABASE": path,
                    "CAMPAIGN": "c",
                    "LANDMARKS": "[]",
                    "SHIFT_COUNT": 0,
                    "HEIGHT": 1.5,
                },
            )
            row = read_campaign(path, "c")
        self.assertEqual(row["recalage_reperes"], "{oops")
        self.assertEqual(row["hauteur_camera_m"], 1.5)


class Warnings(QgsProcessingFeedback):
    def __init__(self) -> None:
        super().__init__()
        self.said = []

    def pushWarning(self, warning: str) -> None:
        self.said.append(warning)


class TestOneCampaignAtATime(unittest.TestCase):
    def setUp(self) -> None:
        real = RecomputeFromAimsAlgorithm.altimetry_class
        RecomputeFromAimsAlgorithm.altimetry_class = Flat
        self.addCleanup(setattr, RecomputeFromAimsAlgorithm, "altimetry_class", real)
        down = math.degrees(math.atan2(-1.7, 10.0))
        self.text = aims.record([vertex(aim(elevation=down))], 1.7)
        self.layer = QgsVectorLayer(
            "Point?crs=EPSG:4326&field=visees:string(20000)&field=campagne:string",
            "objects",
            "memory",
        )
        for code in ("first", "second"):
            feature = QgsFeature(self.layer.fields())
            feature.setGeometry(QgsGeometry.fromWkt("Point (2.4 48.85)"))
            feature["visees"], feature["campagne"] = self.text, code
            self.layer.dataProvider().addFeatures([feature])

    def run_on(self, **parameters):
        context, feedback = QgsProcessingContext(), Warnings()
        results, ok = (
            RecomputeFromAimsAlgorithm()
            .create()
            .run(
                {
                    "INPUT": self.layer,
                    "OUTPUT": "TEMPORARY_OUTPUT",
                    "CAMERA_HEIGHT": 2.04,
                    **parameters,
                },
                context,
                feedback,
                {},
                False,
            )
        )
        self.assertTrue(ok)
        out = QgsProcessingUtils.mapLayerFromString(results["OUTPUT"], context)
        found = {
            f["campagne"]: (f.geometry().asPoint(), str(f["visees"]))
            for f in out.getFeatures()
        }
        return found, feedback.said

    def test_the_objects_of_the_other_campaigns_are_unchanged(self) -> None:
        found, said = self.run_on(CAMPAIGN="first")
        self.assertEqual(found["second"], (QgsPointXY(2.4, 48.85), self.text))
        self.assertNotEqual(found["first"][0], QgsPointXY(2.4, 48.85))
        kept = json.loads(found["first"][1])["points"][0]["visees"][0]
        self.assertEqual(kept["hauteur_m"], 2.04)
        self.assertEqual(said, [])

    def test_a_height_is_refused_without_the_campaign_it_belongs_to(self) -> None:
        with self.assertRaises(QgsProcessingException) as refused:
            self.run_on()
        self.assertIn("first, second", str(refused.exception))

    def test_without_height_nor_turn_every_object_is_computed(self) -> None:
        found, said = self.run_on(CAMERA_HEIGHT=None)
        self.assertEqual(len(found), 2)
        self.assertEqual(said, [])


class TestObjectOfSeveralCampaigns(unittest.TestCase):
    def setUp(self) -> None:
        real = RecomputeFromAimsAlgorithm.altimetry_class
        RecomputeFromAimsAlgorithm.altimetry_class = Flat
        self.addCleanup(setattr, RecomputeFromAimsAlgorithm, "altimetry_class", real)
        frame = LocalFrame(QgsPointXY(2.4, 48.85))
        self.aims = [
            Sighting(
                name,
                frame.to_wgs84(east, 0.0),
                azimuth,
                -7.0,
                campaign=code,
                camera=camera,
                camera_height=height,
                heading_offset=offset,
            )
            for name, east, azimuth, code, camera, height, offset in (
                ("a", 0.0, 45.0, "first", "Max", 1.7, 0.0),
                ("b", 20.0, 315.0, "second", "HERO", 2.5, 1.5),
            )
        ]
        self.text = aims.record([vertex(*self.aims)], 1.7)

    def test_the_settings_of_each_camera_are_noted(self) -> None:
        said = aims.per_camera(self.text)
        for part in ("first (Max)", "second (HERO)", "1.70", "2.50", "+1.5"):
            self.assertIn(part, said)
        alone = aims.record([vertex(self.aims[0])], 1.7)
        self.assertEqual(aims.per_camera(alone), "")
        self.assertEqual(aims.per_camera("{oops"), "")

    def test_a_height_only_changes_the_aims_of_its_campaign(self) -> None:
        layer = objects(self.text)
        layer.dataProvider().addAttributes([QgsField("campagne", STRING)])
        layer.updateFields()
        context, feedback = QgsProcessingContext(), Warnings()
        results, ok = (
            RecomputeFromAimsAlgorithm()
            .create()
            .run(
                {
                    "INPUT": layer,
                    "OUTPUT": "TEMPORARY_OUTPUT",
                    "CAMPAIGN": "second",
                    "CAMERA_HEIGHT": 2.04,
                    "HEADING_SHIFT": 1.0,
                },
                context,
                feedback,
                {},
                False,
            )
        )
        self.assertTrue(ok)
        out = QgsProcessingUtils.mapLayerFromString(results["OUTPUT"], context)
        feature = next(out.getFeatures())
        kept = json.loads(feature["visees"])["points"][0]["visees"]
        self.assertEqual([item["hauteur_m"] for item in kept], [1.7, 2.04])
        self.assertEqual([item["azimut"] for item in kept], [45.0, 316.0])
        self.assertEqual([item["correction_cap_deg"] for item in kept], [0.0, 2.5])
        self.assertEqual(feature["hauteur_camera_m"], 1.7)
        self.assertIn("2.04", feature["calcul_campagnes"])
        (warned,) = feedback.said
        self.assertIn("calcul_campagnes", warned)

    def test_the_fix_of_a_campaign_moves_its_aims_only(self) -> None:
        mark = position_fix.Landmark(2.4, 48.85, 2.0, 1.0)
        fixed, moves = position_fix.refit(self.text, [mark], campaign="second")
        kept = json.loads(fixed)["points"][0]["visees"]
        self.assertNotIn("decalage", kept[0])
        self.assertEqual(kept[1]["decalage"], [2.0, 1.0])
        self.assertAlmostEqual(moves[0][0], 1.0, 3)  # the mean over both aims
        self.assertIn("2.24", aims.per_camera(fixed))


class TestHeightOfEachAim(unittest.TestCase):
    def test_a_single_aim_uses_the_height_of_its_own_camera(self) -> None:
        down = math.degrees(math.atan2(-2.0, 10.0))
        sighting = Sighting("a", QgsPointXY(2.0, 48.0), 90.0, down, camera_height=2.5)
        located = locate(
            [sighting], 0.5, 1.0, 2.0, lambda points: ([0.0] * len(points), "flat")
        )
        east, _north = LocalFrame(sighting.origin).to_enu(located.result.point)
        self.assertAlmostEqual(east, 12.5, delta=0.1)


class TestSecondViewpointOfAnotherCampaign(test_journey.TestJourney):
    def setUp(self) -> None:
        for key in ("position_fixes", "camera_height_calibration"):
            PlgOptionsManager.set_value_from_key(key, "")
            self.addCleanup(PlgOptionsManager.set_value_from_key, key, "")
        super().setUp()

    def show(self, shot: Picture) -> None:
        self.controller.map_tool.current_picture = shot
        self.controller.on_picture_displayed(shot)

    def test_each_aim_keeps_the_height_of_its_campaign(self) -> None:
        here = picture("a", 48.0)
        there = picture("b", 48.00005, datetime="2026-11-02T09:15:00+00:00")
        self.controller.record_height(1.9, context_from_picture(here))
        self.controller.record_height(2.5, context_from_picture(there))
        layer = QgsVectorLayer(
            "Point?crs=EPSG:2154&field=visees:string(0)&field=hauteur_camera_m:double"
            "&field=campagne:string&field=calcul_campagnes:string(0)",
            "objects",
            "memory",
        )
        config = layer.editFormConfig()
        config.setSuppress(QgsEditFormConfig.FeatureFormSuppress.SuppressOn)
        layer.setEditFormConfig(config)
        QgsProject.instance().addMapLayer(layer)
        # each camera was mounted its own way
        library = self.controller.calibration_library
        library.record(context_from_picture(here, 0.0))
        library.record(context_from_picture(there, 3.0))
        self.show(here)
        self.assertEqual(self.controller.offset_of(there), 3.0)
        self.start(layer)
        self.controller.handle_aim(70.0, -16.0, here)
        self.controller.handle_aim(110.0, -16.0, there)  # in the second view
        self.controller.on_command("finish")  # two campaigns: not saved at once
        feature = next(layer.getFeatures())
        kept = json.loads(feature["visees"])["points"][0]["visees"]
        self.assertEqual([item["hauteur_m"] for item in kept], [1.9, 2.5])
        self.assertEqual(feature["hauteur_camera_m"], 1.9)
        self.assertEqual([item["correction_cap_deg"] for item in kept], [0.0, 3.0])
        codes = [item["campagne"] for item in kept]
        self.assertNotEqual(*codes)
        self.assertEqual(feature["campagne"], codes[0])
        for part in (*codes, "1.90", "2.50", "+3.0"):
            self.assertIn(part, feature["calcul_campagnes"])

    def test_unreadable_landmarks_stop_the_fix(self) -> None:
        flow = self.controller.fix
        stored = {"recalage_reperes": "{oops"}
        with (
            mock.patch.object(
                position_fix_flow, "geopackage_of", lambda layer: Path("survey.gpkg")
            ),
            mock.patch.object(
                position_fix_flow, "read_campaign", lambda path, code: stored
            ),
            mock.patch.object(self.panel, "set_message") as said,
        ):
            self.show(picture("a", 48.0))
            flow.start()
            self.assertFalse(flow.active)
            self.assertIn("recalage_reperes", said.call_args.args[0])
            self.assertIn("recalage_reperes", flow.describe(picture("a", 48.0)))

    def test_the_panel_names_the_lenses_not_offered(self) -> None:
        controller, panel = self.controller, self.controller.panel
        controller.lens_problems = [f"cameras.json: Wide: {lens.STRETCHED}"]
        said = controller.lenses_left_aside()
        self.assertIn("Wide", said)
        self.assertNotIn(lens.STRETCHED, said)
        panel.set_lenses([], aside=said)
        self.assertFalse(panel.lbl_lens_aside.isHidden())
        self.assertEqual(panel.lbl_lens_aside.text(), said)
        panel.set_lenses(None, aside=said)
        self.assertTrue(panel.lbl_lens_aside.isHidden())


class TestShapeOfAPictureLoadedAside(unittest.TestCase):
    def test_the_second_view_reads_a_panorama_too(self) -> None:
        image = QImage(200, 100, QImage.Format.Format_RGB32)
        image.fill(0)
        client = ApiClient(base_url="http://127.0.0.1:9")
        got = []
        client._request = lambda url, done: done(b"{}")
        client._request_picture(
            "url",
            lambda found: bare(),
            lambda shot, pixmap: got.append(shot),
            lambda url: QPixmap.fromImage(image),
        )
        self.assertEqual(got[0].get_field_of_view(), 360)


if __name__ == "__main__":
    unittest.main()
