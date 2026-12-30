#! python3  # noqa: E265

"""Address and municipality of a position.

In France the address is the one of the land the object stands in front of: the
nearest cadastral parcel, then the addresses the BAN-PLUS database links to it.
The nearest address point alone may be the one across the street. The layers are
searched by area only: filtering them by identifier takes several seconds. The IGN
reverse geocoder answers when no parcel does, and Nominatim (OpenStreetMap)
where the IGN has nothing, that is outside France.
"""

from __future__ import annotations

import json
import time

from qgis.core import QgsBlockingNetworkRequest, QgsGeometry, QgsPointXY
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest

from panoramax2vector.logic.photogrammetry import LocalFrame

SERVICE_URL = "https://data.geopf.fr/geocodage/reverse"
WFS_URL = "https://data.geopf.fr/wfs/ows"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"

PARCELS = "CADASTRALPARCELS.PARCELLAIRE_EXPRESS:parcelle"
LINKS = "BAN-PLUS:lien_adresse_parcelle"
ADDRESSES = "BAN.DATA.GOUV:ban"

#: Beyond this distance the nearest address says nothing about the object.
MAX_ADDRESS_DISTANCE_M = 50
#: A parcel farther than this is not the one the object stands in front of.
MAX_PARCEL_DISTANCE_M = 20
#: Parcels tried, nearest first, when the closest has no address.
PARCELS_TRIED = 3
#: Most features asked of a layer: far more than a street block holds.
MOST_FEATURES = 1000

TIMEOUT_MS = 4000
#: Nominatim asks for one request a second at most, and a name for the client.
NOMINATIM_INTERVAL_S = 1.1
USER_AGENT = b"QGIS Panoramax plugin"
#: after a failure, the Géoplateforme is left alone this long
RETRY_S = 60.0


def parse_reverse(payload: str) -> dict:
    """Properties of the first answer, empty when there is none."""
    features = json.loads(payload).get("features") or []
    return features[0].get("properties", {}) if features else {}


def insee_of_parcel(parcel: dict) -> str:
    """INSEE code from the codes of a cadastral parcel.

    Five characters: the department, two or three of them, then the end of the
    municipality number.
    """
    department = str(parcel.get("departmentcode") or "")
    municipality = str(parcel.get("municipalitycode") or "")
    if not department or not municipality:
        return ""
    return department + municipality[-(5 - len(department)) :]


def distance_to(geometry: dict, frame: LocalFrame) -> float:
    """Meters from the origin of the frame to a GeoJSON (multi)polygon."""
    polygons = geometry.get("coordinates") or []
    if geometry.get("type") == "Polygon":
        polygons = [polygons]
    local = [
        [[QgsPointXY(*frame.to_enu(QgsPointXY(*v[:2]))) for v in ring] for ring in part]
        for part in polygons
    ]
    if not local:
        return float("inf")
    return QgsGeometry.fromMultiPolygonXY(local).distance(
        QgsGeometry.fromPointXY(QgsPointXY(0.0, 0.0))
    )


