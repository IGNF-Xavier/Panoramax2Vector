#! python3  # noqa: E265

"""What the campaign tab shows and does.

It says what is known of the campaign on screen and from where, measures the
tilt of a picture on its verticals, and takes a lens typed by the operator or a
stretched picture declared. The controller keeps the capture.
"""

from __future__ import annotations

import math
import shutil
import tempfile

from qgis.PyQt.QtCore import QCoreApplication, QObject

from panoramax2vector.gui.wdg_campaign import CAMERA, FIX, STRETCHES
from panoramax2vector.logic import measured_tilt, position_fix
from panoramax2vector.logic.aimed_pixel import model_of
from panoramax2vector.logic.calibration import context_from_picture
from panoramax2vector.logic.campaigns import (
    campaign_code,
    geopackage_of,
    has_table,
    measures_of,
    read_shots,
    shot_row,
)
from panoramax2vector.logic.calibration_tags import ATTITUDE, PERS
from panoramax2vector.logic.lens import TAG, fits_picture, from_tag, from_warp_tag
from panoramax2vector.logic.lens_choice import (
    DECLARED_STRETCHED,
    declared_stretched,
    lens_setting,
)
from panoramax2vector.logic.lens_entry import typed_camera, typed_entry, write_entry
from panoramax2vector.logic.lens_math import LensError, Warp
from panoramax2vector.logic.tilt import camera_to_level, normalize_tilt
from panoramax2vector.toolbelt import PlgOptionsManager

#: labels of the two verticals and the next ones
EDGE_NAME = "V{0}"
#: two usual edges do not reach it, three or four do
SURE_ENOUGH_DEG = 0.45


def _declares_tilt(picture) -> bool:
    return bool(getattr(picture, "has_tilt", lambda: False)())


