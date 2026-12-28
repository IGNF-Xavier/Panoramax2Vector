"""Links of the objects which open a picture in the plugin, turned to them.

A form or an action opens ``panoramaxqgis:<picture>?azimut=..&site=..``: Qt
hands it to the plugin instead of the web browser.
"""

from qgis.PyQt.QtCore import QObject, QUrl, QUrlQuery, pyqtSlot
from qgis.PyQt.QtGui import QDesktopServices

SCHEME = "panoramaxqgis"


def _number(query: QUrlQuery, name: str):
    try:
        return float(query.queryItemValue(name))
    except (TypeError, ValueError):
        return None


class PictureLinks(QObject):
    """Receive the picture links for as long as the plugin is loaded."""

    def __init__(self, open_picture, parent=None) -> None:
        """
        :param open_picture: called with (picture id, azimuth, elevation), the
            last two ``None`` when the link does not say where to look
        """
        super().__init__(parent)
        self._open_picture = open_picture
        QDesktopServices.setUrlHandler(SCHEME, self, "follow")

    def unregister(self) -> None:
        QDesktopServices.unsetUrlHandler(SCHEME)

    @pyqtSlot(QUrl)
    def follow(self, url: QUrl) -> None:
        query = QUrlQuery(url)
        picture_id = url.path()
        if picture_id:
            self._open_picture(
                picture_id, _number(query, "azimut"), _number(query, "site")
            )
