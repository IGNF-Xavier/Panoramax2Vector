#! python3  # noqa: E265

"""What is surveyed: the models and layers ticked, on one page of the panel."""

from dataclasses import dataclass

from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.gui.model_dots import dot_icon

MUTED_STYLE = "QLabel {color: #757575;}"
TITLE_STYLE = "font-weight: bold;"


@dataclass(frozen=True)
class ModelRow:
    key: str
    name: str
    colour: str
    #: what ticking it brings: layers already there, or to be created
    state: str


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

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        title = QLabel(self.tr("What I survey"))
        title.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(title)
        self.lbl_intro = QLabel(
            self.tr(
                "Tick what you want to capture, then click on a street of the map, "
                "aim at an object and say what it is."
            )
        )
        self.lbl_intro.setWordWrap(True)
        layout.addWidget(self.lbl_intro)

        self.lbl_others = QLabel(self.tr("Layers of the project"))
        self.lbl_others.setStyleSheet(TITLE_STYLE)
        layout.addWidget(self.lbl_others)
        self.others_layout = QVBoxLayout()
        layout.addLayout(self.others_layout)

        heading = QLabel(self.tr("Models"))
        heading.setStyleSheet(TITLE_STYLE)
        layout.addWidget(heading)
        self.models_layout = QVBoxLayout()
        layout.addLayout(self.models_layout)
        self.lbl_priority = QLabel(
            self.tr("An object known to two models is filed in the upper one.")
        )
        self.lbl_priority.setStyleSheet(MUTED_STYLE)
        self.lbl_priority.setWordWrap(True)
        layout.addWidget(self.lbl_priority)
        self.btn_models = QPushButton(self.tr("Import or edit models..."))
        self.btn_models.setFlat(True)
        self.btn_models.clicked.connect(lambda _=False: self.modelsRequested.emit())
        row = QHBoxLayout()
        row.addWidget(self.btn_models)
        row.addStretch(1)
        layout.addLayout(row)

        self.chk_ortho = QCheckBox(
            self.tr("IGN orthophoto background (down to 5 cm)")
        )
        self.chk_ortho.setToolTip(
            self.tr(
                "Added under the captured objects: it is what a position is checked "
                "and fixed on."
            )
        )
        self.chk_ortho.setChecked(True)
        self.chk_ortho.setVisible(False)
        layout.addWidget(self.chk_ortho)

        self.lbl_file = QLabel()
        self.lbl_file.setWordWrap(True)
        layout.addWidget(self.lbl_file)
        row = QHBoxLayout()
        self.btn_file = QPushButton(self.tr("Change the file..."))
        self.btn_file.setFlat(True)
        self.btn_file.clicked.connect(lambda _=False: self.fileRequested.emit())
        self.btn_open = QPushButton(self.tr("Open existing layers..."))
        self.btn_open.setFlat(True)
        self.btn_open.clicked.connect(lambda _=False: self.openRequested.emit())
        row.addWidget(self.btn_file)
        row.addWidget(self.btn_open)
        row.addStretch(1)
        layout.addLayout(row)

        self.lbl_error = QLabel()
        self.lbl_error.setWordWrap(True)
        self.lbl_error.setStyleSheet("QLabel {color: #b71c1c;}")
        self.lbl_error.setVisible(False)
        layout.addWidget(self.lbl_error)
        row = QHBoxLayout()
        self.btn_start = QPushButton(self.tr("Start"))
        self.btn_start.setStyleSheet(primary_style)
        self.btn_start.setMinimumHeight(30)
        self.btn_start.clicked.connect(lambda _=False: self._start())
        self.btn_cancel = QPushButton(self.tr("Cancel"))
        self.btn_cancel.clicked.connect(lambda _=False: self.cancelled.emit())
        row.addWidget(self.btn_start, 2)
        row.addWidget(self.btn_cancel, 1)
        layout.addLayout(row)
        layout.addStretch(1)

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
    ) -> None:
        """Fill the page.

        :param models: ModelRow of every model, by priority
        :param ticked: keys of the models ticked
        :param others: (layer id, name, ticked) of the layers of no model
        :param file: GeoPackage which receives new layers
        """
        self._models = list(models)
        self._ticked = set(ticked)
        self._others = {layer_id: bool(on) for layer_id, _name, on in others}
        self.lbl_intro.setVisible(first_time)
        self.lbl_others.setVisible(bool(others))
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
        self._fill_models()
        self.set_file(file)
        self.chk_ortho.setVisible(offer_ortho)
        self.btn_cancel.setVisible(can_cancel)
        self.lbl_error.setVisible(False)

    def set_file(self, file: str) -> None:
        name = file.replace("\\", "/").rsplit("/", 1)[-1]
        self.lbl_file.setText(self.tr("New layers go to <b>{0}</b>").format(name))
        self.lbl_file.setToolTip(file)

    def _fill_models(self) -> None:
        self._clear(self.models_layout)
        self.model_boxes, self.up_buttons = {}, {}
        for number, model in enumerate(self._models):
            line = QWidget()
            row = QHBoxLayout(line)
            row.setContentsMargins(0, 0, 0, 0)
            box = QCheckBox(model.name)
            box.setIcon(dot_icon([model.colour]))
            box.setChecked(model.key in self._ticked)
            box.toggled.connect(lambda on, key=model.key: self._toggle(key, on))
            self.model_boxes[model.key] = box
            row.addWidget(box)
            state = QLabel(model.state)
            state.setStyleSheet(MUTED_STYLE)
            row.addWidget(state, 1)
            up = QPushButton("\u25b2")
            up.setFlat(True)
            up.setFixedWidth(28)
            up.setToolTip(self.tr("Higher priority"))
            up.setEnabled(number > 0)
            up.clicked.connect(lambda _=False, key=model.key: self._raise(key))
            self.up_buttons[model.key] = up
            row.addWidget(up)
            self.models_layout.addWidget(line)
        self._priority_shown()

    @staticmethod
    def _clear(layout) -> None:
        while layout.count():
            widget = layout.takeAt(0).widget()
            widget.setParent(None)
            widget.deleteLater()

    def _priority_shown(self) -> None:
        self.lbl_priority.setVisible(len(self._ticked) > 1)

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
