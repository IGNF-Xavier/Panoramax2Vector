#! python3  # noqa: E265

"""The data models at hand: tick those to survey with, adapt, import, export."""

from __future__ import annotations

import json
from pathlib import Path

from qgis.PyQt.QtCore import QCoreApplication, QDir, Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.gui import ui
from panoramax2vector.gui.help import HelpBox
from panoramax2vector.gui.model_dots import dot_icon
from panoramax2vector.gui.wdg_model_editor import ModelEditor
from panoramax2vector.gui.wdg_survey import LINK_STYLE, MUTED_STYLE
from panoramax2vector.logic.capture_layers import available_models, ordered
from panoramax2vector.logic.data_model import ModelError, load_model, save_model

#: a model ticked is framed in blue; adding one, in a dashed line
TICKED_CARD = (
    "QFrame#section {background: white; border: 2px solid %s; border-radius: 6px;}"
    % ui.BLUE
)
IDLE_CARD = (
    "QFrame#section {background: white; border: 1px solid %s; border-radius: 6px;}"
    % ui.EDGE
)
ADD_STYLE = (
    "QPushButton {border: 2px dashed %s; border-radius: 6px; background: white; "
    "color: %s; padding: 8px; text-align: left;} "
    "QPushButton:hover {background: #f2f5ff;}" % (ui.BLUE, ui.BLUE)
)


def read_content(path) -> dict:
    """JSON content of a model file, after checking it can be used."""
    load_model(path)
    return json.loads(Path(path).read_text(encoding="utf-8"))


