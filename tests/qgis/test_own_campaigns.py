"""The campaigns of the user, told apart on the map."""

import unittest

from qgis.core import (
    QgsMarkerSymbol,
    QgsVectorTileBasicRenderer,
    QgsVectorTileBasicRendererStyle,
    QgsVectorTileLayer,
    QgsWkbTypes,
)
from qgis.testing import start_app

from panoramax2vector.gui import own_campaigns
from panoramax2vector.gui.dlg_digitizing import DlgDigitizing
from panoramax2vector.gui.panoramax_map_tool import tiled_layer_uri
from panoramax2vector.service.sign_in import SignIn

start_app()

ACCOUNT = "d8f8cb84-9386-4da0-87d8-6a0d3683fd18"


def _layer() -> QgsVectorTileLayer:
    style = QgsVectorTileBasicRendererStyle(
        "geovisio_pictures", "pictures", QgsWkbTypes.GeometryType.PointGeometry
    )
    style.setSymbol(QgsMarkerSymbol.createSimple({"color": "#FF6F00"}))
    renderer = QgsVectorTileBasicRenderer()
    renderer.setStyles([style])
    layer = QgsVectorTileLayer()
    layer.setRenderer(renderer)
    return layer


def _styles(layer) -> list:
    return layer.renderer().styles()


class OwnCampaignsTest(unittest.TestCase):
    def test_mine_are_drawn_over_the_others_which_fade(self) -> None:
        layer = _layer()
        own_campaigns.mark(layer, ACCOUNT)
        own_campaigns.mark(layer, ACCOUNT)  # twice adds nothing
        styles = _styles(layer)
        self.assertEqual(
            [style.styleName() for style in styles],
            ["geovisio_pictures", "p2v_mine_sequences", "p2v_mine_pictures"],
        )
        self.assertIn(ACCOUNT, styles[-1].filterExpression())
        self.assertLess(styles[0].symbol().opacity(), 1.0)
        self.assertTrue(styles[0].isEnabled())

    def test_only_mine_then_forgotten(self) -> None:
        layer = _layer()
        own_campaigns.mark(layer, ACCOUNT, only_mine=True)
        self.assertFalse(_styles(layer)[0].isEnabled())
        own_campaigns.mark(layer, "")
        (style,) = _styles(layer)
        self.assertTrue(style.isEnabled())
        self.assertEqual(style.symbol().opacity(), 1.0)

    def test_the_style_of_the_tiles_is_read(self) -> None:
        layer = QgsVectorTileLayer(tiled_layer_uri("https://example.invalid"), "t")
        layer.loadDefaultStyle()
        self.assertIn(
            "geovisio_sequences", [style.styleName() for style in _styles(layer)]
        )

    def test_signing_in_gives_the_account_and_leaves_no_access(self) -> None:
        asked, opened, signed = [], [], []

        def transport(verb, url, token, done) -> None:
            asked.append((verb, url, token))
            if verb == "POST":
                done(
                    200,
                    {
                        "id": "t1",
                        "jwt_token": "jwt",
                        "links": [{"rel": "claim", "href": "https://x/claim"}],
                    },
                )
            elif verb == "GET" and len(asked) < 3:
                done(401, {"message": "Authentication is mandatory"})
            elif verb == "GET":
                done(200, {"id": ACCOUNT, "name": "someone"})

        sign_in = SignIn(transport=transport)
        sign_in.waiting.connect(opened.append)
        sign_in.signed_in.connect(lambda *account: signed.append(account))
        sign_in.start("panoramax.ign.fr/")
        self.assertEqual(opened, ["https://x/claim"])
        sign_in._poll()  # not signed in yet
        self.assertEqual(signed, [])
        sign_in._poll()
        self.assertEqual(signed, [(ACCOUNT, "someone", "https://panoramax.ign.fr")])
        # the access is deleted as soon as the name is known
        self.assertEqual(asked[-1][0], "DELETE")
        self.assertTrue(asked[-1][1].endswith("/api/users/me/tokens/t1"))
        self.assertFalse(sign_in.timer.isActive())

    def test_an_abandoned_sign_in_says_nothing_more(self) -> None:
        pending, opened = [], []
        sign_in = SignIn(transport=lambda verb, url, token, done: pending.append(done))
        sign_in.waiting.connect(opened.append)
        sign_in.failed.connect(opened.append)
        sign_in.start("https://panoramax.ign.fr")
        sign_in.cancel()
        pending[0](200, {"jwt_token": "jwt", "links": []})
        self.assertEqual(opened, [])

    def test_an_instance_which_does_not_answer_is_said_so(self) -> None:
        problems = []
        sign_in = SignIn(transport=lambda verb, url, token, done: done(0, None))
        sign_in.failed.connect(problems.append)
        sign_in.start("https://example.invalid")
        self.assertEqual(problems, ["unreachable"])

    def test_the_panel_offers_to_sign_in_then_says_the_colours(self) -> None:
        panel = DlgDigitizing()
        panel.show_account("", False)
        self.assertFalse(panel.btn_mine.isHidden())
        self.assertTrue(panel.mine_box.isHidden())
        panel.show_account("someone", True)
        self.assertTrue(panel.btn_mine.isHidden())
        self.assertFalse(panel.mine_box.isHidden())
        self.assertTrue(panel.chk_only_mine.isChecked())

        box = panel.settings.account
        self.assertEqual(box.state, "out")
        asked = []
        box.signInRequested.connect(asked.append)
        box.btn_sign_in.click()
        self.assertEqual(asked, ["https://panoramax.ign.fr"])
        box.show_waiting()
        self.assertTrue(box.btn_sign_in.isHidden())
        self.assertFalse(box.btn_cancel.isHidden())
        box.show_signed_in("someone", "https://panoramax.ign.fr")
        self.assertIn("panoramax.ign.fr", box.lbl_state.text())
        self.assertFalse(box.btn_sign_out.isHidden())


if __name__ == "__main__":
    unittest.main()
