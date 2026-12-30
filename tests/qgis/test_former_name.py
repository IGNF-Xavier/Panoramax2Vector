"""What was saved under the former name of the plugin is found again."""

import tempfile
import unittest
from pathlib import Path

from qgis.core import QgsSettings
from qgis.testing import start_app

from panoramax2vector.__about__ import __title__
from panoramax2vector.toolbelt import former_name

start_app()


class TestFormerName(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = QgsSettings()
        self.clear()

    def tearDown(self) -> None:
        self.clear()

    def clear(self) -> None:
        self.settings.remove(__title__)
        self.settings.remove(former_name.FORMER_GROUP)

    def test_settings_are_copied_once_and_kept_where_they_were(self) -> None:
        self.settings.setValue("Panoramax/instance_url", "https://example.org")
        self.settings.setValue("Panoramax/custom_instances", "[]")

        self.assertEqual(former_name.adopt_settings(), 2)
        self.assertEqual(
            self.settings.value(f"{__title__}/instance_url"), "https://example.org"
        )
        self.assertEqual(
            self.settings.value("Panoramax/instance_url"), "https://example.org"
        )

        self.settings.setValue("Panoramax/instance_url", "https://changed.org")
        self.assertEqual(former_name.adopt_settings(), 0)
        self.assertEqual(
            self.settings.value(f"{__title__}/instance_url"), "https://example.org"
        )

    def test_a_new_user_gets_nothing(self) -> None:
        self.assertEqual(former_name.adopt_settings(), 0)

    def test_models_and_lenses_are_copied_and_not_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            profile = Path(folder)
            self.assertFalse(former_name.adopt_folder(profile))
            lens = profile / "panoramax" / "lenses" / "mine.json"
            lens.parent.mkdir(parents=True)
            lens.write_text("{}", encoding="utf-8")

            self.assertTrue(former_name.adopt_folder(profile))
            copy = profile / "panoramax2vector" / "lenses" / "mine.json"
            self.assertEqual(copy.read_text(encoding="utf-8"), "{}")
            self.assertTrue(lens.is_file())

            lens.write_text("[]", encoding="utf-8")
            self.assertFalse(former_name.adopt_folder(profile))
            self.assertEqual(copy.read_text(encoding="utf-8"), "{}")


if __name__ == "__main__":
    unittest.main()
