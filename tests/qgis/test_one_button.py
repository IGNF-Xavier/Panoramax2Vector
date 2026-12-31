"""One button opens and closes the photos and the capture panel."""

import unittest
from unittest import mock

from qgis.gui import QgsMapCanvas, QgsMapToolPan
from qgis.PyQt.QtWidgets import QAction, QApplication, QMainWindow, QMenu
from qgis.testing import start_app

from panoramax2vector.gui.panoramax_map_tool import PanoramaxMapTool
from panoramax2vector.plugin_main import Panoramax2VectorPlugin

start_app()


class FakeIface:
    def __init__(self) -> None:
        self.window = QMainWindow()
        self.canvas = QgsMapCanvas()
        self.window.setCentralWidget(self.canvas)
        self.toolbar, self.menu, self.help_menu = [], [], QMenu()
        self.pan = QAction(self.window)
        self.pan_tool = QgsMapToolPan(self.canvas)
        self.pan.triggered.connect(lambda: self.canvas.setMapTool(self.pan_tool))

    def mapCanvas(self):
        return self.canvas

    def mainWindow(self):
        return self.window

    def actionPan(self):
        return self.pan

    def pluginHelpMenu(self):
        return self.help_menu

    def addToolBarIcon(self, action):
        self.toolbar.append(action)

    def removeToolBarIcon(self, action):
        self.toolbar.remove(action)

    def addPluginToMenu(self, _name, action):
        self.menu.append(action)

    def removePluginMenu(self, _name, action):
        if action in self.menu:
            self.menu.remove(action)

    def addDockWidget(self, area, dock):
        self.window.addDockWidget(area, dock)

    def removeDockWidget(self, dock):
        self.window.removeDockWidget(dock)

    def registerOptionsWidgetFactory(self, _factory):
        pass

    def unregisterOptionsWidgetFactory(self, _factory):
        pass


class TestOneButton(unittest.TestCase):
    def setUp(self) -> None:
        # no layer of the instance is fetched
        patcher = mock.patch.object(PanoramaxMapTool, "ensure_tile_layer")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.iface = FakeIface()
        self.plugin = Panoramax2VectorPlugin(self.iface)
        self.plugin.initGui()
        self.addCleanup(self.plugin.unload)
        self.button = self.plugin.action_panel
        self.viewer = self.plugin.map_tool.dlg_image_viewer
        self.canvas = self.iface.canvas
        self.canvas.setMapTool(self.iface.pan_tool)

    def press(self) -> None:
        self.button.trigger()
        QApplication.processEvents()

    def assert_open(self) -> None:
        self.assertTrue(self.button.isChecked())
        self.assertFalse(self.viewer.isHidden())
        self.assertIs(self.canvas.mapTool(), self.plugin.map_tool)

    def test_one_button_and_two_menu_entries(self) -> None:
        self.assertEqual(self.iface.toolbar, [self.button])
        self.assertEqual(self.iface.menu, [self.button, self.plugin.action_help])

    def test_the_button_opens_then_closes(self) -> None:
        self.press()
        self.assert_open()
        self.assertFalse(self.viewer.panel_column.isHidden())
        self.assertTrue(self.plugin.digitizing_controller.enabled)
        self.press()
        self.assertFalse(self.button.isChecked())
        self.assertTrue(self.viewer.isHidden())
        self.assertFalse(self.plugin.digitizing_controller.enabled)
        self.assertIs(self.canvas.mapTool(), self.iface.pan_tool)

    def test_photos_only_puts_the_panel_away_and_back(self) -> None:
        self.press()
        self.viewer.btn_photos_only.click()
        self.assertTrue(self.viewer.panel_column.isHidden())
        self.assertFalse(self.viewer.pano_widget.aiming_enabled)
        self.assertTrue(self.plugin.digitizing_controller.enabled)  # nothing lost
        self.assert_open()
        self.viewer.btn_photos_only.click()
        self.assertFalse(self.viewer.panel_column.isHidden())
        self.assertTrue(self.viewer.pano_widget.aiming_enabled)

    def test_another_tool_closes_nothing_and_the_button_takes_it_back(self) -> None:
        self.press()
        self.canvas.setMapTool(self.iface.pan_tool)
        self.assertTrue(self.button.isChecked())
        self.assertFalse(self.viewer.panel_column.isHidden())
        self.press()
        self.assert_open()

    def test_the_cross_of_the_window_releases_the_button(self) -> None:
        self.press()
        self.viewer.close()
        self.assertFalse(self.button.isChecked())
        self.assertFalse(self.plugin.digitizing_controller.enabled)
        self.press()
        self.assert_open()

    def test_a_photo_linked_from_a_form_opens_without_the_panel(self) -> None:
        with mock.patch.object(PanoramaxMapTool, "open_picture") as asked:
            self.plugin.show_linked_picture("picture", 10.0, 0.0)
        asked.assert_called_once_with("picture", 10.0, 0.0)
        self.assert_open()
        self.assertTrue(self.viewer.panel_column.isHidden())
        self.assertTrue(self.viewer.photos_only)


if __name__ == "__main__":
    unittest.main()
