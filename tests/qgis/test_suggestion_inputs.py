"""Inputs of the second-shot suggestion: search answer and trajectory."""

import math
import unittest

from qgis.core import QgsDistanceArea, QgsPointXY

from panoramax.gui.panoramax_map_tool import PanoramaxMapTool
from panoramax.service.api_client import parse_candidates


class TestSuggestionInputs(unittest.TestCase):
    def test_bearing_is_geodesic(self) -> None:
        area = QgsDistanceArea()
        area.setEllipsoid("WGS84")
        start = QgsPointXY(2.3522, 48.8566)
        end = area.computeSpheroidProject(start, 100.0, math.radians(45.0))
        bearing = PanoramaxMapTool.compute_bearing(None, start, end)
        self.assertAlmostEqual(bearing, 45.0, places=2)

    def test_incomplete_items_are_skipped(self) -> None:
        payload = {
            "features": [
                {"id": "a", "geometry": {"coordinates": [2.0, 48.0]}},
                {"id": "b", "geometry": None},
                {"geometry": {"coordinates": [2.0, 48.0]}},
            ]
        }
        self.assertEqual([item[0] for item in parse_candidates(payload)], ["a"])

    def test_empty_answer(self) -> None:
        self.assertEqual(parse_candidates(None), [])
