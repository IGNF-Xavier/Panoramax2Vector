"""The calculations StreetCam2Panoramax copies need neither QGIS nor the plugin."""

import ast
import subprocess
import sys
import unittest
from pathlib import Path

LOGIC = Path(__file__).resolve().parents[2] / "panoramax2vector" / "logic"
#: the files the other extension copies, as they are
SHARED = (
    "calibration_tags",
    "height_calibration",
    "lens_math",
    "shift_math",
    "tilt",
)
#: run in another interpreter: QGIS, Qt and the plugin cannot be imported there
LOAD = """
import importlib.util, sys
for name in ("qgis", "PyQt5", "PyQt6", "panoramax2vector"):
    sys.modules[name] = None
spec = importlib.util.spec_from_file_location("shared", sys.argv[1])
module = importlib.util.module_from_spec(spec)
sys.modules["shared"] = module
spec.loader.exec_module(module)
"""


class TestSharedModules(unittest.TestCase):
    def test_they_load_on_their_own(self) -> None:
        for name in SHARED:
            with self.subTest(name):
                run = subprocess.run(
                    [sys.executable, "-c", LOAD, str(LOGIC / f"{name}.py")],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(run.returncode, 0, run.stderr)

    def test_they_are_written_for_python_3_9(self) -> None:
        """StreetCam2Panoramax also runs under QGIS 3.28."""
        for name in SHARED:
            with self.subTest(name):
                source = (LOGIC / f"{name}.py").read_text(encoding="utf-8")
                ast.parse(source, feature_version=(3, 9))


if __name__ == "__main__":
    unittest.main()
