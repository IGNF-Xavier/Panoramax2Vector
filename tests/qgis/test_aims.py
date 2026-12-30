"""The aims kept with an object, and what can be computed from them again."""

import json
import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from qgis.core import (
    QgsEditFormConfig,
    QgsFeature,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsVectorFileWriter,
    QgsVectorLayer,
    QgsWkbTypes,
)

from panoramax2vector.logic import aims
from panoramax2vector.logic.digitizing import DigitizingSession, SessionState
from panoramax2vector.logic.model_layers import ensure_capture_fields
from panoramax2vector.logic.photogrammetry import LocalFrame, Sighting
from panoramax2vector.processing.recompute_from_aims import RecomputeFromAimsAlgorithm
from panoramax2vector.processing.runner import run_algorithm
from tests.qgis.test_journey import TestJourney

FRAME = LocalFrame(QgsPointXY(2.4, 48.85))


def aim(picture="a", elevation=-10.0, azimuth=90.0, **more) -> Sighting:
    return Sighting(picture, FRAME.to_wgs84(0, 0), azimuth, elevation, **more)


def vertex(*sightings, top=None, height_in_z=True):
    return SimpleNamespace(sightings=list(sightings), top=top, height_in_z=height_in_z)


def objects(text, wkt="Point (2.4 48.85)") -> QgsVectorLayer:
    geometry = QgsGeometry.fromWkt(wkt)
    kind = QgsWkbTypes.displayString(geometry.wkbType())
    layer = QgsVectorLayer(
        f"{kind}?crs=EPSG:4326&field=visees:string(20000)&field=hauteur:double"
        "&field=hauteur_camera_m:double&field=precision_m:double",
        "objects",
        "memory",
    )
    feature = QgsFeature(layer.fields())
    feature.setGeometry(geometry)
    feature["visees"] = text
    layer.dataProvider().addFeatures([feature])
    return layer


class Flat:
    """A level ground at 30 m, without the network."""

    def elevations(self, points):
        return [30.0] * len(points), "flat"


def recompute(layer, **parameters):
    results, context = run_algorithm(
        "recompute_from_aims",
        {
            "INPUT": layer,
            "OUTPUT": "TEMPORARY_OUTPUT",
            **parameters,
        },
    )
    out = context.getMapLayer(results["OUTPUT"])
    feature = next(out.getFeatures())
    return QgsFeature(feature)


def east_of(feature) -> float:
    return FRAME.to_enu(feature.geometry().asPoint())[0]


class TestRecord(unittest.TestCase):
    def test_what_is_kept_is_read_back(self):
        first = aim("a", position_accuracy=0.05, tilt_known=False)
        top = aim("a", elevation=5.0)
        text = aims.record(
            [vertex(first, aim("b"), top=top, height_in_z=False)], 1.73, 1.5, "hero"
        )
        content = aims.parse(text)
        self.assertEqual(content["hauteur_camera_m"], 1.73)
        self.assertEqual(content["correction_cap_deg"], 1.5)
        self.assertEqual(content["objectif"], "hero")
        point = content["points"][0]
        self.assertEqual([s.picture_id for s in point["aims"]], ["a", "b"])
        self.assertEqual(point["aims"][0].position_accuracy, 0.05)
        self.assertFalse(point["aims"][0].tilt_known)
        self.assertEqual(point["top"].elevation, 5.0)
        self.assertFalse(point["top_in_z"])

    def test_anything_else_is_refused(self):
        for text in ("", "{}", "not json", '{"points": []}', "[1]"):
            with self.assertRaises(ValueError, msg=text):
                aims.parse(text)


