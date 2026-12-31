#! python3  # noqa: E265

"""The look shared with StreetCam2Panoramax: the blues of Panoramax, one colour
per kind of action with an icon on each button, one text scale, and texts which
are never squeezed.

Adapted from the ui.py of StreetCam2Panoramax. The kind of a button is given by
the caller rather than guessed from its words, which change with the language.

Filled blue: what moves the work forward. Blue outline: going elsewhere and side
actions. Red outline: what removes. No size is set in pixels for a text: all
follow the font of QGIS.
"""

from __future__ import annotations

from qgis.PyQt.QtCore import QByteArray, QEvent, QObject, QSize, Qt
from qgis.PyQt.QtGui import QFont, QIcon, QPainter, QPixmap
from qgis.PyQt.QtSvg import QSvgRenderer
from qgis.PyQt.QtWidgets import (
    QAbstractButton,
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

# the blues of the Panoramax site: bright, night, pale
BLUE, NIGHT, PALE, HOVER = "#2954e9", "#0a1f69", "#f2f5ff", "#d7dffc"
RED, WHITE, GREY = "#b71c1c", "#ffffff", "#7b8190"
GREEN, MUTED = "#1f7a45", "#55626d"

#: points added to the font of QGIS: titles and lists, then information texts
LARGER, TEXT = 2.0, 1.0

_PATHS = {
    "camera": '<path d="M5 15h9l4-6h12l4 6h9v26H5z"/><circle cx="24" cy="27" r="8"/>',
    "check": '<path d="M7 25l11 11 23-24"/>',
    "cross": '<path d="M11 11l26 26M37 11L11 37"/>',
    "left": '<path d="M40 24H9M20 12L8 24l12 12"/>',
    "right": '<path d="M8 24h31M28 12l12 12-12 12"/>',
    "zoom": '<circle cx="20" cy="20" r="13"/><path d="M30 30l12 12"/>',
    "rectangle": '<path d="M8 12h32v24H8z"/>',
    "polygon": '<path d="M16 10h26L32 38H6z"/>',
    "edit": '<path d="M8 40l3-11L33 7l8 8-22 22zM28 12l8 8"/>',
    "export": '<path d="M24 31V7M13 18L24 7l11 11M7 33v8h34v-8"/>',
    "eye": '<path d="M4 24s8-13 20-13 20 13 20 13-8 13-20 13S4 24 4 24z"/>'
    '<circle cx="24" cy="24" r="6"/>',
    "help": '<circle cx="24" cy="24" r="19"/><path d="M18 19a6 6 0 1112 2c-2 3-6 3-6 '
    '8M24 36v1"/>',
    "import": '<path d="M24 7v24M13 21l11 11 11-11M7 33v8h34v-8"/>',
    "list": '<path d="M17 12h26M17 24h26M17 36h26M6 12h2M6 24h2M6 36h2"/>',
    "pin": '<path d="M24 5c-8 0-13 6-13 13 0 10 13 25 13 25s13-15 13-25c0-7-5-13-13-13z"/>'
    '<circle cx="24" cy="18" r="4"/>',
    "plus": '<path d="M24 8v32M8 24h32"/>',
    "refresh": '<path d="M39 18a16 16 0 10 1 11M41 6v13H28"/>',
    "ruler": '<path d="M5 33L33 5l10 10-28 28zM13 27l5 5M20 20l5 5M27 13l5 5"/>',
    "target": '<circle cx="24" cy="24" r="14"/><circle cx="24" cy="24" r="4"/>'
    '<path d="M24 3v10M24 35v10M3 24h10M35 24h10"/>',
    "trash": '<path d="M7 12h34M18 12V6h12v6M11 12l3 31h20l3-31M20 20v15M28 20v15"/>',
    "undo": '<path d="M17 9L7 19l10 10M7 19h21a12 12 0 010 24h-9"/>',
}

_SHAPE = "border-radius: 4px; padding: 5px 8px;"
_OFF = "color: #4a5578; background: #e6e9f4; border: 1px solid #9aa8d0;"
CSS = {
    "main": "QPushButton, QToolButton {background: %s; color: white; "
    "border: 1px solid %s; %s} "
    "QPushButton:hover, QToolButton:hover {background: %s;} "
    "QPushButton:disabled, QToolButton:disabled {%s}"
    % (BLUE, BLUE, _SHAPE, NIGHT, _OFF),
    "secondary": "QPushButton, QToolButton {background: white; color: %s; "
    "border: 1px solid %s; %s} "
    "QPushButton:hover, QToolButton:hover {background: %s;} "
    "QPushButton:checked {background: %s; color: white;} "
    "QPushButton:disabled, QToolButton:disabled {%s}"
    % (BLUE, BLUE, _SHAPE, HOVER, BLUE, _OFF),
    "danger": "QPushButton, QToolButton {background: white; color: %s; "
    "border: 1px solid %s; %s} "
    "QPushButton:hover, QToolButton:hover {background: #ffebee;} "
    "QPushButton:disabled, QToolButton:disabled {%s}" % (RED, RED, _SHAPE, _OFF),
}
_INK = {"main": WHITE, "secondary": BLUE, "danger": RED}


def _pixmap(svg: str, width: int, height: int) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pixmap = QPixmap(width, height)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return pixmap


def icon(name: str, color: str = WHITE) -> QIcon:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" fill="none" '
        'stroke="%s" stroke-width="3.5" stroke-linecap="round" '
        'stroke-linejoin="round">%s</svg>' % (color, _PATHS[name])
    )
    return QIcon(_pixmap(svg, 96, 96))


