"""Under the pictures: what to do now, and the buttons which do it."""

from __future__ import annotations

from qgis.PyQt.QtCore import QEvent, QSize, Qt
from qgis.PyQt.QtWidgets import (
    QAbstractButton,
    QBoxLayout,
    QGridLayout,
    QHBoxLayout,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.gui.style import MODES

#: kept whatever is said, so that the pictures do not move at every step: a line
#: of text and one of buttons, more where the bar is too narrow for that
ROW_PX = 64
NARROW_ROW_PX = 80
NARROW_PX = 900
#: between two messages sharing a line
GAP_PX = 10
#: buttons side by side before a second line is taken
PER_LINE_PX = 90
#: kept free: a button squeezed by a few pixels loses the end of its label
MARGIN_PX = 12


class _Buttons(QWidget):
    """Buttons centred, on a second line when the bar is too narrow."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)  # it would be taken from the last button
        outer.addStretch(1)
        self._grid = QGridLayout()
        self._grid.setSpacing(4)
        outer.addLayout(self._grid)
        outer.addStretch(1)
        self.buttons: list = []
        self._columns = 0

    def add(self, button: QAbstractButton) -> None:
        hidden = button.isHidden() and button.testAttribute(
            Qt.WidgetAttribute.WA_WState_ExplicitShowHide
        )
        button.setParent(self)
        button.setVisible(not hidden)  # shown with the bar
        button.installEventFilter(self)
        self.buttons.append(button)
        self._columns = 0
        self.arrange(self.width())

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if event.type() in (QEvent.Type.ShowToParent, QEvent.Type.HideToParent):
            self.arrange(self.width())  # a button came or went
        return super().eventFilter(watched, event)

    def event(self, event) -> bool:  # noqa: N802
        handled = super().event(event)
        if event.type() == QEvent.Type.LayoutRequest:  # a label got longer
            self.arrange(self.width())
        return handled

    def arrange(self, width: int) -> None:
        """Lay the buttons out for this width, the way forward last."""
        shown = [b for b in self.buttons if not b.isHidden()]
        needed = sum(b.sizeHint().width() + 4 for b in shown)
        columns = len(shown) or 1
        if width > PER_LINE_PX and needed > width - MARGIN_PX:
            columns = max(1, (columns + 1) // 2)
        order = tuple(id(b) for b in shown)
        if (columns, order) == self._columns:
            return
        self._columns = (columns, order)
        while self._grid.count():
            self._grid.takeAt(0)
        for position, button in enumerate(shown):
            self._grid.addWidget(button, position // columns, position % columns)


class ActionBar(QWidget):
    """The instruction, and under it the buttons of what is going on.

    The buttons which throw work away come first, the one which moves on last.
    The colour of the bar is the one of the mode.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Panoramax2VectorActions")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 5, 8, 6)
        layout.setSpacing(4)
        layout.addStretch(1)
        self.messages = QBoxLayout(QBoxLayout.Direction.TopToBottom)
        self.messages.setSpacing(2)
        layout.addLayout(self.messages)
        #: aiming at an object, aiming again while its form is open, answering
        #: about an object of the pictures, saying why it is set aside
        self.groups = {name: _Buttons() for name in ("capture", "form", "found", "why")}
        for name, group in self.groups.items():
            group.setVisible(name == "capture")
            layout.addWidget(group)
        layout.addStretch(1)
        self.capture, self.form = self.groups["capture"], self.groups["form"]
        self.mode = ""
        #: nothing to say nor to press: the room is kept, not the colour
        self.blank = False
        self.set_mode("new")
        self.setMinimumHeight(ROW_PX)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def add(self, button: QAbstractButton, group: str = "capture") -> None:
        """Append a button, to the right of the ones already there."""
        self.groups[group].add(button)

    def set_mode(self, mode: str) -> None:
        if mode != self.mode:
            self.mode = mode
            self._paint()

    def _paint(self) -> None:
        background, text = MODES[self.mode][1:]
        self.setStyleSheet(
            "QWidget#Panoramax2VectorActions {background-color: %s; border-radius: 4px;}"
            "QWidget#Panoramax2VectorActions QLabel {color: %s;}"
            % ("transparent" if self.blank else background, text)
        )

    def _check_blank(self) -> None:
        shown = any(
            not self.messages.itemAt(rank).widget().isHidden()
            for rank in range(self.messages.count())
        ) or any(
            not group.isHidden() and any(not b.isHidden() for b in group.buttons)
            for group in self.groups.values()
        )
        if self.blank == shown:
            self.blank = not shown
            self._paint()

    def show_group(self, name: str) -> None:
        """One of the groups, or none while another page has its buttons."""
        for key, group in self.groups.items():
            group.setVisible(key == name)
        self.arrange()
        self._check_blank()

    def arrange_messages(self) -> None:
        """Plain lines share one when they fit: the pictures get the height."""
        labels = [
            self.messages.itemAt(rank).widget() for rank in range(self.messages.count())
        ]
        widths = [label.line_width() for label in labels if not label.isHidden()]
        side = (
            len(widths) > 1
            and None not in widths
            and sum(widths) + GAP_PX * (len(widths) - 1) <= self.width() - 16
        )
        self.messages.setDirection(
            QBoxLayout.Direction.LeftToRight
            if side
            else QBoxLayout.Direction.TopToBottom
        )
        self.messages.setSpacing(GAP_PX if side else 2)
        self.messages.setAlignment(
            Qt.AlignmentFlag.AlignHCenter if side else Qt.AlignmentFlag(0)
        )
        for label in labels:
            label.setWordWrap(not side)

    def arrange(self) -> None:
        """Buttons may have been shown or hidden."""
        for group in self.groups.values():
            group.arrange(self.width() - 16)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        # the buttons must not stop the panel from being narrowed
        return QSize(240, super().minimumSizeHint().height())

    def event(self, event) -> bool:  # noqa: N802
        handled = super().event(event)
        if event.type() == QEvent.Type.LayoutRequest:  # a message changed
            self.arrange_messages()
            self._check_blank()
        return handled

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.setMinimumHeight(NARROW_ROW_PX if self.width() < NARROW_PX else ROW_PX)
        self.arrange_messages()
        self.arrange()
