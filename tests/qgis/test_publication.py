"""Publishing corrections, against a fake instance on this computer."""

import json
import threading
import time
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from qgis.PyQt.QtWidgets import QApplication
from qgis.testing import start_app

from panoramax2vector.logic import (
    calibration_tags,
    kept_tags,
    position_fix,
    publication,
    publication_values,
    shift_math,
)
from panoramax2vector.logic.calibration import CalibrationContext
from panoramax2vector.logic.publication import Shot, Values
from panoramax2vector.model.picture import Picture
from panoramax2vector.service.publisher import (
    NOT_SIGNED_IN,
    NOT_YOURS,
    Publisher,
    send,
)
from panoramax2vector.service.sign_in import SignIn

start_app()

ME, OTHER = "account-me", "account-other"
TOKEN = "test-token"
FIRST = "00000000-0000-4000-8000-000000000001"
HEIGHT = {"v": 1, "m": 0.9, "statut": "saisie", "methode": "saisie"}


def tag(key: str, content: dict) -> dict:
    return {"key": key, "value": json.dumps(content)}


class Instance:
    """Pictures and the few routes a publication uses, as the server answers."""

    def __init__(self) -> None:
        self.pictures: dict = {}
        self.patched: list = []
        self.deleted_tokens: list = []
        self.failing: set = set()  # pictures whose change is refused once
        self.lock = threading.Lock()

    def add(self, name: str, owner: str = ME, *semantics) -> None:
        self.pictures[name] = {
            "owner": owner,
            "semantics": list(semantics),
            "pitch": 0.0,
            "roll": 0.0,
        }

    def patch(self, name: str, body: dict) -> tuple:
        if name in self.failing:
            self.failing.discard(name)
            return 500, {"message": "try again"}
        picture = self.pictures[name]
        unknown = set(body) - {"semantics", "pitch", "roll"}
        assert not unknown, unknown  # nothing else is ever written
        said = [dict(one) for one in picture["semantics"]]
        changes = body.get("semantics") or []
        for one in changes:  # deletions first, as the server applies them
            if one["action"] == "delete":
                said = [
                    s
                    for s in said
                    if (s["key"], s["value"]) != (one["key"], one["value"])
                ]
        for one in changes:
            if one["action"] == "add":
                added = {"key": one["key"], "value": one["value"]}
                if added in said:
                    return 400, {"message": "duplicates"}
                said.append(added)
        picture["semantics"] = said
        for angle in ("pitch", "roll"):
            picture[angle] = body.get(angle, picture[angle])
        self.patched.append(name)
        return 200, {}

    def shots(self, **extras) -> list:
        """What reading the instance gives."""
        found = []
        for index, (name, picture) in enumerate(self.pictures.items()):
            found.append(
                Shot(
                    name,
                    "sequence",
                    picture["owner"],
                    [dict(one) for one in picture["semantics"]],
                    lon=2.0,
                    lat=48.0 + index * 0.0001,
                    time=1000.0 + index * 5,
                    name=f"{name}.jpg",
                    pitch=picture["pitch"],
                    roll=picture["roll"],
                    **extras,
                )
            )
        return found


def serve(instance: Instance) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def answer(self, status: int, content) -> None:
            data = json.dumps(content).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def signed_in(self) -> bool:
            if self.headers.get("Authorization") == "Bearer " + TOKEN:
                return True
            self.answer(401, {"message": "no token"})
            return False

        def do_GET(self) -> None:
            if self.signed_in():
                self.answer(200, {"id": ME, "name": "me"})

        def do_PATCH(self) -> None:
            length = int(self.headers["Content-Length"])
            body = json.loads(self.rfile.read(length))
            if not self.signed_in():
                return
            with instance.lock:
                parts = self.path.split("/")
                assert parts[1:4] == ["api", "collections", "sequence"], self.path
                self.answer(*instance.patch(parts[5], body))

        def do_DELETE(self) -> None:
            instance.deleted_tokens.append(self.path.rsplit("/", 1)[-1])
            self.answer(200, {})

        def log_message(self, *_args) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def pump(until, seconds: float = 30.0) -> None:
    end = time.time() + seconds
    while time.time() < end and not until():
        QApplication.processEvents()
        time.sleep(0.01)


