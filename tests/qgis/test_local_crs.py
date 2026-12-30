"""The coordinate system of the captured objects."""

import unittest

from qgis.core import QgsCoordinateReferenceSystem
from qgis.testing import start_app

from panoramax2vector.logic.local_crs import is_suitable, local_crs

start_app()


class TestLocalCrs(unittest.TestCase):
    def test_french_territories_and_elsewhere(self) -> None:
        for place, code in (
            ((2.35, 48.85), "EPSG:2154"),  # Paris
            ((-61.07, 14.6), "EPSG:5490"),  # Fort-de-France
            ((-52.33, 4.93), "EPSG:2972"),  # Cayenne
            ((55.45, -20.88), "EPSG:2975"),  # Saint-Denis
            ((45.23, -12.78), "EPSG:4471"),  # Mamoudzou
            ((-73.57, 45.5), "EPSG:32618"),  # Montreal
            ((151.2, -33.87), "EPSG:32756"),  # Sydney
        ):
            self.assertEqual(local_crs(*place).authid(), code, place)

    def test_the_project_system_is_kept_when_it_can_be_measured_in(self) -> None:
        for code, expected in (
            ("EPSG:2154", True),
            ("EPSG:32631", True),
            ("EPSG:3857", False),
            ("EPSG:4326", False),
        ):
            self.assertEqual(is_suitable(QgsCoordinateReferenceSystem(code)), expected)
        self.assertFalse(is_suitable(QgsCoordinateReferenceSystem()))


if __name__ == "__main__":
    unittest.main()
