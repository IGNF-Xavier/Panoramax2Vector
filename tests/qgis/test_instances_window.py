"""The instance window asks everything inside itself."""

import unittest
from unittest import mock

from qgis.testing import start_app

from panoramax.gui.dlg_instances import DlgInstances
from panoramax.model.instance import Instance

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


class TestInstancesWindow(unittest.TestCase):
    def test_add_and_forget_without_another_window(self) -> None:
        registry = Registry()
        window = DlgInstances(registry)
        with mock.patch.object(window, "exec", side_effect=AssertionError):
            window.lne_address.setText("https://bad.example")
            window.add_instance()
            self.assertIn("not a Panoramax", window.lbl_status.text())
            window.lne_address.setText("https://mine.example")
            window.add_instance()
        self.assertEqual(len(registry.known), 2)
        self.assertEqual(window.current_instance().url, "https://mine.example")
        window.forget_instance()  # asked
        self.assertEqual(len(registry.known), 2)
        window.forget_instance()  # confirmed
        self.assertEqual(len(registry.known), 1)
