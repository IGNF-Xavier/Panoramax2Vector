#! python3  # noqa: E265

"""Sending the corrections of a campaign to its instance, then reading them back.

The pictures are read just before sending and only what still differs is sent:
sending again after a failure makes no duplicate. Nothing but tags, pitch and
roll is ever written.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import partial

from qgis.core import QgsNetworkAccessManager
from qgis.PyQt.QtCore import QObject, QUrl, pyqtSignal
from qgis.PyQt.QtNetwork import QNetworkRequest

#: why nothing was sent
NOT_SIGNED_IN, UNREADABLE, NOT_YOURS = "not_signed_in", "unreadable", "not_yours"
#: the instance refuses the access: nothing more is tried
REFUSED = (401, 403)

#: requests not yet answered: collected while in flight, they take QGIS down
_in_flight: dict = {}


def send(verb: str, url: str, token: str, body, done) -> None:
    """One request which does not hold QGIS; ``done(status, answer)``."""
    request = QNetworkRequest(QUrl(url))
    request.setRawHeader(b"Content-Type", b"application/json")
    if token:
        request.setRawHeader(b"Authorization", ("Bearer " + token).encode())
    manager = QgsNetworkAccessManager.instance()
    if verb == "PATCH":
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        reply = manager.sendCustomRequest(request, b"PATCH", data)
    elif verb == "DELETE":
        reply = manager.deleteResource(request)
    else:
        reply = manager.get(request)

    key = object()

    def answered() -> None:
        _in_flight.pop(key, None)
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        try:
            answer = json.loads(bytes(reply.readAll()) or b"null")
        except ValueError:
            answer = None
        reply.deleteLater()
        done(status or 0, answer)

    _in_flight[key] = (request, reply, answered)
    reply.finished.connect(answered)


@dataclass
class Report:
    """What a publication did."""

    #: why nothing could be done, empty when it was tried
    problem: str = ""
    #: pictures which had something to change
    planned: int = 0
    #: their names, or identifiers, when the change is still not there
    missing: list = field(default_factory=list)
    #: what the instance answered to the first refused change
    error: str = ""
    #: pictures of other accounts, left as they are
    others: int = 0
    #: the pictures read back after sending
    pictures: list = field(default_factory=list)

    @property
    def done(self) -> int:
        return self.planned - len(self.missing)


class Publisher(QObject):
    """One publication at a time."""

    progress = pyqtSignal(int, int)  # sent, to send
    finished = pyqtSignal(object)  # a Report

    def __init__(self, instance: str, read, plan, parent=None, transport=send):
        """
        :param read: ``read(callback)`` gives the pictures as published now, to
            the callback, or None when they cannot be read
        :param plan: ``plan(pictures, account)`` the changes of that account
        """
        super().__init__(parent)
        self._instance = instance.rstrip("/")
        self._read = read
        self._plan = plan
        self._send = transport
        self._token = self._token_id = self._account = ""
        self._queue: list = []
        self._report = Report()

    def run(self, token: str, token_id: str = "") -> None:
        """Publish with an access token, which is deleted once done."""
        self._token, self._token_id = token, token_id
        self._report = Report()
        self._send(
            "GET", self._instance + "/api/users/me", token, None, self._signed_in
        )

    def _signed_in(self, status: int, answer) -> None:
        if status != 200 or not isinstance(answer, dict) or not answer.get("id"):
            self._end(NOT_SIGNED_IN)
            return
        self._account = str(answer["id"])
        self._read(self._planned)

    def _planned(self, pictures) -> None:
        if pictures is None:
            self._end(UNREADABLE)
            return
        changes = self._plan(pictures, self._account)
        self._report.others = len(self._plan(pictures, "")) - len(changes)
        if not changes and self._report.others:
            self._end(NOT_YOURS)
            return
        self._report.planned = len(changes)
        self._report.pictures = list(pictures)
        self._queue = list(changes)
        self._next()

    def _next(self) -> None:
        if not self._queue:
            self._read(self._checked)
            return
        change = self._queue.pop(0)
        url = (
            f"{self._instance}/api/collections/{change.collection_id}"
            f"/items/{change.picture_id}"
        )
        self._send("PATCH", url, self._token, change.body(), partial(self._sent))

    def _sent(self, status: int, answer) -> None:
        if status != 200:
            if not self._report.error:
                said = answer.get("message") if isinstance(answer, dict) else ""
                self._report.error = f"{status} {said or ''}".strip()
            if status in REFUSED:
                self._queue = []
        sent = self._report.planned - len(self._queue)
        self.progress.emit(sent, self._report.planned)
        self._next()

    def _checked(self, pictures) -> None:
        """What still differs once sent is what failed."""
        if pictures is None:
            self._end(UNREADABLE)
            return
        self._report.pictures = list(pictures)
        self._report.missing = [
            change.name or change.picture_id
            for change in self._plan(pictures, self._account)
        ]
        self._end()

    def _end(self, problem: str = "") -> None:
        self._report.problem = problem
        if self._token and self._token_id:  # nothing of the access stays behind
            self._send(
                "DELETE",
                f"{self._instance}/api/users/me/tokens/{self._token_id}",
                self._token,
                None,
                lambda *_: None,
            )
        self._token = self._token_id = ""
        self.finished.emit(self._report)
