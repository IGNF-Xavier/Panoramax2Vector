"""The attributes of an object, filled in before it is added to its layer."""

from __future__ import annotations

from qgis.core import QgsVectorLayerUtils
from qgis.gui import QgsGui
from qgis.PyQt.QtCore import pyqtSignal
from qgis.PyQt.QtWidgets import QFormLayout, QWidget

from panoramax2vector.logic.model_layers import (
    LOCATION_FIELDS,
    MEASURED_FIELDS,
    SURFACE_FIELD,
)

#: fields the capture, the geocoding or the sign answer fill themselves
FILLED = {field.name for field in MEASURED_FIELDS + LOCATION_FIELDS} | {
    SURFACE_FIELD.name,
    "fid",
    "precisionPlanimetrique",
    "dateLeve",
    "urlMedia",
    "hauteurObsPoseSol",
    "code_panneau",
    "plaquette",
}


class ObjectFields(QWidget):
    """One editor per attribute, the same as in the form of the layer."""

    #: (name of the field, value typed by the operator)
    edited = pyqtSignal(str, object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._form = QFormLayout(self)
        self._form.setContentsMargins(0, 0, 0, 0)
        self._form.setVerticalSpacing(3)
        self._form.setHorizontalSpacing(6)
        #: name of the field to its editor
        self.editors: dict = {}

    def clear(self) -> None:
        self.editors = {}
        while self._form.rowCount():
            self._form.removeRow(0)
        self.setVisible(False)

    def show_fields(self, layer, skip: str, values: dict) -> None:
        """Offer the attributes of a layer.

        :param skip: field of the type, chosen above
        :param values: what is known already, by name of field
        """
        self.clear()
        if layer is None:
            return
        feature = QgsVectorLayerUtils.createFeature(layer)
        for name, value in values.items():
            index = layer.fields().lookupField(name)
            if index >= 0:
                feature.setAttribute(index, value)
        registry = QgsGui.editorWidgetRegistry()
        keys = set(layer.primaryKeyAttributes())
        for index, field in enumerate(layer.fields()):
            name = field.name()
            if name in FILLED or name == skip or index in keys:
                continue
            setup = layer.editorWidgetSetup(index)
            if not setup.type():
                setup = registry.findBest(layer, name)
            if setup.type() == "Hidden":
                continue
            wrapper = registry.create(
                setup.type(), layer, index, setup.config(), None, self
            )
            if wrapper is None:
                continue
            editor = wrapper.widget()
            wrapper.setFeature(feature)
            wrapper.valuesChanged.connect(
                lambda value, _others=None, name=name: self.edited.emit(name, value)
            )
            self._form.addRow(layer.attributeDisplayName(index), editor)
            self.editors[name] = wrapper
        self.setVisible(bool(self.editors))
