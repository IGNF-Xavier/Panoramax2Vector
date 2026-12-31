"""The campaign tab: what is known, the tilt on the verticals, the lens."""

import json
import math
import random
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from qgis.core import (
    QgsCoordinateTransformContext,
    QgsProject,
    QgsVectorFileWriter,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QCoreApplication, QEvent, Qt
from qgis.PyQt.QtWidgets import QAbstractButton

from panoramax2vector.logic import kept_tags, lens, measured_tilt
from panoramax2vector.logic.aimed_pixel import AimedPixel
from panoramax2vector.logic.campaigns import (
    read_campaign,
    read_shots,
    write_campaign,
)
from panoramax2vector.logic.detected import detections
from panoramax2vector.logic.lens_choice import chosen_lens, lens_setting
from panoramax2vector.logic.lens_entry import (
    number,
    typed_camera,
    typed_entry,
    write_entry,
)
from panoramax2vector.logic.lens_math import LensError, Warp, parse_warp
from panoramax2vector.logic.tilt import level_to_camera
from panoramax2vector.processing import detect_objects
from panoramax2vector.toolbelt import PlgOptionsManager
from tests.qgis import test_campaign_tables, test_journey
from tests.qgis.test_calibration_tags import picture
from tests.qgis.test_warp import SUPERVIEW

OPTICS = Path(__file__).resolve().parents[2] / "contrat" / "optique"
#: a pinhole HERO frame, to type and to click through
FLAT = {
    "projection_type": "perspective",
    "width": 4000,
    "height": 3000,
    "focal": "0,55",
    "k1": "-0.02",
    "k2": "0.004",
}


def pano_pixel(azimuth: float, elevation: float) -> AimedPixel:
    """The pixel of a 360° picture seen in a direction of the camera."""
    return AimedPixel(
        ((azimuth / 360.0 + 0.5) % 1.0),
        0.5 - elevation / 180.0,
        5760,
        2880,
        360,
        heading=0.0,
    )


def vertical(azimuth: float, pitch: float, roll: float, noise=None) -> list:
    """The two clicks on a vertical edge 6 m away, camera 1.5 m high."""
    clicks = []
    for height in (0.1, 3.5):
        elevation = math.degrees(math.atan2(height - 1.5, 6.0))
        seen = level_to_camera(azimuth, elevation, pitch, roll)
        if noise:
            seen = tuple(value + noise() for value in seen)
        clicks.append(pano_pixel(*seen))
    return clicks


def edges_of(*clicks: list) -> list:
    rays = [measured_tilt.camera_ray(point) for point in sum(clicks, [])]
    return list(zip(rays[::2], rays[1::2]))


def only_own(cls):
    """The setting up of the journey is wanted, not its tests a second time."""
    for name in dir(cls):
        if name.startswith("test_") and name not in vars(cls):
            setattr(cls, name, None)
    return cls


class TestVerticals(unittest.TestCase):
    def test_two_edges_give_the_tilt_of_the_camera(self) -> None:
        for pitch, roll in ((0.0, 0.0), (4.0, -1.0), (-12.0, 7.5), (20.0, -15.0)):
            found = measured_tilt.solve(
                edges_of(vertical(20.0, pitch, roll), vertical(110.0, pitch, roll))
            )
            self.assertAlmostEqual(found.pitch, pitch, delta=0.01)
            self.assertAlmostEqual(found.roll, roll, delta=0.01)
            self.assertLess(found.misfit, 0.01)

    def test_five_entries_agree(self) -> None:
        """T-I5 simulated: four edges, clicked within a pixel of a 5760 wide 360°.

        One pixel is 0.0625°. Two edges only are within 0.5° about two times in
        three, hence the panel asking for more.
        """
        drawn = random.Random(12)

        def noise() -> float:
            return drawn.gauss(0.0, 0.0625)

        found = [
            measured_tilt.solve(
                edges_of(
                    *[
                        vertical(azimuth, 6.0, -3.0, noise)
                        for azimuth in (20.0, 100.0, 200.0, 290.0)
                    ]
                )
            )
            for _ in range(5)
        ]
        for values in ([f.pitch for f in found], [f.roll for f in found]):
            self.assertLess(max(values) - min(values), 0.5)
        self.assertLess(max(f.uncertainty for f in found), 0.45)

    def test_edges_which_cannot_say_are_refused(self) -> None:
        cases = (
            (measured_tilt.TiltError.CLOSE, edges_of(vertical(20.0, 4.0, 0.0))),
            (
                measured_tilt.TiltError.CLOSE,
                edges_of(vertical(20.0, 4.0, 0.0), vertical(25.0, 4.0, 0.0)),
            ),
            (
                measured_tilt.TiltError.SHORT,
                edges_of(
                    [pano_pixel(20.0, 0.0), pano_pixel(20.0, 1.0)],
                    vertical(110.0, 0.0, 0.0),
                ),
            ),
        )
        for reason, edges in cases:
            with self.assertRaises(measured_tilt.TiltError) as raised:
                measured_tilt.solve(edges)
            self.assertEqual(raised.exception.reason, reason)

    def test_measures_are_kept_and_the_unreadable_dropped(self) -> None:
        kept = {"a": measured_tilt.Measure(4.25, -1.0, measured_tilt.TYPED)}
        self.assertEqual(measured_tilt.load(measured_tilt.dump(kept)), kept)
        for text in ("", "{oops", "[1]", '{"a": [99, 0, "saisie"]}', '{"a": [1]}'):
            self.assertEqual(measured_tilt.load(text), {})


class TestLensFiles(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_the_cases_of_the_contract_are_judged_alike(self) -> None:
        """T-O1, on the side of this application: the files are imported."""
        cases = json.loads((OPTICS / "verdicts.json").read_text(encoding="utf-8"))
        for case in cases["cas"]:
            with self.subTest(case["fichier"]):
                try:
                    lens.read_lens_file(OPTICS / case["fichier"])
                    verdict = "accepte"
                except LensError:
                    verdict = "refuse"
                self.assertEqual(verdict, case["verdict"])

    def test_a_typed_camera_is_checked_as_an_imported_one(self) -> None:
        camera = typed_camera("perspective", 4000, 3000, FLAT, "HERO11 Black")
        self.assertEqual(camera["focal"], 0.55)
        key, entry = typed_entry(camera)
        (read,), _ = lens.read_lens_file(write_entry(self.folder, key, entry))
        self.assertEqual(read.camera_model, "HERO11 Black")
        with self.assertRaises(LensError):
            typed_camera("perspective", 4000, 3000, {**FLAT, "focal": ""})
        with self.assertRaises(LensError):
            number("twelve")

    def test_a_typed_camera_replaces_the_one_of_a_warp(self) -> None:
        warp = parse_warp(SUPERVIEW, "gopro superview 1920x1080")
        camera = typed_camera("perspective", 1440, 1080, FLAT, "HERO11 Black")
        key, entry = typed_entry(camera, warp)
        (read,), _ = lens.read_lens_file(write_entry(self.folder, key, entry))
        self.assertIsInstance(read, Warp)
        self.assertEqual(read.x, warp.x)
        self.assertEqual(read.camera.focal[0], 0.55)
        # typed again: the same entry, not a longer and longer name
        self.assertEqual(typed_entry(camera, read)[0], key)


@only_own
class TestCampaignTab(test_campaign_tables.TestPanel):
    """A campaign without a tag, on a GeoPackage made for campaigns."""

    def setUp(self) -> None:
        before = PlgOptionsManager.get_value_from_key("tilt_measures", "", str)
        PlgOptionsManager.set_value_from_key("tilt_measures", "")
        self.addCleanup(PlgOptionsManager.set_value_from_key, "tilt_measures", before)
        super().setUp()
        self.bare = picture("bare", 48.0)
        self.page = self.panel.campaign
        self.flow = self.controller.campaign_flow
        self.show(self.bare)
        self.panel.cbo_layer.setLayer(self.layer)
        self.flow.refresh()

    def show(self, shown) -> None:
        self.controller.map_tool.current_picture = shown

    def click(self, shown, seen: AimedPixel) -> None:
        self.controller.handle_aim(0.0, 0.0, shown, seen)

    def trace(self, shown, pitch: float, roll: float) -> None:
        for point in vertical(20.0, pitch, roll) + vertical(110.0, pitch, roll):
            self.click(shown, point)

    def badge(self, key: str) -> str:
        # the arrow says the line opens what completes it
        return self.page.lines[key][1].text().removesuffix(" →")

    def test_what_is_missing_is_said(self) -> None:
        self.assertEqual(self.badge("tilt"), "unknown")
        self.assertEqual(self.badge("height"), "to measure")
        self.assertEqual(self.badge("position"), "to do")
        self.assertEqual(self.badge("lens"), "360°")
        self.assertIn("360", self.page.lbl_stretch.text())
        self.assertIn("3", self.panel.btn_known.text())

    def test_the_verticals_give_the_tilt_and_it_is_kept(self) -> None:
        self.panel.go_to("campaign")
        self.page.btn_measure.setChecked(True)
        self.assertTrue(self.flow.measuring)
        self.trace(self.bare, 4.0, -1.0)
        pitch, roll = self.controller.tilt_of(self.bare)
        self.assertAlmostEqual(pitch, 4.0, delta=0.05)
        self.assertAlmostEqual(roll, -1.0, delta=0.05)
        self.assertEqual(self.badge("tilt"), "local")
        row = {r["photo"]: r for r in read_shots(self.path, self.code)}["bare"]
        self.assertEqual(row["attitude_mesuree"], 1)
        self.assertEqual(row["source_attitude"], measured_tilt.ON_PICTURE)
        self.assertAlmostEqual(row["tangage"], 4.0, delta=0.05)
        self.assertEqual(self.layer.featureCount(), 0)  # no object was aimed

        # another computer: the GeoPackage alone says it
        PlgOptionsManager.set_value_from_key("tilt_measures", "")
        self.flow.measures.clear()
        self.flow.forget()
        self.assertAlmostEqual(self.flow.measure_of(self.bare).pitch, 4.0, delta=0.05)

    def test_leaving_the_tab_stops_the_measure(self) -> None:
        self.panel.go_to("campaign")
        self.page.btn_measure.setChecked(True)
        self.panel.go_to("capture")
        self.assertFalse(self.flow.measuring)
        self.assertFalse(self.page.btn_measure.isChecked())

    def test_a_click_taken_back(self) -> None:
        self.panel.go_to("campaign")
        self.page.btn_measure.setChecked(True)
        first, second = vertical(20.0, 4.0, -1.0)
        self.click(self.bare, first)
        self.flow.undo()
        self.assertEqual(self.flow.points, [])
        self.assertIn("bottom", self.controller.current_hint())

    def test_a_typed_tilt_and_its_reset(self) -> None:
        self.page.spin_pitch.setValue(3.5)
        self.page.spin_pitch.editingFinished.emit()
        self.assertEqual(self.controller.tilt_of(self.bare), (3.5, 0.0))
        self.assertEqual(self.flow.source_of(self.bare), measured_tilt.TYPED)
        self.page.btn_reset_tilt.click()
        self.assertEqual(self.controller.tilt_of(self.bare), (0.0, 0.0))
        row = {r["photo"]: r for r in read_shots(self.path, self.code)}["bare"]
        self.assertEqual(row["attitude_mesuree"], 0)

    def test_the_operator_comes_before_the_tag(self) -> None:
        self.show(self.one)
        self.flow.refresh()
        self.assertEqual(self.badge("tilt"), "tag")
        self.flow.type_tilt(1.0, 2.0)
        self.assertEqual(self.controller.tilt_of(self.one), (1.0, 2.0))
        self.assertEqual(self.badge("tilt"), "local")


@only_own
class TestCampaignLens(test_journey.TestJourney):
    def test_proposed_objects_follow_what_the_operator_said(self) -> None:
        box = {
            "shape": {
                "type": "Polygon",
                "coordinates": [
                    [[1500, 700], [1560, 700], [1560, 900], [1500, 900], [1500, 700]]
                ],
            },
            "semantics": [{"key": "osm|barrier", "value": "bollard"}],
        }
        self.flow.type_tilt(5.0, -2.0)
        reader = detect_objects._tilt_reader({})
        (found,) = detections(self.flat, [box], tilt_of=reader)
        (plain,) = detections(self.flat, [box])
        aimed = found.sighting
        self.assertEqual((aimed.pixel.pitch, aimed.pixel.roll), (5.0, -2.0))
        self.assertEqual(aimed.pixel.attitude_source, measured_tilt.TYPED)
        self.assertTrue(aimed.tilt_known)
        self.assertGreater(abs(aimed.elevation - plain.sighting.elevation), 1.0)

        # declared stretched, with no warp: left out, and no lens of the tag
        camera = {"width": 1920, "height": 1080, "focal": 0.5, "name": "Sent"}
        tagged = picture(
            "flat",
            48.0,
            {"key": lens.TAG, "value": json.dumps(camera)},
            **{
                "pers:interior_orientation": {
                    "field_of_view": 102,
                    "camera_model": "HERO11 Black",
                    "sensor_array_dimensions": [1920, 1080],
                }
            },
        )
        self.controller.map_tool.current_picture = tagged
        self.assertEqual(self.controller.lens_of(tagged).name, "Sent")
        self.page.stretchPicked.emit("hyperview")
        choices = self.controller._lens_choices()
        self.assertEqual(choices[lens_setting(tagged)], "stretched:hyperview")
        self.assertIsNone(chosen_lens(tagged, choices, []))
        self.assertIsNone(self.controller.lens_of(tagged))
        reader = detect_objects._lens_reader({})
        self.assertEqual(detections(tagged, [box], lens_of=reader), [])

    """Flat pictures: a lens typed, a stretched picture declared."""

    def setUp(self) -> None:
        for key in ("lens_choices", "tilt_measures"):
            before = PlgOptionsManager.get_value_from_key(key, "", str)
            PlgOptionsManager.set_value_from_key(key, "")
            self.addCleanup(PlgOptionsManager.set_value_from_key, key, before)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patched = mock.patch.object(lens, "user_lenses_dir", lambda: Path(folder.name))
        patched.start()
        self.addCleanup(patched.stop)
        super().setUp()
        self.controller.lenses = []
        self.page = self.panel.campaign
        self.flow = self.controller.campaign_flow
        self.flat = picture(
            "flat",
            48.0,
            **{
                "pers:interior_orientation": {
                    "field_of_view": 102,
                    "camera_model": "HERO11 Black",
                    "sensor_array_dimensions": [1920, 1080],
                }
            },
        )
        self.controller.map_tool.current_picture = self.flat
        self.controller.show_lens()
        self.flow.refresh()

    def badge(self, key: str) -> str:
        return self.page.lines[key][1].text().removesuffix(" →")

    def type_lens(self, size=(1920, 1080)) -> None:
        self.page.fill_lens(
            {
                "projection_type": "perspective",
                "width": size[0],
                "height": size[1],
                "focal": 0.55,
                "k1": -0.02,
                "k2": 0.004,
            }
        )
        self.page.btn_use_typed.click()

    def test_a_typed_lens_is_imported_and_used(self) -> None:
        self.assertEqual(self.badge("lens"), "unknown")
        self.type_lens()
        used = self.controller.lens_of(self.flat)
        self.assertIsNotNone(used)
        self.assertEqual(used.focal[0], 0.55)
        self.assertEqual(self.badge("lens"), "local")

    def test_a_stretched_picture_waits_for_its_warp(self) -> None:
        self.page.stretchPicked.emit("superview")
        self.assertIsNone(self.controller.lens_of(self.flat))
        self.assertEqual(self.badge("lens"), "unknown")
        self.assertIn("warp.json", self.page.lbl_stretch.text())
        self.page.btn_measure.setChecked(True)
        self.assertFalse(self.flow.measuring)
        self.type_lens()
        self.assertFalse(self.page.lbl_entry_error.isHidden())
        self.assertIsNone(self.controller.lens_of(self.flat))

        with tempfile.TemporaryDirectory() as folder:
            path = write_entry(folder, "HERO11 Black superview", SUPERVIEW)
            self.assertTrue(self.controller.add_lens(str(path)))
        self.flow.refresh()
        self.assertIsInstance(self.controller.lens_of(self.flat), Warp)
        self.page.stretchPicked.emit("")
        self.assertIsNone(self.controller.lens_of(self.flat))


if __name__ == "__main__":
    unittest.main()


@only_own
class TestCampaignLink(test_campaign_tables.TestPanel):
    """The attributes of a campaign go with the data captured."""

    def joined(self, layer) -> dict:
        feature = next(layer.getFeatures())
        return {
            field.name(): feature[field.name()]
            for field in layer.fields()
            if field.name().startswith("campagne")
        }

    def test_each_captured_feature_carries_its_campaign(self) -> None:
        self.start(self.layer)
        self.controller.handle_aim(70.0, -16.0, self.one)
        self.controller.handle_aim(110.0, -16.0, self.two)
        self.wait()
        values = self.joined(self.layer)
        self.assertEqual(values["campagne"], self.code)
        record = read_campaign(self.path, self.code)
        self.assertEqual(values["campagne_appareil"], record["appareil"])
        self.assertEqual(values["campagne_hauteur_camera_m"], 1.35)
        # one join, however many features are captured
        self.controller.show_campaigns(self.path)
        self.assertEqual(len(self.layer.vectorJoins()), 1)
        photos = json.loads(next(self.layer.getFeatures())["photos_sources"])
        self.assertEqual({one["campagne"] for one in photos}, {self.code})

    def test_a_layer_of_the_user_is_given_the_campaign_on_request(self) -> None:
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.layerName = "mine"
        path = str(Path(self.folder.name) / "mine.gpkg")
        QgsVectorFileWriter.writeAsVectorFormatV3(
            self.memory_layer("Point"),
            path,
            QgsCoordinateTransformContext(),
            options,
        )
        mine = QgsVectorLayer(f"{path}|layername=mine", "mine", "ogr")
        QgsProject.instance().addMapLayer(mine)
        self.panel.cbo_layer.setLayer(mine)
        page, flow = self.panel.campaign, self.controller.campaign_flow
        self.panel.go_to("campaign")
        flow.refresh()
        self.assertFalse(page.btn_keep.isHidden())
        self.assertIn("mine", page.lbl_kept.text())
        self.assertIsNone(read_campaign(path, self.code))  # nothing without asking

        page.btn_keep.click()
        self.assertTrue(page.btn_keep.isHidden())
        self.assertGreaterEqual(mine.fields().lookupField("campagne"), 0)
        self.assertEqual(read_campaign(path, self.code)["campagne"], self.code)
        self.assertEqual(len(mine.vectorJoins()), 1)


@only_own
class TestFollowInstance(test_campaign_tables.TestPanel):
    """A tag deleted on the instance: said, and forgotten on request."""

    def setUp(self) -> None:
        super().setUp()
        lost = kept_tags.pairs(self.one.properties)
        write_campaign(
            self.path, {"campagne": self.code, "tags_photos": json.dumps({"one": lost})}
        )
        self.panel.cbo_layer.setLayer(self.layer)
        self.panel.go_to("campaign")
        self.bare = picture("one", 48.0)
        self.controller.map_tool.current_picture = self.bare
        self.controller.on_picture_displayed(self.bare)
        self.page = self.panel.campaign

    def test_kept_values_are_said_under_the_picture(self) -> None:
        self.assertIsNotNone(self.bare.calibration.height)
        count, keys = self.controller.kept_in_use()
        self.assertEqual(count, 1)
        self.assertIn("camera:height", keys)
        self.assertIn("camera:height", self.panel.lbl_picture.text())
        self.assertFalse(self.page.btn_follow.isHidden())

    def test_following_the_instance_forgets_them(self) -> None:
        self.page.btn_follow.click()
        self.assertIsNone(self.bare.calibration.height)
        self.assertEqual(self.controller.kept_in_use(), (0, []))
        self.assertTrue(self.page.btn_follow.isHidden())
        self.assertNotIn("camera:height", self.panel.lbl_picture.text())
        stored = read_campaign(self.path, self.code).get("tags_photos")
        self.assertEqual(kept_tags.loads(stored), {})
        again = picture("one", 48.0)
        self.controller.keep_tags(again)
        self.assertIsNone(again.calibration.height)


@only_own
class TestCampaignLook(test_campaign_tables.TestPanel):
    def test_no_button_of_the_campaign_tab_is_narrower_than_its_label(self) -> None:
        viewer = self.controller.viewer
        viewer.wide = True
        viewer.main_splitter.setOrientation(Qt.Orientation.Horizontal)
        viewer._place_head()
        column = viewer.panel_column
        column.setParent(None)
        self.panel.go_to("campaign")
        viewer._mirror_tabs()
        self.panel.cbo_layer.setLayer(self.layer)
        self.controller.campaign_flow.refresh()
        for widget in (viewer.tab_bar, viewer.digitizing_scroll, column):
            widget.setVisible(True)
        page = self.panel.campaign
        for width in (340, 420):
            for part in ("known", "camera", "fix"):
                page.set_part(part)
                column.setFixedSize(width, 900)
                for _ in range(5):
                    QCoreApplication.processEvents()
                    QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
                for button in page.findChildren(QAbstractButton):
                    if button.isVisibleTo(page) and button.text():
                        with self.subTest(width=width, button=button.text()):
                            self.assertGreaterEqual(
                                button.width(), button.sizeHint().width()
                            )
