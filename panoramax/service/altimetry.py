#! python3  # noqa: E265

"""Ground altitudes from the IGN elevation service (Géoplateforme)."""

from __future__ import annotations

import json
import time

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
#: after a failure, a model is left alone this long rather than waited for again
RETRY_S = 60.0
#: altitudes kept in memory, more than a long survey asks
MOST_KEPT = 50000


def parse_elevations(payload: str, expected: int) -> list:
    """Altitudes of a service answer, ``None`` where it has no data."""
    values = json.loads(payload)["elevations"]
    if len(values) != expected:
        raise ValueError(f"{expected} altitudes expected, {len(values)} received")
    # the service answers -99999 outside the coverage of a model
    return [None if value <= -1000 else float(value) for value in values]


def _key(resource: str, point) -> tuple:
    return resource, round(point.x(), 7), round(point.y(), 7)


class AltimetryClient:
    """Terrain altitude of WGS84 points, LiDAR HD first, RGE ALTI otherwise.

    What the service answered is kept: a background task asks for the points an
    action will need, and the action then finds them without waiting.
    """

    #: (resource, point) -> altitude, shared by all clients
    _kept: dict = {}
    #: resource -> moment until which it is not asked again
    _down: dict = {}

    @classmethod
    def forget(cls) -> None:
        """Drop what is kept, failures included."""
        cls._kept.clear()
        cls._down.clear()

    @classmethod
    def down(cls) -> bool:
        """Whether no terrain model answered lately."""
        return all(cls._paused(resource) for resource, _label in RESOURCES)

    @classmethod
    def _paused(cls, resource: str) -> bool:
        return time.monotonic() < cls._down.get(resource, 0.0)

    def has(self, points: list) -> bool:
        """Whether asking for these points would not wait on the network."""
        if self.down():
            return True  # it fails at once
        missing = [True] * len(points)
        for resource, _label in RESOURCES:
            if self._paused(resource):
                continue
            keys = [_key(resource, point) for point in points]
            if any(need and key not in self._kept for need, key in zip(missing, keys)):
                return False
            missing = [
                need and self._kept.get(key) is None
                for need, key in zip(missing, keys)
            ]
            if not any(missing):
                break
        return True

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
        answered = False
        for resource, label in RESOURCES:
            try:
                values = self._cached(resource, points)
            except (ConnectionError, ValueError, KeyError, TypeError):
                continue  # the other model may still answer
            answered = True
            if all(value is not None for value in values):
                return values, label
            for index, value in enumerate(values):
                if merged[index] is None and value is not None:
                    merged[index] = value
                    if label not in used:
                        used.append(label)
        if not answered:
            raise ConnectionError("The IGN altimetry service does not answer.")
        return merged, " + ".join(used)

    def _cached(self, resource: str, points: list) -> list:
        keys = [_key(resource, point) for point in points]
        missing = {
            key: point for key, point in zip(keys, points) if key not in self._kept
        }
        if missing:
            if self._paused(resource):
                raise ConnectionError("paused after a failure")
            try:
                values = self._query(resource, list(missing.values()))
            except (ConnectionError, ValueError, KeyError, TypeError):
                self._down[resource] = time.monotonic() + RETRY_S
                raise
            if len(self._kept) > MOST_KEPT:
                self._kept.clear()
                missing = dict(zip(keys, points))
                values = self._query(resource, list(missing.values()))
            self._kept.update(zip(missing, values))
        return [self._kept[key] for key in keys]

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
