#! python3  # noqa: E265

"""The coloured dot which tells which model something comes from."""

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QIcon, QPainter, QPixmap

SIZE = 12


def dot_icon(colours: list) -> QIcon:
    """A dot of one colour, or shared between those of several models."""
    pixmap = QPixmap(SIZE * 2, SIZE * 2)  # sharp on dense screens
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    share = 360 * 16 // len(colours)
    for number, colour in enumerate(colours):
        painter.setBrush(QColor(colour))
        painter.drawPie(2, 2, SIZE * 2 - 4, SIZE * 2 - 4, 90 * 16 + number * share, share)
    painter.end()
    return QIcon(pixmap)


def dot_html(colour: str) -> str:
    """The same dot inside a rich text."""
    return f'<span style="color:{colour}; font-size:15px;">\u25cf</span>'
