"""The reference cases of ``contrat/``, shared with StreetCam2Panoramax."""

import hashlib
import json
import math
import unittest
from pathlib import Path
from types import SimpleNamespace

from qgis.core import QgsPointXY
from qgis.testing import start_app

from panoramax2vector.logic import (
    calibration_tags,
    ground_math,
    kept_tags,
    position_fix,
    route,
    shift_math,
)
from panoramax2vector.logic.height_calibration import (
    CalibrationError,
    camera_height,
    camera_height_from_object,
)
from panoramax2vector.logic.lens import LensError, load_lenses, parse_warp
from panoramax2vector.logic.photogrammetry import (
    Sighting,
    TriangulationError,
    triangulate,
)

start_app()

CONTRACT = Path(__file__).resolve().parents[2] / "contrat"


def content(name: str) -> dict:
    return json.loads((CONTRACT / name).read_text(encoding="utf-8"))


def read_lens(name: str, kind: str):
    path = CONTRACT / "optique" / name
    if kind == "warp":
        return parse_warp(json.loads(path.read_text(encoding="utf-8")))
    return load_lenses(path)[0]


def new_values(read) -> dict:
    """The expected keys which are there only when something was read."""
    said: dict = {}
    if read.video:
        video = read.video
        said["video"] = {
            "largeur": video.width,
            "hauteur": video.height,
            "ips": video.fps,
            "champ": video.field,
            "stabilisation": video.stabilisation,
            "lecture_ms": video.readout_ms,
        }
    if read.accuracy:
        accuracy = read.accuracy
        said["precision"] = {
            "h_m": accuracy.meters,
            "origine": accuracy.origin,
            "dop": accuracy.dop,
            "fixe": accuracy.fix,
            "residu_m": accuracy.residual,
        }
    if read.frame:
        said["image_video"] = {"video": read.frame.video, "t": read.frame.seconds}
    if read.motion:
        said["mouvement"] = {
            "rotation_dps": read.motion.rotation_dps,
            "flou_px": read.motion.blur_px,
        }
    if read.heading_source:
        said["cap_etabli"] = read.heading_source
    pictures = {mark.id: mark.picture for mark in read.landmarks if mark.picture}
    if pictures:
        said["photos_reperes"] = pictures
    if read.skipped_pictures:
        said["photos_passees"] = list(read.skipped_pictures)
    return said


