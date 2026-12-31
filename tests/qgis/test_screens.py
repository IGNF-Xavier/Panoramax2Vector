"""The labels, colours and gestures of the screens shared with StreetCam2Panoramax
(``contrat/ecrans/ecrans.json``)."""

import json
import unittest
from pathlib import Path

from qgis.PyQt.QtCore import QCoreApplication
from qgis.testing import start_app

from panoramax2vector.gui import panoramax_widget, position_fix_flow, wdg_route
from panoramax2vector.logic import route
from panoramax2vector.toolbelt.translation import TsTranslator

start_app()

ROOT = Path(__file__).parents[2]
FRENCH = ROOT / "panoramax2vector/resources/i18n/panoramax2vector_fr.ts"
SCREENS = json.loads((ROOT / "contrat/ecrans/ecrans.json").read_text(encoding="utf-8"))[
    "recalage"
]


class TestFixScreen(unittest.TestCase):
    def setUp(self) -> None:
        self.translator = TsTranslator(FRENCH)
        QCoreApplication.installTranslator(self.translator)
        self.addCleanup(QCoreApplication.removeTranslator, self.translator)

    def said(self, context: str, text: str) -> str:
        return QCoreApplication.translate(context, text)

    def test_the_states_have_the_colours_of_the_contract(self) -> None:
        for state, expected in SCREENS["jalons"].items():
            self.assertEqual(wdg_route.STOP_COLOURS[state], expected["couleur"])
        states = {
            "encadre": route.FRAMED,
            "prolonge": route.EXTENDED,
            "non_recale": route.NOT_FIXED,
        }
        for name, state in states.items():
            expected = SCREENS["parcours"][name]["couleur"]
            self.assertEqual(wdg_route.COLOURS[state], expected)

    def test_the_aims_have_the_colours_of_the_contract(self) -> None:
        colours = SCREENS["couleurs"]
        self.assertEqual(wdg_route.SEEN, colours["selection"])
        self.assertEqual(panoramax_widget.SIGHT_COLOUR, colours["visee"])
        self.assertEqual(wdg_route.AIM, colours["visee_en_cours"])
        self.assertEqual(panoramax_widget.AIM_CROSS_COLOUR, colours["visee_en_cours"])

    def test_the_gestures_reach_as_far_as_the_contract_says(self) -> None:
        gestures = SCREENS["gestes"]
        self.assertEqual(position_fix_flow.CLICK_PX, gestures["portee_du_clic_px"])
        self.assertEqual(position_fix_flow.SNAP_PX, gestures["accrochage_px"])
        self.assertEqual(position_fix_flow.VIEW_M, gestures["demi_cote_du_zoom_m"])
        self.assertEqual(position_fix_flow.FURTHEST_M, SCREENS["ecart_refuse_m"])

    def test_the_french_texts_are_those_of_the_contract(self) -> None:
        labels = SCREENS["libelles"]
        flow, panel = "PositionFixFlow", "RoutePanel"
        states = SCREENS["jalons"]
        expected = {
            (flow, "to do"): states["a_faire"]["libelle"],
            (flow, "accepted without a landmark"): states["passe"]["libelle"],
            (flow, "set by the neighbouring landmarks"): labels["par_les_voisins"],
            (flow, "advised after a turn"): labels["virage"],
            (flow, "to be checked"): labels["a_verifier"],
            (panel, "Nothing left to do"): labels["rien"],
            (panel, "Skip this milestone"): labels["passer"],
            (panel, "Take this milestone back"): labels["reprendre"],
            (panel, "Remove the landmark"): labels["retirer"],
            (panel, "Point on the map"): labels["pointer"],
        }
        for (context, source), french in expected.items():
            self.assertEqual(self.said(context, source), french, source)
        one = self.said(flow, "landmark set, shift {0:.1f} m")
        self.assertEqual(
            one.replace("{0:.1f}", "{metres}"), labels["un_repere"], "un_repere"
        )
        many = self.said(flow, "{0} landmarks, shift {1:.1f} m")
        self.assertEqual(
            many.replace("{0}", "{nombre}").replace("{1:.1f}", "{metres}"),
            labels["plusieurs_reperes"],
        )
        following = self.said(panel, "Next to do: {0}")
        self.assertEqual(following.replace("{0}", "{numero}"), labels["prochain"])


if __name__ == "__main__":
    unittest.main()
