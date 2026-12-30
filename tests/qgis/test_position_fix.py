"""Fixing the position of a campaign on landmarks, and measuring the gaps."""

import json
import math
import tempfile
import time
import unittest
from pathlib import Path

from qgis.PyQt.QtWidgets import QApplication
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsEditFormConfig,
    QgsFeature,
    QgsGeometry,
    QgsPointXY,
    QgsProcessingContext,
    QgsProcessingFeedback,
    QgsProcessingUtils,
    QgsProject,
    QgsVectorLayer,
)
from qgis.testing import start_app

from panoramax2vector.gui.wdg_settings import add_ortho, has_ortho
from panoramax2vector.logic import aims, position_fix, shapes, shift_math
from panoramax2vector.logic.calibration import context_from_picture
from panoramax2vector.logic.campaigns import campaign_code, read_campaign, write_campaign
from panoramax2vector.logic.photogrammetry import LocalFrame, Sighting
from panoramax2vector.processing.apply_position_fix import ApplyPositionFixAlgorithm
from panoramax2vector.processing.check_position_fix import CheckPositionFixAlgorithm
from panoramax2vector.processing.compare_positions import (
    ComparePositionsAlgorithm,
    pair,
    statistics,
)
from tests.qgis import test_journey

start_app()

HERE = QgsPointXY(2.0, 48.0)


def run(algorithm, parameters: dict):
    context = QgsProcessingContext()
    context.setProject(QgsProject.instance())
    feedback = QgsProcessingFeedback()
    algorithm.initAlgorithm({})
    results, ok = algorithm.run(parameters, context, feedback, catchExceptions=False)
    assert ok, feedback.textLog()
    layer = QgsProcessingUtils.mapLayerFromString(results["OUTPUT"], context)
    return results, layer, context


def memory(uri: str, rows: list) -> QgsVectorLayer:
    """A layer with these (geometry, attributes) rows."""
    layer = QgsVectorLayer(uri, "layer", "memory")
    features = []
    for geometry, attributes in rows:
        feature = QgsFeature(layer.fields())
        feature.setGeometry(geometry)
        for name, value in attributes.items():
            feature.setAttribute(name, value)
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    return layer


class TestPositionFix(unittest.TestCase):
    def test_a_landmark_moves_the_shot_by_the_gap(self) -> None:
        frame = LocalFrame(HERE)
        computed = frame.to_wgs84(8.0, 0.0)
        true = frame.to_wgs84(10.0, -1.0)
        mark = position_fix.measure(HERE, computed, true, "one")
        self.assertAlmostEqual(mark.east, 2.0, 2)
        self.assertAlmostEqual(mark.north, -1.0, 2)
        shift = position_fix.shift_at([mark], HERE)
        self.assertAlmostEqual(shift[0], 2.0, 2)

    def test_a_landmark_does_not_hold_far_away(self) -> None:
        mark = position_fix.Landmark(2.0, 48.0, 1.0, 1.0)
        near = LocalFrame(HERE).to_wgs84(0.0, position_fix.REACH_M - 5)
        far = LocalFrame(HERE).to_wgs84(0.0, position_fix.REACH_M + 5)
        self.assertIsNotNone(position_fix.shift_at([mark], near))
        self.assertIsNone(position_fix.shift_at([mark], far))

    def test_the_nearest_landmark_weighs_the_most(self) -> None:
        other = LocalFrame(HERE).to_wgs84(150.0, 0.0)
        marks = [
            position_fix.Landmark(2.0, 48.0, 1.0, 0.0),
            position_fix.Landmark(other.x(), other.y(), 3.0, 0.0),
        ]
        self.assertAlmostEqual(position_fix.shift_at(marks, HERE)[0], 1.0, 1)
        self.assertAlmostEqual(position_fix.summary(marks)[0], 2.0)

    def test_text_round_trip(self) -> None:
        marks = [
            position_fix.Landmark(2.0, 48.0, 1.25, -0.5, "one", 60.0, "PCRS")
        ]
        self.assertEqual(position_fix.loads(position_fix.dumps(marks)), marks)
        self.assertEqual(position_fix.loads(None), [])
        self.assertEqual(position_fix.loads("nonsense"), [])

    def test_applying_twice_changes_nothing_and_removing_restores(self) -> None:
        sighting = Sighting("one", HERE, 90.0, -15.0)
        vertex = type(
            "V", (), {"sightings": [sighting], "top": None, "height_in_z": False}
        )()
        text = aims.record([vertex], 2.0)
        marks = [position_fix.Landmark(2.0, 48.0, 2.0, 1.0)]
        fixed, moves = position_fix.refit(text, marks)
        self.assertAlmostEqual(moves[0][0], 2.0, 3)
        kept = aims.parse(fixed)["points"][0]["aims"][0]
        self.assertEqual(kept.shift, (2.0, 1.0))
        again, moves = position_fix.refit(fixed, marks)
        self.assertEqual(moves, [(0.0, 0.0)])
        back, moves = position_fix.refit(again, [])
        self.assertAlmostEqual(moves[0][0], -2.0, 3)
        self.assertNotIn("decalage", back)
        self.assertAlmostEqual(json.loads(back)["points"][0]["visees"][0]["lon"], 2.0)