class TestContract(unittest.TestCase):
    def test_the_manifest_matches_the_files(self) -> None:
        listed = content("MANIFESTE.json")["sha256"]
        found = {
            p.relative_to(CONTRACT)
            .as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n"))
            .hexdigest()
            for p in CONTRACT.rglob("*")
            if p.is_file()
            and p.name != "MANIFESTE.json"
            and "__pycache__" not in p.parts
        }
        self.assertEqual(found, listed, "run contrat/generer.py")

    def test_the_text_names_what_the_code_reads(self) -> None:
        text = (CONTRACT / "CONTRAT.md").read_text(encoding="utf-8")
        for word in (
            *calibration_tags.KEYS,
            *calibration_tags.CHECKED_STATUSES,
            "camera:distortion",
            "camera:warp",
            "pers:pitch",
            "pers:roll",
            str(calibration_tags.MAX_CHARS),
            *(key.rsplit(".", 1)[0] for key in calibration_tags.EXIF_PITCH),
        ):
            with self.subTest(word):
                self.assertIn(word, text)

    def test_tags(self) -> None:
        names = (
            "attitude",
            "hauteur",
            "recalage",
            "video",
            "precision",
            "image_video",
            "mouvement",
            "cap",
            "identifiants",
        )
        for name in names:
            for case in content(f"tags/{name}.json")["cas"]:
                with self.subTest(f"{name}: {case['nom']}"):
                    read = calibration_tags.read(case["properties"])
                    attitude, height, shift = read.attitude, read.height, read.shift
                    self.assertEqual(
                        {
                            "attitude": attitude
                            and {
                                "tangage": attitude.pitch,
                                "roulis": attitude.roll,
                                "origine": attitude.origin,
                                "source": attitude.source,
                                "incertitude": attitude.uncertainty,
                            },
                            "hauteur": height
                            and {"m": height.meters, "verifiee": height.checked},
                            "recalage": shift and [shift.east, shift.north],
                            "reperes": [mark.id for mark in read.landmarks],
                            "ignores": [
                                [problem.key, problem.reason]
                                for problem in read.problems
                            ],
                            **({"passe": True} if read.skipped else {}),
                            **new_values(read),
                            **(
                                {"visees_reperes": seen}
                                if (
                                    seen := {
                                        mark.id: list(mark.pixel)
                                        for mark in read.landmarks
                                        if mark.pixel
                                    }
                                )
                                else {}
                            ),
                        },
                        case["attendu"],
                    )

    def test_annotations_of_measures(self) -> None:
        reference = content("annotations/cas.json")
        for case in reference["lecture"]:
            with self.subTest(case["nom"]):
                found = calibration_tags.annotation_role(case["annotation"])
                self.assertEqual(
                    found and {"role": found[0], "repere": found[1]}, case["attendu"]
                )
        for case in reference["carres"]:
            with self.subTest(case["nom"]):
                self.assertEqual(
                    calibration_tags.landmark_square(
                        case["pixel"], case["largeur"], case["hauteur"]
                    ),
                    case["attendu"],
                )

    def test_what_a_correction_sends(self) -> None:
        for case in content("publication/cas.json")["cas"]:
            with self.subTest(case["nom"]):
                self.assertEqual(
                    calibration_tags.tag_changes(case["actuels"], case["voulus"]),
                    case["envoi"],
                )

    def test_what_is_kept_of_the_tags(self) -> None:
        for case in content("gardes/cas.json")["cas"]:
            with self.subTest(case["nom"]):
                properties = {"semantics": case["portes"]}
                stored = {"one": case["gardes"]}
                found = kept_tags.restored(properties, case["gardes"])
                taken = found["semantics"][len(case["portes"]) :] if found else []
                self.assertEqual(
                    [[one["key"], one["value"]] for one in taken],
                    case["attendu"]["reprises"],
                )
                after = kept_tags.merged(
                    json.dumps(stored), {"one": kept_tags.pairs(properties)}
                )
                self.assertEqual(
                    kept_tags.loads(after).get("one", []),
                    case["attendu"]["gardes_apres_lecture"],
                )

    def test_the_picture_a_landmark_was_pointed_in(self) -> None:
        reference = content("recalage/rattachement.json")
        pictures = [tuple(picture) for picture in reference["photos"]]
        for case in reference["cas"]:
            with self.subTest(case["nom"]):
                index, found = calibration_tags.pointed_picture(
                    case["picture"], case["heure_s"], pictures
                )
                self.assertEqual({"rang": index, "trouvee": found}, case["attendu"])

    def test_distances_to_the_ground(self) -> None:
        reference = content("sol/cas.json")
        steps = ground_math.profile_distances()
        self.assertEqual(steps[1], reference["pas_m"])
        self.assertEqual(steps[-1], reference["portee_m"])
        for case in reference["distances"]:
            with self.subTest(case["nom"]):
                terrain = case["terrain"]
                profile = [None] * len(steps)
                if terrain is not None:
                    at, rise = terrain.get("marche", (0.0, 0.0))
                    profile = [
                        100.0 + terrain["pente"] * d + (rise if d >= at else 0.0)
                        for d in steps
                    ]
                if "erreur" in case:
                    with self.assertRaises(ground_math.GroundError) as raised:
                        ground_math.ground_distance(
                            case["hauteur_m"], case["site"], profile
                        )
                    self.assertEqual(raised.exception.reason, case["erreur"])
                    continue
                found = ground_math.ground_distance(
                    case["hauteur_m"], case["site"], profile
                )
                self.assertAlmostEqual(
                    found,
                    case["distance_m"],
                    delta=reference["tolerance_distance_m"],
                )

    def test_crossings(self) -> None:
        """The shared function, and the one this extension captures with."""
        reference = content("sol/cas.json")
        tolerance = reference["tolerance_position_m"]
        for case in reference["croisements"]:
            with self.subTest(case["nom"]):
                shots = (case["premiere"], case["seconde"])
                sightings = [
                    Sighting(str(rank), QgsPointXY(*shot), azimuth, 0.0)
                    for rank, (shot, azimuth) in enumerate(zip(shots, case["azimuts"]))
                ]
                if "erreur" in case:
                    with self.assertRaises(ground_math.GroundError) as raised:
                        ground_math.cross(
                            tuple(shots[0]),
                            case["azimuts"][0],
                            tuple(shots[1]),
                            case["azimuts"][1],
                        )
                    self.assertEqual(raised.exception.reason, case["erreur"])
                    with self.assertRaises(TriangulationError):
                        triangulate(*sightings)
                    continue
                shared = ground_math.cross(
                    tuple(shots[0]),
                    case["azimuts"][0],
                    tuple(shots[1]),
                    case["azimuts"][1],
                )
                point = triangulate(*sightings).point
                for found in (shared, (point.x(), point.y())):
                    east, north = shift_math.offset(tuple(case["attendu"]), found)
                    self.assertLess(math.hypot(east, north), tolerance)

    def test_optics_verdicts(self) -> None:
        for case in content("optique/verdicts.json")["cas"]:
            with self.subTest(case["fichier"]):
                try:
                    read_lens(case["fichier"], case["genre"])
                    verdict = "accepte"
                except LensError:
                    verdict = "refuse"
                self.assertEqual(verdict, case["verdict"])

    def test_directions(self) -> None:
        reference = content("optique/directions.json")
        for case in reference["cas"]:
            kind = "warp" if case["fichier"].endswith("warp.json") else "camera"
            lens = read_lens(case["fichier"], kind)
            width, height = case["photo"]["largeur"], case["photo"]["hauteur"]
            self.assertGreaterEqual(len(case["points"]), 5, case["fichier"])
            for point in case["points"]:
                with self.subTest(f"{case['fichier']} {point['u']},{point['v']}"):
                    x, y, z = lens.ray(
                        point["u"] - width / 2, height / 2 - point["v"], width, height
                    )
                    azimuth = math.degrees(math.atan2(x, z))
                    elevation = math.degrees(math.atan2(y, math.hypot(x, z)))
                    limit = reference["tolerance_deg"]
                    self.assertAlmostEqual(azimuth, point["azimut"], delta=limit)
                    self.assertAlmostEqual(elevation, point["site"], delta=limit)

    def test_camera_heights(self) -> None:
        reference = content("hauteur/cas.json")
        for case in reference["cas"]:
            with self.subTest(case["nom"]):
                if case["type"] == "objet":
                    found = camera_height_from_object(
                        case["pied"],
                        case["sommet"],
                        case["hauteur_objet_m"],
                        case["sol_m"],
                    )
                elif "erreur" in case:
                    with self.assertRaises(CalibrationError) as refused:
                        camera_height(*case["visees"], case["largeur_m"])
                    self.assertEqual(refused.exception.reason, case["erreur"])
                    continue
                else:
                    found = camera_height(*case["visees"], case["largeur_m"])
                self.assertAlmostEqual(
                    found, case["attendu_m"], delta=reference["tolerance_m"]
                )

    @staticmethod
    def _marks(found: list) -> list:
        return [
            position_fix.Landmark(m["lon"], m["lat"], m["e"], m["n"], "", m["t"])
            for m in found
        ]

    def _same(self, found, expected, tolerance) -> None:
        if expected is None:
            self.assertIsNone(found)
            return
        self.assertIsNotNone(found)
        for value, wanted in zip(found, expected):
            self.assertAlmostEqual(value, wanted, delta=tolerance)

    def test_route(self) -> None:
        reference = content("route/cas.json")
        limit = reference["tolerance_m"]
        self.assertEqual(
            (route.MILESTONE_M, route.FRAME_M, route.CUT_M, route.CUT_S),
            tuple(
                reference[key]
                for key in ("jalons_m", "encadrement_m", "coupure_m", "coupure_s")
            ),
        )

        def walked(case: dict) -> list:
            rtk, tags = case.get("rtk", []), case.get("tags", {})
            return route.walk(
                [
                    route.Shot(
                        f"p{index}",
                        lon,
                        lat,
                        time=time,
                        rtk=index in rtk,
                        tagged=str(index) in tags,
                        tag_marks=tags.get(str(index), 0),
                        skipped=index in case.get("passes", []),
                    )
                    for index, (lon, lat, time) in enumerate(case["photos"])
                ]
            )

        def marks(case: dict) -> list:
            return [
                shift_math.Landmark(
                    case["photos"][mark["photo"]][0],
                    case["photos"][mark["photo"]][1],
                    mark["e"],
                    mark["n"],
                    f"p{mark['photo']}",
                    case["photos"][mark["photo"]][2],
                    id=f"r{number}",
                )
                for number, mark in enumerate(case["reperes"])
            ]

        for case in reference["parcours"]:
            with self.subTest(case["nom"]):
                steps = walked(case)
                self.assertEqual(
                    [len(part) for part in route.sections(steps)], case["portions"]
                )
                states = route.coverage(steps, [])
                found = route.milestones(steps, states, [])
                self.assertEqual(
                    [(m.step.section, m.after_turn) for m in found],
                    [(m["portion"], m["apres_virage"]) for m in case["jalons"]],
                )
                for stone, wanted in zip(found, case["jalons"]):
                    self.assertAlmostEqual(
                        stone.along, wanted["distance_m"], delta=limit
                    )
        for case in reference["couverture"]:
            with self.subTest(case["nom"]):
                states = route.coverage(walked(case), marks(case))
                self.assertEqual(
                    {index: states[int(index)] for index in case["etats"]},
                    case["etats"],
                )
        for case in reference["jalons_passes"]:
            with self.subTest(case["nom"]):
                steps, set_marks = walked(case), marks(case)
                states = route.coverage(steps, set_marks)
                found = route.milestones(steps, states, set_marks)
                self.assertEqual(
                    [m.number for m in found if m.passed], case["passes_attendus"]
                )
        for case in reference["reperes_douteux"]:
            with self.subTest(case["nom"]):
                self.assertEqual(
                    [i for i, (_, bad) in enumerate(route.review(marks(case))) if bad],
                    case["a_verifier"],
                )

    def test_accuracy_after_a_fix(self) -> None:
        reference = content("recalage/precision.json")
        limit = reference["tolerance_m"]
        for case in reference["cas"]:
            with self.subTest(case["nom"]):
                found = shift_math.fixed_accuracy(self._marks(case["reperes"]))
                expected = case["attendu"]
                self._same(
                    found, expected and (expected["h_m"], expected["residu_m"]), limit
                )

    def test_position_fix(self) -> None:
        reference = content("recalage/cas.json")
        limit = reference["tolerance_m"]
        self.assertEqual(
            (position_fix.REACH_M, position_fix.REACH_S),
            (reference["portee_m"], reference["portee_s"]),
        )
        for case in reference["decalages"]:
            with self.subTest(case["nom"]):
                found = position_fix.shift_at(
                    self._marks(case["reperes"]),
                    QgsPointXY(*case["position"]),
                    case["t"],
                )
                self._same(found, case["attendu"], limit)
        for case in reference["mesures"]:
            with self.subTest(case["nom"]):
                mark = position_fix.measure(
                    QgsPointXY(*case["calcule"]),
                    QgsPointXY(*case["calcule"]),
                    QgsPointXY(*case["vrai"]),
                )
                self._same((mark.east, mark.north), case["attendu"], limit)
        for case in reference["priorites"]:
            with self.subTest(case["nom"]):
                tagged = case["tag"]
                picture = SimpleNamespace(
                    geom=QgsPointXY(*case["position"]),
                    rtk_fix=case["rtk"],
                    date="1970-01-01T00:00:00+00:00",
                    calibration=calibration_tags.Calibration(
                        shift=tagged and calibration_tags.Shift(*tagged)
                    ),
                )
                if case["t"]:
                    picture.date = f"1970-01-01T{case['t'] // 3600:02d}:{case['t'] % 3600 // 60:02d}:{case['t'] % 60:02d}+00:00"
                found = position_fix.shift_for(picture, self._marks(case["reperes"]))
                self._same(found, case["attendu"], limit)


if __name__ == "__main__":
    unittest.main()
