"""Inputs of the second-shot suggestion: search answer and trajectory."""

import math
import unittest

from qgis.core import QgsDistanceArea, QgsPointXY

from panoramax2vector.gui.panoramax_map_tool import PanoramaxMapTool
from panoramax2vector.service.api_client import parse_candidates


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

    def test_the_frame_of_each_picture_is_read(self) -> None:
        where = {"coordinates": [2.0, 48.0]}
        payload = {
            "features": [
                {
                    "id": "flat",
                    "geometry": where,
                    "properties": {
                        "view:azimuth": 12,
                        "pers:interior_orientation": {"field_of_view": 85},
                    },
                },
                {"id": "bare", "geometry": where},
                {
                    "id": "odd",
                    "geometry": where,
                    "properties": {"view:azimuth": "north"},
                },
            ]
        }
        found = parse_candidates(payload)
        self.assertEqual([item[0] for item in found], ["flat", "bare", "odd"])
        self.assertEqual(found.views, {"flat": (12.0, 85.0)})

    def test_empty_answer(self) -> None:
        self.assertEqual(parse_candidates(None), [])
