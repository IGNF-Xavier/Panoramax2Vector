#! python3  # noqa: E265

"""Address and municipality of a position, from the IGN reverse geocoder."""

from __future__ import annotations

import json

from qgis.core import QgsBlockingNetworkRequest
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest

SERVICE_URL = "https://data.geopf.fr/geocodage/reverse"

#: Beyond this distance the nearest address says nothing about the object.
MAX_ADDRESS_DISTANCE_M = 50

TIMEOUT_MS = 4000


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


class GeocodingClient:
    """Where an object stands, in words."""

    def locate(self, point) -> dict:
        """Address and municipality at a WGS84 point.

        The nearest address is kept when close enough. Otherwise only the
        municipality is given, read from the nearest cadastral parcel.

        :return: any of ``adresse``, ``code_postal``, ``code_insee``, ``commune``
        :raises Exception: when the service cannot be reached
        """
        address = self._reverse(point, "address")
        if address and address.get("distance", 0) <= MAX_ADDRESS_DISTANCE_M:
            values = {
                "adresse": address.get("name"),
                "code_postal": address.get("postcode"),
                "code_insee": address.get("citycode"),
                "commune": address.get("city"),
            }
        else:
            parcel = self._reverse(point, "parcel")
            values = {
                "code_insee": insee_of_parcel(parcel),
                "commune": parcel.get("city"),
            }
        return {name: value for name, value in values.items() if value}

    def _reverse(self, point, index: str) -> dict:
        url = (
            f"{SERVICE_URL}?lon={point.x():.7f}&lat={point.y():.7f}"
            f"&index={index}&limit=1"
        )
        return parse_reverse(self._get(url))

    def _get(self, url: str) -> str:
        request = QNetworkRequest(QUrl(url))
        request.setTransferTimeout(TIMEOUT_MS)
        blocking = QgsBlockingNetworkRequest()
        blocking.get(request)
        reply = blocking.reply()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            raise ConnectionError(reply.errorString())
        return bytes(reply.content()).decode()
