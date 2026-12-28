#! python3  # noqa: E265

"""Whether the services the plugin relies on answer."""

from __future__ import annotations

from qgis.core import QgsBlockingNetworkRequest
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtNetwork import QNetworkRequest

#: One small request per IGN service: Notre-Dame de Paris.
ALTIMETRY_URL = (
    "https://data.geopf.fr/altimetrie/1.0/calcul/alti/rest/elevation.json"
    "?lon=2.3499&lat=48.8530&resource=ign_rge_alti_wld"
)
GEOCODING_URL = (
    "https://data.geopf.fr/geocodage/reverse?lon=2.3499&lat=48.8530&limit=1"
)


def answers(url: str, timeout_ms: int = 8000) -> bool:
    """Whether a GET on ``url`` succeeds in time."""
    request = QNetworkRequest(QUrl(url))
    request.setTransferTimeout(timeout_ms)
    return (
        QgsBlockingNetworkRequest().get(request, True)
        == QgsBlockingNetworkRequest.ErrorCode.NoError
    )
