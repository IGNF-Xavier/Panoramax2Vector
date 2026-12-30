#! python3  # noqa: E265

"""Editor of a capture data model: its layers, fields and lists of values.

It works on the JSON content itself, so that whatever it does not show
(standards, expressions) is kept untouched.
"""

from __future__ import annotations

import copy
import re

from qgis.PyQt.QtCore import QCoreApplication, Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.gui import ui
from panoramax2vector.gui.help import HelpBox
from panoramax2vector.gui.model_dots import dot_icon
from panoramax2vector.logic.data_model import (
    FIELD_TYPES,
    GEOMETRIES,
    ModelError,
    save_model,
)

#: Colours offered for a layer; any other can be typed.
COLOURS = (
    "#1e88e5", "#e53935", "#43a047", "#fb8c00", "#8e24aa", "#00897b",
    "#6d4c41", "#d81b60", "#fdd835", "#546e7a", "#000000",
)  # fmt: skip
#: Entry of the list column for a field holding its own values.
OWN_VALUES = "\u2026"


def slug(text: str) -> str:
    """A name a database accepts, from a title."""
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") or "layer"


def _look(button: QPushButton, removes: bool) -> None:
    """Red for what takes away, the plus for what adds."""
    if removes:
        ui.danger(button, "trash")
    else:
        ui.secondary(button, "plus")


class FieldTable(QWidget):
    """Fields of a layer, or the fields shared by all of them."""

    def __init__(self, lists, tr, parent=None) -> None:
        super().__init__(parent)
        self.lists = lists  # callable giving the names of the value lists
        self.tr_ = tr
        self.entries: list = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            [tr("Name"), tr("Label"), tr("Type"), tr("List"), tr("Required")]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table)
        row = QHBoxLayout()
        add = QPushButton(tr("Add a field"))
        ui.secondary(add, "plus")
        remove = QPushButton(tr("Remove the field"))
        ui.danger(remove, "trash")
        add.clicked.connect(self.add)
        remove.clicked.connect(self.remove)
        row.addWidget(add)
        row.addWidget(remove)
        row.addStretch(1)
        layout.addLayout(row)

    def load(self, entries: list) -> None:
        self.entries = entries
        self.table.setRowCount(0)
        for entry in entries:
            self._row(entry)

    def _row(self, entry: dict) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(entry.get("name", "")))
        self.table.setItem(row, 1, QTableWidgetItem(entry.get("label", "")))
        kind = QComboBox()
        kind.addItems(FIELD_TYPES)
        kind.setCurrentText(entry.get("type", "string"))
        self.table.setCellWidget(row, 2, kind)
        values = QComboBox()
        values.addItem("")
        values.addItems(self.lists())
        current = entry.get("values", "")
        if isinstance(current, list):
            values.addItem(OWN_VALUES)
            current = OWN_VALUES
        values.setCurrentText(current)
        self.table.setCellWidget(row, 3, values)
        required = QTableWidgetItem()
        required.setFlags(
            Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled
        )
        required.setCheckState(
            Qt.CheckState.Checked
            if entry.get("required")
            else Qt.CheckState.Unchecked
        )
        self.table.setItem(row, 4, required)

    def add(self) -> None:
        number = len(self.entries) + 1
        entry = {"name": f"champ_{number}", "type": "string", "label": ""}
        self.store()
        self.entries.append(entry)
        self._row(entry)
        self.table.selectRow(self.table.rowCount() - 1)
        self.table.scrollToBottom()

    def remove(self) -> None:
        row = self.table.currentRow()
        if 0 <= row < len(self.entries):
            self.store()
            del self.entries[row]
            self.table.removeRow(row)

    def store(self) -> None:
        """Write what the table shows back into the entries."""
        for row, entry in enumerate(self.entries):
            if row >= self.table.rowCount():
                break
            entry["name"] = self.table.item(row, 0).text().strip()
            label = self.table.item(row, 1).text().strip()
            if label:
                entry["label"] = label
            else:
                entry.pop("label", None)
            entry["type"] = self.table.cellWidget(row, 2).currentText()
            chosen = self.table.cellWidget(row, 3).currentText()
            if chosen != OWN_VALUES:
                if chosen:
                    entry["values"] = chosen
                else:
                    entry.pop("values", None)
            if self.table.item(row, 4).checkState() == Qt.CheckState.Checked:
                entry["required"] = True
            else:
                entry.pop("required", None)


