"""The pixel aimed at is kept: a lens, a tilt or a heading can be changed later."""

import json
import unittest

from qgis.core import (
    QgsFeature,
    QgsField,
    QgsPointXY,
    QgsProcessingContext,
    QgsProcessingFeedback,
    QgsProcessingUtils,
)
from qgis.PyQt.QtCore import QPoint, Qt
from qgis.PyQt.QtGui import QPixmap
from qgis.PyQt.QtTest import QTest
from qgis.testing import start_app

from panoramax2vector.gui.panoramax_widget import PanoramaxWidget
from panoramax2vector.logic import aims, lens
from panoramax2vector.logic.aimed_pixel import AimedPixel, lens_from, model_of
from panoramax2vector.logic.detected import detections
from panoramax2vector.logic.field_types import STRING
from panoramax2vector.logic.photogrammetry import LocalFrame, Sighting
from panoramax2vector.processing.recompute_from_aims import (
    RecomputeFromAimsAlgorithm,
)
from tests.qgis import test_journey
from tests.qgis.test_aims import Flat, objects, recompute, vertex
from tests.qgis.test_fallbacks import flat_shot
from tests.qgis.test_warp import SUPERVIEW

start_app()

HERO_FILE = "gopro_hero11_16x9_large.json"


def hero():
    return lens.load_lenses(lens.LENSES_DIR / HERO_FILE)[0]


def apart(first: float, second: float) -> float:
    return abs((first - second + 180.0) % 360.0 - 180.0)


class TestLensKeptAsData(unittest.TestCase):
    def test_every_bundled_lens_is_read_back(self) -> None:
        for one in lens.all_lenses():
            again = lens_from(json.loads(json.dumps(model_of(one))))
            self.assertEqual(again.key, one.key)
            for dx, dy in ((100, 50), (-300, 200)):
                for seen, kept in zip(
                    one.ray(dx, dy, one.width, one.height),
                    again.ray(dx, dy, one.width, one.height),
                ):
                    self.assertAlmostEqual(seen, kept, 9)

    def test_the_warp_of_a_stretched_picture_too(self) -> None:
        warp = lens.from_warp_tag(json.dumps(SUPERVIEW))
        again = lens_from(model_of(warp))
        self.assertEqual(
            again.ray(300, 200, 1920, 1080), warp.ray(300, 200, 1920, 1080)
        )


class TestClick(unittest.TestCase):
    """The kept pixel gives the direction the click gave."""

    def check(self, width: int, height: int, field: float, model) -> None:
        widget = PanoramaxWidget()
        widget.resize(800, 400)
        widget.show()
        pixmap = QPixmap(width, height)
        pixmap.fill()
        widget.setPixmap(pixmap, field)
        widget.initial_heading = 47.0
        widget.set_heading_offset(2.5)
        widget.set_tilt(4.0, -3.0)
        widget.set_lens(model)
        widget.set_aiming_enabled(True)
        got = []
        widget.aimed.connect(lambda az, el: got.append((az, el, widget.aimed_pixel)))
        for position in (QPoint(150, 90), QPoint(420, 260), QPoint(700, 330)):
            QTest.mouseClick(
                widget,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
                position,
            )
        self.assertEqual(len(got), 3)
        for azimuth, elevation, pixel in got:
            found = pixel.direction(model, 2.5)
            self.assertLess(apart(found[0], azimuth), 0.01)
            self.assertAlmostEqual(found[1], elevation, 2)

    def test_in_a_panorama(self) -> None:
        self.check(4096, 2048, 360, None)

    def test_in_a_flat_picture_read_with_a_lens(self) -> None:
        self.check(1920, 1080, 102, hero())


def two_aims(model) -> list:
    """Two flat aims crossing on the ground, with their pixels."""
    frame = LocalFrame(QgsPointXY(2.4, 48.85))
    found = []
    for name, east, heading, x in (("a", 0.0, 20.0, 0.8), ("b", 20.0, 340.0, 0.2)):
        pixel = AimedPixel(x, 0.75, 1920, 1080, 102, heading)
        azimuth, elevation = pixel.direction(model)
        found.append(
            Sighting(
                name,
                frame.to_wgs84(east, 0.0),
                azimuth,
                elevation,
                pixel=pixel,
                model=model_of(model),
                lens="" if model is None else model.name,
            )
        )
    return found


class TestRecord(unittest.TestCase):
    def test_the_pixel_and_the_lens_are_read_back(self) -> None:
        sightings = two_aims(hero())
        text = aims.record([vertex(*sightings)], 1.7)
        content = json.loads(text)
        self.assertEqual(content["version"], 2)
        self.assertEqual(list(content["modeles"]), [hero().key])  # kept once
        read = aims.parse(text)["points"][0]["aims"]
        for before, after in zip(sightings, read):
            azimuth, elevation = after.pixel.direction(lens_from(after.model))
            self.assertLess(apart(azimuth, before.azimuth), 0.01)
            self.assertAlmostEqual(elevation, before.elevation, 2)

    def test_two_models_of_one_name_are_both_kept(self) -> None:
        models: dict = {}
        first = model_of(hero())
        second = {**first, "focal": 0.5}
        self.assertEqual(aims.add_model(models, first), hero().key)
        self.assertEqual(aims.add_model(models, second), f"{hero().key}_2")
        self.assertEqual(aims.add_model(models, dict(first)), hero().key)