class TestPublishing(unittest.TestCase):
    def setUp(self) -> None:
        self.instance = Instance()
        server = serve(self.instance)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}"

    def publish(self, values: Values, token: str = TOKEN, **extras):
        def read(callback) -> None:
            callback(self.instance.shots(**extras))

        def plan(shots, account) -> list:
            return publication.plan(shots, values, account)

        publisher = Publisher(self.url, read, plan, transport=send)
        reports: list = []
        publisher.finished.connect(reports.append)
        publisher.run(token, "token-id")
        pump(lambda: reports)
        pump(lambda: self.instance.deleted_tokens, 5.0)
        return reports[0]

    def said(self, name: str) -> list:
        return [
            (one["key"], json.loads(one["value"]))
            for one in self.instance.pictures[name]["semantics"]
        ]

    def test_only_my_pictures_and_the_keys_set_here(self) -> None:
        old = tag("camera:height", {"v": 1, "m": 1.4, "statut": "saisie"})
        kept = tag("camera:video", {"v": 1})
        self.instance.add("a", ME, old, kept)
        self.instance.add("b", OTHER, old)
        report = self.publish(Values(height=HEIGHT))
        self.assertEqual(
            (report.problem, report.planned, report.done, report.others),
            ("", 1, 1, 1),
        )
        self.assertEqual(
            self.said("a"), [("camera:video", {"v": 1}), ("camera:height", HEIGHT)]
        )
        self.assertEqual(self.said("b"), [("camera:height", json.loads(old["value"]))])
        self.assertEqual(self.instance.deleted_tokens, ["token-id"])

    def test_a_failed_picture_is_named_and_sent_again_alone(self) -> None:
        self.instance.add("a")
        self.instance.add("b")
        self.instance.failing = {"b"}
        report = self.publish(Values(height=HEIGHT))
        self.assertEqual((report.missing, report.error), (["b.jpg"], "500 try again"))
        self.instance.patched.clear()
        report = self.publish(Values(height=HEIGHT))
        self.assertEqual((self.instance.patched, report.missing), (["b"], []))
        self.assertEqual(len(self.said("a")), 1)  # no duplicate
        self.instance.patched.clear()
        self.assertEqual(self.publish(Values(height=HEIGHT)).planned, 0)
        self.assertEqual(self.instance.patched, [])

    def test_a_wrong_token_writes_nothing(self) -> None:
        self.instance.add("a")
        report = self.publish(Values(height=HEIGHT), token="other")
        self.assertEqual(report.problem, NOT_SIGNED_IN)
        self.assertEqual(self.instance.patched, [])

    def test_pictures_of_somebody_else(self) -> None:
        self.instance.add("a", OTHER)
        self.assertEqual(self.publish(Values(height=HEIGHT)).problem, NOT_YOURS)
        self.assertEqual(self.instance.patched, [])

    def test_a_measured_tilt_sets_the_tag_and_the_angles(self) -> None:
        self.instance.add("a")
        report = self.publish(Values(), tilt=(3.2, -1.5, "image"))
        self.assertEqual(report.missing, [])
        picture = self.instance.pictures["a"]
        self.assertEqual((picture["pitch"], picture["roll"]), (3.2, -1.5))
        self.assertEqual(
            self.said("a"),
            [
                (
                    "camera:attitude",
                    {
                        "v": 1,
                        "tangage": 3.2,
                        "roulis": -1.5,
                        "source": "image",
                        "incertitude": 0.5,
                    },
                )
            ],
        )

    def test_a_lens_replaces_the_other_kind(self) -> None:
        self.instance.add("a", ME, tag("camera:warp", {"type": "polynomial"}))
        model = {"name": "test", "projection_type": "perspective"}
        self.publish(Values(), lens=("camera:distortion", model))
        self.assertEqual(self.said("a"), [("camera:distortion", model)])


class TestAccess(unittest.TestCase):
    def test_to_publish_the_token_is_handed_over_not_deleted(self) -> None:
        asked = []

        def transport(verb: str, url: str, token: str, done) -> None:
            asked.append(verb)
            claim = [{"rel": "claim", "href": "http://claim"}]
            done(
                200,
                (
                    {"jwt_token": TOKEN, "id": "token-id", "links": claim}
                    if verb == "POST"
                    else {"id": ME}
                ),
            )

        sign_in = SignIn(transport=transport)
        granted, signed = [], []
        sign_in.granted.connect(lambda *args: granted.append(args))
        sign_in.signed_in.connect(lambda *args: signed.append(args))
        sign_in.start("http://instance", publishing=True)
        sign_in._poll()
        self.assertEqual(granted, [(TOKEN, "token-id", "http://instance")])
        self.assertEqual((asked, signed), (["POST", "GET"], []))


