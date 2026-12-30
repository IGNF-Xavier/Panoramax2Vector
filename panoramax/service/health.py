#! python3  # noqa: E265

"""Whether the services the plugin relies on answer."""

from __future__ import annotations

from qgis.core import QgsNetworkAccessManager
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest

#: One small request per IGN service: Notre-Dame de Paris.
ALTIMETRY_URL = (
    "https://data.geopf.fr/altimetrie/1.0/calcul/alti/rest/elevation.json"
    "?lon=2.3499&lat=48.8530&resource=ign_rge_alti_wld"
)
GEOCODING_URL = (
    "https://data.geopf.fr/geocodage/reverse?lon=2.3499&lat=48.8530&limit=1"
)


#: requests not yet answered: left to the garbage collector, they crash QGIS
_in_flight: dict = {}


def ask(url: str, done, timeout_ms: int = 8000) -> None:
    """GET ``url`` without blocking; ``done`` is told whether it succeeded."""
    request = QNetworkRequest(QUrl(url))
    request.setTransferTimeout(timeout_ms)
    reply = QgsNetworkAccessManager.instance().get(request)
    token = object()

    def finished() -> None:
        _in_flight.pop(token, None)
        answered = reply.error() == QNetworkReply.NetworkError.NoError
        reply.deleteLater()
        done(answered)

    _in_flight[token] = (request, reply, finished)
    reply.finished.connect(finished)
