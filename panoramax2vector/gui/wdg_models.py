#! python3  # noqa: E265

"""Import, edit and export the capture data models."""

from __future__ import annotations

import json
from pathlib import Path

from qgis.PyQt.QtCore import QCoreApplication, QDir, Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QFileDialog,
    QGridLayout,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.gui import ui
from panoramax2vector.gui.help import HelpBox
from panoramax2vector.gui.wdg_model_editor import ModelEditor
from panoramax2vector.logic.data_model import (
    BUNDLED_MODELS,
    ModelError,
    load_model,
    save_model,
    user_models,
)


def read_content(path) -> dict:
    """JSON content of a model file, after checking it can be used."""
    load_model(path)
    return json.loads(Path(path).read_text(encoding="utf-8"))


class ModelsPage(QWidget):
    """The models at hand: the bundled ones, read only, and the user's."""

    surveyModel = pyqtSignal(str)  # path of the model to survey with
    editing = pyqtSignal(bool)  # the editor takes or leaves the page

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._confirming = None  # model whose deletion was asked once
        # the editor takes the place of the list, in the same tab
        self.stack = QStackedWidget()
        whole = QVBoxLayout(self)
        whole.setContentsMargins(0, 0, 0, 0)
        whole.addWidget(self.stack)
        page = QWidget()
        self.stack.addWidget(page)
        outer = QVBoxLayout(page)
        outer.setContentsMargins(6, 6, 6, 6)
        outer.addWidget(HelpBox("models"))

        self.lst = QListWidget()
        outer.addWidget(self.lst, 1)
        grid = QGridLayout()
        self.btn_create = QPushButton(self.tr("Survey with this model"))
        ui.main(self.btn_create, "check")
        self.btn_copy = QPushButton(self.tr("Duplicate and edit..."))
        ui.secondary(self.btn_copy, "plus")
        self.btn_edit = QPushButton(self.tr("Edit..."))
        ui.secondary(self.btn_edit, "edit")
        self.btn_import = QPushButton(self.tr("Import a file..."))
        ui.secondary(self.btn_import, "import")
        self.btn_export = QPushButton(self.tr("Export..."))
        ui.secondary(self.btn_export, "export")
        self.btn_delete = QPushButton(self.tr("Delete"))
        ui.danger(self.btn_delete, "trash")
        grid.addWidget(self.btn_create, 0, 0, 1, 2)
        for number, button in enumerate(
            (
                self.btn_copy,
                self.btn_edit,
                self.btn_import,
                self.btn_export,
                self.btn_delete,
            )
        ):
            grid.addWidget(button, 1 + number // 2, number % 2)
        outer.addLayout(grid)
        self.lbl_message = ui.Label()
        self.lbl_message.setStyleSheet("QLabel {color: #b71c1c;}")
        self.lbl_message.setVisible(False)
        outer.addWidget(self.lbl_message)

        self.btn_create.clicked.connect(self.create_layers)
        self.btn_copy.clicked.connect(self.duplicate)
        self.btn_edit.clicked.connect(self.edit)
        self.btn_import.clicked.connect(self.ask_import)
        self.btn_export.clicked.connect(self.export)
        self.btn_delete.clicked.connect(self.delete)
        self.lst.currentItemChanged.connect(lambda *_: self._selected())
        self.lst.itemDoubleClicked.connect(lambda _: self.create_layers())
        self.reload()

    # ------------------------------------------------------------------

    def reload(self, select=None) -> None:
        self.lst.clear()
        entries = [
            (self.tr("{} (bundled)").format(load_model(path).name), path, True)
            for path in BUNDLED_MODELS.values()
        ]
        entries += [(name, path, False) for name, path in user_models()]
        for label, path, bundled in entries:
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, (str(path), bundled))
            self.lst.addItem(item)
            if select is not None and Path(path) == Path(select):
                self.lst.setCurrentItem(item)
        if self.lst.currentItem() is None:
            self.lst.setCurrentRow(0)
        self._buttons()

    def current(self) -> tuple:
        """(path, bundled) of the selected model, or (None, True)."""
        item = self.lst.currentItem()
        if item is None:
            return None, True
        path, bundled = item.data(Qt.ItemDataRole.UserRole)
        return Path(path), bundled

    def _selected(self) -> None:
        self._confirming = None
        self.lbl_message.setVisible(False)
        self._buttons()

    def _buttons(self) -> None:
        path, bundled = self.current()
        for button in (self.btn_create, self.btn_copy, self.btn_export):
            button.setEnabled(path is not None)
        self.btn_edit.setEnabled(not bundled)
        self.btn_delete.setEnabled(not bundled)
        self.btn_delete.setText(self.tr("Delete"))

    def create_layers(self) -> None:
        path, _ = self.current()
        if path is not None:
            self.surveyModel.emit(str(path))

    def duplicate(self) -> None:
        path, _ = self.current()
        content = read_content(path)
        content["name"] = self.tr("{} (copy)").format(content["name"])
        self.open_editor(content, None)

    def edit(self) -> None:
        path, bundled = self.current()
        if not bundled:
            self.open_editor(read_content(path), path)

    def editor(self):
        """The model editor on screen, or None."""
        return self.stack.currentWidget() if self.stack.currentIndex() else None

    def open_editor(self, content: dict, path) -> None:
        editor = ModelEditor(content, path)
        editor.done.connect(lambda saved: self._edited(editor, saved))
        self.stack.addWidget(editor)
        self.stack.setCurrentWidget(editor)
        self.editing.emit(True)

    def _edited(self, editor, saved: bool) -> None:
        self.stack.setCurrentIndex(0)
        self.stack.removeWidget(editor)
        editor.deleteLater()
        self.editing.emit(False)
        if saved:
            self.reload(editor.saved_path)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape and self.editor() is not None:
            self.editor().done.emit(False)
            event.accept()
            return
        super().keyPressEvent(event)

    def ask_import(self) -> None:
        source, _ = QFileDialog.getOpenFileName(
            self, self.tr("Model file"), QDir.homePath(), "JSON (*.json)"
        )
        if source:
            self.import_model(source)

    def import_model(self, source):
        """Copy a model into the user's models. Return its path, or None."""
        try:
            path = save_model(read_content(source))
        except (ModelError, OSError, ValueError) as error:
            self.complain(str(error))
            return None
        self.reload(path)
        return path

    def export(self) -> None:
        path, _ = self.current()
        target, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("Export the model"),
            f"{QDir.homePath()}/{path.name}",
            "JSON (*.json)",
        )
        if target:
            try:
                Path(target).write_bytes(path.read_bytes())
            except OSError as error:
                self.complain(str(error))

    def delete(self) -> None:
        path, bundled = self.current()
        if bundled:
            return
        if self._confirming != path:
            # the same button, pressed again, rather than a window
            self._confirming = path
            self.btn_delete.setText(self.tr("Confirm the deletion"))
            self.complain(
                self.tr(
                    "Delete '{}'? The layers already created from it are kept."
                ).format(self.lst.currentItem().text())
            )
            return
        self._confirming = None
        path.unlink()
        self.lbl_message.setVisible(False)
        self.reload()

    def complain(self, message: str) -> None:
        self.lbl_message.setText(message)
        self.lbl_message.setVisible(True)

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)