def font(bold: bool = False, extra: float = LARGER) -> QFont:
    found = QFont(QApplication.font())
    found.setPointSizeF(found.pointSizeF() + extra)
    found.setBold(bold)
    return found


def _dress(button: QAbstractButton, kind: str, name: str) -> None:
    button.setStyleSheet(CSS[kind])
    # weight by setFont: written in the style sheet, Qt clips the label
    button.setFont(font(bold=kind == "main", extra=0.0))
    if not name:
        return
    picture = icon(name, _INK[kind])
    if button.isCheckable():  # blue at rest, white on the blue of a pressed one
        picture.addPixmap(
            icon(name, WHITE).pixmap(96, 96), QIcon.Mode.Normal, QIcon.State.On
        )
    button.setIcon(picture)
    button.setIconSize(QSize(18, 18))


def main(button: QAbstractButton, name: str = "") -> None:
    """What moves the work forward."""
    _dress(button, "main", name)


def secondary(button: QAbstractButton, name: str = "") -> None:
    """Going elsewhere, or a side action."""
    _dress(button, "secondary", name)


def danger(button: QAbstractButton, name: str = "") -> None:
    """What removes."""
    _dress(button, "danger", name)


def tile(text: str, name: str, kind: str = "main") -> QToolButton:
    """A large square button, the icon over its label: the gestures of a block,
    side by side."""
    button = QToolButton()
    button.setText(text)
    button.setIconSize(QSize(28, 28))
    button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
    button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    retile(button, name, kind)
    return button


def retile(button: QToolButton, name: str, kind: str) -> None:
    """Give a tile its kind, which changes with what is next to be done."""
    button.setIcon(icon(name, _INK[kind]))
    # narrow sides: two or three of them share a narrow panel
    button.setStyleSheet(CSS[kind].replace("padding: 5px 8px", "padding: 6px 2px"))
    button.setFont(font(bold=kind == "main", extra=0.0))


def heading(label: QLabel) -> None:
    """The title of a part: one size, one weight, one blue everywhere."""
    label.setFont(font(bold=True))
    label.setStyleSheet("color: %s; margin-top: 6px;" % NIGHT)
    label.setProperty("heading", True)  # see frame_sections


#: the edge of a framed block, and of the two sides of the panel
EDGE = "#aab6ea"


