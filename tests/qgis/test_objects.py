"""Objects proposed from the boxes published with the pictures."""

import json
import math
import time
import unittest
from unittest import mock

from qgis.PyQt.QtCore import QPoint, QPointF, Qt
from qgis.PyQt.QtGui import QColor, QPixmap
from qgis.PyQt.QtTest import QTest
from qgis.PyQt.QtWidgets import QApplication
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsEditorWidgetSetup,
    QgsFeature,
    QgsField,
    QgsGeometry,
    QgsProject,
    QgsRectangle,
    QgsVectorLayer,
    QgsPointXY,
    QgsProcessingContext,
    QgsProcessingException,
    QgsProcessingFeedback,
    QgsProcessingUtils,
)
from qgis.testing import start_app

from panoramax2vector.gui.panoramax_widget import PanoramaxWidget
from panoramax2vector.gui.objects_flow import label_of
from panoramax2vector.logic import aims
from panoramax2vector.logic.capture_layers import set_target
from panoramax2vector.logic.detected import SIGN_TAG, read_box
from panoramax2vector.logic.field_types import STRING
from panoramax2vector.logic.photogrammetry import LocalFrame
from panoramax2vector.model.picture import Picture
from panoramax2vector.processing.detect_objects import DetectObjectsAlgorithm
from tests.qgis import test_journey

start_app()

ORIGIN = QgsPointXY(2.437, 48.861)
CAMERA_HEIGHT = 1.6
WIDTH, HEIGHT = 5760, 2880
SIGN_SIZE = 0.7


def _box(code, camera, sign, heading=0.0):
    """The box of a sign (east, north, above ground) seen from a camera."""
    east, north = sign[0] - camera[0], sign[1] - camera[1]
    distance = math.hypot(east, north)
    azimuth = math.degrees(math.atan2(east, north))
    turn = (azimuth - heading + 180.0) % 360.0 - 180.0
    scale = WIDTH / 360.0
    x = WIDTH / 2 + turn * scale
    low, high = (
        math.degrees(math.atan2(sign[2] + side - CAMERA_HEIGHT, distance))
        for side in (-SIGN_SIZE / 2, SIGN_SIZE / 2)
    )
    top, bottom = HEIGHT / 2 - high * scale, HEIGHT / 2 - low * scale
    half = (bottom - top) / 2
    ring = [
        [x - half, top],
        [x + half, top],
        [x + half, bottom],
        [x - half, bottom],
        [x - half, top],
    ]
    return {
        "shape": {"type": "Polygon", "coordinates": [ring]},
        "semantics": [
            {"key": "osm|traffic_sign", "value": "yes"},
            {"key": "osm|traffic_sign", "value": code},
            {"key": "detection_confidence[osm|traffic_sign=yes]", "value": "0.9"},
            {"key": f"classification_confidence[osm|traffic_sign={code}]", "value": "1.0"},
        ],
    }


def _picture(number, camera, boxes, day="2026-10-01"):
    where = LocalFrame(ORIGIN).to_wgs84(*camera)
    return {
        "id": f"picture-{day}-{number}",
        "collection": f"sequence-{day}",
        "geometry": {"type": "Point", "coordinates": [where.x(), where.y()]},
        "links": [],
        "properties": {
            "datetime": f"{day}T10:00:{number:02d}+00:00",
            "view:azimuth": 0,
            "geovisio:producer": "somebody",
            "pers:interior_orientation": {
                "field_of_view": 360,
                "camera_model": "Max",
                "sensor_array_dimensions": [WIDTH, HEIGHT],
            },
            "annotations": boxes,
        },
    }


def _street(signs, day="2026-10-01", cameras=4):
    """Pictures every 8 m going north, each boxing the signs ahead of it."""
    return [
        _picture(
            number,
            (0.0, 8.0 * number),
            [
                _box(code, (0.0, 8.0 * number), place)
                for code, place in signs
                if place[1] - 8.0 * number > 2
            ],
            day,
        )
        for number in range(cameras)
    ]


