#! python3  # noqa: E265

"""A second picture, used to take the counterpart of a sighting.

Triangulating needs two sightings taken from two different shooting positions.
Navigating back and forth between them in a single viewer is painful, and it is
plainly impossible when the two pictures belong to different sequences. Pinning
one picture here lets the main viewer roam freely while the reference stays on
screen, ready to be aimed at.

Unless a picture is pinned, this view follows the main one and shows the next
picture of the sequence, so both aims can be taken side by side.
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
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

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

    def pin(self, picture, pixmap, field_of_view, heading, title: str = "") -> None:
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
        self.pano_widget.set_title(
            (title or self.tr("Pinned: photo {}")).format(self._name(picture))
            if picture
            else ""
        )
        self.header.setVisible(False)

    def show_neighbour(self, picture, pixmap, field_of_view, heading) -> None:
        """Show the picture that follows the one in the main viewer."""
        self.pin(picture, pixmap, field_of_view, heading)
        self.pano_widget.set_title(
            self.tr("Next: photo {}").format(self._name(picture))
        )

    @staticmethod
    def _name(picture) -> str:
        rank = getattr(picture, "get_rank_in_sequence", lambda: None)()
        return str(rank or picture.get_id()[:8])

    def set_title(self, text: str) -> None:
        """Say why there is no picture here, under the empty view."""
        self.header.setText(text)
        self.header.setVisible(True)

    def clear(self) -> None:
        """Forget the picture."""
        self.picture = None
        self.pano_widget.clear_picture()
        self.pano_widget.set_title("")
        self.header.setVisible(True)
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
