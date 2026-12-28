#! python3  # noqa: E265

"""Choose what the object aimed at is, from the whole list."""

from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from panoramax.logic.catalogue import plain

RECENT = 4
#: Geometries a new layer can have.
SHAPES = ("PointZ", "LineStringZ", "PolygonZ")


class KindChooser(QWidget):
    """All the kinds, grouped by layer: the search only narrows the list."""

    chosen = pyqtSignal(object)
    typeWanted = pyqtSignal(str, str)  # name, layer id
    layerWanted = pyqtSignal(str, str)  # name, geometry

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._kinds: list = []
        self._recent: list = []
        self._count = 0
        self._type_layers: list = []
        self._asking = ""  # "type" or "layer" while the small form is open

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        title = QLabel(self.tr("What is it?"))
        title.setStyleSheet("font-weight: bold; font-size: 14px;")
        outer.addWidget(title)

        # the list, or in its place the form of what it lacks: never a window
        self.browse = QWidget()
        outer.addWidget(self.browse, 1)
        layout = QVBoxLayout(self.browse)
        layout.setContentsMargins(0, 0, 0, 0)

        self.search = QLineEdit()
        self.search.setPlaceholderText(self.tr("Narrow the list..."))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _: self._searched())
        self.search.returnPressed.connect(self._take_first)
        layout.addWidget(self.search)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setMinimumHeight(180)
        self.tree.itemClicked.connect(self._take)
        self.tree.itemActivated.connect(self._take)
        layout.addWidget(self.tree, 1)

        buttons = QHBoxLayout()
        self.btn_new_type = QPushButton(self.tr("New type..."))
        self.btn_new_type.clicked.connect(lambda _=False: self.ask("type"))
        self.btn_new_layer = QPushButton(self.tr("New layer..."))
        self.btn_new_layer.clicked.connect(lambda _=False: self.ask("layer"))
        buttons.addWidget(self.btn_new_type)
        buttons.addWidget(self.btn_new_layer)
        layout.addLayout(buttons)

        self.form_box = QWidget()
        self.form_box.setVisible(False)
        outer.addWidget(self.form_box)
        form_layout = QVBoxLayout(self.form_box)
        form_layout.setContentsMargins(0, 0, 0, 0)
        self.lbl_new = QLabel()
        form_layout.addWidget(self.lbl_new)
        self.form = QFormLayout()
        self.txt_name = QLineEdit()
        self.txt_name.returnPressed.connect(self._create)
        self.form.addRow(self.tr("Name"), self.txt_name)
        self.cbo_target = QComboBox()
        self.form.addRow(self.tr("Layer"), self.cbo_target)
        self.cbo_shape = QComboBox()
        for label, shape in zip(
            (self.tr("Points"), self.tr("Lines"), self.tr("Areas")), SHAPES
        ):
            self.cbo_shape.addItem(label, shape)
        self.form.addRow(self.tr("Geometry:"), self.cbo_shape)
        form_layout.addLayout(self.form)
        self.lbl_new_error = QLabel()
        self.lbl_new_error.setWordWrap(True)
        self.lbl_new_error.setStyleSheet("QLabel {color: #b71c1c;}")
        self.lbl_new_error.setVisible(False)
        form_layout.addWidget(self.lbl_new_error)
        row = QHBoxLayout()
        self.btn_form_create = QPushButton(self.tr("Create"))
        self.btn_form_create.clicked.connect(lambda _=False: self._create())
        self.btn_form_cancel = QPushButton(self.tr("Cancel"))
        self.btn_form_cancel.clicked.connect(lambda _=False: self.close_form())
        row.addWidget(self.btn_form_create, 2)
        row.addWidget(self.btn_form_cancel, 1)
        form_layout.addLayout(row)
        form_layout.addStretch(1)

    # -- what the list lacks ---------------------------------------------------

    def set_type_layers(self, layers: list) -> None:
        """The layers which can take one more type, as (id, name)."""
        self._type_layers = list(layers)
        self.btn_new_type.setVisible(bool(self._type_layers))

    def ask(self, what: str) -> None:
        """Put the small form of a new "type" or "layer" in place of the list."""
        current = self.tree.currentItem()
        kind = current.data(0, Qt.ItemDataRole.UserRole) if current else None
        self.cbo_target.clear()
        for layer_id, name in self._type_layers:
            self.cbo_target.addItem(name, layer_id)
        if kind is not None:
            self.cbo_target.setCurrentIndex(
                max(0, self.cbo_target.findData(kind.layer_id))
            )
        self._asking = what
        self.lbl_new.setText(
            self.tr("<b>New type</b>, added to the list of a layer")
            if what == "type"
            else self.tr("<b>New layer</b>, beside the others")
        )
        for widget, shown in (
            (self.cbo_target, what == "type"),
            (self.cbo_shape, what == "layer"),
        ):
            widget.setVisible(shown)
            self.form.labelForField(widget).setVisible(shown)
        # what was searched in vain is what is wanted
        self.txt_name.setText(self.search.text().strip())
        self.lbl_new_error.setVisible(False)
        self.browse.setVisible(False)
        self.form_box.setVisible(True)
        self.txt_name.setFocus()

    def asking(self) -> str:
        return self._asking

    def close_form(self) -> None:
        self._asking = ""
        self.form_box.setVisible(False)
        self.browse.setVisible(True)

    def fail(self, message: str) -> None:
        """Say in the form why nothing was created."""
        self.lbl_new_error.setText(message)
        self.lbl_new_error.setVisible(True)

    def _create(self) -> None:
        name = self.txt_name.text().strip()
        if not self._asking:
            return
        if not name:
            self.fail(self.tr("Give it a name."))
        elif self._asking == "type":
            self.typeWanted.emit(name, self.cbo_target.currentData() or "")
        else:
            self.layerWanted.emit(name, self.cbo_shape.currentData())

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape and self._asking:
            self.close_form()
            event.accept()
            return
        super().keyPressEvent(event)

    def _searched(self) -> None:
        self._fill()
        text = self.search.text().strip()
        self.btn_new_type.setText(
            self.tr("Create '{0}'...").format(text)
            if text and not self._shown()
            else self.tr("New type...")
        )

    # -- the list --------------------------------------------------------------

    def offer(self, kinds: list, recent: list, count: int) -> None:
        """List the kinds.

        :param kinds: everything that can be captured
        :param recent: keys of those used last, the latest first
        :param count: vertices already located, which rules points out
        """
        state = (list(kinds), list(recent), count)
        if state == (self._kinds, self._recent, self._count):
            return  # keep the scroll and the search as they are
        self._kinds, self._recent, self._count = state
        self._fill()

    def reset(self) -> None:
        self.close_form()
        self.search.clear()
        self._kinds = []
        self.tree.clear()

    def _shown(self) -> list:
        wanted = plain(self.search.text().strip())
        return [
            kind
            for kind in self._kinds
            if kind.fits(self._count)
            and wanted in plain(f"{kind.label} {kind.layer_name}")
        ]

    def _fill(self) -> None:
        self.tree.clear()
        shown = self._shown()
        by_key = {kind.key: kind for kind in shown}
        recent = [by_key[key] for key in self._recent if key in by_key][:RECENT]
        if recent:
            self._group(self.tr("Used last"), recent, with_layer=True)
        groups: dict = {}
        for kind in shown:
            groups.setdefault(kind.layer_id, []).append(kind)
        for kinds in groups.values():
            self._group(kinds[0].layer_name, kinds)
        self.tree.expandAll()

    def _group(self, title: str, kinds: list, with_layer: bool = False) -> None:
        shape = {1: "", 2: self.tr("line"), 3: self.tr("area")}
        parent = QTreeWidgetItem([title])
        parent.setFlags(Qt.ItemFlag.ItemIsEnabled)
        font = parent.font(0)
        font.setBold(True)
        parent.setFont(0, font)
        self.tree.addTopLevelItem(parent)
        for kind in kinds:
            text = kind.label
            details = [kind.layer_name] if with_layer else []
            if shape[kind.vertices]:
                details.append(shape[kind.vertices])
            if details:
                text += f"  ({', '.join(details)})"
            item = QTreeWidgetItem([text])
            item.setData(0, Qt.ItemDataRole.UserRole, kind)
            parent.addChild(item)

    def items(self) -> list:
        """The kinds on screen, in their order."""
        found = []
        for number in range(self.tree.topLevelItemCount()):
            group = self.tree.topLevelItem(number)
            for row in range(group.childCount()):
                found.append(group.child(row).data(0, Qt.ItemDataRole.UserRole))
        return found

    def _take(self, item, _column: int = 0) -> None:
        kind = item.data(0, Qt.ItemDataRole.UserRole)
        if kind is not None:
            self.chosen.emit(kind)

    def _take_first(self) -> None:
        items = self.items()
        if items and self.search.text().strip():
            self.chosen.emit(items[0])
