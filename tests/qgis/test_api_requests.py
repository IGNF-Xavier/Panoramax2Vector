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


if __name__ == "__main__":
    unittest.main()
