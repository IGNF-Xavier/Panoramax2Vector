#! python3  # noqa: E265

"""What is surveyed: the models and layers ticked, on one page of the panel."""

from dataclasses import dataclass
from pathlib import Path

from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.gui import ui
from panoramax2vector.gui.help import HelpBox
from panoramax2vector.gui.model_dots import dot_icon

MUTED_STYLE = "QLabel {color: #757575;}"
#: a line of text which unfolds something: no frame, nothing to weigh on the page
LINK_STYLE = (
    "QPushButton {border: none; background: transparent; color: %s; "
    "padding: 1px 0; text-align: left;} "
    "QPushButton:hover {text-decoration: underline;}" % ui.BLUE
)


@dataclass(frozen=True)
class ModelRow:
    key: str
    name: str
    colour: str
    #: said when some of its layers are already in the project
    state: str = ""
    description: str = ""
    #: titles of its layers
    layers: tuple = ()
    #: layers which ticking it would create
    missing: int = 0


class SurveyPage(QWidget):
    """Tick what is surveyed. Nothing changes before 'Start'."""

    startRequested = pyqtSignal(list, dict)  # model keys by priority, {layer: on}
    openRequested = pyqtSignal()
    fileRequested = pyqtSignal()
    modelsRequested = pyqtSignal()
    cancelled = pyqtSignal()

    def __init__(self, primary_style: str = "", parent=None) -> None:
        super().__init__(parent)
        self._models: list = []  # in priority order, as listed
        self._ticked: set = set()
        self._others: dict = {}  # layer id: ticked
        self.model_boxes: dict = {}
        self.other_boxes: dict = {}
        self.up_buttons: dict = {}
        self._previous = ""
        self._file = ""

        # the choices scroll, what starts the survey stays in sight
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(HelpBox("survey"))

        title = QLabel(self.tr("1 \u00b7 What will you survey?"))
        ui.heading(title)
        layout.addWidget(title)

        self.others_card = ui.Card()
        self.lbl_others = QLabel(self.tr("Layers of the project"))
        self.lbl_others.setFont(ui.font(bold=True, extra=0.0))
        self.others_card.box.addWidget(self.lbl_others)
        self.others_layout = QVBoxLayout()
        self.others_card.box.addLayout(self.others_layout)
        layout.addWidget(self.others_card)

        self.models_layout = QVBoxLayout()  # one frame per model
        layout.addLayout(self.models_layout)
        self.lbl_priority = ui.Label(
            self.tr("An object known to two models is filed in the upper one.")
        )
        self.lbl_priority.setStyleSheet(MUTED_STYLE)
        layout.addWidget(self.lbl_priority)
        self.btn_models = self._link(self.tr("Import or edit models..."), "list")
        self.btn_models.clicked.connect(lambda _=False: self.modelsRequested.emit())
        layout.addLayout(self._left(self.btn_models))

        title = QLabel(self.tr("2 \u00b7 Where to save it?"))
        ui.heading(title)
        layout.addWidget(title)

        self.rad_new = QRadioButton(self.tr("A new survey"))
        self.rad_new.setChecked(True)
        self.lbl_file = ui.Label()
        self.btn_file = self._link(self.tr("Another name or folder..."), "edit")
        self.btn_file.clicked.connect(lambda _=False: self.fileRequested.emit())
        self.rad_continue = QRadioButton(self.tr("Continue an existing survey"))
        self.rad_continue.clicked.connect(lambda _=False: self._continue_picked())
        self.rad_continue.toggled.connect(lambda _=False: self._say_next())
        self.lbl_previous = ui.Label()
        self.btn_open = self._link(self.tr("Open existing layers..."), "import")
        self.btn_open.clicked.connect(lambda _=False: self.openRequested.emit())
        layout.addWidget(
            ui.boxed(
                self.rad_new,
                self.lbl_file,
                self._left(self.btn_file),
                self.rad_continue,
                self.lbl_previous,
                self._left(self.btn_open),
            )
        )

        self.chk_ortho = QCheckBox(self.tr("IGN orthophoto background (down to 5 cm)"))
        self.chk_ortho.setToolTip(
            self.tr(
                "Added under the captured objects: it is what a position is checked "
                "and fixed on."
            )
        )
        self.chk_ortho.setChecked(True)
        self.chk_ortho.setVisible(False)
        layout.addWidget(self.chk_ortho)
        layout.addStretch(1)

        footer = QVBoxLayout()
        footer.setContentsMargins(6, 4, 6, 6)
        outer.addLayout(footer)
        self.lbl_error = ui.Label()
        self.lbl_error.setStyleSheet("QLabel {color: #b71c1c;}")
        self.lbl_error.setVisible(False)
        footer.addWidget(self.lbl_error)
        row = QHBoxLayout()
        self.btn_start = QPushButton(self.tr("Start surveying"))
        ui.main(self.btn_start, "check")
        self.btn_start.setMinimumHeight(30)
        self.btn_start.clicked.connect(lambda _=False: self._start())
        self.btn_cancel = QPushButton(self.tr("Cancel"))
        ui.secondary(self.btn_cancel, "cross")
        self.btn_cancel.clicked.connect(lambda _=False: self.cancelled.emit())
        row.addWidget(self.btn_start, 2)
        row.addWidget(self.btn_cancel, 1)
        footer.addLayout(row)
        self.lbl_next = ui.Label()
        self.lbl_next.setStyleSheet(MUTED_STYLE)
        footer.addWidget(self.lbl_next)

    @staticmethod
    def _link(text: str, icon: str = "") -> QPushButton:
        button = QPushButton(text)
        ui.secondary(button, icon)
        button.setFlat(True)
        return button

    @staticmethod
    def _left(widget) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addWidget(widget)
        row.addStretch(1)
        return row

    def _continue_picked(self) -> None:
        if self._previous:
            return
        # nothing known to continue: it is a file to pick
        self.rad_new.setChecked(True)
        self.openRequested.emit()

    def continued(self) -> str:
        """The earlier survey chosen to be continued, empty otherwise."""
        if self._previous and self.rad_continue.isChecked():
            return self._previous
        return ""

    def show_state(
        self,
        models: list,
        ticked: list,
        others: list,
        file: str,
        *,
        can_cancel: bool,
        first_time: bool,
        offer_ortho: bool = False,
        previous: str = "",
    ) -> None:
        """Fill the page.

        :param models: ModelRow of every model, by priority
        :param ticked: keys of the models ticked
        :param others: (layer id, name, ticked) of the layers of no model
        :param file: GeoPackage which receives new layers
        :param first_time: nothing is surveyed yet: a new survey or an earlier one
        :param previous: earlier survey which can be continued
        """
        self._models = list(models)
        self._ticked = set(ticked)
        self._others = {layer_id: bool(on) for layer_id, _name, on in others}
        self.others_card.setVisible(bool(others))
        self._clear(self.others_layout)
        self.other_boxes = {}
        for layer_id, name, on in others:
            box = QCheckBox(name)
            box.setChecked(on)
            box.toggled.connect(
                lambda on, layer_id=layer_id: self._others.__setitem__(layer_id, on)
            )
            self.other_boxes[layer_id] = box
            self.others_layout.addWidget(box)
        self._previous = previous if first_time else ""
        self._first_time = first_time
        self.rad_new.setVisible(first_time)
        self.rad_continue.setVisible(first_time)
        self.rad_new.setChecked(True)
        name = previous.replace("\\", "/").rsplit("/", 1)[-1]
        self.lbl_previous.setText(self.tr("The last one: <b>{0}</b>").format(name))
        self.lbl_previous.setToolTip(previous)
        self.lbl_previous.setVisible(bool(self._previous))
        # without a known survey, the choice itself asks for the file
        self.btn_open.setVisible(bool(self._previous) or not first_time)
        self._fill_models()
        self.set_file(file)
        self.chk_ortho.setVisible(offer_ortho)
        self.btn_cancel.setVisible(can_cancel)
        self.lbl_error.setVisible(False)

    def set_file(self, file: str) -> None:
        name = file.replace("\\", "/").rsplit("/", 1)[-1]
        text = self.tr("New layers go to <b>{0}</b>").format(name)
        if Path(file).is_file():
            text += " " + self.tr("(completed, nothing in it is overwritten)")
        self.lbl_file.setText(text)
        self.lbl_file.setToolTip(file)
        self._file = file
        self._say_next()

    def _fill_models(self) -> None:
        self._clear(self.models_layout)
        self.model_boxes, self.up_buttons = {}, {}
        for number, model in enumerate(self._models):
            card = ui.Card()
            card.box.setContentsMargins(8, 8, 8, 8)
            row = QHBoxLayout()
            box = QCheckBox(model.name)
            box.setFont(ui.font(bold=True, extra=0.0))
            box.setIcon(dot_icon([model.colour]))
            box.setChecked(model.key in self._ticked)
            box.toggled.connect(lambda on, key=model.key: self._toggle(key, on))
            self.model_boxes[model.key] = box
            row.addWidget(box, 1)
            up = QPushButton("\u25b2")
            ui.secondary(up)
            up.setFlat(True)
            up.setFixedWidth(28)
            up.setToolTip(self.tr("Higher priority"))
            up.setEnabled(number > 0)
            up.clicked.connect(lambda _=False, key=model.key: self._raise(key))
            self.up_buttons[model.key] = up
            row.addWidget(up)
            card.box.addLayout(row)
            for text in (model.description, model.state):
                if text:
                    label = ui.Label(text)
                    label.setStyleSheet(MUTED_STYLE)
                    card.box.addWidget(label)
            if model.layers:
                names = ui.Label("\n".join(model.layers))
                names.setVisible(False)
                more = QPushButton(self._more(model, False))
                more.setStyleSheet(LINK_STYLE)
                more.setCursor(Qt.CursorShape.PointingHandCursor)
                more.setCheckable(True)
                more.toggled.connect(
                    lambda on, names=names, more=more, model=model: (
                        names.setVisible(on),
                        more.setText(self._more(model, on)),
                    )
                )
                card.box.addLayout(self._left(more))
                card.box.addWidget(names)
            self.models_layout.addWidget(card)
        self._priority_shown()

    def _more(self, model, shown: bool) -> str:
        if shown:
            return self.tr("Hide the layers") + " \u25b4"
        return self.tr("See the {0} layers").format(len(model.layers)) + " \u25be"

    @staticmethod
    def _clear(layout) -> None:
        while layout.count():
            widget = layout.takeAt(0).widget()
            widget.setParent(None)
            widget.deleteLater()

    def _priority_shown(self) -> None:
        self.lbl_priority.setVisible(len(self._ticked) > 1)
        for button in self.up_buttons.values():  # a priority needs two models
            button.setVisible(len(self._ticked) > 1)
        self._say_next()

    def _say_next(self) -> None:
        """Under the button: what it will do, and in which file."""
        count = sum(m.missing for m in self._models if m.key in self._ticked)
        text = self.tr("Then click a street on the map.")
        file = self.continued() or self._file
        if count and file:
            name = file.replace("\\", "/").rsplit("/", 1)[-1]
            created = self.tr("{0} layers in {1}.").format(count, name)
            text = created + " " + text
        self.lbl_next.setText(text)

    def _toggle(self, key: str, on: bool) -> None:
        (self._ticked.add if on else self._ticked.discard)(key)
        self._priority_shown()
        self.lbl_error.setVisible(False)

    def _raise(self, key: str) -> None:
        number = next(i for i, m in enumerate(self._models) if m.key == key)
        models = self._models
        models[number - 1], models[number] = models[number], models[number - 1]
        self._fill_models()

    def ticked(self) -> list:
        """Keys of the ticked models, by priority."""
        return [model.key for model in self._models if model.key in self._ticked]

    def wants_ortho(self) -> bool:
        return not self.chk_ortho.isHidden() and self.chk_ortho.isChecked()

    def order(self) -> list:
        return [model.key for model in self._models]

    def others(self) -> dict:
        return dict(self._others)

    def fail(self, message: str) -> None:
        self.lbl_error.setText(message)
        self.lbl_error.setVisible(True)

    def _start(self) -> None:
        if not self.ticked() and not any(self._others.values()):
            self.fail(self.tr("Tick at least one model or layer."))
            return
        self.startRequested.emit(self.ticked(), self.others())

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape and self.btn_cancel.isVisibleTo(self):
            self.cancelled.emit()
            event.accept()
            return
        super().keyPressEvent(event)
