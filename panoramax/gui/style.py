"""How buttons and messages look, with the icons of QGIS."""

from __future__ import annotations

import re

from qgis.core import QgsApplication
from qgis.PyQt.QtCore import QLocale, QSize, Qt
from qgis.PyQt.QtGui import QColor, QIcon, QPainter, QTextDocument
from qgis.PyQt.QtWidgets import QAbstractButton, QLabel

ICON_PX = 16
#: what makes a message rich text rather than a plain sentence
_TAG = re.compile(r"</?[a-zA-Z][^>]*>")
#: a decimal number, not a piece of "1.6.0" or of "07.12.2026"
_DECIMAL = re.compile(r"(?<![\d.])(\d+)\.(\d+)(?!\.?\d)")

_BUTTON = (
    "QAbstractButton {{border: 1px solid {border}; border-radius: 4px; "
    "padding: 4px 10px; background-color: {back}; color: {text};}}"
    "QAbstractButton:hover {{background-color: {hover};}}"
    "QAbstractButton:pressed, QAbstractButton:checked {{background-color: {down};}}"
    "QAbstractButton:disabled {{color: palette(mid); background-color: transparent;}}"
)
#: the one action which moves the capture forward
PRIMARY = (
    "QPushButton {border: 1px solid #1f4e8c; border-radius: 4px; "
    "padding: 4px 14px; background-color: #1f4e8c; color: white; font-weight: bold;}"
    "QPushButton:hover {background-color: #2a62ab;}"
    "QPushButton:disabled {background-color: palette(button); color: palette(mid); "
    "border-color: palette(mid);}"
)
#: the other actions
SECONDARY = _BUTTON.format(
    border="palette(mid)",
    back="palette(button)",
    text="palette(button-text)",
    hover="palette(light)",
    down="palette(midlight)",
)
#: throws work away: told apart without shouting
QUIET = _BUTTON.format(
    border="transparent",
    back="transparent",
    text="#9b2c2c",
    hover="#fdecec",
    down="#f9d5d5",
)

#: the bar under each picture, the same height so that they stay level
BAR_PX = 50

#: what the operator is doing -> (colour of the mode, its pale tint, its text)
MODES = {
    "new": ("#185fa5", "#e6f1fb", "#0c447c"),
    "found": ("#993c1d", "#faece7", "#712b13"),
}


def mode_look(mode: str) -> str:
    """One of the two buttons choosing what is done, filled when chosen."""
    colour, tint, _text = MODES[mode]
    return (
        "QPushButton {border: 1px solid palette(mid); border-radius: 4px; "
        "padding: 5px 8px; background-color: palette(button); "
        "color: palette(button-text);}"
        "QPushButton:hover {background-color: %s; color: %s;}"
        "QPushButton:checked {background-color: %s; border-color: %s; color: white; "
        "font-weight: bold;}"
        "QPushButton:disabled {color: palette(mid);}"
    ) % (tint, colour, colour, colour)


#: kind of message -> (background, text, edge, icon of QGIS)
TONES = {
    # what to do now
    "step": ("#eef3fb", "#14345c", "#1f4e8c", "cursors/mCrossHair.svg"),
    "info": ("#f5f6f8", "#37404a", "#9aa5b1", "propertyicons/metadata.svg"),
    "success": ("#edf7ed", "#1b5e20", "#4c9a50", "mIconSuccess.svg"),
    "warning": ("#fff4e5", "#7a3d00", "#f08c00", "mIconWarning.svg"),
    "error": ("#fdecea", "#8c1d18", "#d93025", "mIconCritical.svg"),
}


def icon(name: str) -> QIcon:
    """An icon of the QGIS theme."""
    if not name.endswith(".svg"):
        name += ".svg"
    return QgsApplication.getThemeIcon("/" + name)


def white_icon(name: str) -> QIcon:
    """The shape of an icon in white, to sit on a filled button."""
    pixmap = icon(name).pixmap(QSize(ICON_PX * 2, ICON_PX * 2))
    if pixmap.isNull():
        return QIcon()
    painter = QPainter(pixmap)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(pixmap.rect(), QColor("white"))
    painter.end()
    return QIcon(pixmap)


def dress(button: QAbstractButton, look: str, name: str = "", tip: str = "") -> None:
    """Give a button its look and its icon.

    :param look: PRIMARY, SECONDARY or QUIET
    :param name: icon of the QGIS theme, none when empty
    """
    button.setStyleSheet(look)
    if name:
        button.setIcon(white_icon(name) if look == PRIMARY else icon(name))
        button.setIconSize(QSize(ICON_PX, ICON_PX))
    if tip:
        button.setToolTip(tip)


def localised(text: str) -> str:
    """Write the decimals of a sentence the way the user's language does.

    Numbers with a single point only, outside the tags: neither a version nor
    a date nor a style of the markup is touched.
    """
    mark = QLocale().decimalPoint()
    if mark == "." or not text:
        return text
    parts = re.split(f"({_TAG.pattern})", text)
    parts[::2] = [_DECIMAL.sub(rf"\1{mark}\2", part) for part in parts[::2]]
    return "".join(parts)


class Message(QLabel):
    """A wrapped text with an icon and an edge telling what kind it is."""

    def __init__(self, tone: str = "info", parent=None, plain: bool = False) -> None:
        super().__init__(parent)
        self.setWordWrap(True)
        #: in the bar under the pictures, what is not a warning is a plain line
        self.plain = plain
        self.tone = ""
        self._pixmap = None
        self.set_tone(tone)

    def setText(self, text: str) -> None:  # noqa: N802
        super().setText(localised(text))

    def set_tone(self, tone: str) -> None:
        if tone == self.tone:
            return
        self.tone = tone if tone in TONES else "info"
        back, text, edge, name = TONES[self.tone]
        if self.plain and self.tone in ("step", "info"):
            self._pixmap = None
            self.setAlignment(Qt.AlignmentFlag.AlignCenter)
            weight = "bold" if self.tone == "step" else "normal"
            self.setStyleSheet(
                f"QLabel {{background: transparent; font-weight: {weight}; "
                "padding: 1px 4px;}"
            )
            return
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self._pixmap = icon(name).pixmap(QSize(ICON_PX, ICON_PX))
        self.setStyleSheet(
            f"QLabel {{background-color: {back}; color: {text}; border: none; "
            f"border-left: 3px solid {edge}; border-radius: 3px; "
            f"padding: 5px 8px 5px {ICON_PX + 14}px;}}"
        )

    def line_width(self) -> int | None:
        """What the text takes on one line, None when it must keep its own."""
        if not self.plain or self.tone not in ("step", "info"):
            return None
        self.ensurePolished()
        font = self.font()
        font.setBold(self.tone == "step")
        document = QTextDocument()
        document.setDocumentMargin(0)
        document.setDefaultFont(font)
        if _TAG.search(self.text()):  # PyQt6 has no Qt.mightBeRichText
            document.setHtml(self.text())
        else:
            document.setPlainText(self.text())
        return int(document.idealWidth()) + 12  # the padding of the label

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        if self._pixmap is None or self._pixmap.isNull():
            return
        painter = QPainter(self)
        painter.drawPixmap(9, (self.height() - ICON_PX) // 2, ICON_PX, ICON_PX,
                           self._pixmap)  # fmt: skip
