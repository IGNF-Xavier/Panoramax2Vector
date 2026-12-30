"""The reference cases of ``contrat/``, shared with StreetCam2Panoramax."""

import hashlib
import json
import math
import unittest
from pathlib import Path
from types import SimpleNamespace

from qgis.core import QgsPointXY
from qgis.testing import start_app

from panoramax2vector.logic import calibration_tags, position_fix
from panoramax2vector.logic.height_calibration import (
    CalibrationError,
    camera_height,
    camera_height_from_object,
)
from panoramax2vector.logic.lens import LensError, load_lenses, parse_warp

start_app()

CONTRACT = Path(__file__).resolve().parents[2] / "contrat"


def content(name: str) -> dict:
    return json.loads((CONTRACT / name).read_text(encoding="utf-8"))


def read_lens(name: str, kind: str):
    path = CONTRACT / "optique" / name
    if kind == "warp":
        return parse_warp(json.loads(path.read_text(encoding="utf-8")))
    return load_lenses(path)[0]


class TestContract(unittest.TestCase):
    def test_the_manifest_matches_the_files(self) -> None:
        listed = content("MANIFESTE.json")["sha256"]
        found = {
            p.relative_to(CONTRACT).as_posix(): hashlib.sha256(
                p.read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest()
            for p in CONTRACT.rglob("*")
            if p.is_file()
            and p.name != "MANIFESTE.json"
            and "__pycache__" not in p.parts
        }
        self.assertEqual(found, listed, "run contrat/generer.py")

    def test_tags(self) -> None:
        for name in ("attitude", "hauteur", "recalage"):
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
                        },
                        case["attendu"],
                    )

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