class TestRecompute(unittest.TestCase):
    def setUp(self):
        real = RecomputeFromAimsAlgorithm.altimetry_class
        RecomputeFromAimsAlgorithm.altimetry_class = Flat
        self.addCleanup(setattr, RecomputeFromAimsAlgorithm, "altimetry_class", real)

    def test_a_new_camera_height_moves_a_single_aim(self):
        elevation = math.degrees(math.atan2(-1.7, 10.0))
        text = aims.record([vertex(aim(elevation=elevation))], 1.7)
        same = recompute(objects(text))
        self.assertAlmostEqual(east_of(same), 10.0, delta=0.05)

        higher = recompute(objects(text), CAMERA_HEIGHT=2.04)
        self.assertAlmostEqual(east_of(higher), 12.0, delta=0.05)
        self.assertEqual(higher["hauteur_camera_m"], 2.04)
        self.assertEqual(aims.parse(higher["visees"])["hauteur_camera_m"], 2.04)

    def test_the_height_follows_the_distance(self):
        foot = math.degrees(math.atan2(-1.7, 10.0))
        top = math.degrees(math.atan2(1.3, 10.0))
        text = aims.record(
            [vertex(aim(elevation=foot), top=aim(elevation=top))], 1.7
        )
        self.assertAlmostEqual(recompute(objects(text))["hauteur"], 3.0, places=1)

    def test_a_turn_is_applied_and_remembered(self):
        elevation = math.degrees(math.atan2(-1.7, 10.0))
        text = aims.record([vertex(aim(elevation=elevation))], 1.7)
        turned = recompute(objects(text), HEADING_SHIFT=90.0)
        east, north = FRAME.to_enu(turned.geometry().asPoint())
        self.assertAlmostEqual(north, -10.0, delta=0.05)
        kept = json.loads(turned["visees"])
        self.assertEqual(kept["correction_cap_deg"], 90.0)
        self.assertEqual(kept["points"][0]["visees"][0]["azimut"], 180.0)

    def test_an_object_without_aims_is_left_alone(self):
        feature = recompute(objects("typed by hand"))
        self.assertEqual(feature.geometry().asPoint(), QgsPointXY(2.4, 48.85))


class TestCapture(TestJourney):
    """What a capture leaves behind."""

    def test_the_aims_are_kept_with_the_object(self) -> None:
        layer = QgsVectorLayer(
            "Point?crs=EPSG:2154&field=visees:string(20000)", "p", "memory"
        )
        config = layer.editFormConfig()
        config.setSuppress(QgsEditFormConfig.FeatureFormSuppress.SuppressOn)
        layer.setEditFormConfig(config)
        QgsProject.instance().addMapLayer(layer)
        self.start(layer)
        self.point()
        content = aims.parse(next(layer.getFeatures())["visees"])
        self.assertEqual(
            [s.picture_id for s in content["points"][0]["aims"]], ["one", "two"]
        )
        self.assertEqual(content["points"][0]["aims"][0].azimuth, 70.0)

    def test_the_vertical_of_the_foot_is_shown_for_the_top(self) -> None:
        self.start(self.memory_layer("Point"))
        self.assertEqual(self.controller.plumb_lines("one"), [])
        self.panel.chk_height.setChecked(True)
        self.controller.session.measure_height = True
        self.point()
        self.assertEqual(self.controller.session.state, SessionState.AWAIT_APEX)
        ((azimuth, elevation, distance),) = self.controller.plumb_lines("one")
        self.assertEqual((azimuth, elevation), (70.0, -16.0))
        self.assertGreater(distance, 1.0)
        self.assertEqual(self.controller.plumb_lines("elsewhere"), [])


class TestLeaningTop(unittest.TestCase):
    """A top aimed beside the vertical of the foot is reported."""

    def test_only_a_top_aside_is_reported(self) -> None:
        session = DigitizingSession()
        session.single_aim = True
        session.measure_height = True
        session.terrain = lambda points: ([0.0] * len(points), "flat")
        said = []
        session.message.connect(lambda text, warning: said.append(warning))
        down = math.degrees(math.atan2(-2.0, 8.0))
        up = math.degrees(math.atan2(1.0, 8.0))
        for turn, warned in ((0.2, False), (6.0, True)):
            session.start()
            session.add_sighting(aim(elevation=down))
            session.add_sighting(aim(elevation=up, azimuth=90.0 + turn))
            self.assertEqual(said[-1], warned, turn)


class TestOlderFiles(unittest.TestCase):
    def test_a_layer_of_an_earlier_version_gets_the_field(self):
        memory = QgsVectorLayer(
            "Point?crs=EPSG:4326&field=campagne:string", "m", "memory"
        )
        self.assertFalse(ensure_capture_fields(memory))  # not a file of the plugin
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = str(Path(folder.name) / "old.gpkg")
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName = "GPKG"
        QgsVectorFileWriter.writeAsVectorFormatV3(
            memory, path, QgsProject.instance().transformContext(), options
        )
        layer = QgsVectorLayer(path, "old", "ogr")
        self.assertTrue(ensure_capture_fields(layer))
        self.assertGreaterEqual(layer.fields().lookupField("visees"), 0)
        self.assertFalse(ensure_capture_fields(layer))


if __name__ == "__main__":
    unittest.main()
