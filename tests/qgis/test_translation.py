"""The French texts are shown even without a compiled translation."""

import unittest
from pathlib import Path

from qgis.PyQt.QtCore import QCoreApplication

from panoramax2vector.gui.dlg_digitizing import DlgDigitizing
from panoramax2vector.toolbelt.translation import TsTranslator

FRENCH = Path(__file__).parents[2] / "panoramax2vector/resources/i18n/panoramax2vector_fr.ts"


class TestFrench(unittest.TestCase):
    def setUp(self) -> None:
        self.translator = TsTranslator(FRENCH)
        QCoreApplication.installTranslator(self.translator)
        self.addCleanup(QCoreApplication.removeTranslator, self.translator)

    def test_the_panel_speaks_french(self) -> None:
        panel = DlgDigitizing()
        self.assertEqual(panel.btn_start.text(), "Nouvel objet")

    def test_other_texts_are_left_alone(self) -> None:
        self.assertEqual(
            QCoreApplication.translate("QgisApp", "New object"), "New object"
        )