def _drawn(tags, camera, place, top=1.0):
    """A box a person drew around an object standing on the ground."""
    east, north = place[0] - camera[0], place[1] - camera[1]
    distance = math.hypot(east, north)
    scale = WIDTH / 360.0
    turn = (math.degrees(math.atan2(east, north)) + 180.0) % 360.0 - 180.0
    x = WIDTH / 2 + turn * scale
    low, high = (
        HEIGHT / 2 - math.degrees(math.atan2(z - CAMERA_HEIGHT, distance)) * scale
        for z in (0.0, top)
    )
    ring = [[x - 20, high], [x + 20, high], [x + 20, low], [x - 20, low], [x - 20, high]]
    return {
        "shape": {"type": "Polygon", "coordinates": [ring]},
        "semantics": [{"key": k, "value": v} for k, v in tags],
    }


def _objects(boxed, cameras=4):
    """Pictures every 8 m going north, each object boxed in the ones listed."""
    return [
        _picture(
            number,
            (0.0, 8.0 * number),
            [
                _drawn(tags, (0.0, 8.0 * number), place)
                for tags, place, pictures in boxed
                if number in pictures
            ],
        )
        for number in range(cameras)
    ]


BENCH = [("osm|amenity", "bench"), ("osm|material", "wood")]
BOLLARD = [("osm|barrier", "bollard")]


class _Client:
    pictures: list = []

    def __init__(self, url):
        self.url = url

    def get(self, endpoint, params):
        return {"features": list(self.pictures)}


class _Algorithm(DetectObjectsAlgorithm):
    client_class = _Client


def _run(pictures, **parameters):
    _Client.pictures = pictures
    algorithm = _Algorithm().create()
    context = QgsProcessingContext()
    results, ok = algorithm.run(
        {
            "EXTENT": "2.436,2.438,48.860,48.862 [EPSG:4326]",
            "OUTPUT": "TEMPORARY_OUTPUT",
            **parameters,
        },
        context,
        QgsProcessingFeedback(),
        {},
        False,
    )
    assert ok
    layer = QgsProcessingUtils.mapLayerFromString(results["OUTPUT"], context)
    return results, [
        (LocalFrame(ORIGIN).to_enu(f.geometry().asPoint()), dict(zip(f.fields().names(), f.attributes())))
        for f in layer.getFeatures()
    ]


