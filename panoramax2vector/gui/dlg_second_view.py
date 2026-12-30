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

from qgis.PyQt.QtCore import QCoreApplication, Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.gui.style import SECONDARY
from panoramax2vector.gui.panoramax_widget import PanoramaxWidget

HINT_STYLE = (
    "QLabel {background-color: #ede7f6; color: #4527a0; border: 1px solid "
    "#b39ddb; border-radius: 3px; padding: 4px;}"
)


class DlgSecondView(QWidget):
    """The pinned picture and its own aiming widget.

    Shown beside the main viewer, inside the same panel.
    """

    #: the user leafs through the pictures of the object: -1 or 1
    stepped = pyqtSignal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Panoramax2VectorSecondView")

        self.picture = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self.pano_widget = PanoramaxWidget()
        layout.addWidget(self.pano_widget, 1)

        # said over the picture, which keeps the height of the other one
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet(HINT_STYLE)
        self.hint.setVisible(False)
        self.hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        over = QVBoxLayout(self.pano_widget)
        over.setContentsMargins(6, 6, 6, 6)
        over.addWidget(self.hint)
        over.addStretch(1)

        #: the row of this picture, which the viewer puts beside the one of the
        #: main picture
        self.under = QWidget()
        self.bar = QHBoxLayout(self.under)
        self.bar.setContentsMargins(0, 0, 0, 0)
        self.bar.setSpacing(4)
        layout.addWidget(self.under)
        #: given by the viewer: the button which lets go of the picture
        self.unpin_holder = QWidget()
        self.header = QLabel()
        self.header.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self.header.setWordWrap(True)
        self.header.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.header.setText(self.tr("No picture pinned yet."))

        self.object_row = QWidget()
        row = QHBoxLayout(self.object_row)
        row.setContentsMargins(0, 0, 0, 0)
        self.btn_object_previous = QToolButton()
        self.btn_object_previous.setStyleSheet(SECONDARY)
        self.btn_object_previous.setText("\u2039")
        self.btn_object_previous.setToolTip(self.tr("Previous photo of this object"))
        self.btn_object_previous.clicked.connect(lambda: self.stepped.emit(-1))
        self.lbl_object = QLabel()
        self.lbl_object.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.btn_object_next = QToolButton()
        self.btn_object_next.setStyleSheet(SECONDARY)
        self.btn_object_next.setText("\u203a")
        self.btn_object_next.setToolTip(self.tr("Next photo of this object"))
        self.btn_object_next.clicked.connect(lambda: self.stepped.emit(1))
        row.addWidget(self.btn_object_previous)
        row.addWidget(self.lbl_object, 1)
        row.addWidget(self.btn_object_next)
        self.object_row.setVisible(False)
        self.bar.addStretch(0)  # keeps the row to the right without the header
        self.bar.addWidget(self.header, 1)
        self.bar.addWidget(self.object_row)

    def take_unpin(self, holder: QWidget) -> None:
        """Put the button which lets go of the picture under it."""
        self.unpin_holder = holder
        holder.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        self.bar.addWidget(holder)

    def set_object_pictures(self, position: int, count: int) -> None:
        """Offer the other pictures of the object looked at.

        :param position: rank of the one shown here, 0 when this view shows
            something else
        :param count: how many there are besides the main picture
        """
        # the only one there is, and it is already here: nothing to leaf through
        self.object_row.setVisible(count > 1 or (count == 1 and not position))
        if position:
            text = self.tr("Other photo of the object: {0}/{1}").format(position, count)
        else:
            text = self.tr("Photos of this object: {}").format(count)
        self.lbl_object.setText(text)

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

    def show_neighbour(
        self, picture, pixmap, field_of_view, heading, of_object: bool = False
    ) -> None:
        """Show the picture beside the one of the main viewer.

        :param of_object: it is another picture of the object looked at, not the
            one which follows
        """
        self.pin(picture, pixmap, field_of_view, heading)
        title = (
            self.tr("Same object: photo {}") if of_object else self.tr("Next: photo {}")
        )
        self.pano_widget.set_title(title.format(self._name(picture)))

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
