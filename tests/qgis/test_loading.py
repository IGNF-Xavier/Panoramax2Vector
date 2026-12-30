"""Pictures are read while QGIS goes on: late and failed answers."""

import unittest
from types import SimpleNamespace

from qgis.core import QgsPointXY
from qgis.gui import QgsMapCanvas
from qgis.PyQt.QtGui import QPixmap
from qgis.PyQt.QtWidgets import QMainWindow
from qgis.testing import start_app

from panoramax2vector.gui.panoramax_map_tool import PanoramaxMapTool

start_app()


def picture(name: str):
    return SimpleNamespace(
        get_id=lambda: name,
        get_url=lambda: f"https://example.invalid/{name}.jpg",
        get_sequence_id=lambda: "sequence",
    )


class TestLoading(unittest.TestCase):
    def setUp(self) -> None:
        self.canvas = QgsMapCanvas()
        window = QMainWindow()
        self.window = window
        self.tool = PanoramaxMapTool(
            self.canvas, SimpleNamespace(mainWindow=lambda: window)
        )
        self.asked = []  # (url, callback)
        self.tool._api_client = SimpleNamespace(
            base_url=self.tool.instance_url,
            request_image=lambda url, done: self.asked.append((url, done)),
        )
        self.shown = []
        self.messages = []
        self.tool.display_image = lambda item, pixmap: self.shown.append(item.get_id())
        self.tool.log = lambda **kwargs: self.messages.append(kwargs)

    def test_a_picture_shows_when_its_image_arrives(self) -> None:
        self.tool.show_picture(picture("one"))
        self.assertTrue(self.tool.loading)
        self.assertEqual(self.shown, [])
        self.asked[0][1](QPixmap(4, 2))
        self.assertEqual(self.shown, ["one"])
        self.assertFalse(self.tool.loading)

    def test_an_answer_overtaken_by_another_is_ignored(self) -> None:
        self.tool.show_picture(picture("one"))
        self.tool.show_picture(picture("two"))
        self.asked[1][1](QPixmap(4, 2))
        self.asked[0][1](QPixmap(4, 2))
        self.assertEqual(self.shown, ["two"])

    def test_a_picture_already_read_shows_at_once(self) -> None:
        self.tool.remember_pixmap(picture("one").get_url(), QPixmap(4, 2))
        done = []
        self.tool.show_picture(picture("one"), lambda: done.append(True))
        self.assertEqual((self.shown, done, self.asked), (["one"], [True], []))

    def test_a_failure_is_said_and_waiting_ends(self) -> None:
        self.tool.show_picture(picture("one"))
        self.asked[0][1](None)
        self.assertEqual(self.shown, [])
        self.assertFalse(self.tool.loading)
        self.assertTrue(any(message.get("push") for message in self.messages))

    def test_nothing_shows_once_loading_is_given_up(self) -> None:
        self.tool.show_picture(picture("one"))
        self.tool.stop_loading()
        self.asked[0][1](QPixmap(4, 2))
        self.assertEqual(self.shown, [])

    def test_a_click_opens_the_picture_found(self) -> None:
        searches = []
        self.tool._api_client.request_newest = lambda bbox, done: searches.append(done)
        self.tool.show_picture = lambda found, then=None: self.shown.append(
            found.get_id()
        )
        self.canvas.setDestinationCrs(self.canvas.mapSettings().destinationCrs())
        self.tool.open_at(QgsPointXY(0.0, 0.0))
        searches[0](picture("one"), True)
        self.assertEqual(self.shown, ["one"])

    def test_a_place_without_pictures_is_said(self) -> None:
        searches = []
        self.tool._api_client.request_newest = lambda bbox, done: searches.append(done)
        self.tool.open_at(QgsPointXY(0.0, 0.0))
        searches[0](None, True)
        self.assertFalse(self.tool.loading)
        self.assertTrue(any(message.get("push") for message in self.messages))


if __name__ == "__main__":
    unittest.main()
