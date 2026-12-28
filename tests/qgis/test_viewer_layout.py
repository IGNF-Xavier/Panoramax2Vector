"""Docked below the map, the height goes to the pictures and the panel."""

import unittest

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QApplication
from qgis.testing import start_app

from panoramax.gui.dlg_digitizing import DlgDigitizing
from panoramax.gui.dlg_image_viewer import DlgImageViewer
from panoramax.gui.dlg_second_view import DlgSecondView

start_app()


class TestViewerLayout(unittest.TestCase):
    def test_the_dates_take_one_line_and_no_more(self) -> None:
        viewer = DlgImageViewer()
        panel = DlgDigitizing()
        viewer.embed_digitizing(panel=panel, second_view=DlgSecondView())
        viewer.apply_dock_area(Qt.DockWidgetArea.BottomDockWidgetArea)
        viewer.set_digitizing_panel_visible(True)
        viewer.set_surroundings([("today", "a"), ("before", "b")], "a")
        viewer.resize(2000, 700)
        viewer.show()
        QApplication.processEvents()
        self.assertLess(viewer.around_row.height(), 45)
        self.assertGreater(viewer.digitizing_scroll.height(), 550)
        self.assertGreater(viewer.view_splitter.height(), 450)
        viewer.close()


if __name__ == "__main__":
    unittest.main()