class Card(QFrame):
    """A framed block, so that one sees where it starts and where it ends."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("section")
        self.setStyleSheet(
            "QFrame#section {background: white; border: 1px solid %s; "
            "border-radius: 6px;}" % EDGE
        )
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(8, 2, 8, 8)

    def hold(self, layout, index: int) -> None:
        """Take what a layout holds at ``index``: a widget, or a layout.

        Never by takeAt: Python would own the item, and destroy it some day.
        """
        item = layout.itemAt(index)
        widget = item.widget()
        if widget is None:
            child = item.layout()
            layout.removeItem(child)
            child.setParent(None)
            self.box.addLayout(child)
            return
        layout.removeWidget(widget)
        if widget.property("heading"):  # underlined: the head of the block
            widget.setStyleSheet(
                "color: %s; border: none; border-bottom: 1px solid %s; "
                "padding: 4px 0;" % (NIGHT, HOVER)
            )
        hidden = widget.isHidden()
        self.box.addWidget(widget)
        widget.setVisible(not hidden)  # moving it must not show or hide it


def boxed(*layouts_or_widgets) -> Card:
    """A frame around blocks which have no heading."""
    card = Card()
    for found in layouts_or_widgets:
        if isinstance(found, QWidget):
            card.box.addWidget(found)
        else:
            card.box.addLayout(found)
    return card


def frame_sections(layout) -> None:
    """Frame each heading of a page with what follows it, up to the next one."""
    index = 0
    while index < layout.count():
        widget = layout.itemAt(index).widget()
        if widget is None or not widget.property("heading"):
            index += 1
            continue
        card = Card()
        empty = True
        while index < layout.count():
            item = layout.itemAt(index)
            found = item.widget()
            if item.spacerItem() is not None:
                break
            if found is not None and not empty:
                if found.property("heading") or found.findChild(Card) is not None:
                    break
            card.hold(layout, index)
            empty = False
        layout.insertWidget(index, card)
        index += 1


class Label(QLabel):
    """A wrapped text never squeezed by its neighbours: its least height follows
    what it holds, the panel scrolls rather than cutting it."""

    _fitting = False

    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setWordWrap(True)
        self.setFont(font(extra=TEXT))
        if text:
            self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 - Qt name
        super().setText(text)
        self._fit()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt name
        super().resizeEvent(event)
        self._fit()

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt name
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._fit()

    def _fit(self) -> None:
        if self._fitting or not self.wordWrap() or self.width() <= 0:
            return
        self._fitting = True
        self.setMinimumHeight(0)  # else heightForWidth never comes back down
        self.setMinimumHeight(max(0, self.heightForWidth(self.width())))
        self._fitting = False


#: the mark of the extension: a street in perspective and an object digitised
_MARK = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">'
    '<rect width="48" height="48" rx="10" fill="%s"/>'
    '<path d="M6 44L19 25h10l13 19z" fill="%s"/>'
    '<path d="M12 21L24 9l13 8-4 14-17-1z" fill="none" stroke="#ffffff" '
    'stroke-width="2.5" stroke-linejoin="round"/>'
    '<g fill="%s" stroke="#ffffff" stroke-width="2">'
    '<circle cx="12" cy="21" r="3.5"/><circle cx="24" cy="9" r="3.5"/>'
    '<circle cx="37" cy="17" r="3.5"/><circle cx="33" cy="31" r="3.5"/>'
    '<circle cx="16" cy="30" r="3.5"/></g></svg>'
) % (NIGHT, BLUE, BLUE)


def mark_icon() -> QIcon:
    """The square mark of the plugin, for the button of the toolbar."""
    return QIcon(_pixmap(_MARK, 64, 64))


def brand(name: str) -> QWidget:
    """The head of the panel, as on the Panoramax site: the square mark, then
    the name, very bold, in night blue."""
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(4, 2, 4, 2)
    layout.setSpacing(8)
    title = QLabel(name)
    face = font(bold=True, extra=5.0)
    face.setWeight(QFont.Weight.ExtraBold)
    title.setFont(face)
    title.setStyleSheet("color: %s;" % NIGHT)
    size = title.fontMetrics().height() + 6
    pixmap = _pixmap(_MARK, size * 2, size * 2)
    pixmap.setDevicePixelRatio(2)
    mark = QLabel()
    mark.setPixmap(pixmap)
    layout.addWidget(mark)
    layout.addWidget(title, 1)
    return row


#: (points added to the font of QGIS, side margin): from roomy to tight
_TAB_SIZES = ((1.5, 12), (1.0, 9), (0.5, 7), (0.0, 5), (-0.5, 3), (-0.5, 1))


class _TabFit(QObject):
    """Bold tabs, the chosen one filled blue, at the largest size which shows
    every name whole."""

    def __init__(self, bar, holder: QWidget) -> None:
        super().__init__(bar)
        self.bar, self.holder = bar, holder
        holder.installEventFilter(self)
        bar.setElideMode(Qt.TextElideMode.ElideNone)
        self.fit()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 - Qt name
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self.fit()
        return False

    def fit(self) -> None:
        for extra, margin in _TAB_SIZES:
            face = font(bold=True, extra=extra)
            self.bar.setFont(face)  # on the bar itself: the widths are then right
            self.bar.setStyleSheet(
                "QTabBar::tab {background: white; color: %s; border: 1px solid %s; "
                "border-top-left-radius: 4px; border-top-right-radius: 4px; "
                "padding: 6px %dpx; margin-right: 2px;} "
                "QTabBar::tab:selected {background: %s; color: white;} "
                "QTabBar::tab:hover:!selected {background: %s;}"
                % (BLUE, BLUE, margin, BLUE, HOVER)
            )
            if self.bar.sizeHint().width() <= self.holder.width():
                break  # else tighter; at the last one Qt scrolls


def fit_tabs(tabs, holder: QWidget | None = None) -> None:
    """Style a QTabWidget, or a QTabBar measured against the widget holding it."""
    if isinstance(tabs, QTabWidget):
        holder, tabs = holder or tabs, tabs.tabBar()
    fitter = getattr(tabs, "_fitter", None)
    if fitter is None:
        tabs._fitter = _TabFit(tabs, holder)
    else:
        fitter.fit()
