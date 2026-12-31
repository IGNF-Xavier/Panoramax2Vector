import json
import math
from functools import partial
from urllib.parse import quote

from qgis.core import (
    Qgis,
    QgsBlockingNetworkRequest,
    QgsNetworkAccessManager,
    QgsPointXY,
)
from qgis.PyQt.QtCore import QByteArray, QCoreApplication, QUrl
from qgis.PyQt.QtGui import QPixmap
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest

from panoramax2vector.logic.nearby import newest
from panoramax2vector.model.picture import Picture
from panoramax2vector.model.sequence import Sequence
from panoramax2vector.toolbelt.log_handler import PlgLogger

#: pictures of a sequence asked at once, and pages read at most
ITEMS_PER_PAGE = 1000
MAX_PAGES = 100


def _in_sequence(pictures) -> list:
    """Pictures in the order of their sequence, as sent when they say none."""
    found = list(pictures)
    if all(isinstance(p.rank_in_sequence, int) for p in found):
        found.sort(key=lambda p: p.rank_in_sequence)
    return found


#: how far from a place the shots which see it are looked for, in meters
SEEING_DISTANCE_M = "3-30"


class Candidates(list):
    """(picture_id, position) pairs, with the campaign of each picture."""

    def __init__(self, pairs=()) -> None:
        super().__init__(pairs)
        #: picture_id -> (day, author, camera model)
        self.campaigns = {}
        #: picture_id -> (heading, horizontal field of view), in degrees
        self.views = {}

    def joined(self, others) -> "Candidates":
        """These, and those of ``others`` which are not among them."""
        known = {picture_id for picture_id, _origin in self}
        added = [pair for pair in others if pair[0] not in known]
        together = Candidates([*self, *added])
        for part in (others, self):
            together.campaigns.update(getattr(part, "campaigns", {}))
            together.views.update(getattr(part, "views", {}))
        return together


def _campaign(feature: dict) -> tuple:
    properties = feature.get("properties") or {}
    camera = (properties.get("pers:interior_orientation") or {}).get("camera_model")
    return (
        str(properties.get("datetime") or "")[:10],
        str(properties.get("geovisio:producer") or ""),
        str(camera or (properties.get("exif") or {}).get("Exif.Image.Model") or ""),
    )


def _view(feature: dict) -> tuple | None:
    properties = feature.get("properties") or {}
    orientation = properties.get("pers:interior_orientation") or {}
    try:
        return (
            float(properties["view:azimuth"]),
            float(orientation["field_of_view"]),
        )
    except (KeyError, TypeError, ValueError):
        return None


def parse_candidates(payload) -> list:
    """Extract (picture_id, position) pairs from a search response.

    Only what ranking needs is read, so an item with incomplete metadata does
    not discard the whole answer.
    """
    candidates = Candidates()
    for feature in (payload or {}).get("features") or []:
        try:
            lon, lat = feature["geometry"]["coordinates"][:2]
            candidates.append((feature["id"], QgsPointXY(lon, lat)))
            candidates.campaigns[feature["id"]] = _campaign(feature)
            view = _view(feature)
            if view:
                candidates.views[feature["id"]] = view
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return candidates


