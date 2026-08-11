#! python3  # noqa: E265

"""A second, pinned picture, used to take the counterpart of a sighting.

Triangulating needs two sightings taken from two different shooting positions.
Navigating back and forth between them in a single viewer is painful, and it is
plainly impossible when the two pictures belong to different sequences. Pinning
one picture here lets the main viewer roam freely while the reference stays on
screen, ready to be aimed at.
"""

from __future__ import annotations

from qgis.PyQt.QtCore import QCoreApplication
from qgis.PyQt.QtWidgets import QLabel, QVBoxLayout, QWidget

from panoramax.gui.panoramax_widget import PanoramaxWidget

HINT_STYLE = (
    "QLabel {background-color: #ede7f6; color: #4527a0; border: 1px solid "
    "#b39ddb; border-radius: 3px; padding: 4px;}"
)


class DlgSecondView(QWidget):
    """The pinned picture and its own aiming widget.

    Shown beside the main viewer, inside the same panel.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("PanoramaxSecondView")

        self.picture = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet(HINT_STYLE)
        self.hint.setVisible(False)
        layout.addWidget(self.hint)

        self.pano_widget = PanoramaxWidget()
        layout.addWidget(self.pano_widget, 1)

        self.header = QLabel()
        self.header.setWordWrap(True)
        self.header.setText(self.tr("No picture pinned yet."))
        layout.addWidget(self.header)

    # ------------------------------------------------------------------

    def pin(self, picture, pixmap, field_of_view, heading) -> None:
        """Freeze a picture in this view.

        :param picture: the :class:`Picture` being pinned
        :param pixmap: its already decoded pixmap
        :param field_of_view: horizontal field of view, in degrees
        :param heading: azimuth of the centre of the picture, in degrees
        """
        self.picture = picture
        self.pano_widget.setPixmap(pixmap, field_of_view)
        self.pano_widget.initial_heading = heading or 0.0
        self.pano_widget.center_on_heading(heading or 0.0)
        self.header.setText(
            self.tr("Pinned picture: {}").format(picture.get_id() if picture else "-")
        )

    def clear(self) -> None:
        """Forget the pinned picture."""
        self.picture = None
        self.pano_widget.clear_overlay()
        self.header.setText(self.tr("No picture pinned yet."))
        self.set_hint(None)

    def set_hint(self, message) -> None:
        """Display (or hide) an instruction above the pinned picture."""
        if not message:
            self.hint.setVisible(False)
            self.hint.clear()
            return
        self.hint.setText(message)
        self.hint.setVisible(True)

    def tr(self, message: str) -> str:
        """Get the translation for a string using Qt translation API."""
        return QCoreApplication.translate(self.__class__.__name__, message)