def mark_at(east: float, north: float, shift: float, time=None):
    where = LocalFrame(HERE).to_wgs84(east, north)
    return position_fix.Landmark(where.x(), where.y(), shift, 0.0, "", time)


class TestDistances(unittest.TestCase):
    """The distances computed without QGIS are those of QGIS."""

    def test_like_qgis_to_the_millimeter(self) -> None:
        for lon, lat in ((2.4272, 48.8478), (-61.2, 14.6), (55.5, -21.1), (0.0, 0.0)):
            frame = LocalFrame(QgsPointXY(lon, lat))
            for east, north in ((3.0, -2.0), (-150.0, 80.0), (0.0, 2000.0)):
                with self.subTest(f"{lon} {lat} {east} {north}"):
                    there = frame.to_wgs84(east, north)
                    ours = shift_math.moved((lon, lat), (east, north))
                    self.assertLess(
                        frame.distance(there, QgsPointXY(*ours)), 0.001
                    )
                    back = shift_math.offset((lon, lat), (there.x(), there.y()))
                    self.assertAlmostEqual(back[0], east, delta=0.001)
                    self.assertAlmostEqual(back[1], north, delta=0.001)


class TestInTime(unittest.TestCase):
    def test_the_shift_follows_the_clock_between_two_landmarks(self) -> None:
        marks = [mark_at(0, 0, 1.0, 100.0), mark_at(200, 0, 3.0, 200.0)]
        middle = LocalFrame(HERE).to_wgs84(20.0, 0.0)  # near the first one
        self.assertAlmostEqual(position_fix.shift_at(marks, middle, 150.0)[0], 2.0, 2)
        self.assertAlmostEqual(position_fix.shift_at(marks, middle, 90.0)[0], 1.0, 2)

    def test_two_passes_in_a_street_keep_each_its_own(self) -> None:
        later = 100.0 + position_fix.REACH_S * 3
        marks = [mark_at(0, 0, 1.0, 100.0), mark_at(0, 0, 5.0, later)]
        self.assertAlmostEqual(position_fix.shift_at(marks, HERE, 130.0)[0], 1.0)
        self.assertAlmostEqual(position_fix.shift_at(marks, HERE, later)[0], 5.0)
        self.assertIsNone(
            position_fix.shift_at(marks, HERE, later - position_fix.REACH_S * 1.5)
        )

    def test_each_landmark_is_checked_by_the_others(self) -> None:
        self.assertEqual(position_fix.check([mark_at(0, 0, 1.0, 0.0)]), ([], 0))
        # a drift as regular as the clock is found again, except at the ends
        marks = [mark_at(n * 100, 0, 1.0 + n, n * 60.0) for n in range(3)]
        found, alone = position_fix.check(marks)
        self.assertEqual(alone, 0)
        self.assertEqual([round(gap, 2) for gap, _ in found], [1.0, 0.0, 1.0])

    def test_marks_of_one_stop_count_once(self) -> None:
        marks = [mark_at(0, 0, 1.0, 0.0), mark_at(3, 0, 1.2, 2.0)]
        self.assertEqual(len(position_fix.stops(marks)), 1)
        self.assertEqual(position_fix.check(marks), ([], 0))

    def test_the_time_of_a_landmark_is_kept(self) -> None:
        marks = [mark_at(0, 0, 1.0, position_fix.parse_time("2024-09-18T10:00:00Z"))]
        self.assertEqual(position_fix.loads(position_fix.dumps(marks))[0].time, 1726653600)
        self.assertIsNone(position_fix.parse_time("18/09/2024"))