class ApiClient:
    #: requests sent and not yet answered. Nothing else holds them: left to the
    #: garbage collector while in flight, they take QGIS down with them.
    _in_flight: dict = {}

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
                f"API request error: {reply.errorString()}. "
                "Please check the instance URL and your network connection."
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
                f"API request error: {reply.errorString()}. "
                "Please check the instance URL and your network connection."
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
        pictures = self.search_pictures(bbox, limit=30)
        if not pictures:
            self.log(
                message=self.tr("No pictures found in the area"),
                log_level=Qgis.MessageLevel.Info,
                push=True,
            )
            return None
        # several campaigns may cover the spot: the latest one by default
        west, south, east, north = map(float, bbox.split(","))
        middle = QgsPointXY((west + east) / 2, (south + north) / 2)
        return newest(pictures, middle)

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
                picture.settle_field(pixmap.width(), pixmap.height())
                callback(picture, pixmap)
                return

            def on_image(image) -> None:
                pixmap = QPixmap()
                if image is None or not pixmap.loadFromData(QByteArray(image)):
                    callback(None, None)
                    return
                picture.settle_field(pixmap.width(), pixmap.height())
                callback(picture, pixmap)

            self._request(picture.get_url(), on_image)

        self._request(url, on_item)

    def _send(self, url: str, answered, fresh: bool = False):
        """GET without blocking, holding the request until it is answered.

        :param answered: called with the reply, finished
        :param fresh: from the server, never from the cache
        :return: the reply, which the caller may abort
        """
        request = QNetworkRequest(QUrl(url))
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy,
        )
        if fresh:  # the instance says "public" without saying for how long
            request.setAttribute(
                QNetworkRequest.Attribute.CacheLoadControlAttribute,
                QNetworkRequest.CacheLoadControl.AlwaysNetwork,
            )
        reply = QgsNetworkAccessManager.instance().get(request)
        token = object()

        def on_finished() -> None:
            try:
                answered(reply)
            finally:
                reply.deleteLater()
                self._in_flight.pop(token, None)

        self._in_flight[token] = (request, reply, on_finished)
        reply.finished.connect(on_finished)
        return reply

    def _request(self, url: str, done) -> None:
        """GET without blocking; ``done`` receives the bytes, or ``None``."""

        def answered(reply) -> None:
            data = None
            if reply.error() == QNetworkReply.NetworkError.NoError:
                data = bytes(reply.readAll())
            done(data)

        self._send(url, answered)

    def request_candidates(self, bbox: str, limit: int, callback):
        """List the shots of an area without blocking the interface.

        :param bbox: bounding box, as a 'minx,miny,maxx,maxy' string
        :param limit: maximum number of pictures to return
        :param callback: called with a list of (picture_id, position) pairs,
            or with ``None`` when the request failed or was aborted
        :return: the pending network reply, which the caller may abort
        """
        url = f"{self.base_url}/api/search?bbox={bbox}&limit={limit}"
        return self._send(url, partial(self._on_candidates, callback=callback))

    def request_seeing(self, point, callback):
        """List the shots which look at a place, without blocking the interface.

        The instance leaves aside flat pictures turned elsewhere.

        :param callback: called as for :meth:`request_candidates`
        """
        url = (
            f"{self.base_url}/api/search?place_position={point.x():.7f},"
            f"{point.y():.7f}&place_distance={SEEING_DISTANCE_M}&limit=200"
        )
        return self._send(url, partial(self._on_candidates, callback=callback))

    def request_crossings(self, sequence_id: str, callback):
        """The pictures of a sequence where a pedestrian crossing is annotated.

        :param callback: called with a list of :class:`Picture`, or with
            ``None`` when the request failed
        """
        wanted = quote("\"semantics.osm|highway\"='crossing'")
        url = (
            f"{self.base_url}/api/search?collections={sequence_id}"
            f"&filter={wanted}&limit=200"
        )
        return self._send(url, partial(self._on_nearby, callback=callback))

    def request_newest(self, bbox: str, callback):
        """The picture to open in an area, without blocking the interface.

        :param bbox: bounding box, as a 'minx,miny,maxx,maxy' string
        :param callback: called with (picture, answered): the latest picture
            of the area, ``None`` when there is none, and whether the server
            did answer
        """

        def done(pictures) -> None:
            if not pictures:
                callback(None, pictures is not None)
                return
            # several campaigns may cover the spot: the latest one by default
            west, south, east, north = map(float, bbox.split(","))
            middle = QgsPointXY((west + east) / 2, (south + north) / 2)
            callback(newest(pictures, middle), True)

        url = f"{self.base_url}/api/search?bbox={bbox}&limit=30"
        return self._send(url, partial(self._on_nearby, callback=done))

    def request_sequence(self, sequence_id: str, callback) -> None:
        """Fetch a sequence without blocking; ``None`` when it failed."""

        def done(data) -> None:
            try:
                sequence = Sequence(json.loads(data))
            except (TypeError, ValueError, KeyError, AttributeError):
                sequence = None
            callback(sequence)

        self._request(f"{self.base_url}/api/collections/{sequence_id}", done)

    def request_collections(self, account_id: str, callback) -> None:
        """The sequences of an account, without blocking.

        :param callback: called with [(identifier, first day, last day)], days
            as ``YYYY-MM-DD``, or with ``None`` when a page could not be had
        """
        url = f"{self.base_url}/api/users/{quote(account_id)}/collection?limit=200"
        self._request_collections(url, [], 1, callback)

    def _request_collections(self, url: str, found: list, page: int, callback) -> None:
        def answered(reply) -> None:
            if reply.error() != QNetworkReply.NetworkError.NoError:
                callback(None)
                return
            try:
                links = json.loads(bytes(reply.readAll()))["links"]
                following = ""
                for link in links:
                    if link.get("rel") == "next":
                        following = link["href"]
                    elif link.get("rel") == "child":
                        days = link["extent"]["temporal"]["interval"][0]
                        found.append((link["id"], str(days[0])[:10], str(days[1])[:10]))
            except (TypeError, ValueError, KeyError, IndexError, AttributeError):
                callback(None)
                return
            if not following:
                callback(found)
                return
            link = reply.url().resolved(QUrl(following))
            hosts = {QUrl(self.base_url).host(), reply.url().host()}
            if page >= MAX_PAGES or link.host() not in hosts:
                callback(None)
                return
            encoded = bytes(link.toEncoded()).decode()
            self._request_collections(encoded, found, page + 1, callback)

        self._send(url, answered, fresh=True)

    def request_items(self, sequence_id: str, callback, fresh: bool = False) -> None:
        """All the pictures of a sequence, page after page, without blocking.

        :param callback: called with a list of :class:`Picture` in the order of
            the sequence, or with ``None`` when a page could not be had: part of
            a route would pass for all of it
        """
        url = (
            f"{self.base_url}/api/collections/{sequence_id}/items"
            f"?limit={ITEMS_PER_PAGE}"
        )
        self._request_page(url, {}, 1, callback, fresh)

    def _request_page(
        self, url: str, found: dict, page: int, callback, fresh: bool = False
    ) -> None:
        def answered(reply) -> None:
            if reply.error() != QNetworkReply.NetworkError.NoError:
                callback(None)
                return
            try:
                content = json.loads(bytes(reply.readAll()))
                items = content["features"]
                following = next(
                    (
                        link["href"]
                        for link in content.get("links") or []
                        if link.get("rel") == "next"
                    ),
                    "",
                )
            except (TypeError, ValueError, KeyError, AttributeError):
                callback(None)
                return
            for item in items:
                try:
                    picture = Picture(item)
                except (TypeError, ValueError, KeyError, AttributeError):
                    continue  # one picture without a place cuts nothing
                found[picture.id] = picture
            if not following or not items:
                callback(_in_sequence(found.values()))
                return
            link = reply.url().resolved(QUrl(following))
            # only the server which was asked, or which answered for it
            hosts = {QUrl(self.base_url).host(), reply.url().host()}
            if page >= MAX_PAGES or link.host() not in hosts:
                callback(None)
                return
            encoded = bytes(link.toEncoded()).decode()
            self._request_page(encoded, found, page + 1, callback, fresh)

        self._send(url, answered, fresh)

    def request_image(self, url: str, callback) -> None:
        """Fetch an image without blocking; ``None`` when it failed."""

        def done(data) -> None:
            pixmap = QPixmap()
            if data is None or not pixmap.loadFromData(QByteArray(data)):
                pixmap = None
            callback(pixmap)

        self._request(url, done)

    def request_nearby(self, point, radius: float, callback):
        """The pictures around a point, without blocking the interface.

        :param callback: called with a list of :class:`Picture`, or with
            ``None`` when the request failed
        """
        north = radius / 111320.0
        east = north / max(0.1, math.cos(math.radians(point.y())))
        bbox = (
            f"{point.x() - east:.7f},{point.y() - north:.7f},"
            f"{point.x() + east:.7f},{point.y() + north:.7f}"
        )
        url = f"{self.base_url}/api/search?bbox={bbox}&limit=200"
        return self._send(url, partial(self._on_nearby, callback=callback))

    def _on_nearby(self, reply, callback) -> None:
        pictures = None
        if reply.error() == QNetworkReply.NetworkError.NoError:
            try:
                content = json.loads(bytes(reply.readAll()))
                pictures = [Picture(item) for item in content.get("features", [])]
            except (ValueError, AttributeError, KeyError, TypeError) as error:
                self.log(
                    message=f"Unreadable search response: {error}",
                    log_level=Qgis.MessageLevel.Warning,
                )
        reply.deleteLater()
        callback(pictures)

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