class TestDetectObjects(unittest.TestCase):
    def test_the_national_code_of_a_sign_is_kept(self):
        found = read_box(_box("FR:B1", (0, 0), (3, 10, 2.3)))
        self.assertEqual(found, (SIGN_TAG, "FR:B1", 0.9, False))
        # detected, its code still to be computed by the instance
        yes = {
            "semantics": [
                {"key": "osm|traffic_sign", "value": "yes"},
                {"key": "detection_confidence[osm|traffic_sign=yes]", "value": "0.8"},
            ]
        }
        self.assertEqual(read_box(yes), (SIGN_TAG, "", 0.8, False))

    def test_any_tag_is_read_as_published(self):
        # whoever drew the box chose it: no list of objects is assumed
        box = {"semantics": [{"key": "osm|amenity", "value": "charging_station"}]}
        self.assertEqual(read_box(box), ("osm|amenity=charging_station", "", 1.0, True))
        own = {"semantics": [{"key": "osm|my_thing", "value": "gnome"}]}
        self.assertEqual(read_box(own)[0], "osm|my_thing=gnome")
        # the tag naming the object is picked among those describing it
        described = {
            "semantics": [
                {"key": "osm|material", "value": "wood"},
                {"key": "osm|amenity", "value": "bench"},
            ]
        }
        self.assertEqual(read_box(described)[0], "osm|amenity=bench")
        shop = {"semantics": [{"key": "osm|shop", "value": "bakery"}]}
        self.assertEqual(read_box(shop, {"osm|shop=*"})[0], "")

    def test_an_object_framed_once_is_placed_by_its_foot(self):
        results, found = _run(
            _objects([(BENCH, (3.0, 14.0), {1})]), CAMERA_HEIGHT=CAMERA_HEIGHT
        )
        ((east, north), values), = found
        self.assertAlmostEqual(east, 3.0, delta=0.2)
        self.assertAlmostEqual(north, 14.0, delta=0.3)
        self.assertEqual(
            (values["vues"], values["une_visee"], values["sans_position"]), (1, 1, 0)
        )
        self.assertEqual(values["tags"], "amenity=bench; material=wood")
        # other pictures to aim at it again, those taken before first
        self.assertEqual(values["voisines"].split(";")[0], "picture-2026-10-01-0")

    def test_two_frames_make_two_aims(self):
        _, found = _run(_objects([(BENCH, (5.0, 20.0), {1, 2})]))
        ((east, north), values), = found
        self.assertAlmostEqual(east, 5.0, delta=0.2)
        self.assertAlmostEqual(north, 20.0, delta=0.3)
        self.assertEqual((values["vues"], values["une_visee"]), (2, 0))

    def test_posts_in_a_row_stay_apart(self):
        row = [(BOLLARD, (3.0, north), {0, 1}) for north in (14.0, 15.6, 17.2)]
        _, found = _run(_objects(row))
        self.assertEqual(sorted(round(north) for (_, north), _ in found), [14, 16, 17])

    def test_what_is_left_aside_is_counted(self):
        results, found = _run(_objects([([("osm|shop", "yes")], (3.0, 14.0), {1})]))
        self.assertEqual((found, results["IGNORED"]), ([], 1))

    def test_a_sign_is_placed_where_the_aims_meet(self):
        results, found = _run(_street([("FR:B1", (4.0, 30.0, 2.3))]))
        self.assertEqual(results["PICTURES"], 4)
        self.assertEqual(len(found), 1)
        (east, north), values = found[0]
        self.assertAlmostEqual(east, 4.0, delta=0.2)
        self.assertAlmostEqual(north, 30.0, delta=0.3)
        self.assertAlmostEqual(values["hauteur_m"], 2.3, delta=0.15)
        self.assertAlmostEqual(values["taille_m"], SIGN_SIZE, delta=0.1)
        self.assertEqual(values["code"], "FR:B1")
        self.assertEqual(values["vues"], 4)
        # the aims are kept as with any captured object
        self.assertEqual(len(aims.parse(values["visees"])["points"][0]["aims"]), 4)
        # and each picture keeps where its box was
        boxes = json.loads(values["cadres"])
        self.assertEqual(len(boxes), 4)
        ring = _box("FR:B1", (0.0, 0.0), (4.0, 30.0, 2.3))["shape"]["coordinates"][0]
        self.assertAlmostEqual(
            boxes["picture-2026-10-01-0"][0], ring[0][0] / WIDTH, places=4
        )
        self.assertAlmostEqual(
            boxes["picture-2026-10-01-0"][3], ring[2][1] / HEIGHT, places=4
        )

    def test_two_signs_of_a_code_seen_together_stay_two(self):
        _, found = _run(
            _street([("FR:B1", (4.0, 30.0, 2.3)), ("FR:B1", (-4.0, 30.0, 2.3))])
        )
        self.assertEqual(sorted(round(east) for (east, _), _ in found), [-4, 4])

    def test_one_picture_places_nothing(self):
        _, found = _run(_street([("FR:B1", (4.0, 30.0, 2.3))], cameras=1))
        self.assertEqual(found, [])

    def test_the_latest_campaign_is_kept(self):
        sign = [("FR:B1", (4.0, 30.0, 2.3))]
        _, found = _run(
            _street(sign, "2025-05-01") + _street(sign, "2026-10-01", cameras=3)
        )
        self.assertEqual(len(found), 1)
        values = found[0][1]
        self.assertEqual(values["date_prise_de_vue"], "2026-10-01")
        self.assertEqual(len(values["campagnes"].split(";")), 2)

    def test_a_wide_area_is_refused(self):
        _Client.pictures = []
        with self.assertRaises(QgsProcessingException):
            _Algorithm().create().run(
                {"EXTENT": "2.3,2.5,48.8,48.9 [EPSG:4326]", "OUTPUT": "TEMPORARY_OUTPUT"},
                QgsProcessingContext(),
                QgsProcessingFeedback(),
                {},
                False,
            )