class ModelsPage(QWidget):
    """The models at hand: the bundled ones, read only, and the user's."""

    #: keys of the models ticked, by priority, then the order of them all
    surveyModels = pyqtSignal(list, list)
    editing = pyqtSignal(bool)  # the editor takes or leaves the page

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._confirming = None  # model whose deletion was asked once
        self._ticked: set = set()
        self._order: list = []
        self._applied = None  # what was surveyed when the page was last filled
        #: tells (keys surveyed, their order); set by whoever surveys
        self.state = None
        self.boxes: dict = {}  # key: its check box
        self.links: dict = {}  # (key, action): its link
        self.up_buttons: dict = {}
        # the editor takes the place of the list, in the same tab
        self.stack = QStackedWidget()
        whole = QVBoxLayout(self)
        whole.setContentsMargins(0, 0, 0, 0)
        whole.addWidget(self.stack)
        page = QWidget()
        self.stack.addWidget(page)
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(HelpBox("models"))
        self.cards = QVBoxLayout()  # one frame per model
        layout.addLayout(self.cards)
        self.btn_add = QPushButton(
            self.tr("+ Add a model")
            + "\n"
            + self.tr("Import a file, or adapt a bundled model.")
        )
        self.btn_add.setStyleSheet(ADD_STYLE)
        self.btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_add.clicked.connect(lambda _=False: self.ask_import())
        layout.addWidget(self.btn_add)
        layout.addStretch(1)

        footer = QVBoxLayout()
        footer.setContentsMargins(6, 4, 6, 6)
        outer.addLayout(footer)
        self.lbl_message = ui.Label()
        self.lbl_message.setStyleSheet("QLabel {color: #b71c1c;}")
        self.lbl_message.setVisible(False)
        footer.addWidget(self.lbl_message)
        self.btn_create = QPushButton()
        ui.main(self.btn_create, "check")
        self.btn_create.setMinimumHeight(30)
        self.btn_create.clicked.connect(lambda _=False: self.create_layers())
        footer.addWidget(self.btn_create)
        self.refresh()

    # -- what is listed and ticked -----------------------------------------------

    def refresh(self) -> None:
        """Fill the page; what is surveyed is ticked, once it has changed."""
        keys, order = self.state() if self.state else (["mobilier"], [])
        if (keys, order) != self._applied:
            self._applied = (keys, order)
            self._ticked, self._order = set(keys), list(order)
        self.reload()

    def models(self) -> list:
        """Every model, by priority."""
        return ordered(available_models(), self._order)

    def ticked(self) -> list:
        """Keys of the ticked models, by priority."""
        return [model.key for model in self.models() if model.key in self._ticked]

    def order(self) -> list:
        return [model.key for model in self.models()]

    def reload(self) -> None:
        self._confirming = None
        self.lbl_message.setVisible(False)
        while self.cards.count():
            widget = self.cards.takeAt(0).widget()
            widget.setParent(None)
            widget.deleteLater()
        self.boxes, self.links, self.up_buttons = {}, {}, {}
        self._frames, self._ranks = {}, {}
        for model in self.models():
            self.cards.addWidget(self._card(model))
        self._update()

    def _card(self, model) -> QWidget:
        key, bundled = model.key, model.key != model.path
        card = ui.Card()
        card.box.setContentsMargins(8, 8, 8, 8)
        row = QHBoxLayout()
        box = QCheckBox(model.name)
        box.setFont(ui.font(bold=True, extra=0.0))
        box.setIcon(dot_icon([model.colour]))
        box.setChecked(key in self._ticked)
        box.toggled.connect(lambda on, key=key: self._toggle(key, on))
        row.addWidget(box, 1)
        rank = QLabel()
        rank.setStyleSheet(MUTED_STYLE)
        row.addWidget(rank)
        up = QPushButton("\u25b2")
        ui.secondary(up)
        up.setFlat(True)
        up.setFixedWidth(28)
        up.setToolTip(self.tr("Higher priority"))
        up.clicked.connect(lambda _=False, key=key: self._raise(key))
        row.addWidget(up)
        card.box.addLayout(row)
        origin = self.tr("bundled") if bundled else self.tr("yours")
        about = ui.Label(
            " \u00b7 ".join(part for part in (model.model.description, origin) if part)
        )
        about.setStyleSheet(MUTED_STYLE)
        card.box.addWidget(about)
        names = ui.Label("\n".join(layer.title for layer in model.model.layers))
        names.setVisible(False)
        if bundled:
            more = self._link(key, "layers", self._more(model, False))
            more.setCheckable(True)
            more.toggled.connect(
                lambda on, names=names, more=more, model=model: (
                    names.setVisible(on),
                    more.setText(self._more(model, on)),
                )
            )
            actions = [("adapt", self.tr("Adapt"), self.duplicate)]
        else:
            actions = [
                ("edit", self.tr("Edit"), self.edit),
                ("export", self.tr("Export"), self.export),
                ("delete", self.tr("Delete"), self.delete),
            ]
        for name, label, action in actions:
            link = self._link(key, name, label)
            link.clicked.connect(lambda _=False, key=key, action=action: action(key))
        links = QHBoxLayout()
        for index, link in enumerate(
            button for (owner, _name), button in self.links.items() if owner == key
        ):
            if index:
                links.addWidget(QLabel("\u00b7"))
            links.addWidget(link)
        links.addStretch(1)
        card.box.addLayout(links)
        card.box.addWidget(names)
        self.boxes[key], self.up_buttons[key] = box, up
        self._frames[key], self._ranks[key] = card, rank
        return card

    def _link(self, key: str, name: str, text: str) -> QPushButton:
        button = QPushButton(text)
        button.setStyleSheet(LINK_STYLE)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.links[key, name] = button
        return button

    def _more(self, model, shown: bool) -> str:
        if shown:
            return self.tr("Hide the layers") + " \u25b4"
        return self.tr("See the layers") + " \u25be"

    def _update(self) -> None:
        """Say the priorities, and what the button will do."""
        ticked = self.ticked()
        several = len(ticked) > 1
        for key, card in self._frames.items():
            on = key in self._ticked
            card.setStyleSheet(TICKED_CARD if on else IDLE_CARD)
            rank = ticked.index(key) + 1 if on else 0
            self._ranks[key].setText(self.tr("priority {0}").format(rank))
            self._ranks[key].setVisible(several and on)
            self.up_buttons[key].setVisible(several and rank > 1)
        self.btn_create.setEnabled(bool(ticked))
        if several:
            text = self.tr("Survey with the {0} models").format(len(ticked))
        elif ticked:
            text = self.tr("Survey with this model")
        else:
            text = self.tr("Tick a model to survey")
        self.btn_create.setText(text)

    def _toggle(self, key: str, on: bool) -> None:
        (self._ticked.add if on else self._ticked.discard)(key)
        self.lbl_message.setVisible(False)
        self._update()

    def _raise(self, key: str) -> None:
        """Above the ticked model which came before it."""
        order, ticked = self.order(), self.ticked()
        before = ticked[ticked.index(key) - 1]
        order.remove(key)
        order.insert(order.index(before), key)
        self._order = order
        self.reload()

    def _model(self, key: str):
        return next((model for model in self.models() if model.key == key), None)

    # -- what is done with one ---------------------------------------------------

    def create_layers(self) -> None:
        if self.ticked():
            self.surveyModels.emit(self.ticked(), self.order())

    def duplicate(self, key: str) -> None:
        content = read_content(self._model(key).path)
        content["name"] = self.tr("{} (copy)").format(content["name"])
        self.open_editor(content, None)

    def edit(self, key: str) -> None:
        path = Path(self._model(key).path)
        self.open_editor(read_content(path), path)

    def editor(self):
        """The model editor on screen, or None."""
        return self.stack.currentWidget() if self.stack.currentIndex() else None

    def open_editor(self, content: dict, path) -> None:
        editor = ModelEditor(content, path)
        editor.done.connect(lambda saved: self._edited(editor, saved, path))
        self.stack.addWidget(editor)
        self.stack.setCurrentWidget(editor)
        self.editing.emit(True)

    def _edited(self, editor, saved: bool, before) -> None:
        self.stack.setCurrentIndex(0)
        self.stack.removeWidget(editor)
        editor.deleteLater()
        self.editing.emit(False)
        if saved:
            # a new model is ticked; an edited one stays as it was
            if before is None or str(before) in self._ticked:
                self._ticked.discard(str(before))
                self._ticked.add(str(editor.saved_path))
            self.reload()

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
        self._ticked.add(str(path))
        self.reload()
        return path

    def export(self, key: str) -> None:
        path = Path(self._model(key).path)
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

    def delete(self, key: str) -> None:
        model = self._model(key)
        if model is None or model.key != model.path:
            return  # a bundled model stays
        if self._confirming != key:
            # the same link, pressed again, rather than a window
            self._confirming = key
            self.links[key, "delete"].setText(self.tr("Confirm the deletion"))
            self.complain(
                self.tr(
                    "Delete '{}'? The layers already created from it are kept."
                ).format(model.name)
            )
            return
        Path(model.path).unlink()
        self._ticked.discard(key)
        self.reload()

    def complain(self, message: str) -> None:
        self.lbl_message.setText(message)
        self.lbl_message.setVisible(True)

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)
