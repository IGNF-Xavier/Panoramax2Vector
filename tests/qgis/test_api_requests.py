"""A request is held until answered: collected in flight, it crashes QGIS."""

import time
import unittest

from qgis.core import QgsPointXY
from qgis.PyQt.QtWidgets import QApplication
from qgis.testing import start_app

from panoramax2vector.service.api_client import ApiClient

start_app()


def pump(until, seconds: float = 20.0) -> None:
    end = time.time() + seconds
    while time.time() < end and not until():
        QApplication.processEvents()
        time.sleep(0.02)


class TestRequestsInFlight(unittest.TestCase):
    def test_every_request_is_held_then_let_go(self) -> None:
        client = ApiClient(base_url="http://127.0.0.1:9")  # nobody answers
        ApiClient._in_flight.clear()
        got = []
        client.request_candidates("0,0,1,1", 1, got.append)
        client.request_nearby(QgsPointXY(2.0, 48.0), 25.0, got.append)
        client.request_picture("a", "b", lambda picture, image: got.append(picture))
        self.assertEqual(len(ApiClient._in_flight), 3)
        pump(lambda: len(got) == 3)
        self.assertEqual(got, [None, None, None])
        self.assertEqual(ApiClient._in_flight, {})

    def test_the_shots_which_see_a_place(self) -> None:
        client = ApiClient(base_url="http://127.0.0.1:9")
        asked = []
        client._send = lambda url, done: asked.append(url)
        client.request_seeing(QgsPointXY(2.0, 48.0), lambda found: None)
        self.assertEqual(
            asked,
            [
                "http://127.0.0.1:9/api/search?place_position=2.0000000,48.0000000"
                "&place_distance=3-30&limit=200"
            ],
        )

    def test_the_annotated_crossings_of_a_sequence(self) -> None:
        client = ApiClient(base_url="http://127.0.0.1:9")
        asked = []
        client._send = lambda url, done: asked.append(url)
        client.request_crossings("abc", lambda found: None)
        self.assertEqual(
            asked,
            [
                "http://127.0.0.1:9/api/search?collections=abc&filter="
                "%22semantics.osm%7Chighway%22%3D%27crossing%27&limit=200"
            ],
        )


if __name__ == "__main__":
    unittest.main()
