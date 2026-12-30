"""Address and municipality of a position, without the network."""

import json
import unittest
from urllib.parse import unquote

from qgis.core import QgsPointXY

from panoramax2vector.logic.photogrammetry import LocalFrame
from panoramax2vector.service.geocoding import (
    LINKS,
    PARCELS,
    GeocodingClient,
    insee_of_parcel,
)

HERE = QgsPointXY(2.4245, 48.8458)

ADDRESS = {
    "name": "6 Rue Cart",
    "postcode": "94160",
    "citycode": "94067",
    "city": "Saint-Mandé",
    "distance": 3,
}
PARCEL = {"departmentcode": "94", "municipalitycode": "067", "city": "Saint-Mandé"}


def square(east: float) -> dict:
    """A GeoJSON parcel 4 m wide, its west side ``east`` meters from the object."""
    frame = LocalFrame(HERE)
    corners = [(east, -2), (east + 4, -2), (east + 4, 2), (east, 2), (east, -2)]
    points = [frame.to_wgs84(*corner) for corner in corners]
    return {"type": "Polygon", "coordinates": [[[p.x(), p.y()] for p in points]]}


def address(identifier: str, number: str, town: str, east: float) -> dict:
    point = LocalFrame(HERE).to_wgs84(east, 0)
    return {
        "geometry": {"type": "Point", "coordinates": [point.x(), point.y()]},
        "properties": {
            "id": identifier,
            "numero": number,
            "rep": "bis" if identifier == "b" else "",
            "nom_voie": "Avenue de Paris",
            "code_postal": "94160",
            "code_insee": "94080" if town == "Vincennes" else "94067",
            "nom_commune": town,
        },
    }


class Answers(GeocodingClient):
    """Services answering from memory."""

    def __init__(self, street: dict | None = None, parcels=(), osm=None) -> None:
        self.asked = []
        self.street = street
        self.parcels = parcels  # (idu, meters, [addresses])
        self.osm = osm

    def _get(self, url: str, agent: bytes = b"") -> str:
        url = unquote(url)
        if "nominatim" in url:
            self.asked.append("osm")
            assert agent, "Nominatim asks who is calling"
            return json.dumps(self.osm or {"error": "Unable to geocode"})
        if "index=" in url:
            index = url.split("index=")[1].split("&")[0]
            self.asked.append(index)
            properties = self.street if index == "address" else PARCEL
            found = [] if self.street is None else [{"properties": properties}]
            return json.dumps({"features": found})
        layer = url.split("TYPENAMES=")[1].split("&")[0]
        assert "BBOX=" in url and "CQL_FILTER" not in url, "searched by area only"
        self.asked.append(layer.split(":")[1])
        addresses = [item for _, _, found in self.parcels for item in found]
        if layer == PARCELS:
            features = [
                {"geometry": square(meters), "properties": {"idu": idu}}
                for idu, meters, _ in self.parcels
            ]
        elif layer == LINKS:
            features = [
                {"properties": {"idu": idu, "id_adr": item["properties"]["id"]}}
                for idu, _, found in self.parcels
                for item in found
            ]
        else:
            features = addresses
        return json.dumps({"features": features})


class TestGeocoding(unittest.TestCase):
    def test_the_address_of_the_parcel_beats_a_closer_one_across(self) -> None:
        across = address("a", "73", "Vincennes", -6)
        ours = address("b", "73", "Saint-Mandé", 12)
        client = Answers(
            ADDRESS, parcels=[("94080far", 15, [across]), ("94067near", 3, [ours])]
        )
        found = client.locate(HERE)
        self.assertEqual(
            found,
            {
                "adresse": "73bis Avenue de Paris",
                "code_postal": "94160",
                "code_insee": "94067",
                "commune": "Saint-Mandé",
            },
        )
        self.assertNotIn("address", client.asked)

    def test_a_parcel_without_address_gives_way_to_the_next(self) -> None:
        ours = address("b", "73", "Saint-Mandé", 12)
        client = Answers(ADDRESS, parcels=[("94067garden", 2, []), ("94067near", 8, [ours])])
        self.assertEqual(client.locate(HERE)["commune"], "Saint-Mandé")

    def test_a_link_across_a_municipal_boundary_is_ignored(self) -> None:
        stray = address("a", "73", "Vincennes", 2)
        ours = address("b", "73", "Saint-Mandé", 12)
        client = Answers(
            ADDRESS,
            parcels=[
                ("940670000D0014", 2, [stray]),
                ("940670000D0015", 8, [ours]),
            ],
        )
        self.assertEqual(client.locate(HERE)["commune"], "Saint-Mandé")

    def test_without_parcel_a_close_address_is_kept_whole(self) -> None:
        client = Answers(ADDRESS)
        found = client.locate(HERE)
        self.assertEqual(found["adresse"], "6 Rue Cart")
        self.assertEqual(found["code_insee"], "94067")
        self.assertEqual(client.asked, ["parcelle", "address"])

    def test_a_far_address_only_leaves_the_municipality(self) -> None:
        client = Answers(dict(ADDRESS, distance=400), parcels=[("p", 90, [])])
        found = client.locate(HERE)
        self.assertEqual(found, {"code_insee": "94067", "commune": "Saint-Mandé"})

    def test_outside_france_openstreetmap_answers(self) -> None:
        client = Answers(
            osm={
                "address": {
                    "house_number": "16",
                    "road": "Rue de la Loi",
                    "postcode": "1000",
                    "city": "Bruxelles",
                }
            }
        )
        self.assertEqual(
            client.locate(QgsPointXY(4.3676, 50.8467)),
            {
                "adresse": "16 Rue de la Loi",
                "code_postal": "1000",
                "commune": "Bruxelles",
            },
        )
        self.assertEqual(client.asked[-1], "osm")

    def test_nowhere(self) -> None:
        self.assertEqual(Answers().locate(QgsPointXY(-30.0, 40.0)), {})

    def test_overseas_codes_stay_five_characters(self) -> None:
        self.assertEqual(
            insee_of_parcel({"departmentcode": "971", "municipalitycode": "105"}),
            "97105",
        )


if __name__ == "__main__":
    unittest.main()