class CampaignFlow(QObject):
    """The campaign tab of the panel, on behalf of the controller."""

    def __init__(self, controller) -> None:
        super().__init__(controller)
        self.c = controller
        self.page = controller.panel.campaign
        #: tilt given by the operator on this computer, by picture
        self.measures = measured_tilt.load(
            PlgOptionsManager.get_plg_settings().tilt_measures
        )
        #: those the GeoPackage keeps, by (GeoPackage, campaign)
        self._kept: dict = {}
        #: the measure running: the picture, and the pixels clicked on it
        self.measuring = False
        self.picture = None
        self.points: list = []
        #: what the typed lens fields were last filled for
        self._filled_for = None

        page = self.page
        page.captureRequested.connect(lambda: controller.panel.go_to("capture"))
        page.keepRequested.connect(self.keep)
        page.followRequested.connect(self.follow_instance)
        page.fixRequested.connect(controller.panel.fixRequested)
        page.fixStartRequested.connect(controller.panel.fixRequested)
        page.partChanged.connect(self._on_part)
        page.measureToggled.connect(self.measure)
        page.tiltTyped.connect(self.type_tilt)
        page.tiltReset.connect(self.reset_tilt)
        page.stretchPicked.connect(self.declare_stretch)
        page.lensTyped.connect(self.use_typed_lens)
        page.knownMenuRequested.connect(self.fill_known_menu)
        controller.panel.tabChanged.connect(self._on_tab)

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)

    # -- tilt ----------------------------------------------------------------

    def forget(self) -> None:
        """The GeoPackage may say something else now."""
        self._kept.clear()

    def measure_of(self, picture):
        """Tilt the operator gave a picture, None when none was."""
        if picture is None:
            return None
        found = self.measures.get(picture.get_id())
        if found is not None:
            return found
        path = geopackage_of(self.c.panel.target_layer())
        code = campaign_code(context_from_picture(picture))
        if path is None or not code:
            return None
        key = (str(path), code)
        if key not in self._kept:
            shots = read_shots(path, code) if has_table(path) else []
            self._kept[key] = measures_of(shots)
        return self._kept[key].get(picture.get_id())

    def tilt_of(self, picture) -> tuple:
        """(pitch, roll) to correct: the operator's, else the picture's."""
        if picture is None:
            return 0.0, 0.0
        found = self.measure_of(picture)
        if found is not None:
            return found.pitch, found.roll
        if not self.c.panel.correct_tilt():
            return 0.0, 0.0
        return normalize_tilt(
            getattr(picture, "pitch", None), getattr(picture, "roll", None)
        )

    def source_of(self, picture) -> str:
        """Source of a tilt given by the operator, empty when it is not."""
        found = self.measure_of(picture)
        return found.source if found else ""

    def type_tilt(self, pitch: float, roll: float) -> None:
        picture = self.c.current_picture
        if picture is None:
            return
        shown = self.tilt_of(picture)
        if abs(shown[0] - pitch) < 0.05 and abs(shown[1] - roll) < 0.05:
            return
        self._give(picture, measured_tilt.Measure(pitch, roll, measured_tilt.TYPED))

    def reset_tilt(self) -> None:
        picture = self.c.current_picture
        if picture is not None:
            self.page.say_measure("")
            self._give(picture, None)

    def _give(self, picture, measure) -> None:
        """Keep, or drop, the tilt of a picture, here and with the campaign."""
        if measure is None:
            self.measures.pop(picture.get_id(), None)
        else:
            self.measures[picture.get_id()] = measure
        PlgOptionsManager.set_value_from_key(
            "tilt_measures", measured_tilt.dump(self.measures)
        )
        if measure is None:
            tilt = (
                normalize_tilt(picture.pitch, picture.roll)
                if self.c.panel.correct_tilt()
                else (0.0, 0.0)
            )
            source = ""
        else:
            tilt, source = (measure.pitch, measure.roll), measure.source
        row = shot_row(picture, tilt, position_fix.tag_shift(picture), source)
        self.c.write_campaign(
            self.c.panel.target_layer(),
            context_from_picture(picture),
            {"pictures": [row]},
        )
        self.forget()
        self.c.apply_tilt()
        self.c.refresh_overlay()
        self.refresh()

    # -- measure on the verticals --------------------------------------------

    def measure(self, active: bool) -> None:
        """Start or stop tracing the vertical edges of the picture on screen."""
        picture = self.c.current_picture
        if active and not self._can_measure(picture):
            active = False
        if active:
            self.c.stop_calibration()
            self.c.fix.stop()
            self.picture = picture
        self.points = []
        self.measuring = active
        self.page.set_measuring(active)
        if active:
            self.page.say_measure(self.step())
        elif self.page.lbl_measure.tone == "info":
            self.page.say_measure("")
        self.c.refresh_overlay()

    def stop(self) -> None:
        if self.measuring:
            self.measure(False)

    def _can_measure(self, picture) -> bool:
        if picture is None:
            problem = self.tr("Open a picture first.")
        elif self.c.lens_pending(picture):
            self.c.ask_about_lens(picture)
            problem = self.tr(
                "First say which lens took these pictures (Capture tab): the "
                "measure depends on it."
            )
        elif self._stretched(picture) and self.c.lens_of(picture) is None:
            problem = self.tr(
                "Stretched picture: import the warp.json of the recording first."
            )
        else:
            return True
        self.page.say_measure(problem, "warning")
        return False

    def _stretched(self, picture) -> bool:
        """Said by the picture, or by the operator."""
        choice = self.c._lens_choices().get(lens_setting(picture))
        return getattr(picture, "stretched", False) or declared_stretched(choice)

    def step(self) -> str:
        edge, end = divmod(len(self.points), 2)
        text = (
            self.tr("Click the bottom of a vertical edge ({0}).")
            if end == 0
            else self.tr("Click the top of the same edge ({0}).")
        ).format(EDGE_NAME.format(edge + 1))
        return text

    def aim(self, picture, seen) -> None:
        """A click in a picture while measuring."""
        if seen is None or picture is None:
            return
        if picture.get_id() != self.picture.get_id():
            if not self._can_measure(picture):
                return
            self.picture, self.points = picture, []  # another picture: start over
        self.points.append(seen)
        if len(self.points) % 2:
            self.page.say_measure(self.step())
        else:
            self._solve()
        self.c.refresh_overlay()

    def undo(self) -> None:
        if self.points:
            self.points.pop()
            self.page.say_measure(self.step())
            self.c.refresh_overlay()

    def _edges(self) -> list:
        """(ray, ray) of each edge traced so far."""
        lens = self.c.lens_of(self.picture)
        rays = [measured_tilt.camera_ray(point, lens) for point in self.points]
        return list(zip(rays[::2], rays[1::2]))

    def _solve(self) -> None:
        edges = self._edges()
        length = math.degrees(
            math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(*edges[-1])))))
        )
        if length < measured_tilt.MIN_EDGE_DEG:
            del self.points[-2:]
            self.page.say_measure(
                self.tr("Edge too short: take a longer one. {0}").format(self.step()),
                "warning",
            )
            return
        if len(edges) < 2:
            self.page.say_measure(self.step())
            return
        try:
            found = measured_tilt.solve(edges)
        except measured_tilt.TiltError as error:
            del self.points[-2:]
            reason = {
                error.CLOSE: self.tr(
                    "The two edges are too close to one another: take one far to "
                    "the left or to the right of the first."
                ),
                error.SHORT: self.tr("Edge too short: take a longer one."),
                error.TILTED: self.tr(
                    "These edges would tilt the camera by more than 45°: one of "
                    "them is not vertical."
                ),
            }[error.reason]
            self.page.say_measure(f"{reason} {self.step()}", "warning")
            return
        lines = [
            self.tr("Pitch {0:.1f}°, roll {1:.1f}°, within about {2:.1f}°.").format(
                found.pitch, found.roll, found.uncertainty
            )
        ]
        tone = "success"
        if found.uncertainty > SURE_ENOUGH_DEG:
            lines.append(
                self.tr(
                    "Trace other edges, long and in other directions, zoomed in: "
                    "it gets surer with each."
                )
            )
            tone = "warning"
        if found.misfit > 1.0:
            lines.append(
                self.tr(
                    "One edge disagrees by {0:.1f}°: is it really vertical?"
                ).format(found.misfit)
            )
            tone = "warning"
        if self.c._flat(self.picture) and self.c.lens_of(self.picture) is None:
            lines.append(self.tr("Without a lens model the measure is approximate."))
            tone = "warning"
        else:
            lines.append(self.tr("Another edge checks it."))
        self.page.say_measure(" ".join(lines), tone)
        self._give(
            self.picture,
            measured_tilt.Measure(found.pitch, found.roll, measured_tilt.ON_PICTURE),
        )

    def decorations(self, picture) -> tuple[list, list]:
        """(markers, segments) of the edges traced on a picture."""
        if not self.measuring or picture.get_id() != self.picture.get_id():
            return [], []
        tilt = self.c.tilt_of(picture)
        offset = self.c.offset_of(picture)
        lens = self.c.lens_of(picture)
        directions = []
        for point in self.points:
            x, y, z = measured_tilt.camera_ray(point, lens)
            azimuth, elevation = camera_to_level(
                math.degrees(math.atan2(x, y)),
                math.degrees(math.asin(max(-1.0, min(1.0, z)))),
                *tilt,
            )
            directions.append(((point.heading + offset + azimuth) % 360.0, elevation))
        markers = [
            (*direction, "first", EDGE_NAME.format(index // 2 + 1) if index % 2 else "")
            for index, direction in enumerate(directions)
        ]
        return markers, list(zip(directions[::2], directions[1::2]))

    # -- lens ------------------------------------------------------------------

    def declare_stretch(self, field: str) -> None:
        """The operator says how the pictures of the campaign were stretched."""
        picture = self.c.current_picture
        if not self.c._flat(picture):
            return
        if not field:
            self.c.choose_lens(
                TAG if from_tag(getattr(picture, "lens_tag", "")) else "", picture
            )
        else:
            warps = self.warps_for(picture, field)
            current = self.c.lens_of(picture)
            if current in warps:
                pass  # already read with one of them
            elif warps:
                self.c.choose_lens(warps[0].key, picture)
            elif not getattr(picture, "stretched", False):
                self.c.choose_lens(f"{DECLARED_STRETCHED}:{field}", picture)
        self.refresh()

    def warps_for(self, picture, field: str = "") -> list:
        """Warps known here which may straighten a picture."""
        sensor = picture.sensor or (0, 0)
        camera = picture.get_camera_model()
        found = [
            lens
            for lens in self.c.lenses
            if isinstance(lens, Warp) and fits_picture(lens, camera, *sensor)
        ]
        own = from_warp_tag(getattr(picture, "warp_tag", ""))
        if own is not None:
            found.insert(0, own)
        return [lens for lens in found if field in f"{lens.key} {lens.name}".lower()]

    def _stretch_of(self, picture) -> tuple:
        """(field checked or None, note) of a flat picture."""
        lens = self.c.lens_of(picture)
        if isinstance(lens, Warp):
            text = f"{lens.key} {lens.name}".lower()
            field = next((f for f in STRETCHES[1:] if f in text), None)
            return field, self.tr(
                "Stretched: read with a warp. The values typed below would "
                "describe its camera before stretching."
            )
        choice = self.c._lens_choices().get(lens_setting(picture)) or ""
        declared = choice.partition(":")[2]
        if self._stretched(picture):
            return declared or None, self.tr(
                "Stretched, without what straightens it: import the warp.json of "
                "the recording. Until then it is read without correction, and the "
                "objects say so."
            )
        return "", ""

    def use_typed_lens(self) -> None:
        """Import and use the camera typed in the fields."""
        picture = self.c.current_picture
        self.page.say_entry_error("")
        if not self.c._flat(picture):
            return
        lens = self.c.lens_of(picture)
        if self._stretched(picture) and not isinstance(lens, Warp):
            self.page.say_entry_error(
                self.tr(
                    "A stretched picture needs its warp.json first: the values typed "
                    "only describe the camera before stretching."
                )
            )
            return
        projection, width, height, values = self.page.typed_lens()
        folder = tempfile.mkdtemp(prefix="p2v_lens_")
        try:
            camera = typed_camera(
                projection,
                width,
                height,
                values,
                picture.get_camera_model(),
                self.tr("typed"),
            )
            warp = lens if isinstance(lens, Warp) else None
            key, entry = typed_entry(camera, warp, self.tr("typed"))
            if not self.c.add_lens(str(write_entry(folder, key, entry))):
                return
        except (LensError, OSError) as error:
            self.page.say_entry_error(str(error))
            return
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        self.refresh()

    def fill_known_menu(self, menu) -> None:
        """The models which may start the typing, those of this shape first."""
        menu.clear()
        picture = self.c.current_picture
        if picture is None:
            return
        sensor = picture.sensor or (0, 0)
        camera = picture.get_camera_model()
        ordered = sorted(
            self.c.lenses,
            key=lambda item: (not fits_picture(item, camera, *sensor), item.name),
        )
        for lens in ordered[:30]:
            straight = lens.camera if isinstance(lens, Warp) else lens
            menu.addAction(lens.name).triggered.connect(
                lambda _=False, straight=straight: self.page.fill_lens(
                    model_of(straight)
                )
            )

    def _prefill(self, picture) -> None:
        """Start the typing from the picture, once per campaign and shape."""
        sensor = picture.sensor or (0, 0)
        key = (campaign_code(context_from_picture(picture)), tuple(sensor))
        if key == self._filled_for:
            return
        self._filled_for = key
        self.page.say_entry_error("")
        lens = self.c.lens_of(picture)
        if lens is not None:
            straight = lens.camera if isinstance(lens, Warp) else lens
            self.page.fill_lens(model_of(straight))
            return
        projection = (
            "fisheye_opencv"
            if "hero" in picture.get_camera_model().lower()
            else "perspective"
        )
        self.page.fill_lens(
            {
                "projection_type": projection,
                "width": sensor[0] or 1,
                "height": sensor[1] or 1,
            }
        )

    # -- what is known -----------------------------------------------------------

    def refresh(self) -> None:
        """Say what is known of the campaign of the picture on screen."""
        picture = self.c.current_picture if self.c.enabled else None
        self.c.publication.follow(picture)
        if picture is None:
            self.page.show_campaign("")
            self.c.panel.show_missing(0)
            return
        context = context_from_picture(picture)
        parts = [context.day, context.author, context.camera_model]
        self.page.show_campaign(
            self.tr("Campaign: {0}").format(
                " · ".join(str(part) for part in parts if part) or self.tr("unknown")
            )
        )
        lines = {
            "lens": self._lens_line(picture),
            "tilt": self._tilt_line(picture),
            "height": self._height_line(),
            "position": self._position_line(picture),
        }
        for key, line in lines.items():
            self.page.show_line(key, *line)
        missing = sum(1 for line in lines.values() if line[2] != "ok")
        self.c.panel.show_missing(missing)
        self.page.lbl_published.setVisible(bool(missing))
        self._show_kept()
        self.page.show_followed(*self.c.kept_in_use())
        self._show_tilt(picture)
        flat = self.c._flat(picture)
        self.page.stretch_row.setVisible(flat)
        self.page.entry_box.setVisible(flat)
        if flat:
            field, note = self._stretch_of(picture)
            self.page.show_stretch(field)
            self.page.lbl_stretch.setText(note)
            self.page.lbl_stretch.setVisible(bool(note))
            self.page.lbl_entry.setText(
                self.tr(
                    "Values of an OpenSfM camera, the lengths as parts of the "
                    "largest side."
                )
            )
            self._prefill(picture)
        else:
            self.page.lbl_stretch.setText(self.tr("360° picture: nothing to correct"))
            self.page.lbl_stretch.setVisible(True)

    def _lens_line(self, picture) -> tuple:
        if not self.c._flat(picture):
            return self.tr("360° picture: nothing to correct"), "360°", "ok"
        if self.c.lens_pending(picture):
            return (
                self.tr("A model is recognised, to be confirmed"),
                self.tr("to confirm"),
                "warn",
            )
        lens = self.c.lens_of(picture)
        if lens is not None:
            stretched = getattr(picture, "stretched", False)
            own = (
                from_warp_tag(getattr(picture, "warp_tag", ""))
                if stretched
                else from_tag(getattr(picture, "lens_tag", ""))
            )
            badge = self.tr("tag") if lens == own else self.tr("local")
            return lens.name, badge, "ok"
        if self._stretched(picture):
            return (
                self.tr("Stretched picture, not corrected"),
                self.tr("unknown"),
                "missing",
            )
        if self.c._lens_choices().get(lens_setting(picture)) == "":
            return self.tr("No correction chosen"), self.tr("local"), "warn"
        return self.tr("No model recognised"), self.tr("unknown"), "missing"

    def _tilt_line(self, picture) -> tuple:
        pitch, roll = self.tilt_of(picture)
        values = self.tr("pitch {0:.1f}°, roll {1:.1f}°").format(pitch, roll)
        found = self.measure_of(picture)
        if found is not None:
            said = (
                self.tr("measured on this picture: {0}")
                if found.source == measured_tilt.ON_PICTURE
                else self.tr("typed for this picture: {0}")
            )
            return said.format(values), self.tr("local"), "ok"
        if not _declares_tilt(picture):
            return self.tr("nothing in the picture"), self.tr("unknown"), "missing"
        if not self.c.panel.correct_tilt():
            return (
                self.tr("declared, but not corrected (see Settings)"),
                self.tr("ignored"),
                "warn",
            )
        attitude = getattr(getattr(picture, "calibration", None), "attitude", None)
        origin = getattr(attitude, "origin", PERS)
        badge = self.tr("tag") if origin in (ATTITUDE, PERS) else "EXIF"
        return values, badge, "ok"

    def _height_line(self) -> tuple:
        height = self.c.session.camera_height
        origin = self.c.height_source
        said, badge, level = {
            "recorded": (
                self.tr("{0:.2f} m, given for this campaign"),
                self.tr("local"),
                "ok",
            ),
            "calibrated": (
                self.tr("{0:.2f} m, given for this campaign"),
                self.tr("local"),
                "ok",
            ),
            "tag": (self.tr("{0:.2f} m, from the pictures"), self.tr("tag"), "ok"),
            "tag_unchecked": (
                self.tr("{0:.2f} m, from the pictures, not checked"),
                self.tr("tag"),
                "warn",
            ),
            "metadata": (
                self.tr("{0:.2f} m, from the picture metadata"),
                "EXIF",
                "ok",
            ),
            "inherited": (
                self.tr("{0:.2f} m, taken from another day"),
                self.tr("to measure"),
                "warn",
            ),
        }.get(
            origin,
            (self.tr("{0:.2f} m by default"), self.tr("to measure"), "warn"),
        )
        return said.format(height), badge, level

    def _position_line(self, picture) -> tuple:
        landmarks = position_fix.active(
            self.c.fix.landmarks(context_from_picture(picture))
        )
        if landmarks:
            return (
                self.tr("{0} landmark(s)").format(len(landmarks)),
                self.tr("local"),
                "ok",
            )
        if getattr(picture, "rtk_fix", False):
            return self.tr("fixed RTK position"), "RTK", "ok"
        if any(position_fix.tag_shift(picture)):
            return self.tr("shift published with the pictures"), self.tr("tag"), "ok"
        return self.tr("no landmark"), self.tr("to do"), "missing"

    def _show_kept(self) -> None:
        layer = self.c.panel.target_layer()
        path = geopackage_of(layer)
        linked = path is not None and layer.fields().lookupField("campagne") >= 0
        if linked:
            text = self.tr(
                "These campaign attributes go into the table 'campagnes_photos' of "
                "{0}. The data captured find them by their field 'campagne'."
            ).format(path.name)
        elif path is not None:
            text = self.tr(
                "These campaign attributes are kept on this computer only: the "
                "layer '{0}' has no field 'campagne'."
            ).format(layer.name())
        else:
            text = self.tr(
                "These campaign attributes are kept on this computer only. Choose in "
                "the Capture tab a layer of a GeoPackage: they will go into one of "
                "its tables."
            )
        self.page.lbl_kept.setText(text)
        self.page.btn_keep.setVisible(path is not None and not linked)

    def keep(self) -> None:
        """Have the campaign of the picture go with the capture layer."""
        picture = self.c.current_picture
        if picture is None:
            return
        self.c.keep_with(self.c.panel.target_layer(), context_from_picture(picture))
        self.refresh()

    def follow_instance(self) -> None:
        """Forget what was kept of the tags of the campaign."""
        self.c.follow_instance()
        self.refresh()

    def _show_tilt(self, picture) -> None:
        self.page.set_tilt(*self.tilt_of(picture))
        found = self.measure_of(picture)
        if found is None:
            text = (
                self.tr("Values the picture declares.")
                if _declares_tilt(picture)
                else self.tr("Nothing declared: measure or type them.")
            )
        elif found.source == measured_tilt.ON_PICTURE:
            text = self.tr("Measured on the verticals of this picture.")
        else:
            text = self.tr("Typed for this picture.")
        self.page.lbl_tilt.setText(text)
        self.page.btn_reset_tilt.setVisible(found is not None)

    # -- leaving -----------------------------------------------------------------

    def _on_part(self, part: str) -> None:
        """A part of the tab picked: what another was doing stops."""
        if part != CAMERA:
            self.stop()
        if part == FIX:
            self._start_fix()
        else:
            self.c.fix.stop()

    def _on_tab(self, name: str) -> None:
        if name != "campaign":
            self.stop()
            self.c.fix.stop()
        elif self.page.part() == FIX:
            self._start_fix()

    def _start_fix(self) -> None:
        if not self.c.fix.active:
            self.c.fix.start()
