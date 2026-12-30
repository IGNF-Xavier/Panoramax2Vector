#! python3  # noqa: E265

"""Help in the panel: two to four gestures for each screen, without leaving QGIS.

Adapted from the help.py of StreetCam2Panoramax.
"""

from __future__ import annotations

from qgis.core import QgsSettings
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QFrame, QToolButton, QVBoxLayout

from panoramax2vector.gui import ui


class HelpBox(QFrame):
    """The "How to?" box of a screen: open on a first visit, folding it is
    remembered for this screen."""

    def __init__(self, key: str, parent=None) -> None:
        super().__init__(parent)
        self.setting = f"panoramax2vector/help/{key}"
        self.setObjectName("help")
        self.setStyleSheet(
            "#help {background: %s; border-left: 4px solid %s;}" % (ui.PALE, ui.BLUE)
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(2)
        self.toggle = QToolButton()
        self.toggle.setCheckable(True)
        self.toggle.setIcon(ui.icon("help", ui.BLUE))
        self.toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle.setFont(ui.font(bold=True, extra=0.0))
        self.toggle.setStyleSheet("QToolButton {border: none; color: %s;}" % ui.NIGHT)
        layout.addWidget(self.toggle)
        self.body = ui.Label()
        self.body.setTextFormat(Qt.TextFormat.RichText)
        self.body.setFont(ui.font(extra=-0.5))
        self.body.setStyleSheet("color: %s;" % ui.NIGHT)
        self.body.setText(
            "<ol style='margin-left:-22px'>%s</ol>"
            % "".join(f"<li>{step}</li>" for step in self.steps(key))
        )
        layout.addWidget(self.body)
        self.toggle.setChecked(QgsSettings().value(self.setting, True, type=bool))
        self._show(self.toggle.isChecked())
        self.toggle.toggled.connect(self._set_open)

    def steps(self, key: str) -> tuple:
        return {
            "capture": (
                self.tr("Click a street of the map: the latest picture there opens."),
                self.tr("Aim at the object in two pictures."),
                self.tr("Say what it is, check its form, save."),
            ),
            "annotations": (
                self.tr("Load the annotations of the area shown on the map."),
                self.tr("Check each one: keep it, skip it or set it aside."),
            ),
            "form": (
                self.tr("Check what was filled in for you, complete the rest."),
                self.tr("Save the object, or go back to the capture."),
            ),
            "height": (
                self.tr("Click two points on one edge of a crossing stripe."),
                self.tr("Then one point on the other edge of the same stripe."),
                self.tr("Measure two or three stripes, then use the height."),
            ),
            "kinds": (
                self.tr("Choose what it is in the list, or search it."),
                self.tr("Missing? Add it: it is there the next time."),
            ),
            "survey": (
                self.tr("Tick what you want to capture."),
                self.tr("Click a street of the map."),
                self.tr("Aim at an object and say what it is."),
            ),
            "models": (
                self.tr("A model says which layers to create, fields and lists."),
                self.tr("Survey with a bundled one, or duplicate it to adapt it."),
            ),
            "editor": (
                self.tr("Name the layers, then their fields and lists."),
                self.tr("Save: the model joins yours."),
            ),
            "settings": (
                self.tr("Choose the Panoramax instance your pictures are on."),
                self.tr("Each line below says what is ready and what is missing."),
                self.tr("Then click a street of the map to start."),
            ),
            "known": (
                self.tr(
                    "Open a picture: what is known of its campaign is listed below."
                ),
                self.tr("Green is done, blue is to be checked, white is missing."),
                self.tr("Complete what is missing, or start capturing right away."),
            ),
            "camera": (
                self.tr("Check the lens: change it if it is not that of the camera."),
                self.tr(
                    "Level the picture: measure two verticals, or type pitch and roll."
                ),
                self.tr("Give the camera height, or calibrate it on a crossing."),
            ),
            "fix": (
                self.tr(
                    "Aim at a mark of the ground in the picture, then click the same "
                    "one on the map."
                ),
                self.tr(
                    "Go from milestone to milestone: one landmark every 175 m or so."
                ),
                self.tr(
                    "Preview, then move the objects already captured: you can undo it."
                ),
            ),
        }[key]

    def _show(self, shown: bool) -> None:
        self.body.setVisible(shown)
        mark = "▾" if shown else "▸"
        self.toggle.setText(self.tr("How to?") + "  " + mark)
        self.toggle.setToolTip(
            self.tr("Hide the steps") if shown else self.tr("Show the steps")
        )

    def _set_open(self, shown: bool) -> None:
        self._show(shown)
        QgsSettings().setValue(self.setting, shown)