class TestState(unittest.TestCase):
    def test_an_object_says_what_the_fix_did_to_it(self) -> None:
        def state(*sightings):
            vertices = [
                type(
                    "V", (), {"sightings": [s], "top": None, "height_in_z": False}
                )()
                for s in sightings
            ]
            return position_fix.status(aims.record(vertices, 2.0))

        plain = Sighting("a", HERE, 0.0, -10.0)
        fixed = Sighting("b", HERE, 0.0, -10.0, shift=(3.0, 4.0), time=60.0)
        rtk = Sighting("c", HERE, 0.0, -10.0, rtk=True)
        self.assertEqual(state(plain), (position_fix.NOT_FIXED, 0.0))
        self.assertEqual(state(fixed), (position_fix.FIXED, 5.0))
        self.assertEqual(state(fixed, plain), (position_fix.PARTLY_FIXED, 5.0))
        self.assertEqual(state(fixed, rtk), (position_fix.FIXED, 5.0))
        self.assertEqual(state(rtk), (position_fix.RTK, 0.0))


class TestCampaignTable(unittest.TestCase):
    def test_a_table_of_an_earlier_version_gets_the_new_columns(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            path = Path(folder) / "releve.gpkg"
            write_campaign(path, {"campagne": "c", "auteur": "a"})
            table = QgsVectorLayer(f"{path}|layername=campagnes_photos", "t", "ogr")
            provider = table.dataProvider()
            provider.deleteAttributes([table.fields().lookupField("recalage_reperes")])
            del table, provider
            self.assertNotIn("recalage_reperes", read_campaign(path, "c"))
            write_campaign(path, {"campagne": "c", "recalage_reperes": "[]"})
            row = read_campaign(path, "c")
            self.assertEqual((row["recalage_reperes"], row["auteur"]), ("[]", "a"))


class TestAlgorithms(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.folder.cleanup)

    def test_objects_are_moved_by_the_fix_of_their_campaign(self) -> None:
        path = Path(self.folder.name) / "releve.gpkg"
        mark = position_fix.Landmark(2.0, 48.0, 2.0, 1.0)
        write_campaign(
            path,
            {"campagne": "c", "recalage_reperes": position_fix.dumps([mark])},
        )
        sighting = Sighting("one", HERE, 90.0, -15.0)
        vertex = type(
            "V", (), {"sightings": [sighting], "top": None, "height_in_z": False}
        )()
        to_plane = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem("EPSG:4326"),
            QgsCoordinateReferenceSystem("EPSG:2154"),
            QgsProject.instance(),
        )
        start = to_plane.transform(LocalFrame(HERE).to_wgs84(8.0, 0.0))
        row = {"campagne": "c", "visees": aims.record([vertex], 2.0)}
        layer = memory(
            "Point?crs=EPSG:2154&field=campagne:string&field=visees:string(0)",
            [
                (QgsGeometry.fromPointXY(start), row),
                (QgsGeometry.fromPointXY(start), {**row, "campagne": "other"}),
            ],
        )
        results, output, _context = run(
            ApplyPositionFixAlgorithm(),
            {"INPUT": layer, "CAMPAIGNS": str(path), "OUTPUT": "memory:"},
        )
        self.assertEqual(results["MOVED"], 1)
        moved, kept = [f.geometry().asPoint() for f in output.getFeatures()]
        self.assertAlmostEqual(kept.x(), start.x(), 3)
        self.assertAlmostEqual(math.hypot(2.0, 1.0), moved.distance(start), 1)

    def test_a_polygon_moves_as_a_whole(self) -> None:
        path = Path(self.folder.name) / "releve.gpkg"
        mark = position_fix.Landmark(2.0, 48.0, 3.0, 0.0)
        write_campaign(
            path,
            {"campagne": "c", "recalage_reperes": position_fix.dumps([mark])},
        )
        vertices = [
            type(
                "V",
                (),
                {
                    "sightings": [Sighting("one", HERE, azimuth, -15.0)],
                    "top": None,
                    "height_in_z": False,
                },
            )()
            for azimuth in (60.0, 90.0, 120.0)
        ]
        ring = "Polygon((700000 6600000, 700010 6600000, 700000 6600010, "
        layer = memory(
            "Polygon?crs=EPSG:2154&field=campagne:string&field=visees:string(0)",
            [
                (
                    QgsGeometry.fromWkt(ring + "700000 6600000))"),
                    {"campagne": "c", "visees": aims.record(vertices, 2.0)},
                )
            ],
        )
        _results, output, _context = run(
            ApplyPositionFixAlgorithm(),
            {"INPUT": layer, "CAMPAIGNS": str(path), "OUTPUT": "memory:"},
        )
        moved = next(output.getFeatures()).geometry()
        before = next(layer.getFeatures()).geometry()
        self.assertAlmostEqual(moved.area(), before.area(), 1)
        self.assertAlmostEqual(
            moved.centroid().asPoint().distance(before.centroid().asPoint()), 3.0, 1
        )
        points = list(moved.vertices())
        self.assertEqual(
            (points[0].x(), points[0].y()), (points[-1].x(), points[-1].y())
        )

    def fixed_surface(self, shape: str, corners: list) -> list:
        """Meters each vertex of a surface closed from three aims moves east.

        The fix drifts between the three aims: 1, 2 and 5 m.
        """
        marks = [mark_at(0, 0, 1.0, 1000.0), mark_at(0, 0, 5.0, 1100.0)]
        vertices = [
            type(
                "V",
                (),
                {
                    "sightings": [Sighting("one", HERE, azimuth, -15.0, time=moment)],
                    "top": None,
                    "height_in_z": False,
                },
            )()
            for azimuth, moment in ((60.0, 1000.0), (90.0, 1025.0), (120.0, 1100.0))
        ]
        ring = ", ".join(
            f"{700000 + x} {6600000 + y}" for x, y in corners + corners[:1]
        )
        layer = memory(
            "Polygon?crs=EPSG:2154&field=campagne:string&field=visees:string(0)",
            [
                (
                    QgsGeometry.fromWkt(f"Polygon(({ring}))"),
                    {
                        "campagne": "c",
                        "visees": aims.record(vertices, 2.0, shape=shape),
                    },
                )
            ],
        )
        _results, output, _context = run(
            ApplyPositionFixAlgorithm(),
            {
                "INPUT": layer,
                "LANDMARKS": position_fix.dumps(marks),
                "CAMPAIGN": "c",
                "OUTPUT": "memory:",
            },
        )
        to_wgs84 = QgsCoordinateTransform(
            layer.crs(),
            QgsCoordinateReferenceSystem("EPSG:4326"),
            QgsProject.instance(),
        )
        before, after = (
            [
                to_wgs84.transform(QgsPointXY(v.x(), v.y()))
                for v in next(source.getFeatures()).geometry().vertices()
            ]
            for source in (layer, output)
        )
        self.assertEqual(len(after), 5)
        self.assertEqual(after[0], after[-1])
        self.after = [LocalFrame(after[0]).to_enu(point) for point in after[:4]]
        return [LocalFrame(a).to_enu(b)[0] for a, b in zip(before, after)]

    def test_each_corner_of_a_closed_surface_gets_its_own_move(self) -> None:
        moved = self.fixed_surface(
            shapes.PARALLELOGRAM, [(0, 0), (4, 0), (5, 2), (1, 2)]
        )
        # the corner which was not aimed at follows the three others: 1 - 2 + 5
        for found, expected in zip(moved, (1.0, 2.0, 5.0, 4.0, 1.0)):
            self.assertAlmostEqual(found, expected, 1)

    def test_a_rectangle_stays_a_rectangle(self) -> None:
        moved = self.fixed_surface(shapes.RECTANGLE, [(0, 0), (4, 0), (4, 2), (0, 2)])
        self.assertAlmostEqual(moved[0], 1.0, 1)
        self.assertAlmostEqual(moved[1], 2.0, 1)
        a, b, c, d = self.after
        side = (b[0] - a[0], b[1] - a[1])
        for start, end in ((b, c), (a, d)):
            across = (end[0] - start[0], end[1] - start[1])
            cosine = (side[0] * across[0] + side[1] * across[1]) / (
                math.hypot(*side) * math.hypot(*across)
            )
            self.assertAlmostEqual(cosine, 0.0, 3)

    def test_a_rectangle_edited_by_hand_keeps_its_shape(self) -> None:
        moved = self.fixed_surface(shapes.RECTANGLE, [(0, 0), (4, 0), (4, 2), (-1, 3)])
        for found, expected in zip(moved, (1.0, 2.0, 5.0, 4.0, 1.0)):
            self.assertAlmostEqual(found, expected, 1)

    def test_the_check_says_how_good_the_fix_is_between_landmarks(self) -> None:
        marks = [mark_at(n * 100, 0, 1.0 + n, n * 60.0) for n in range(3)]
        results, places, _context = run(
            CheckPositionFixAlgorithm(),
            {"LANDMARKS": position_fix.dumps(marks), "OUTPUT": "memory:"},
        )
        self.assertEqual((results["STOPS"], results["CHECKED"]), (3, 3))
        self.assertAlmostEqual(results["MAX"], 1.0, 2)
        self.assertEqual(places.featureCount(), 3)

    def test_the_gaps_are_split_into_shift_and_scatter(self) -> None:
        references = [(700000, 6600000), (700020, 6600000), (700040, 6600000)]
        errors = [(2.0, 1.0), (2.2, 1.0), (1.8, 1.0)]

        def layer(points):
            return memory(
                "Point?crs=EPSG:2154&field=n:integer",
                [
                    (QgsGeometry.fromPointXY(QgsPointXY(x, y)), {"n": i})
                    for i, (x, y) in enumerate(points)
                ],
            )

        results, lines, _context = run(
            ComparePositionsAlgorithm(),
            {
                "INPUT": layer(
                    [
                        (x + dx, y + dy)
                        for (x, y), (dx, dy) in zip(references, errors)
                    ]
                ),
                "REFERENCE": layer(references),
                "OUTPUT": "memory:",
            },
        )
        self.assertEqual(results["COUNT"], 3)
        self.assertAlmostEqual(results["MEAN_EAST"], 2.0, 3)
        self.assertAlmostEqual(results["MEAN_NORTH"], 1.0, 3)
        self.assertAlmostEqual(results["MEDIAN"], math.hypot(2.0, 1.0), 3)
        self.assertLess(results["SCATTER"], 0.21)
        self.assertEqual(lines.featureCount(), 3)

    def test_pairs_by_name_or_by_the_nearest(self) -> None:
        objects = [("a", QgsPointXY(0, 0)), ("b", QgsPointXY(100, 0))]
        references = [("b", QgsPointXY(1, 0)), ("a", QgsPointXY(99, 0))]
        self.assertEqual(sorted(pair(objects, references, 10, False)), [(0, 0), (1, 1)])
        self.assertEqual(sorted(pair(objects, references, 10, True)), [(0, 1), (1, 0)])
        self.assertEqual(pair(objects, references, 0.5, False), [])
        self.assertEqual(statistics([])["COUNT"], 0.0)


