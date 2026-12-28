#! python3  # noqa: E265

"""Ground altitudes from the IGN elevation service (Géoplateforme)."""

from __future__ import annotations

import json

from qgis.core import QgsBlockingNetworkRequest
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest

SERVICE_URL = "https://data.geopf.fr/altimetrie/1.0/calcul/alti/rest/elevation.json"

#: Terrain models, best first: (service resource, name shown to the user).
RESOURCES = (
    ("ign_lidar_hd_mnt_mono_wld", "LiDAR HD"),
    ("ign_rge_alti_wld", "RGE ALTI"),
)

#: Points per request: keeps the address well within usual limits.
CHUNK_SIZE = 100
TIMEOUT_MS = 4000


def parse_elevations(payload: str, expected: int) -> list:
    """Altitudes of a service answer, ``None`` where it has no data."""
    values = json.loads(payload)["elevations"]
    if len(values) != expected:
        raise ValueError(f"{expected} altitudes expected, {len(values)} received")
    # the service answers -99999 outside the coverage of a model
    return [None if value <= -1000 else float(value) for value in values]


class AltimetryClient:
    """Terrain altitude of WGS84 points, LiDAR HD first, RGE ALTI otherwise."""

    def elevations(self, points: list) -> tuple[list, str]:
        """Altitude of each point.

        A single model is used for the whole list whenever possible, so that a
        profile has no artificial step between two of them.

        :param points: list of QgsPointXY in WGS84
        :return: (altitudes, names of the models used)
        :raises Exception: when the service cannot be reached
        """
        merged: list = [None] * len(points)
        used: list[str] = []
        for resource, label in RESOURCES:
            values = self._query(resource, points)
            if all(value is not None for value in values):
                return values, label
            for index, value in enumerate(values):
                if merged[index] is None and value is not None:
                    merged[index] = value
                    if label not in used:
                        used.append(label)
        return merged, " + ".join(used)

    def _query(self, resource: str, points: list) -> list:
        values: list = []
        for start in range(0, len(points), CHUNK_SIZE):
            chunk = points[start : start + CHUNK_SIZE]
            url = (
                f"{SERVICE_URL}?resource={resource}&zonly=true&delimiter=|"
                f"&lon={'|'.join(f'{point.x():.7f}' for point in chunk)}"
                f"&lat={'|'.join(f'{point.y():.7f}' for point in chunk)}"
            )
            values += parse_elevations(self._get(url), len(chunk))
        return values

    def _get(self, url: str) -> str:
        request = QNetworkRequest(QUrl(url))
        request.setTransferTimeout(TIMEOUT_MS)
        blocking = QgsBlockingNetworkRequest()
        blocking.get(request)
        reply = blocking.reply()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            raise ConnectionError(reply.errorString())
        return bytes(reply.content()).decode()
