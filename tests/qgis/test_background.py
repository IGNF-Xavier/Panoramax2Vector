"""Terrain and address are read in the background, and may fail."""

import json
import threading
import unittest
from unittest import mock

from qgis.core import (
    QgsFeature,
    QgsField,
    QgsGeometry,
    QgsPointXY,
    QgsProcessingContext,
    QgsProcessingFeedback,
    QgsProject,
    QgsVectorLayer,
)
from qgis.testing import start_app

from panoramax2vector.logic.field_types import STRING
from panoramax2vector.processing.geocode import GeocodeAlgorithm
from panoramax2vector.processing.terrain_altitude import TerrainAltitudeAlgorithm
from panoramax2vector.service.altimetry import RESOURCES, AltimetryClient
from panoramax2vector.service.geocoding import GeocodingClient
from tests.qgis import test_journey

start_app()

HERE = QgsPointXY(2.0, 48.0)
LIDAR, RGE = (resource for resource, _label in RESOURCES)


class Service:
    """The altimetry service, flat at 50 m, or failing."""

    def __init__(self, failing: tuple = ()) -> None:
        self.failing = failing
        self.asked: list = []
        self.threads: list = []

    def __call__(self, resource: str, points: list) -> list:
        self.asked.append(resource)
        self.threads.append(threading.current_thread())
        if resource in self.failing:
            raise ConnectionError("503")
        return [50.0] * len(points)

    def patch(self, case) -> "Service":
        AltimetryClient.forget()
        case.addCleanup(AltimetryClient.forget)
        patcher = mock.patch.object(
            AltimetryClient, "_query", lambda _client, *args: self(*args)
        )
        patcher.start()
        case.addCleanup(patcher.stop)
        return self


class TestAltimetryFailure(unittest.TestCase):
    def test_a_service_which_fails_is_not_waited_for_again(self) -> None:
        service = Service(failing=(LIDAR, RGE)).patch(self)
        client = AltimetryClient()
        for _ in range(3):
            with self.assertRaises(ConnectionError):
                client.elevations([HERE])
        self.assertEqual(service.asked, [LIDAR, RGE])
        self.assertTrue(AltimetryClient.down())
        self.assertTrue(client.has([HERE]))  # nothing to wait for

    def test_the_other_model_answers_for_the_one_which_fails(self) -> None:
        service = Service(failing=(LIDAR,)).patch(self)
        client = AltimetryClient()
        self.assertEqual(client.elevations([HERE]), ([50.0], "RGE ALTI"))
        self.assertEqual(client.elevations([HERE]), ([50.0], "RGE ALTI"))
        self.assertEqual(service.asked, [LIDAR, RGE])
        self.assertFalse(AltimetryClient.down())

    def test_the_algorithm_says_the_service_is_down(self) -> None:
        Service(failing=(LIDAR, RGE)).patch(self)
        layer = QgsVectorLayer("Point?crs=EPSG:4326", "p", "memory")
        feature = QgsFeature()
        feature.setGeometry(QgsGeometry.fromPointXY(HERE))
        layer.dataProvider().addFeatures([feature])
        algorithm = TerrainAltitudeAlgorithm()
        algorithm.initAlgorithm({})
        feedback = QgsProcessingFeedback()
        _results, ok = algorithm.run(
            {"INPUT": layer, "OUTPUT": "memory:"}, QgsProcessingContext(), feedback
        )
        self.assertFalse(ok)
        self.assertIn("does not answer", feedback.textLog())


class TestGeocodingFailure(unittest.TestCase):
    def test_a_service_which_fails_is_not_waited_for_again(self) -> None:
        GeocodingClient.forget()
        self.addCleanup(GeocodingClient.forget)
        asked = []

        class Down(GeocodingClient):
            def _get(self, url: str, agent: bytes = b"") -> str:
                asked.append(url)
                raise ConnectionError("503")

        for _ in range(2):
            with self.assertRaises(ConnectionError):
                Down().locate(HERE)
        self.assertEqual(len(asked), 2)  # parcel then reverse, once

    def test_an_error_page_is_a_failure_too(self) -> None:
        GeocodingClient.forget()
        self.addCleanup(GeocodingClient.forget)

        class Page(GeocodingClient):
            def _get(self, url: str, agent: bytes = b"") -> str:
                return "<html>Bad gateway</html>"

        with self.assertRaises(json.JSONDecodeError):
            Page().locate(HERE)


class TestCaptureInBackground(test_journey.TestJourney):
    def single_aim(self):
        layer = self.memory_layer("Point")
        self.start(layer)
        self.panel.chk_single.setChecked(True)
        self.panel.chk_terrain.setChecked(True)
        self.controller.handle_aim(70.0, -16.0, test_journey.ONE)

    def test_the_terrain_is_read_without_holding_the_interface(self) -> None:
        service = Service().patch(self)
        self.single_aim()
        self.assertTrue(self.controller.busy)
        self.assertEqual(self.controller.session.vertices, [])  # not yet
        self.wait()
        self.assertEqual(len(self.controller.session.vertices), 1)
        self.assertNotIn(threading.main_thread(), service.threads)

    def test_without_the_service_the_aim_says_why(self) -> None:
        Service(failing=(LIDAR, RGE)).patch(self)
        said: list = []
        self.controller.session.message.connect(lambda text, _: said.append(text))
        self.single_aim()
        self.wait()
        self.assertEqual(self.controller.session.vertices, [])
        self.assertIn("does not answer", said[-1])

    def test_without_the_geocoder_the_object_is_kept(self) -> None:
        class Down:
            def locate(self, point) -> dict:
                raise ConnectionError("503")

        patcher = mock.patch.object(GeocodeAlgorithm, "geocoder_class", Down)
        patcher.start()
        self.addCleanup(patcher.stop)
        layer = self.memory_layer("Point")
        layer.dataProvider().addAttributes(
            [QgsField("adresse", STRING)]
        )
        layer.updateFields()
        self.start(layer)
        self.point()
        self.assertEqual(layer.featureCount(), 1)
        self.wait()
        self.assertIn("does not answer", self.panel.lbl_state.text())

    def test_the_address_reaches_the_form_still_open(self) -> None:
        class Found:
            def locate(self, point) -> dict:
                return {"adresse": "1 rue de la Poste"}

        patcher = mock.patch.object(GeocodeAlgorithm, "geocoder_class", Found)
        patcher.start()
        self.addCleanup(patcher.stop)
        layer = QgsVectorLayer("Point?crs=EPSG:2154", "shown", "memory")
        layer.dataProvider().addAttributes([QgsField("adresse", STRING)])
        layer.updateFields()
        QgsProject.instance().addMapLayer(layer)
        self.start(layer)
        self.point()
        self.assertIsNotNone(self.controller.form)
        self.wait()
        self.controller.save_form()
        self.assertEqual(
            [f["adresse"] for f in layer.getFeatures()], ["1 rue de la Poste"]
        )


# the journey is tested in its own file
for name in [n for n in vars(test_journey.TestJourney) if n.startswith("test_")]:
    setattr(TestCaptureInBackground, name, None)
del name
