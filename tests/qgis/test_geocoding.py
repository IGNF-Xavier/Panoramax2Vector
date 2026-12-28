"""Address and municipality from the reverse geocoder, without the network."""

import json
import unittest

from qgis.core import QgsPointXY

from panoramax.service.geocoding import GeocodingClient, insee_of_parcel

ADDRESS = {
    "name": "6 Rue Cart",
    "postcode": "94160",
    "citycode": "94067",
    "city": "Saint-Mandé",
    "distance": 3,
}
PARCEL = {"departmentcode": "94", "municipalitycode": "067", "city": "Saint-Mandé"}


class Answers(GeocodingClient):
    def __init__(self, address: dict) -> None:
        self.asked = []
        self.address = address

    def _get(self, url: str) -> str:
        index = url.split("index=")[1].split("&")[0]
        self.asked.append(index)
        properties = self.address if index == "address" else PARCEL
        return json.dumps({"features": [{"properties": properties}]})


class TestGeocoding(unittest.TestCase):
    def test_a_close_address_is_kept_whole(self) -> None:
        client = Answers(ADDRESS)
        found = client.locate(QgsPointXY(2.4188, 48.8446))
        self.assertEqual(found["adresse"], "6 Rue Cart")
        self.assertEqual(found["code_insee"], "94067")
        self.assertEqual(client.asked, ["address"])

    def test_a_far_address_only_leaves_the_municipality(self) -> None:
        client = Answers(dict(ADDRESS, distance=400))
        found = client.locate(QgsPointXY(2.4188, 48.8446))
        self.assertEqual(found, {"code_insee": "94067", "commune": "Saint-Mandé"})

    def test_overseas_codes_stay_five_characters(self) -> None:
        self.assertEqual(
            insee_of_parcel({"departmentcode": "971", "municipalitycode": "105"}),
            "97105",
        )
