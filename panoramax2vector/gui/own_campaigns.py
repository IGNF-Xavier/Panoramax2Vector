#! python3  # noqa: E265

"""The campaigns of the user, told apart on the map.

The tiles of Panoramax say whose each street and picture is. The account is taken
from a picture the user says is theirs: nothing is asked of the server, no login
is needed.
"""

from __future__ import annotations

from qgis.core import (
    QgsExpression,
    QgsLineSymbol,
    QgsMarkerSymbol,
    QgsVectorTileBasicRenderer,
    QgsVectorTileBasicRendererStyle,
    QgsWkbTypes,
)
from qgis.PyQt.QtGui import QColor

from panoramax2vector.gui import ui

#: the styles added for the user, found again by the start of their name
MINE = "p2v_mine_"
#: how much of the others is left once the user has their own colour
PALE = 0.45
#: the orange of Panoramax: that of the others, as the legend says
ORANGE = "#ff6f00"


def _mine(layer_name: str, account_id: str) -> QgsVectorTileBasicRendererStyle:
    if layer_name == "sequences":
        kind = QgsWkbTypes.GeometryType.LineGeometry
        symbol = QgsLineSymbol.createSimple({"color": ui.BLUE, "width": "1.3"})
    else:
        kind = QgsWkbTypes.GeometryType.PointGeometry
        symbol = QgsMarkerSymbol.createSimple(
            {
                "color": ui.BLUE,
                "size": "3.4",
                "outline_color": "#ffffff",
                "outline_width": "0.4",
            }
        )
    style = QgsVectorTileBasicRendererStyle(MINE + layer_name, layer_name, kind)
    style.setFilterExpression(
        '"account_id" = %s' % QgsExpression.quotedValue(account_id)
    )
    style.setSymbol(symbol)
    return style


def mark(layer, account_id: str, only_mine: bool = False) -> None:
    """Draw the campaigns of ``account_id`` in blue over the others.

    :param layer: the vector tile layer of the instance
    :param account_id: empty to give every campaign its look back
    :param only_mine: hide what belongs to the others
    """
    renderer = layer.renderer()
    if not isinstance(renderer, QgsVectorTileBasicRenderer):
        return
    styles = [s for s in renderer.styles() if not s.styleName().startswith(MINE)]
    for style in styles:
        symbol = style.symbol()
        if symbol is not None:
            symbol = symbol.clone()
            if account_id:
                symbol.setColor(QColor(ORANGE))
            symbol.setOpacity(PALE if account_id else 1.0)
            style.setSymbol(symbol)
        style.setEnabled(not (account_id and only_mine))
    if account_id:
        # drawn last, so over the others
        styles += [_mine(name, account_id) for name in ("sequences", "pictures")]
    changed = renderer.clone()
    changed.setStyles(styles)
    layer.setRenderer(changed)
    layer.triggerRepaint()