class TestRecomputeFromPixels(unittest.TestCase):
    def setUp(self) -> None:
        real = RecomputeFromAimsAlgorithm.altimetry_class
        RecomputeFromAimsAlgorithm.altimetry_class = Flat
        self.addCleanup(setattr, RecomputeFromAimsAlgorithm, "altimetry_class", real)
        self.text = aims.record([vertex(*two_aims(hero()))], 1.7)

    def run_on(self, layer, **parameters):
        context = QgsProcessingContext()
        results, ok = (
            RecomputeFromAimsAlgorithm()
            .create()
            .run(
                {"INPUT": layer, "OUTPUT": "TEMPORARY_OUTPUT", **parameters},
                context,
                QgsProcessingFeedback(),
                {},
                False,
            )
        )
        self.assertTrue(ok)
        out = QgsProcessingUtils.mapLayerFromString(results["OUTPUT"], context)
        return QgsFeature(next(out.getFeatures()))

    def test_the_same_lens_gives_the_same_directions(self) -> None:
        same = recompute(objects(self.text))
        for before, after in zip(
            json.loads(self.text)["points"][0]["visees"],
            json.loads(same["visees"])["points"][0]["visees"],
        ):
            self.assertLess(apart(before["azimut"], after["azimut"]), 0.01)
            self.assertAlmostEqual(before["site"], after["site"], 2)

    def test_changing_the_lens_and_going_back_restores_the_object(self) -> None:
        start = self.run_on(objects(self.text))
        other = self.run_on(objects(self.text), LENS="none")
        self.assertNotAlmostEqual(
            other.geometry().asPoint().y(), start.geometry().asPoint().y(), 6
        )
        kept = json.loads(other["visees"])["points"][0]["visees"][0]
        self.assertIsNone(kept["modele"])
        self.assertEqual(kept["modele_saisie"], hero().key)
        back = self.run_on(objects(other["visees"]), LENS="captured")
        self.assertAlmostEqual(
            back.geometry().asPoint().x(), start.geometry().asPoint().x(), 7
        )
        self.assertAlmostEqual(
            back.geometry().asPoint().y(), start.geometry().asPoint().y(), 7
        )
        restored = json.loads(back["visees"])["points"][0]["visees"][0]
        self.assertEqual(restored["modele"], hero().key)
        self.assertEqual(restored["objectif"], hero().name)
        self.assertNotIn("modele_saisie", restored)

    def test_aims_of_version_1_are_read_but_not_computed_again(self) -> None:
        old = json.loads(self.text)
        old["version"] = 1
        old = json.dumps(old)
        self.assertEqual(len(aims.parse(old)["points"]), 1)  # still recognised
        feature = recompute(objects(old), CAMERA_HEIGHT=3.0)
        self.assertEqual(feature["visees"], old)
        self.assertEqual(feature.geometry().asPoint(), QgsPointXY(2.4, 48.85))


class TestProposedObjects(unittest.TestCase):
    def test_a_box_keeps_its_pixel(self) -> None:
        shot = flat_shot()
        ring = [[1500, 700], [1560, 700], [1560, 900], [1500, 900], [1500, 700]]
        box = {
            "shape": {"type": "Polygon", "coordinates": [ring]},
            "semantics": [{"key": "osm|barrier", "value": "bollard"}],
        }
        (found,) = detections(shot, [box], lens_of=lambda picture: hero())
        sighting = found.sighting
        self.assertAlmostEqual(sighting.pixel.x, 1530 / 1920)
        self.assertAlmostEqual(sighting.pixel.y, 900 / 1080)
        azimuth, elevation = sighting.pixel.direction(lens_from(sighting.model))
        self.assertLess(apart(azimuth, sighting.azimuth), 1e-6)
        self.assertAlmostEqual(elevation, sighting.elevation)


class TestCapture(test_journey.TestJourney):
    def test_a_click_is_kept_with_its_pixel(self) -> None:
        layer = self.memory_layer("Point")
        layer.dataProvider().addAttributes([QgsField(aims.FIELD, STRING)])
        layer.updateFields()
        self.start(layer)
        widget = self.controller.viewer.pano_widget
        widget.resize(800, 400)
        pixmap = QPixmap(2048, 1024)
        pixmap.fill()
        widget.setPixmap(pixmap, 360)
        for shot, azimuth in ((test_journey.ONE, 70.0), (test_journey.TWO, 110.0)):
            widget.aimed_pixel = AimedPixel(
                0.5 + azimuth / 360.0, 0.6, 2048, 1024, 360, 0.0
            )
            self.controller.map_tool.current_picture = shot
            self.controller.on_aimed_main(*widget.aimed_pixel.direction())
        feature = next(layer.getFeatures())
        kept = json.loads(feature["visees"])["points"][0]["visees"]
        self.assertEqual(len(kept), 2)
        for aim in kept:
            self.assertEqual(
                aim["image"], {"largeur": 2048, "hauteur": 1024, "champ_deg": 360.0}
            )
            self.assertIsNone(aim["modele"])
            self.assertAlmostEqual(aim["pixel"]["y"], 0.6)


if __name__ == "__main__":
    unittest.main()