class GeocodingClient:
    """Where an object stands, in words."""

    _last_nominatim = 0.0
    _down_until = 0.0

    @classmethod
    def forget(cls) -> None:
        """Ask again a service which failed."""
        cls._down_until = 0.0

    def locate(self, point) -> dict:
        """Address and municipality at a WGS84 point.

        :return: any of ``adresse``, ``code_postal``, ``code_insee``, ``commune``
        :raises Exception: when no service can be reached
        """
        if time.monotonic() < GeocodingClient._down_until:
            raise ConnectionError("The Géoplateforme geocoding does not answer.")
        try:
            values = self._parcel_address(point)
        except (ConnectionError, ValueError, KeyError, TypeError):
            values = {}  # the reverse geocoder still has a say
        if not values:
            try:
                values = self._french_reverse(point)
            except (ConnectionError, ValueError):
                # no waiting again on each object captured in the next minute
                GeocodingClient._down_until = time.monotonic() + RETRY_S
                raise
        if not values:
            values = self._nominatim(point)
        return {name: value for name, value in values.items() if value}

    # -- through the cadastral parcel --------------------------------------

    def _parcel_address(self, point) -> dict:
        frame = LocalFrame(point)
        parcels = sorted(
            (distance_to(feature["geometry"], frame), feature["properties"]["idu"])
            for feature in self._wfs(PARCELS, frame, MAX_PARCEL_DISTANCE_M)
        )
        parcels = [
            parcel
            for distance, parcel in parcels[:PARCELS_TRIED]
            if distance <= MAX_PARCEL_DISTANCE_M
        ]
        if not parcels:
            return {}
        # a parcel only has addresses of its own municipality, the first five
        # characters of its identifier: the links are drawn by proximity and
        # cross the street where it is a boundary
        # a link is a line from its address to its parcel: it meets the area
        # searched whenever its address is in it
        links = self._wfs(LINKS, frame, MAX_ADDRESS_DISTANCE_M)
        near = {}
        for feature in self._wfs(ADDRESSES, frame, MAX_ADDRESS_DISTANCE_M):
            east, north = frame.to_enu(
                QgsPointXY(*feature["geometry"]["coordinates"][:2])
            )
            gap = (east * east + north * north) ** 0.5
            if gap <= MAX_ADDRESS_DISTANCE_M:
                near[feature["properties"]["id"]] = gap, feature["properties"]
        for parcel in parcels:
            linked = [
                near[link["properties"]["id_adr"]]
                for link in links
                if link["properties"]["idu"] == parcel
                and link["properties"]["id_adr"] in near
                and near[link["properties"]["id_adr"]][1].get("code_insee")
                == parcel[:5]
            ]
            if linked:
                found = min(linked, key=lambda pair: pair[0])[1]
                number = f"{found.get('numero') or ''}{found.get('rep') or ''}"
                return {
                    "adresse": f"{number} {found.get('nom_voie') or ''}".strip(),
                    "code_postal": str(found.get("code_postal") or ""),
                    "code_insee": found.get("code_insee"),
                    "commune": found.get("nom_commune"),
                }
        return {}

    def _wfs(self, layer: str, frame: LocalFrame, reach: float) -> list:
        """Features of a layer meeting a square around the origin of the frame."""
        west = frame.to_wgs84(-reach, -reach)
        east = frame.to_wgs84(reach, reach)
        url = (
            f"{WFS_URL}?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature"
            f"&TYPENAMES={layer}&OUTPUTFORMAT=application/json"
            f"&SRSNAME=CRS:84&COUNT={MOST_FEATURES}"
            f"&BBOX={west.x():.7f},{west.y():.7f},{east.x():.7f},{east.y():.7f},CRS:84"
        )
        return json.loads(self._get(url)).get("features") or []

    # -- reverse geocoders -------------------------------------------------

    def _french_reverse(self, point) -> dict:
        """The nearest address when close enough, else only the municipality."""
        address = self._reverse(point, "address")
        if address and address.get("distance", 0) <= MAX_ADDRESS_DISTANCE_M:
            return {
                "adresse": address.get("name"),
                "code_postal": address.get("postcode"),
                "code_insee": address.get("citycode"),
                "commune": address.get("city"),
            }
        parcel = self._reverse(point, "parcel")
        values = {
            "code_insee": insee_of_parcel(parcel),
            "commune": parcel.get("city"),
        }
        return values if any(values.values()) else {}

    def _reverse(self, point, index: str) -> dict:
        url = (
            f"{SERVICE_URL}?lon={point.x():.7f}&lat={point.y():.7f}"
            f"&index={index}&limit=1"
        )
        return parse_reverse(self._get(url))

    def _nominatim(self, point) -> dict:
        """OpenStreetMap, outside France."""
        wait = GeocodingClient._last_nominatim + NOMINATIM_INTERVAL_S - time.time()
        if wait > 0:
            time.sleep(wait)
        GeocodingClient._last_nominatim = time.time()
        url = (
            f"{NOMINATIM_URL}?format=jsonv2&lat={point.y():.7f}&lon={point.x():.7f}"
            "&zoom=18&addressdetails=1"
        )
        answer = json.loads(self._get(url, USER_AGENT))
        address = answer.get("address") or {}
        values = {
            "code_postal": address.get("postcode"),
            "commune": next(
                (
                    address[key]
                    for key in ("city", "town", "village", "municipality")
                    if address.get(key)
                ),
                None,
            ),
        }
        road = address.get("road") or address.get("pedestrian")
        if road:
            values["adresse"] = f"{address.get('house_number') or ''} {road}".strip()
        return values

    def _get(self, url: str, agent: bytes = b"") -> str:
        request = QNetworkRequest(QUrl(url))
        request.setTransferTimeout(TIMEOUT_MS)
        if agent:
            request.setRawHeader(b"User-Agent", agent)
        blocking = QgsBlockingNetworkRequest()
        blocking.get(request)
        reply = blocking.reply()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            raise ConnectionError(reply.errorString())
        return bytes(reply.content()).decode()