class TestCampaignValues(unittest.TestCase):
    """From what the extension holds of a campaign to the tags."""

    def picture(self, *semantics, **properties) -> Picture:
        return Picture(
            {
                "id": FIRST,
                "collection": "sequence",
                "geometry": {"coordinates": [2.0, 48.0]},
                "providers": [{"id": ME, "roles": ["producer"]}],
                "properties": {
                    "semantics": list(semantics),
                    "datetime": "2026-12-07T11:16:04Z",
                    "original_file:name": "img_000001.jpg",
                    "pers:pitch": 2.0,
                    "pers:roll": 0.0,
                    "pers:interior_orientation": {
                        "sensor_array_dimensions": [1920, 1080]
                    },
                    **properties,
                },
            }
        )

    def test_a_picture_as_read(self) -> None:
        shot = publication_values.shot_of(self.picture())
        self.assertEqual(
            (shot.owner, shot.collection_id, shot.name, shot.pitch, shot.lat),
            (ME, "sequence", "img_000001.jpg", 2.0, 48.0),
        )
        self.assertEqual((shot.time, shot.tilt, shot.lens), (1796642164.0, None, None))

    def test_the_height_as_the_contract_writes_it(self) -> None:
        known = CalibrationContext(
            offset=0.884,
            method="calibrated",
            measures=3,
            spread=0.0213,
            kind="objet_connu",
        )
        content = publication_values.height_of(known)
        self.assertEqual(
            content,
            {
                "v": 1,
                "m": 0.88,
                "methode": "objet_connu",
                "statut": "etalonnee",
                "mesures": 3,
                "ecart": 0.02,
            },
        )
        typed = publication_values.height_of(CalibrationContext(offset=1.2))
        self.assertEqual((typed["methode"], typed["statut"]), ("saisie", "saisie"))
        for one in (content, typed):
            read = calibration_tags.read({"semantics": [tag("camera:height", one)]})
            self.assertFalse(read.problems)

    def test_a_lens_chosen_here_without_its_local_name(self) -> None:
        model = {
            "cle": "mine",
            "name": "Mine",
            "projection_type": "perspective",
            "width": 1920,
            "height": 1080,
            "focal": 0.7,
            "k1": 0.0,
            "k2": 0.0,
        }
        picture = self.picture()
        key, sent = publication_values.lens_tag(picture, json.dumps(model))
        self.assertEqual(
            (key, sent.get("cle"), sent["focal"]), ("camera:distortion", None, 0.7)
        )
        self.assertIsNone(publication_values.lens_tag(picture, ""))
        self.assertIsNone(publication_values.lens_tag(picture, "null"))
        # the same optics already published, under another name: left alone
        said = tag("camera:distortion", {**sent, "name": "Other", "make": "x"})
        shot = publication_values.shot_of(self.picture(said), lens=(key, sent))
        self.assertEqual(publication.plan([shot], Values(), ME), [])

    def test_nothing_fixed_here_leaves_the_position_tags(self) -> None:
        values = publication_values.values_of(None, [], {})
        self.assertEqual((values.height, values.landmarks), (None, None))

    def test_a_removed_tag_is_not_brought_back(self) -> None:
        stored = kept_tags.merged(
            "", {FIRST: [["camera:warp", "{}"], ["camera:height", "{}"]]}
        )
        left = kept_tags.forgotten(stored, {FIRST: {"camera:warp"}})
        self.assertEqual(kept_tags.loads(left), {FIRST: [["camera:height", "{}"]]})