class ModelEditor(QWidget):
    """Edit a model; nothing is written unless it can be used."""

    done = pyqtSignal(bool)  # True once saved, False when given up

    def __init__(self, content: dict, path=None, parent=None) -> None:
        """
        :param content: JSON content of the model, edited on a copy
        :param path: user file to replace, or None for a new one
        """
        super().__init__(parent)
        self.content = copy.deepcopy(content)
        self.content.setdefault("lists", {})
        self.content.setdefault("common", [])
        self.path = path
        self.saved_path = None
        self._layer = -1
        self._list = None
        self._build_ui()
        self.lst_layers.setCurrentRow(0)
        if self.lst_lists.count():
            self.lst_lists.setCurrentRow(0)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        title = QLabel(self.tr("Edit a data model"))
        ui.heading(title)
        outer.addWidget(title)
        outer.addWidget(HelpBox("editor"))
        head = QFormLayout()
        self.txt_name = QLineEdit(self.content.get("name", ""))
        head.addRow(self.tr("Model name"), self.txt_name)
        outer.addLayout(head)

        tabs = QTabWidget()
        outer.addWidget(tabs, 1)
        ui.fit_tabs(tabs)

        # -- layers
        page = QWidget()
        body = QVBoxLayout(page)
        self.lst_layers = QListWidget()
        self.lst_layers.setMaximumHeight(120)
        self.lst_layers.addItems([item["title"] for item in self.content["layers"]])
        body.addWidget(self.lst_layers)
        row = QHBoxLayout()
        for label, slot in (
            (self.tr("Add a layer"), self.add_layer),
            (self.tr("Remove the layer"), self.remove_layer),
        ):
            button = QPushButton(label)
            button.clicked.connect(slot)
            _look(button, slot == self.remove_layer)
            row.addWidget(button)
        row.addStretch(1)
        body.addLayout(row)

        form = QFormLayout()
        self.txt_title = QLineEdit()
        self.txt_title.textEdited.connect(self._rename_layer)
        form.addRow(self.tr("Title"), self.txt_title)
        self.cbo_geometry = QComboBox()
        self.cbo_geometry.addItems(GEOMETRIES)
        form.addRow(self.tr("Geometry"), self.cbo_geometry)
        self.cbo_colour = QComboBox()
        self.cbo_colour.setEditable(True)
        self.cbo_colour.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.cbo_colour.setToolTip(self.tr("Or type a code, #rrggbb"))
        for code in COLOURS:
            self.cbo_colour.addItem(dot_icon([code]), code)
        self.cbo_colour.lineEdit().editingFinished.connect(
            lambda: self._show_colour(self.cbo_colour.currentText())
        )
        form.addRow(self.tr("Colour"), self.cbo_colour)
        self.cbo_symbology = QComboBox()
        form.addRow(self.tr("One colour per value of"), self.cbo_symbology)
        body.addLayout(form)
        self.fields = FieldTable(self.list_names, self.tr)
        self.fields.setMinimumHeight(180)
        body.addWidget(self.fields, 1)
        tabs.addTab(page, self.tr("Layers and fields"))

        # -- value lists
        page = QWidget()
        body = QVBoxLayout(page)
        self.lst_lists = QListWidget()
        self.lst_lists.setMaximumHeight(120)
        self.lst_lists.addItems(self.list_names())
        body.addWidget(self.lst_lists)
        self.txt_list = QLineEdit()
        self.txt_list.setPlaceholderText(self.tr("Name of the list"))
        self.txt_list.returnPressed.connect(self.ask_list)
        body.addWidget(self.txt_list)
        row = QHBoxLayout()
        for label, slot in (
            (self.tr("Add a list"), self.ask_list),
            (self.tr("Remove the list"), self.remove_list),
        ):
            button = QPushButton(label)
            button.clicked.connect(lambda _=False, slot=slot: slot())
            _look(button, slot == self.remove_list)
            row.addWidget(button)
        row.addStretch(1)
        body.addLayout(row)
        self.tbl_values = QTableWidget(0, 2)
        self.tbl_values.setHorizontalHeaderLabels(
            [self.tr("Label shown"), self.tr("Value stored")]
        )
        self.tbl_values.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        body.addWidget(self.tbl_values, 1)
        row = QHBoxLayout()
        for label, slot in (
            (self.tr("Add a value"), self.add_value),
            (self.tr("Remove the value"), self.remove_value),
        ):
            button = QPushButton(label)
            button.clicked.connect(slot)
            _look(button, slot == self.remove_value)
            row.addWidget(button)
        row.addStretch(1)
        body.addLayout(row)
        tabs.addTab(page, self.tr("Lists of values"))

        # -- fields of every layer
        self.common = FieldTable(self.list_names, self.tr)
        self.common.load(self.content["common"])
        tabs.addTab(self.common, self.tr("Fields of every layer"))
        tabs.currentChanged.connect(lambda _: self._reload_lists_in_fields())

        note = ui.Label(
            self.tr(
                "Layers already created keep what they have: creating them again "
                "adds what is new and removes nothing."
            )
        )
        outer.addWidget(note)
        self.lbl_error = ui.Label()
        self.lbl_error.setStyleSheet("QLabel {color: #b71c1c;}")
        self.lbl_error.setVisible(False)
        outer.addWidget(self.lbl_error)
        row = QHBoxLayout()
        self.btn_save = QPushButton(self.tr("Save the model"))
        ui.main(self.btn_save, "check")
        self.btn_save.clicked.connect(lambda _=False: self.save())
        self.btn_cancel = QPushButton(self.tr("Cancel"))
        ui.secondary(self.btn_cancel, "cross")
        self.btn_cancel.clicked.connect(lambda _=False: self.done.emit(False))
        row.addWidget(self.btn_save, 2)
        row.addWidget(self.btn_cancel, 1)
        outer.addLayout(row)

        self.lst_layers.currentRowChanged.connect(self.show_layer)
        self.lst_lists.currentTextChanged.connect(self.show_list)

    # -- layers ----------------------------------------------------------

    def store_layer(self) -> None:
        if not 0 <= self._layer < len(self.content["layers"]):
            return
        layer = self.content["layers"][self._layer]
        layer["title"] = self.txt_title.text().strip()
        layer["geometry"] = self.cbo_geometry.currentText()
        colour = QColor(self.cbo_colour.currentText().strip())
        if colour.isValid():
            layer["colour"] = colour.name()
        if self.cbo_symbology.currentText():
            layer["symbology"] = self.cbo_symbology.currentText()
        else:
            layer.pop("symbology", None)
        self.fields.store()

    def show_layer(self, row: int) -> None:
        self.store_layer()
        self._layer = row
        if row < 0:
            return
        layer = self.content["layers"][row]
        self.txt_title.setText(layer["title"])
        self.cbo_geometry.setCurrentText(layer["geometry"])
        self._show_colour(layer.get("colour", COLOURS[0]))
        self.cbo_symbology.clear()
        self.cbo_symbology.addItem("")
        self.cbo_symbology.addItems(
            [
                entry["name"]
                for entry in layer["fields"] + self.content["common"]
                if entry.get("values")
            ]
        )
        self.cbo_symbology.setCurrentText(layer.get("symbology", ""))
        self.fields.load(layer["fields"])

    def _show_colour(self, code: str) -> None:
        """Select a colour with its swatch, adding it when it is a new one."""
        colour = QColor(code.strip())
        if not colour.isValid():
            return
        index = self.cbo_colour.findText(colour.name())
        if index < 0:
            self.cbo_colour.addItem(dot_icon([colour.name()]), colour.name())
            index = self.cbo_colour.count() - 1
        self.cbo_colour.setCurrentIndex(index)

    def _rename_layer(self, title: str) -> None:
        item = self.lst_layers.currentItem()
        if item is not None:
            item.setText(title)

    def add_layer(self) -> None:
        self.store_layer()
        tables = {layer["table"] for layer in self.content["layers"]}
        number = 1
        while f"couche_{number}" in tables:
            number += 1
        title = self.tr("New layer {}").format(number)
        self.content["layers"].append(
            {
                "table": f"couche_{number}",
                "title": title,
                "geometry": "PointZ",
                "colour": "#1e88e5",
                "fields": [{"name": "nom", "type": "string", "label": "Nom"}],
            }
        )
        self.lst_layers.addItem(title)
        self.lst_layers.setCurrentRow(self.lst_layers.count() - 1)

    def remove_layer(self) -> None:
        row = self.lst_layers.currentRow()
        if row < 0 or len(self.content["layers"]) == 1:
            return
        self._layer = -1  # nothing to store back into a removed layer
        del self.content["layers"][row]
        self.lst_layers.blockSignals(True)
        self.lst_layers.takeItem(row)
        self.lst_layers.blockSignals(False)
        self.show_layer(self.lst_layers.currentRow())

    # -- lists -----------------------------------------------------------

    def list_names(self) -> list:
        return list(self.content["lists"])

    def store_list(self) -> None:
        if self._list not in self.content["lists"]:
            return
        values = []
        for row in range(self.tbl_values.rowCount()):
            label, value = (
                self.tbl_values.item(row, column).text().strip()
                for column in (0, 1)
            )
            if label:
                values.append(label if value in ("", label) else [label, value])
        self.content["lists"][self._list] = values

    def show_list(self, name: str) -> None:
        self.store_list()
        self._list = name
        self.tbl_values.setRowCount(0)
        for value in self.content["lists"].get(name, []):
            label, code = value if isinstance(value, list) else (value, value)
            self._value_row(label, code)

    def _value_row(self, label: str, code: str) -> None:
        row = self.tbl_values.rowCount()
        self.tbl_values.insertRow(row)
        self.tbl_values.setItem(row, 0, QTableWidgetItem(str(label)))
        self.tbl_values.setItem(row, 1, QTableWidgetItem(str(code)))

    def add_value(self) -> None:
        if self._list:
            self._value_row("", "")
            row = self.tbl_values.rowCount() - 1
            self.tbl_values.setCurrentCell(row, 0)
            self.tbl_values.editItem(self.tbl_values.item(row, 0))

    def remove_value(self) -> None:
        self.tbl_values.removeRow(self.tbl_values.currentRow())

    def ask_list(self) -> None:
        """Add the list named beside the button."""
        name = self.txt_list.text().strip()
        if not name:
            self.txt_list.setFocus()
            return
        self.add_list(slug(name))
        self.txt_list.clear()

    def add_list(self, name: str) -> None:
        if name in self.content["lists"]:
            return
        self.store_list()
        self.content["lists"][name] = []
        self.lst_lists.addItem(name)
        self.lst_lists.setCurrentRow(self.lst_lists.count() - 1)

    def remove_list(self) -> None:
        row = self.lst_lists.currentRow()
        if row < 0:
            return
        del self.content["lists"][self.list_names()[row]]
        self._list = None
        self.lst_lists.blockSignals(True)
        self.lst_lists.takeItem(row)
        self.lst_lists.blockSignals(False)
        item = self.lst_lists.currentItem()
        self.show_list(item.text() if item else "")

    def _reload_lists_in_fields(self) -> None:
        """A list just added must be offered to the fields."""
        self.store_list()
        self.store_layer()
        self.common.store()
        self.common.load(self.content["common"])
        row, self._layer = self._layer, -1
        self.show_layer(row)

    # -- saving ----------------------------------------------------------

    def result_content(self) -> dict:
        """The model as edited, with a table name for each layer."""
        self.store_list()
        self.store_layer()
        self.common.store()
        self.content["name"] = self.txt_name.text().strip()
        return self.content

    def save(self) -> None:
        content = self.result_content()
        try:
            if not content["name"]:
                raise ModelError(self.tr("The model needs a name."))
            self.saved_path = save_model(content, self.path)
        except (ModelError, OSError) as error:
            self.lbl_error.setText(str(error))
            self.lbl_error.setVisible(True)
            return
        self.done.emit(True)

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)
