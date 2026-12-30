#! python3  # noqa: E265

"""Field types, spelled as each version of QGIS expects them."""

from qgis.core import Qgis
from qgis.PyQt.QtCore import QVariant

# QgsField takes QMetaType values from QGIS 3.38, QVariant ones before
if Qgis.QGIS_VERSION_INT >= 33800:
    from qgis.PyQt.QtCore import QMetaType

    STRING = QMetaType.Type.QString
    DOUBLE = QMetaType.Type.Double
    BOOLEAN = QMetaType.Type.Bool
    INTEGER = QMetaType.Type.Int
    DATE = QMetaType.Type.QDate
else:
    STRING = QVariant.String
    DOUBLE = QVariant.Double
    BOOLEAN = QVariant.Bool
    INTEGER = QVariant.Int
    DATE = QVariant.Date