class TestReview(unittest.TestCase):
    """From the tab to the captured object, through the background task."""

    setUpClass = test_journey.TestJourney.__dict__["setUpClass"]

    def setUp(self) -> None:
        test_journey.TestJourney.setUp(self)
        self.pictures = _street([("FR:B1", (4.0, 30.0, 2.3))])
        _Client.pictures = self.pictures
        patched = mock.patch.object(DetectObjectsAlgorithm, "client_class", _Client)
        patched.start()
        self.addCleanup(patched.stop)
        map_tool = self.controller.map_tool
        map_tool.instance_url = "https://example.invalid"
        self.serve(self.pictures)
        self.controller.address_of = lambda point, done: done("Rue A, Montreuil")
        map_tool.show_picture = lambda shown: None
        self.opened = []
        map_tool.open_picture = lambda *args: self.opened.append(args)
        self.canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
        self.canvas.setExtent(QgsRectangle(2.436, 48.860, 2.438, 48.862))
        self.page = self.panel.found

    def layer(self) -> QgsVectorLayer:
        layer = test_journey.TestJourney.memory_layer(self, "Point")
        layer.dataProvider().addAttributes(
            [QgsField(name, STRING) for name in ("type", "commentaire", "visees")]
        )
        layer.updateFields()
        layer.setEditorWidgetSetup(
            layer.fields().lookupField("type"),
            QgsEditorWidgetSetup(
                "ValueMap",
                {
                    "map": [
                        {"Banc": "banc"},
                        {"Panneau de signalisation": "panneau"},
                        {"Potelet": "potelet"},
                    ]
                },
            ),
        )
        set_target(layer, True)
        return layer

    def search(self) -> None:
        self.panel.show_tab("capture")  # where the button is
        self.page.btn_search.click()
        end = time.monotonic() + 60
        while not self.page.btn_search.isEnabled() and time.monotonic() < end:
            QApplication.processEvents()
            time.sleep(0.01)
        self.assertTrue(self.page.btn_search.isEnabled())

    def test_a_proposal_becomes_an_object_of_the_layer(self) -> None:
        layer = self.layer()
        self.search()
        self.assertEqual(self.page.tree.topLevelItemCount(), 1)
        # the review starts by itself, on the picture of the sign
        self.assertEqual(self.page.current(), 0)
        self.assertEqual(len(self.opened), 1)

        self.capture_on_ground()
        self.assertEqual(layer.featureCount(), 1)
        feature = next(layer.getFeatures())
        self.assertEqual(feature["type"], "panneau")
        self.assertIn("FR:B1", feature["commentaire"])
        # the clicks of the operator, not the four frames
        self.assertEqual(len(aims.parse(feature["visees"])["points"][0]["aims"]), 2)
        self.assertEqual(self.panel.tab(), "capture")  # everything in one place
        self.assertEqual(self.page.tree.topLevelItemCount(), 0)
        self.assertEqual(self.page.current(), -1)

        # searched again, it is known already
        self.search()
        self.assertEqual(self.page.tree.topLevelItemCount(), 0)
        self.assertIn("1 already captured", self.page.lbl_status.text())

    def test_a_dismissed_proposal_leaves_the_map(self) -> None:
        self.layer()
        layers = len(QgsProject.instance().mapLayers())
        self.search()
        flow = self.controller.found
        self.assertEqual(flow._mark.numberOfVertices(), 1)  # the one reviewed
        # the pictures showing it get its frame
        name = self.pictures[0]["id"]
        ((box, label, number),) = flow.frames_of(name)
        # the one looked at is not to be opened again: a click there is an aim
        self.assertEqual((len(box), label, number), (4, "B1", -1))
        self.assertEqual(flow.frames_of("another picture"), [])
        self.page.btn_dismiss.click()
        self.page.reasons[1].click()
        self.assertEqual(flow.frames_of(name), [])
        self.assertEqual(self.page.tree.topLevelItemCount(), 0)
        self.assertEqual(flow._mark.numberOfVertices(), 0)
        # nothing was added to the project
        self.assertEqual(len(QgsProject.instance().mapLayers()), layers)

    def test_both_views_show_the_sign_looked_at(self) -> None:
        self.layer()
        self.search()
        controller = self.controller
        flow = controller.found
        first, second = self.pictures[0]["id"], self.pictures[1]["id"]
        map_tool = controller.map_tool
        map_tool.current_picture = Picture(self.pictures[0])
        asked = []
        map_tool.request_picture_by_id = lambda name, done: asked.append(name)
        flow.show(0)
        # nothing follows this picture: another one of the sign stands beside it
        (other,) = asked
        self.assertNotEqual(other, first)
        self.assertEqual(len(flow.frames_of(other)), 1)
        # the next picture of the sequence is kept when it shows the sign
        self.assertEqual(flow.companion(first, second), second)
        self.assertNotEqual(flow.companion(first, "not of the sign"), first)
        # a picture without the sign keeps the walk as it was
        self.assertIsNone(flow.companion("not of the sign", second))
        self.page.btn_dismiss.click()
        self.page.reasons[1].click()
        self.assertIsNone(flow.companion(first, second))

    def test_the_other_pictures_stay_in_reach_while_describing(self) -> None:
        self.layer()
        self.search()
        controller = self.controller
        map_tool = controller.map_tool
        map_tool.current_picture = Picture(self.pictures[0])
        asked = []
        map_tool.request_picture_by_id = lambda name, done: asked.append(name)
        controller.found.show(0)
        # four pictures show the sign, the main view has one of them
        others = controller.object_pictures()
        self.assertEqual(len(others), 3)
        for _ in range(3):
            controller.second_view.stepped.emit(1)
        # the one shown first, then the two others, then round again
        self.assertEqual(sorted(set(asked)), sorted(others))
        self.assertEqual(asked[0], asked[-1])
        # away from the sign's pictures, they are all offered again
        map_tool.current_picture = Picture(_street([("FR:B1", (4.0, 30.0, 2.3))])[0] | {"id": "elsewhere"})
        self.assertEqual(len(controller.object_pictures()), 4)

    def serve(self, pictures: list) -> None:
        """Answer for the pictures, without the network."""
        by_id = {item["id"]: Picture(item) for item in pictures}
        pixmap = QPixmap(int(WIDTH), int(HEIGHT))
        pixmap.fill(QColor("gray"))

        def answer(name, done) -> None:
            done(by_id[name], pixmap)

        map_tool = self.controller.map_tool
        map_tool.request_picture_by_id = map_tool.preload_picture = answer

    def two_signs(self) -> None:
        self.pictures = _street(
            [("FR:B1", (4.0, 30.0, 2.3)), ("FR:AB4", (-4.0, 32.0, 2.3))]
        )
        _Client.pictures = self.pictures
        self.serve(self.pictures)

    def answered(self) -> None:
        test_journey.TestJourney.wait(self)
        for _ in range(5):
            QApplication.processEvents()

    def click_foot(self, index: int) -> None:
        """Click, in a picture, the ground under the object looked at."""
        flow = self.controller.found
        picture = Picture(self.pictures[index])
        where = self.controller.fix.position_of(picture)[0]
        east, north = LocalFrame(where).to_enu(flow.proposals[flow.looked]["point"])
        self.controller.handle_aim(
            math.degrees(math.atan2(east, north)),
            -math.degrees(math.atan2(CAMERA_HEIGHT, math.hypot(east, north))),
            picture,
        )
        self.answered()

    def capture_on_ground(self, pictures: tuple = (0, 3)) -> None:
        """Answer the card: ask to click it, click its foot twice, save."""
        self.page.btn_validate.click()
        self.answered()
        for index in pictures:
            self.click_foot(index)
        if self.controller.form is None:
            self.controller.finish_feature()
        self.controller.save_form()
        self.answered()

    def test_validate_adds_the_sign_and_shows_the_next_one(self) -> None:
        layer = self.layer()
        self.two_signs()
        self.search()
        first = self.page.current()
        # its close-ups are cut out of its pictures
        shown = [tile for tile in self.page.tiles if not tile.isHidden()]
        self.assertGreaterEqual(len(shown), 2)
        self.assertTrue(all(tile.crop is not None for tile in shown))
        self.assertEqual(self.page.lbl_address.text(), "Rue A, Montreuil")
        self.assertEqual(self.page.lbl_progress.text(), "Object 1 of 2")

        self.page.cmb_plate.setEditText("Speed hump")
        self.capture_on_ground()
        self.assertEqual(layer.featureCount(), 1)
        comment = next(layer.getFeatures())["commentaire"]
        self.assertIn("plate: Speed hump", comment)
        self.assertNotIn(self.page.current(), (-1, first))
        self.assertEqual(self.panel.tab(), "capture")
        self.assertEqual(self.page.tree.topLevelItemCount(), 1)

        # something before stays within reach of Undo
        self.page.btn_dismiss.click()
        self.page.reasons[1].click()
        self.page.btn_undo.click()
        self.assertFalse(self.page.btn_undo.isHidden())

        self.page.btn_undo.click()
        self.assertEqual(layer.featureCount(), 0)
        self.assertEqual(self.page.current(), first)
        self.assertEqual(self.page.tree.topLevelItemCount(), 2)

    def test_the_list_takes_the_place_of_the_card(self) -> None:
        self.layer()
        self.two_signs()
        self.search()
        self.page.btn_list.click()
        self.assertFalse(self.page.tree.isHidden())
        self.assertTrue(self.page.card.isHidden())
        item = self.page.tree.topLevelItem(1)
        self.page.tree.itemClicked.emit(item, 0)
        self.assertFalse(self.page.card.isHidden())
        self.assertEqual(self.page.current(), 1)

    def test_nothing_is_saved_until_finished_when_asked_so(self) -> None:
        layer = self.layer()
        self.panel.chk_autosave.setChecked(False)
        self.two_signs()
        self.search()
        self.page.btn_validate.click()
        self.answered()
        self.click_foot(0)
        self.click_foot(3)
        self.assertIsNone(self.controller.form)
        self.assertEqual(layer.featureCount(), 0)
        self.controller.finish_feature()
        self.controller.save_form()
        self.answered()
        self.assertEqual(layer.featureCount(), 1)

    def test_the_review_answers_to_the_keyboard(self) -> None:
        self.layer()
        self.two_signs()
        self.search()
        first = self.page.current()
        QTest.keyClick(self.page, Qt.Key.Key_Right)
        self.assertNotEqual(self.page.current(), first)
        QTest.keyClick(self.page, Qt.Key.Key_Left)
        self.assertEqual(self.page.current(), first)
        QTest.keyClick(self.page, Qt.Key.Key_X)  # asks why
        QTest.keyClick(self.page, Qt.Key.Key_X)  # without saying
        self.assertEqual(self.page.tree.topLevelItemCount(), 1)
        QTest.keyClick(self.page, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.page.tree.topLevelItemCount(), 2)
        self.assertEqual(self.page.current(), first)

    def test_one_type_of_sign_is_reviewed_after_the_other(self) -> None:
        self.layer()
        self.two_signs()
        self.search()
        self.assertEqual(self.page.cmb_type.count(), 3)  # all, and both codes
        self.page.cmb_type.setCurrentIndex(self.page.cmb_type.findData(f"{SIGN_TAG} FR:AB4"))
        self.page.cmb_type.activated.emit(self.page.cmb_type.currentIndex())
        self.assertEqual(self.page.tree.topLevelItemCount(), 1)
        self.assertEqual(self.page.lbl_progress.text(), "Object 1 of 1")
        # once the type is done, the others come back
        self.page.btn_dismiss.click()
        self.page.reasons[1].click()
        self.assertEqual(self.page.tree.topLevelItemCount(), 1)

    def test_a_code_is_not_confused_with_a_longer_one(self) -> None:
        layer = self.layer()
        sign = {
            "tag": SIGN_TAG,
            "code": "FR:B1",
            "point": QgsPointXY(2.437, 48.861),
            "boxes": {},
        }
        layer.startEditing()
        feature = QgsFeature(layer.fields())
        where = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem("EPSG:4326"), layer.crs(), QgsProject.instance()
        ).transform(sign["point"])
        feature.setGeometry(QgsGeometry.fromPointXY(where))
        feature["commentaire"] = "Sign FR:B14"
        layer.addFeature(feature)
        flow = self.controller.found
        flow.proposals = {0: sign, 1: {**sign, "code": "FR:B14"}}
        self.assertFalse(flow._captured(0))
        self.assertTrue(flow._captured(1))

    def benches(self, boxed) -> None:
        self.pictures = _objects(boxed)
        _Client.pictures = self.pictures
        self.serve(self.pictures)

    def choose(self, label: str) -> None:
        index = self.page.cmb_kind.findText(label)
        self.page.cmb_kind.setCurrentIndex(index)
        self.page.cmb_kind.activated.emit(index)

    def test_the_tags_inform_and_the_operator_chooses_the_type(self) -> None:
        layer = self.layer()
        self.benches([(BENCH, (5.0, 20.0), {1, 2}), (BENCH, (-5.0, 28.0), {1, 2})])
        self.search()
        self.assertEqual(self.page.lbl_tags.text(), "amenity=bench; material=wood")
        self.assertEqual(self.page.lbl_name.text(), "amenity=bench")
        self.assertEqual(self.page.cmb_kind.currentIndex(), -1)
        self.assertFalse(self.page.btn_validate.isEnabled())
        QTest.keyClick(self.page, Qt.Key.Key_Return)  # nothing without a type
        self.assertEqual(layer.featureCount(), 0)

        self.choose("Banc")
        self.assertTrue(self.page.btn_validate.isEnabled())
        self.capture_on_ground()
        self.assertEqual(layer.featureCount(), 1)
        feature = next(layer.getFeatures())
        self.assertEqual(feature["type"], "banc")
        self.assertEqual(feature["commentaire"], "amenity=bench; material=wood")
        # nothing is assumed from the tag for the next one
        self.assertEqual(self.page.cmb_kind.currentIndex(), -1)
        self.assertFalse(self.page.btn_validate.isEnabled())
        # searched again, the first one is known
        self.search()
        self.assertIn("1 already captured", self.page.lbl_status.text())

    def test_only_what_the_instance_detects_gets_a_type_beforehand(self) -> None:
        self.layer()
        sign = [("osm|traffic_sign", "FR:B1")]
        self.benches([(sign, (3.0, 14.0), {1, 2})])  # framed by a person
        self.search()
        self.assertEqual(self.page.cmb_kind.currentIndex(), -1)
        self.controller.found.clear()
        self.two_signs()  # detected by the instance
        self.search()
        self.assertEqual(self.page.cmb_kind.currentText(), "Panneau de signalisation")

    def test_a_sign_is_recorded_before_its_code_and_completed_after(self) -> None:
        layer = self.layer()
        layer.dataProvider().addAttributes([QgsField("code_panneau", STRING)])
        layer.updateFields()
        coded = self.pictures
        uncoded = json.loads(json.dumps(coded).replace('"FR:B1"', '"yes"'))
        _Client.pictures = uncoded
        self.search()
        self.assertEqual(self.page.cmb_code.currentText(), "")
        self.assertTrue(self.page.btn_validate.isEnabled())
        self.capture_on_ground()
        self.assertEqual(layer.featureCount(), 1)
        feature = next(layer.getFeatures())
        self.assertFalse(str(feature["code_panneau"] or "").strip("NULL"))
        self.assertEqual(feature["commentaire"], "Sign, no code yet")

        _Client.pictures = coded  # computed by the instance since
        self.search()
        feature = next(layer.getFeatures())
        self.assertEqual(layer.featureCount(), 1)
        self.assertEqual(feature["code_panneau"], "FR:B1")
        self.assertEqual(feature["commentaire"], "Sign FR:B1")
        self.assertIn("1 codes computed since", self.page.lbl_status.text())
        self.assertEqual(self.page.tree.topLevelItemCount(), 0)

    def test_a_click_in_a_picture_captures_the_annotation(self) -> None:
        layer = self.layer()
        self.benches([(BENCH, (3.0, 14.0), {1})])
        self.search()
        self.choose("Banc")
        controller = self.controller
        flow = controller.found
        self.assertIn("1 picture", self.page.lbl_quality.text())
        self.click_foot(0)
        self.assertIsNotNone(controller.session.pending)
        self.assertEqual((flow.capturing, self.panel.mode), (0, "found"))
        self.click_foot(2)
        controller.save_form()
        self.answered()
        feature = next(layer.getFeatures())
        self.assertEqual(feature["type"], "banc")
        self.assertEqual(feature["commentaire"], "amenity=bench; material=wood")
        kept = aims.parse(feature["visees"])
        self.assertEqual(list(kept["annotation"]), [self.pictures[1]["id"]])
        # recognised at the next load, though the clicks are not on the frame
        self.search()
        self.assertEqual(self.page.tree.topLevelItemCount(), 0)
        self.assertIn("1 already captured", self.page.lbl_status.text())

    def test_a_new_object_can_be_captured_during_a_review(self) -> None:
        layer = self.layer()
        self.benches([(BENCH, (3.0, 14.0), {1})])
        self.search()
        controller = self.controller
        flow = controller.found
        self.panel.btn_mode_new.click()
        self.assertTrue(self.page.isHidden())
        self.assertTrue(self.panel.btn_mode_found.isEnabled())
        # in this mode a click is a new object, not the annotation
        for number, camera in ((0, (0.0, 0.0)), (2, (0.0, 16.0))):
            east, north = 4.0 - camera[0], 10.0 - camera[1]
            controller.handle_aim(
                math.degrees(math.atan2(east, north)),
                -math.degrees(math.atan2(CAMERA_HEIGHT, math.hypot(east, north))),
                Picture(self.pictures[number]),
            )
            self.answered()
        self.assertEqual(len(controller.session.vertices), 1)
        self.assertEqual(flow.proposals[0]["vues"], 1)
        kind = next(k for k in controller.capture_kinds() if k.label == "Potelet")
        controller.choose_kind(kind)
        controller.save_form()
        self.answered()
        self.assertEqual(layer.featureCount(), 1)
        self.assertEqual(next(layer.getFeatures())["type"], "potelet")
        self.assertEqual(len(flow.proposals), 1)  # still to be reviewed
        self.panel.btn_mode_found.click()
        self.assertFalse(self.page.isHidden())
        self.assertEqual(self.page.current(), 0)

    def test_leaving_before_any_click_lets_go_of_the_annotation(self) -> None:
        self.layer()
        self.benches([(BENCH, (3.0, 14.0), {1})])
        self.search()
        self.choose("Banc")
        controller = self.controller
        self.page.btn_validate.click()
        self.answered()
        self.assertEqual(controller.found.capturing, 0)
        self.panel.btn_mode_new.click()
        self.assertIsNone(controller.found.capturing)
        self.assertEqual(controller.found.values(), {})

    def test_a_frame_or_a_mark_opens_its_object(self) -> None:
        self.layer()
        self.two_signs()
        self.search()
        flow = self.controller.found
        first = self.page.current()
        other = 1 - first
        numbers = [n for _, _, n in flow.frames_of(self.pictures[0]["id"])]
        self.assertEqual(sorted(numbers), [-1, other])
        flow.open(other)
        self.assertEqual(self.page.current(), other)
        where = flow._to_canvas().transform(flow.proposals[first]["point"])
        self.assertTrue(flow.mark_at(where))
        self.assertEqual(self.page.current(), first)
        self.assertFalse(flow.mark_at(QgsPointXY(0, 0)))

        widget = PanoramaxWidget()
        widget.resize(400, 200)
        widget.setPixmap(QPixmap(1440, 720), 360)
        widget.set_frames([((0.499, 0.49, 0.501, 0.51), "B1", 7)])
        clicked, aimed = [], []
        widget.frameClicked.connect(clicked.append)
        widget.aimed.connect(lambda *angles: aimed.append(angles))
        widget.set_aiming_enabled(True)
        ((rect, _),) = widget.frame_rects()[:1]
        name = widget._tag_rect(rect, "B1", widget.fontMetrics()).center().toPoint()
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton, pos=name)
        self.assertEqual((clicked, aimed), ([7], []))
        # inside the frame something else may stand: that is an aim
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton, pos=QPoint(200, 100))
        self.assertEqual((clicked, len(aimed)), ([7], 1))

    def test_a_frame_surrounds_the_object_of_the_picture(self) -> None:
        widget = PanoramaxWidget()
        widget.resize(400, 200)
        picture = QPixmap(1440, 720)
        widget.setPixmap(picture, 360)
        widget.set_frames([((0.499, 0.49, 0.501, 0.51), "B1")])
        ((rect, label),) = widget.frame_rects()
        # around the middle of the view, and large enough to be seen
        self.assertTrue(rect.contains(QPointF(200, 100)))
        self.assertGreaterEqual(rect.width(), 34)
        self.assertEqual(label, "B1")
        widget.setPixmap(picture, 360)  # another picture: no frame left
        self.assertEqual(widget.frame_rects(), [])

    def test_a_code_reads_as_a_name(self) -> None:
        names = {"B6d": "No stopping", "B14": "Speed limit"}
        self.assertEqual(label_of("FR:B6d;FR:M6h", names), "B6d \u00b7 No stopping (+ M6h)")
        self.assertEqual(label_of("FR:B14[30]", names), "B14[30] \u00b7 Speed limit")
        self.assertEqual(label_of("DE:274", names), "DE:274")


if __name__ == "__main__":
    unittest.main()
