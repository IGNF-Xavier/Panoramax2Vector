"""Docked below the map, the height goes to the pictures and the panel."""

import unittest

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QApplication
from qgis.testing import start_app

from panoramax2vector.gui.dlg_digitizing import DlgDigitizing
from panoramax2vector.gui.dlg_image_viewer import DlgImageViewer
from panoramax2vector.gui.dlg_second_view import DlgSecondView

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

    def test_the_tabs_stand_over_what_they_change(self) -> None:
        viewer = DlgImageViewer()
        panel = DlgDigitizing()
        viewer.embed_digitizing(panel=panel, second_view=DlgSecondView())
        viewer.apply_dock_area(Qt.DockWidgetArea.BottomDockWidgetArea)
        viewer.set_digitizing_panel_visible(True)
        # beside the pictures: in the column of the panel, which leaves them
        # the whole height
        self.assertIs(viewer.tab_bar.parentWidget(), viewer.panel_column)
        viewer.apply_dock_area(Qt.DockWidgetArea.RightDockWidgetArea)
        # under the pictures: at the top of the dock
        self.assertEqual(viewer.verticalLayout.indexOf(viewer.tab_bar), 0)
        viewer.close()

    def test_what_to_do_takes_one_line_when_there_is_room(self) -> None:
        viewer = DlgImageViewer()
        panel = DlgDigitizing()
        viewer.embed_digitizing(panel=panel, second_view=DlgSecondView())
        viewer.apply_dock_area(Qt.DockWidgetArea.BottomDockWidgetArea)
        viewer.set_digitizing_panel_visible(True)
        viewer.set_digitizing_hint("Aim at the object.")
        panel.set_message("A bench: click its foot.")
        viewer.resize(1800, 700)
        viewer.show()
        QApplication.processEvents()
        hint, state = viewer.digitizing_hint, panel.lbl_state
        self.assertEqual(hint.y(), state.y())
        self.assertLess(viewer.action_bar.height(), 70)
        viewer.resize(500, 900)
        viewer.apply_dock_area(Qt.DockWidgetArea.RightDockWidgetArea)
        panel.set_message("A much longer sentence about what to click next. " * 2)
        QApplication.processEvents()
        self.assertGreater(state.y(), hint.y())
        viewer.close()


if __name__ == "__main__":
    unittest.main()
