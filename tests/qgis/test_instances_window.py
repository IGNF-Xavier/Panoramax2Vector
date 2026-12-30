"""The instance browser asks everything inside its dock."""

import unittest

from qgis.testing import start_app

from panoramax2vector.gui.dck_instances import InstancesDock
from panoramax2vector.model.instance import Instance

start_app()


class Registry:
    def __init__(self) -> None:
        self.known = [Instance(url="https://meta.example", label="Meta")]

    def instances(self, force_refresh: bool = False) -> list:
        return list(self.known)

    def probe(self, url: str) -> Instance:
        if "bad" in url:
            raise ValueError("not a Panoramax server")
        return Instance(url=url, label="Mine", is_custom=True)

    def add_custom_instance(self, instance: Instance) -> None:
        self.known.append(instance)

    def remove_custom_instance(self, url: str) -> None:
        self.known = [item for item in self.known if item.url != url]


class TestInstancesDock(unittest.TestCase):
    def test_add_and_forget_without_another_window(self) -> None:
        registry = Registry()
        dock = InstancesDock(registry)
        window = dock.pane
        self.assertFalse(window.isWindow())
        chosen = []
        window.chosen.connect(chosen.append)
        window.lne_address.setText("https://bad.example")
        window.add_instance()
        self.assertIn("not a Panoramax", window.lbl_status.text())
        window.lne_address.setText("https://mine.example")
        window.add_instance()
        self.assertEqual(len(registry.known), 2)
        self.assertEqual(window.current_instance().url, "https://mine.example")
        window.btn_use.click()
        self.assertEqual([item.url for item in chosen], ["https://mine.example"])
        window.forget_instance()  # asked
        self.assertEqual(len(registry.known), 2)
        window.forget_instance()  # confirmed
        self.assertEqual(len(registry.known), 1)
