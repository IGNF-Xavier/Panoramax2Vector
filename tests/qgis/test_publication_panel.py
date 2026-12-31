"""The publication section of the campaign tab, over an instance in memory."""

import json
import unittest

from panoramax2vector.logic.calibration import context_from_picture
from panoramax2vector.logic.campaigns import (
    campaign_code,
    read_campaign,
    write_campaign,
)
from panoramax2vector.model.picture import Picture
from tests.qgis import test_campaign_tables
from tests.qgis.test_campaign_tab import only_own

ME = "account-me"


def tag(key: str, content: dict) -> dict:
    return {"key": key, "value": json.dumps(content, separators=(",", ":"))}


class Instance:
    """Two sequences of one campaign, and the changes they accept."""

    def __init__(self) -> None:
        old = tag("camera:height", {"v": 1, "m": 1.35, "statut": "saisie"})
        self.items = {
            name: self.item(name, sequence, owner, old)
            for name, sequence, owner in (
                ("one", "sequence", ME),
                ("two", "sequence", ME),
                ("three", "other-sequence", ME),
                ("theirs", "sequence", "account-other"),
            )
        }
        self.failing: set = set()
        self.patched: list = []
        self.asked: list = []

    @staticmethod
    def item(name: str, sequence: str, owner: str, *semantics) -> dict:
        return {
            "id": name,
            "collection": sequence,
            "geometry": {"type": "Point", "coordinates": [2.0, 48.0]},
            "providers": [{"id": owner, "roles": ["producer"]}],
            "links": [],
            "properties": {
                "view:azimuth": 0.0,
                "datetime": "2026-12-07T09:15:00+00:00",
                "geovisio:producer": "somebody",
                "original_file:name": name + ".jpg",
                "pers:interior_orientation": {
                    "field_of_view": 360,
                    "camera_model": "Max",
                },
                "semantics": list(semantics),
            },
        }

    def picture(self, name: str) -> Picture:
        return Picture(json.loads(json.dumps(self.items[name])))

    # the client of the extension

    def request_collections(self, account: str, callback) -> None:
        self.asked.append(account)
        callback(
            [
                ("sequence", "2026-12-07", "2026-12-07"),
                ("other-sequence", "2026-12-07", "2026-12-07"),
                ("another-day", "2026-11-02", "2026-11-02"),
            ]
        )

    def request_items(self, sequence: str, callback, fresh: bool = False) -> None:
        self.asked.append(sequence)
        callback(
            [
                self.picture(name)
                for name, item in self.items.items()
                if item["collection"] == sequence
            ]
        )

    def request_seeing(self, *_args) -> None:
        pass

    def request_candidates(self, *_args) -> None:
        pass

    # what is sent

    def send(self, verb: str, url: str, _token: str, body, done) -> None:
        if verb == "GET":
            done(200, {"id": ME})
            return
        if verb == "DELETE":
            done(200, {})
            return
        name = url.rsplit("/", 1)[-1]
        if name in self.failing:
            self.failing.discard(name)
            done(500, {"message": "try again"})
            return
        properties = self.items[name]["properties"]
        said = properties["semantics"]
        for one in body.get("semantics", []):
            pair = {"key": one["key"], "value": one["value"]}
            if one["action"] == "delete":
                said = [other for other in said if other != pair]
            else:
                said = said + [pair]
        properties["semantics"] = said
        self.patched.append(name)
        done(200, {})


@only_own
class TestPublicationPanel(test_campaign_tables.TestPanel):
    def setUp(self) -> None:
        super().setUp()
        self.instance = Instance()
        client = self.instance
        client.base_url = "https://example.invalid"
        self.controller.map_tool.api_client = client
        self.controller.map_tool.current_picture = self.instance.picture("one")
        self.flow = self.controller.publication
        self.flow.transport = self.instance.send
        self.flow.sign_in.start = lambda instance, publishing=False: (
            self.flow.sign_in.granted.emit("test-token", "id", instance)
        )
        self.box = self.panel.campaign.publication
        context = context_from_picture(self.controller.current_picture)
        self.code = campaign_code(context)
        write_campaign(
            self.path,
            {
                "campagne": self.code,
                "hauteur_camera_m": 0.9,
                "hauteur_origine": "saisie",
            },
        )
        self.panel.cbo_layer.setLayer(self.layer)

    def height(self, name: str) -> list:
        return [
            json.loads(one["value"])["m"]
            for one in self.instance.items[name]["properties"]["semantics"]
            if one["key"] == "camera:height"
        ]

    def test_looking_writes_nothing_and_counts_the_whole_campaign(self) -> None:
        self.box.btn_preview.click()
        self.assertEqual(self.instance.patched, [])
        self.assertEqual(
            self.instance.asked, [ME, "sequence", "other-sequence"]
        )  # not the sequence of another day
        self.assertIn("4", self.box.lbl_who.text())
        self.assertIn("3", self.box.btn_publish.text())
        self.assertFalse(self.box.preview.isHidden())
        self.assertEqual(self.box.chosen(), {"height"})

    def test_nothing_chosen_nothing_to_send(self) -> None:
        self.box.btn_preview.click()
        self.box.groups["height"][0].setChecked(False)
        self.assertTrue(self.box.btn_publish.isHidden())

    def test_a_failed_picture_is_tried_again_alone(self) -> None:
        self.instance.failing = {"two"}
        self.box.btn_preview.click()
        self.box.btn_publish.click()
        self.assertEqual(sorted(self.instance.patched), ["one", "three"])
        self.assertIn("two.jpg", self.box.lbl_status.text())
        self.assertEqual(self.height("theirs"), [1.35])
        self.instance.patched.clear()
        self.box.btn_publish.click()  # "retry"
        self.assertEqual(self.instance.patched, ["two"])
        self.assertEqual([self.height(n) for n in ("one", "two")], [[0.9], [0.9]])
        self.assertTrue(self.box.btn_publish.isHidden())
        # the picture on screen says what was published
        calibration = self.controller.current_picture.calibration
        self.assertEqual(calibration.height.meters, 0.9)
        self.box.btn_preview.click()
        self.assertTrue(self.box.btn_publish.isHidden())

    def test_somebody_elses_pictures(self) -> None:
        self.controller.map_tool.current_picture = self.instance.picture("theirs")
        self.box.btn_preview.click()
        self.box.btn_publish.click()  # signed in as somebody else
        self.assertEqual(self.instance.patched, [])
        self.assertEqual(self.box.lbl_status.tone, "error")

    def test_another_campaign_starts_afresh(self) -> None:
        self.box.btn_preview.click()
        self.controller.map_tool.current_picture = test_campaign_tables.picture(
            "far", 48.0, **{"datetime": "2026-11-02T09:00:00+00:00"}
        )
        self.controller.campaign_flow.refresh()
        self.assertTrue(self.box.preview.isHidden())
        self.assertEqual(self.box.chosen(), set())

    def test_a_removed_tag_is_not_kept(self) -> None:
        self.flow.code = self.code
        write_campaign(
            self.path,
            {
                "campagne": self.code,
                "tags_photos": json.dumps(
                    {"one": [["camera:warp", "{}"], ["camera:height", "{}"]]}
                ),
            },
        )
        context = context_from_picture(self.controller.current_picture)
        self.controller.write_campaign(
            self.layer, context, {"removed_tags": {"one": ["camera:warp"]}}
        )
        kept = read_campaign(self.path, self.code)["tags_photos"]
        self.assertNotIn("camera:warp", kept)


if __name__ == "__main__":
    unittest.main()
