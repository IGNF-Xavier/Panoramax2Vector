import json
from functools import partial

from qgis.core import (
    Qgis,
    QgsBlockingNetworkRequest,
    QgsNetworkAccessManager,
    QgsPointXY,
)
from qgis.PyQt.QtCore import QByteArray, QCoreApplication, QUrl
from qgis.PyQt.QtGui import QPixmap
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest

from panoramax.model.picture import Picture
from panoramax.model.sequence import Sequence
from panoramax.toolbelt.log_handler import PlgLogger


def parse_candidates(payload) -> list:
    """Extract (picture_id, position) pairs from a search response.

    Only what ranking needs is read, so an item with incomplete metadata does
    not discard the whole answer.
    """
    candidates = []
    for feature in (payload or {}).get("features") or []:
        try:
            lon, lat = feature["geometry"]["coordinates"][:2]
            candidates.append((feature["id"], QgsPointXY(lon, lat)))
        except (KeyError, TypeError, ValueError):
            continue
    return candidates


class ApiClient:
    def __init__(self, base_url=None):

        # toolbelt
        self.log = PlgLogger().log

        if not base_url:
            # set metacatalog as default url
            base_url = "https://explore.panoramax.fr"
        self.base_url = base_url

    def __get(self, url, params={}):
        url += "?" + "&".join(f"{key}={value}" for key, value in params.items())
        request = QNetworkRequest(QUrl(url))
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy,
        )
        request.setMaximumRedirectsAllowed(3)
        blocking_request = QgsBlockingNetworkRequest()
        try:
            blocking_request.get(request)
        except Exception as e:
            self.log(
                message=f"Exception during GET request to {url}: {str(e)}",
                log_level=Qgis.MessageLevel.Critical,
                push=False,
            )
            return

        reply = blocking_request.reply()
        return reply

    def get(self, endpoint, params={}):
        url = f"{self.base_url}/{endpoint}"
        self.log(
            message=f"GET request to {url} with params {params}",
            log_level=Qgis.MessageLevel.Info,
        )
        reply = self.__get(url, params)
        if reply.error() != QNetworkReply.NetworkError.NoError:
            raise Exception(
                f"API request error: {reply.errorString()}. \
                Please check the instance URL and your network connection."
            )
        result = reply.content().data().decode()
        if not result:
            raise Exception("Empty response from API")
        return json.loads(result)

    def get_picture(self, picture_id: str, collection_id: str):
        picture = self.get(
            "/".join(["api", "collections", collection_id, "items", picture_id])
        )
        if not picture:
            raise Exception("Empty response from API")
        return Picture(picture)

    def get_sequence(self, sequence_id: str):
        sequence = self.get(endpoint=f"api/collections/{sequence_id}")
        if not sequence:
            raise Exception("Empty response from API")
        return Sequence(sequence)

    def get_image_by_url(self, url):
        self.log(
            message=f"Downloading image from {url}",
            log_level=Qgis.MessageLevel.Info,
        )
        reply = self.__get(url)
        if reply.error() != QNetworkReply.NetworkError.NoError:
            raise Exception(
                f"API request error: {reply.errorString()}. \
                Please check the instance URL and your network connection."
            )
        data = reply.content()
        if not data:
            raise Exception("Empty response from API")
        pixmap = QPixmap()
        pixmap.loadFromData(QByteArray(data))
        return pixmap

    def search_picture(self, bbox: str):
        """Search for pictures in a given area.

        :param coordinates_transformer: coordinates transformer.
        :type coordinates_transformer: QgsCoordinateTransform

        :return: first picture found in the area.
        :rtype: Picture or None if no picture found
        :raises Exception: if the API request fails or if no picture is found.
        :raises ValueError: if bbox is not a valid bounding box.
        """
        pictures = self.search_pictures(bbox, limit=1)
        if not pictures:
            self.log(
                message=self.tr("No pictures found in the area"),
                log_level=Qgis.MessageLevel.Info,
                push=True,
            )
            return None
        return pictures[0]

    def search_pictures(self, bbox: str, limit: int = 1) -> list:
        """Search for pictures in a given area.

        Unlike :meth:`search_picture`, returns every match up to ``limit``
        instead of only the closest one: used to list candidate shots (e.g.
        for a second digitizing aim) rather than to open a single picture.

        :param bbox: bounding box, as a 'minx,miny,maxx,maxy' string
        :param limit: maximum number of pictures to return
        :return: pictures found in the area, closest first, may be empty
        :raises Exception: if the API request fails.
        :raises ValueError: if bbox is not a valid bounding box.
        """
        if not bbox:
            raise ValueError("Bounding box (bbox) must be provided")
        if not isinstance(bbox, str):
            raise ValueError(
                "Bounding box (bbox) must be a string in the format 'minx,miny,maxx,maxy'"
            )
        # Validate bbox format
        try:
            minx, miny, maxx, maxy = map(float, bbox.split(","))
        except ValueError:
            raise ValueError(
                "Bounding box (bbox) must be a string in the format 'minx,miny,maxx,maxy'"
            )

        # call picture search API
        search_endpoint = "api/search"
        search_params = {
            "bbox": bbox,
            "limit": limit,
        }
        pictures = self.get(endpoint=search_endpoint, params=search_params)
        features = (pictures or {}).get("features") or []
        return [Picture(feature) for feature in features]

    def request_picture(
        self, picture_id: str, collection_id: str, callback, cached=None
    ) -> None:
        """Fetch a picture and its image without blocking the interface.

        :param callback: called with (picture, pixmap), or (None, None) when the
            request failed
        :param cached: callable returning the pixmap already held for a URL
        """
        self._request_picture(
            f"{self.base_url}/api/collections/{collection_id}/items/{picture_id}",
            Picture,
            callback,
            cached,
        )

    def request_picture_by_id(self, picture_id: str, callback, cached=None) -> None:
        """Same as :meth:`request_picture` when the sequence is not known."""
        self._request_picture(
            f"{self.base_url}/api/search?ids={picture_id}",
            lambda found: Picture(found["features"][0]),
            callback,
            cached,
        )

    def _request_picture(self, url: str, read, callback, cached) -> None:
        def on_item(data) -> None:
            try:
                picture = read(json.loads(data))
            except (TypeError, ValueError, KeyError, AttributeError, IndexError):
                callback(None, None)
                return
            pixmap = cached(picture.get_url()) if cached else None
            if pixmap is not None:
                callback(picture, pixmap)
                return

            def on_image(image) -> None:
                pixmap = QPixmap()
                if image is None or not pixmap.loadFromData(QByteArray(image)):
                    callback(None, None)
                    return
                callback(picture, pixmap)

            self._request(picture.get_url(), on_image)

        self._request(url, on_item)

    def _request(self, url: str, done) -> None:
        """GET without blocking; ``done`` receives the bytes, or ``None``."""
        request = QNetworkRequest(QUrl(url))
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy,
        )
        reply = QgsNetworkAccessManager.instance().get(request)

        def on_finished() -> None:
            data = None
            if reply.error() == QNetworkReply.NetworkError.NoError:
                data = bytes(reply.readAll())
            reply.deleteLater()
            done(data)

        reply.finished.connect(on_finished)

    def request_candidates(self, bbox: str, limit: int, callback):
        """List the shots of an area without blocking the interface.

        :param bbox: bounding box, as a 'minx,miny,maxx,maxy' string
        :param limit: maximum number of pictures to return
        :param callback: called with a list of (picture_id, position) pairs,
            or with ``None`` when the request failed or was aborted
        :return: the pending network reply, which the caller may abort
        """
        url = f"{self.base_url}/api/search?bbox={bbox}&limit={limit}"
        request = QNetworkRequest(QUrl(url))
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy,
        )
        reply = QgsNetworkAccessManager.instance().get(request)
        reply.finished.connect(partial(self._on_candidates, reply, callback))
        return reply

    def _on_candidates(self, reply, callback) -> None:
        candidates = None
        if reply.error() == QNetworkReply.NetworkError.NoError:
            try:
                candidates = parse_candidates(json.loads(bytes(reply.readAll())))
            except (ValueError, AttributeError) as error:
                self.log(
                    message=f"Unreadable search response: {error}",
                    log_level=Qgis.MessageLevel.Warning,
                )
        reply.deleteLater()
        callback(candidates)

    def tr(self, message: str) -> str:
        """Get the translation for a string using Qt translation API.

        :param message: string to be translated.
        :type message: str

        :returns: Translated version of message.
        :rtype: str
        """
        return QCoreApplication.translate(self.__class__.__name__, message)
