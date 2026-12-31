"""The first aim has to start the search for a counterpart at once."""

import unittest
from types import SimpleNamespace

from qgis.core import QgsPointXY
from qgis.gui import QgsMapCanvas

from panoramax2vector.gui.digitizing_controller import DigitizingController
from panoramax2vector.gui.dlg_digitizing import DlgDigitizing
from panoramax2vector.gui.dlg_second_view import DlgSecondView


class _Signal:
    def connect(self, slot) -> None:
        pass


class TestSuggestionTrigger(unittest.TestCase):
    def test_first_aim_searches_for_shots(self) -> None:
        requests = []
        canvas = QgsMapCanvas()
        client = SimpleNamespace(
            base_url="https://example.invalid",
            request_seeing=lambda *args: None,
            request_candidates=lambda *args: requests.append(args),
        )
        map_tool = SimpleNamespace(
            api_client=client,
            current_picture=None,
            compute_bearing=lambda first, second: 0.0,
        )
        viewer = SimpleNamespace(
            pano_widget=SimpleNamespace(
                aimed=_Signal(),
                command=_Signal(),
                frameClicked=_Signal(),
                set_heading_offset=lambda offset: None,
                set_tilt=lambda pitch, roll: None,
                set_lens=lambda lens: None,
                set_plumb_lines=lambda lines: None,
                set_aim_markers=lambda markers: None,
                set_epipolar_samples=lambda samples: None,
                clear_overlay=lambda: None,
                set_aiming_enabled=lambda enabled: None,
            ),
            set_digitizing_hint=lambda text: None,
            secondCampaignChosen=_Signal(),
            set_second_campaigns=lambda *args: None,
            set_second_view_visible=lambda visible: None,
        )
        controller = DigitizingController(
            iface=SimpleNamespace(mapCanvas=lambda: canvas),
            viewer=viewer,
            panel=DlgDigitizing(),
            map_tool=map_tool,
            second_view=DlgSecondView(),
        )
        controller.enabled = True
        controller.session.start()
        picture = SimpleNamespace(
            get_id=lambda: "picture-a",
            get_geom=lambda: QgsPointXY(2.3522, 48.8566),
            get_next_geom=lambda: QgsPointXY(2.3522, 48.8567),
            get_previous_geom=lambda: None,
            get_date=lambda: "",
            heading=0.0,
            get_field_of_view=lambda: 360,
        )
        controller.handle_aim(90.0, 0.0, picture)
        self.assertEqual(len(requests), 1)
        controller.cleanup()