class TestFixJourney(test_journey.TestJourney):
    """The steps of the panel, from the landmark to the moved objects."""

    def setUp(self) -> None:
        for key in ("position_fixes", "camera_height_calibration"):
            test_journey.PlgOptionsManager.set_value_from_key(key, "")
            self.addCleanup(
                test_journey.PlgOptionsManager.set_value_from_key, key, ""
            )
        super().setUp()
        for shot in (test_journey.ONE, test_journey.TWO):
            shot.author, shot.camera_model = "somebody", "Max"
        self.addCleanup(self._anonymous)

    @staticmethod
    def _anonymous() -> None:
        for shot in (test_journey.ONE, test_journey.TWO):
            del shot.author, shot.camera_model

    def memory_layer(self, uri: str) -> QgsVectorLayer:
        layer = QgsVectorLayer(uri, "objects", "memory")
        config = layer.editFormConfig()
        config.setSuppress(QgsEditFormConfig.FeatureFormSuppress.SuppressOn)
        layer.setEditFormConfig(config)
        QgsProject.instance().addMapLayer(layer)
        return layer

    def aim_at_a_mark(self) -> None:
        """Two aims crossing on the ground, as without any terrain."""
        self.controller.handle_aim(70.0, -16.0, test_journey.ONE)
        self.assertIsNone(self.controller.fix.measured)  # one is not enough
        self.controller.handle_aim(110.0, -16.0, test_journey.TWO)

    def captured(self) -> QgsVectorLayer:
        source = self.memory_layer(
            "Point?crs=EPSG:2154&field=campagne:string&field=visees:string(0)"
            "&field=recalage:string&field=recalage_m:double"
        )
        source.setCrs(QgsCoordinateReferenceSystem("EPSG:2154"))
        self.start(source)
        self.point()
        self.assertEqual(source.featureCount(), 1)
        return source

    def on_canvas(self, position: QgsPointXY) -> QgsPointXY:
        return QgsCoordinateTransform(
            QgsCoordinateReferenceSystem("EPSG:4326"),
            self.canvas.mapSettings().destinationCrs(),
            QgsProject.instance(),
        ).transform(position)

    def wait(self) -> None:
        """Let the background tasks of the fix finish."""
        end = time.monotonic() + 60
        while self.controller.fix.busy and time.monotonic() < end:
            QApplication.processEvents()
            time.sleep(0.01)
        self.assertFalse(self.controller.fix.busy)

    def apply(self) -> None:
        self.controller.fix.apply()
        self.wait()

    def test_a_campaign_is_fixed_and_its_objects_follow(self) -> None:
        self.canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:2154"))
        layer = self.captured()
        before = QgsPointXY(next(layer.getFeatures()).geometry().asPoint())
        self.assertEqual(
            next(layer.getFeatures())["recalage"], position_fix.NOT_FIXED
        )
        fix = self.controller.fix
        fix.start()
        self.assertTrue(self.panel.fix_box.isVisibleTo(self.panel))
        self.assertTrue(has_ortho(QgsProject.instance()))
        self.aim_at_a_mark()
        self.assertEqual(layer.featureCount(), 1)  # no object made of the aim
        computed = fix.measured[1]
        true = position_fix.moved(computed, (1.5, -0.5))
        self.controller.map_tool.pick(self.on_canvas(true))
        self.assertIsNone(self.controller.map_tool.pick)
        context = context_from_picture(test_journey.ONE)
        self.assertEqual(len(fix.landmarks(context)), 1)
        self.wait()
        self.assertEqual(fix.movable_count, 1)
        self.assertTrue(self.panel.btn_fix_apply.isVisibleTo(self.panel))
        self.apply()
        moved = next(layer.getFeatures())
        self.assertEqual(moved["recalage"], position_fix.FIXED)
        self.assertAlmostEqual(moved["recalage_m"], math.hypot(1.5, 0.5), 1)
        after = QgsPointXY(next(layer.getFeatures()).geometry().asPoint())
        self.assertAlmostEqual(after.distance(before), math.hypot(1.5, 0.5), 1)
        self.assertEqual(fix.movable_count, 0)
        self.assertTrue(campaign_code(context))
        fix.stop()
        self.assertFalse(self.panel.fix_box.isVisibleTo(self.panel))
        shot, shift = fix.position_of(test_journey.ONE)
        self.assertAlmostEqual(shift[0], 1.5, 2)
        self.assertNotEqual(shot, test_journey.ONE.get_geom())

        # removed: the shots and the objects go back
        fix.start()
        fix.remove()
        self.wait()
        self.assertEqual(fix.movable_count, 1)
        self.apply()
        self.assertEqual(
            next(layer.getFeatures())["recalage"], position_fix.NOT_FIXED
        )
        back = QgsPointXY(next(layer.getFeatures()).geometry().asPoint())
        self.assertAlmostEqual(back.distance(before), 0.0, 2)

    def test_a_mark_is_pointed_on_the_layer_of_the_user(self) -> None:
        self.canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:2154"))
        test_journey.PlgOptionsManager.set_value_from_key("fix_reference", "")
        self.addCleanup(
            test_journey.PlgOptionsManager.set_value_from_key, "fix_reference", ""
        )
        captured = self.captured()
        survey = self.memory_layer("Point?crs=EPSG:4326")
        survey.setName("PCRS de la commune")
        fix = self.controller.fix
        fix.start()
        self.assertIn(survey, fix.references())
        self.assertNotIn(captured, fix.references())
        self.assertEqual(self.panel.cbo_fix_reference.currentData(), survey.id())
        self.aim_at_a_mark()
        true = position_fix.moved(fix.measured[1], (1.5, -0.5))
        feature = QgsFeature(survey.fields())
        feature.setGeometry(QgsGeometry.fromPointXY(true))
        survey.dataProvider().addFeatures([feature])
        # a click a few pixels off snaps to the surveyed vertex
        near = self.on_canvas(true)
        near.setX(near.x() + 3 * self.canvas.mapSettings().mapUnitsPerPixel())
        self.controller.map_tool.pick(near)
        mark = fix.landmarks(context_from_picture(test_journey.ONE))[0]
        self.assertEqual(mark.reference, "PCRS de la commune")
        self.assertAlmostEqual(mark.east, 1.5, 2)
        self.assertAlmostEqual(mark.north, -0.5, 2)
        self.wait()
        fix.stop()

    def test_what_covers_the_reference_comes_back(self) -> None:
        self.captured()
        fix = self.controller.fix
        fix.start()
        root = QgsProject.instance().layerTreeRoot()
        names = {layer.name(): layer.id() for layer in fix.references()}
        fix.set_reference(names["BD ORTHO (IGN)"])
        fine = root.findLayer(names["Orthophoto très haute résolution (IGN)"])
        self.assertFalse(fine.itemVisibilityChecked())
        fix.stop()
        self.assertTrue(fine.itemVisibilityChecked())
        test_journey.PlgOptionsManager.set_value_from_key("fix_reference", "")

    def test_a_point_far_from_the_mark_is_refused(self) -> None:
        self.captured()
        fix = self.controller.fix
        fix.start()
        self.aim_at_a_mark()
        far = position_fix.moved(fix.measured[1], (80.0, 0.0))
        self.controller.map_tool.pick(self.on_canvas(far))
        self.assertEqual(fix.landmarks(context_from_picture(test_journey.ONE)), [])
        self.assertIsNotNone(self.controller.map_tool.pick)  # try again
        fix.stop()
        self.assertIsNone(self.controller.map_tool.pick)


class TestOrtho(unittest.TestCase):
    def test_the_fine_orthophoto_lies_above_the_other(self) -> None:
        project = QgsProject.instance()
        project.removeAllMapLayers()
        self.addCleanup(project.removeAllMapLayers)
        self.assertTrue(add_ortho(project))
        self.assertTrue(has_ortho(project))
        names = [node.name() for node in project.layerTreeRoot().children()]
        self.assertLess(
            names.index("Orthophoto très haute résolution (IGN)"),
            names.index("BD ORTHO (IGN)"),
        )
        add_ortho(project)
        self.assertEqual(len(project.mapLayers()), 2)


# the journey is tested in its own file
for name in [n for n in vars(test_journey.TestJourney) if n.startswith("test_")]:
    setattr(TestFixJourney, name, None)
del name