class TestPositionFix(unittest.TestCase):
    """What a position fix publishes, without a server."""

    def shot(self, name: str, north: float, at: float, *semantics, **said) -> Shot:
        return Shot(
            name,
            "sequence",
            ME,
            list(semantics),
            2.0,
            48.0 + north / 111195.0,
            at,
            name=f"{name}.jpg",
            **said,
        )

    def marks(self, *easts) -> list:
        found = []
        for index, east in enumerate(easts):
            true = shift_math.moved((2.0, 48.0 + index * 80 / 111195.0), (east, 0.0))
            found.append(
                shift_math.Landmark(
                    2.0,
                    48.0 + index * 80 / 111195.0,
                    east,
                    0.0,
                    picture_id=FIRST if index == 0 else f"other-{index}",
                    time=1000.0 + index * 100,
                    reference="ortho",
                    id=f"r{index + 1}",
                    computed=(2.0, 48.0 + index * 80 / 111195.0),
                    true=true,
                )
            )
        return found

    def keys(self, change) -> dict:
        return {
            one["key"]: json.loads(one["value"])
            for one in change.semantics
            if one["action"] == "add"
        }

    def test_the_tags_are_those_the_other_extension_reads(self) -> None:
        shot = self.shot(
            FIRST,
            0.0,
            1000.0,
            tag("position:accuracy", {"v": 1, "h_m": 3.0, "origine": "gps", "dop": 1}),
        )
        values = Values(landmarks=self.marks(1.0, 1.0, 1.0))
        (change,) = publication.plan([shot], values, ME)
        read = calibration_tags.read(
            {
                "semantics": [
                    {"key": one["key"], "value": one["value"]}
                    for one in change.semantics
                    if one["action"] == "add"
                ]
            }
        )
        self.assertFalse(read.problems)
        self.assertEqual((read.shift.east, read.shift.origin), (1.0, "repere"))
        self.assertEqual(read.accuracy.meters, 0.5)
        self.assertEqual(read.accuracy.origin, "recalage")
        self.assertEqual(read.accuracy.dop, 1.0)
        self.assertTrue(read.landmarks)
        self.assertEqual(read.landmarks[0].picture, FIRST)

    def test_a_fix_read_from_its_tags_changes_nothing(self) -> None:
        """The other extension writes the time of a landmark to the second, the
        coordinates to about a centimeter: republishing must not rewrite that."""
        shots = [
            self.shot(f"00000000-0000-4000-8000-00000000000{n}", north, at)
            for n, north, at in ((1, 0.0, 1000.4), (2, 40.0, 1050.3), (3, 80.0, 1100.7))
        ]
        values = Values(landmarks=self.marks(1.0, 3.0, 2.0))
        for mark, shot in zip(values.landmarks, shots):
            values.landmarks[values.landmarks.index(mark)] = replace(
                mark, picture_id=shot.picture_id, time=shot.time
            )
        for change in publication.plan(shots, values, ME):
            (shot,) = [s for s in shots if s.picture_id == change.picture_id]
            shot.semantics = [
                {"key": one["key"], "value": one["value"]} for one in change.semantics
            ]
        pictures = [
            Picture(
                {
                    "id": shot.picture_id,
                    "collection": "sequence",
                    "geometry": {"coordinates": [shot.lon, shot.lat]},
                    "providers": [{"id": ME, "roles": ["producer"]}],
                    "properties": {
                        "semantics": shot.semantics,
                        "datetime": datetime.fromtimestamp(
                            shot.time, timezone.utc
                        ).isoformat(),
                    },
                }
            )
            for shot in shots
        ]
        read = position_fix.published(pictures)
        self.assertEqual(
            sorted((mark.picture_id, round(mark.time, 1)) for mark in read),
            sorted((shot.picture_id, shot.time) for shot in shots),
        )
        self.assertEqual(publication.plan(shots, Values(landmarks=read), ME), [])

    def test_published_again_nothing_changes(self) -> None:
        shot = self.shot(FIRST, 0.0, 1000.0)
        values = Values(landmarks=self.marks(1.0, 1.0, 1.0))
        (change,) = publication.plan([shot], values, ME)
        shot.semantics = [
            {"key": one["key"], "value": one["value"]} for one in change.semantics
        ]
        self.assertEqual(publication.plan([shot], values, ME), [])

    def test_out_of_reach_loses_its_shift(self) -> None:
        shot = self.shot(
            "far",
            5000.0,
            5000.0,
            tag("position:shift", {"v": 1, "e": 2, "n": 0}),
            tag("position:accuracy", {"v": 1, "h_m": 0.5, "origine": "recalage"}),
        )
        values = Values(landmarks=self.marks(1.0, 1.0, 1.0))
        (change,) = publication.plan([shot], values, ME)
        self.assertEqual(
            change.keys(),
            {"position:shift": "removed", "position:accuracy": "removed"},
        )

    def test_a_campaign_not_fixed_here_keeps_its_tags(self) -> None:
        shot = self.shot("a", 0.0, 1000.0, tag("position:shift", {"v": 1, "e": 2}))
        self.assertEqual(publication.plan([shot], Values(), ME), [])

    def test_a_milestone_accepted_then_taken_back(self) -> None:
        shot = self.shot(FIRST, 0.0, 1000.0)
        (change,) = publication.plan([shot], Values(passes={FIRST: True}), ME)
        content = self.keys(change)["position:skipped"]
        self.assertEqual(content["picture"], FIRST)
        shot.semantics = [tag("position:skipped", content)]
        self.assertEqual(publication.plan([shot], Values(passes={FIRST: True}), ME), [])
        (change,) = publication.plan([shot], Values(passes={FIRST: False}), ME)
        self.assertEqual(change.keys(), {"position:skipped": "removed"})


if __name__ == "__main__":
    unittest.main()
