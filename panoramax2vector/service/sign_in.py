#! python3  # noqa: E265

"""Signing in to a Panoramax instance, to know whose campaigns are one's own.

The password is typed in the web browser, on the instance, never in QGIS:

1. a token is asked of the instance, which belongs to nobody yet;
2. its claim page is opened in the browser, where the user signs in;
3. the instance is asked, with the token, who is signed in, until it can say;
4. the token is deleted: only the name and the number of the account are kept.

To publish corrections, the token is handed to the publication instead, which
deletes it once done. It is never written to disk.
"""

from __future__ import annotations

import json
from functools import partial

from qgis.core import QgsNetworkAccessManager
from qgis.PyQt.QtCore import QObject, QTimer, QUrl, pyqtSignal
from qgis.PyQt.QtNetwork import QNetworkRequest

#: how often the instance is asked who is signed in, and how many times
POLL_MS = 3000
POLLS = 100  # five minutes to type a password
#: requests not yet answered: collected while in flight, they take QGIS down
_in_flight: dict = {}


def send(verb: str, url: str, token: str, done) -> None:
    """One request which does not hold QGIS; ``done(status, answer)``."""
    request = QNetworkRequest(QUrl(url))
    request.setRawHeader(b"Content-Type", b"application/json")
    if token:
        request.setRawHeader(b"Authorization", ("Bearer " + token).encode())
    manager = QgsNetworkAccessManager.instance()
    if verb == "POST":
        reply = manager.post(request, b"{}")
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


class SignIn(QObject):
    """One sign-in at a time."""

    waiting = pyqtSignal(str)  # the page to open in the browser
    signed_in = pyqtSignal(str, str, str)  # account id, name, instance
    failed = pyqtSignal(str)  # "unreachable" or "too_long"
    #: token and its identifier, to publish with: whoever takes it deletes it
    granted = pyqtSignal(str, str, str)  # token, token id, instance

    def __init__(self, parent=None, transport=send) -> None:
        super().__init__(parent)
        self._send = transport
        self._turn = 0  # answers of an abandoned sign-in are ignored
        self._instance = self._token = self._token_id = ""
        self._polls = 0
        self._publishing = False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._poll)

    def start(self, instance: str, publishing: bool = False) -> None:
        """:param publishing: hand the token over, by :attr:`granted`"""
        self.cancel()
        self._publishing = publishing
        instance = instance.strip().rstrip("/")
        if not instance.startswith(("http://", "https://")):
            instance = "https://" + instance
        self._instance = instance
        self._send(
            "POST",
            instance + "/api/auth/tokens/generate?description=Panoramax2Vector",
            "",
            partial(self._generated, self._turn),
        )

    def cancel(self) -> None:
        self._turn += 1
        self._token = self._token_id = ""
        self.timer.stop()

    def _generated(self, turn: int, status: int, answer) -> None:
        if turn != self._turn:
            return
        claim = ""
        if status == 200 and isinstance(answer, dict):
            claim = next(
                (
                    link.get("href", "")
                    for link in answer.get("links") or []
                    if "claim" in (link.get("rel"), link.get("ref"))
                ),
                "",
            )
        if not claim or not answer.get("jwt_token"):
            self.failed.emit("unreachable")
            return
        self._token = answer["jwt_token"]
        self._token_id = str(answer.get("id") or "")
        self._polls = 0
        self.waiting.emit(claim)
        self.timer.start(POLL_MS)

    def _poll(self) -> None:
        self._polls += 1
        self._send(
            "GET",
            self._instance + "/api/users/me",
            self._token,
            partial(self._told, self._turn),
        )

    def _told(self, turn: int, status: int, answer) -> None:
        if turn != self._turn:
            return
        if status == 200 and isinstance(answer, dict) and answer.get("id"):
            if self._publishing:
                token, token_id = self._token, self._token_id
                self.cancel()
                self.granted.emit(token, token_id, self._instance)
                return
            if self._token_id:  # nothing of the access stays behind
                self._send(
                    "DELETE",
                    self._instance + "/api/users/me/tokens/" + self._token_id,
                    self._token,
                    lambda *_: None,
                )
            self.cancel()
            self.signed_in.emit(
                str(answer["id"]), str(answer.get("name") or ""), self._instance
            )
        elif self._polls >= POLLS:
            self.cancel()
            self.failed.emit("too_long")
        else:  # not signed in yet
            self.timer.start(POLL_MS)
