#! python3  # noqa: E265

"""Choose what the object aimed at is, from the whole list."""

from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.gui import ui
from panoramax2vector.gui.help import HelpBox
from panoramax2vector.gui.model_dots import dot_icon
from panoramax2vector.logic.capture_layers import OWN_COLOUR
from panoramax2vector.logic.catalogue import merged, plain

RECENT = 4
CHIP_STYLE = (
    "QToolButton {border: 1px solid #bdbdbd; border-radius: 10px; padding: 2px 8px;}"
    "QToolButton:checked {border: 2px solid #2954e9; font-weight: bold;}"
)
#: Geometries a new layer can have.
SHAPES = ("PointZ", "LineStringZ", "PolygonZ")


class KindChooser(QWidget):
    """All the kinds, by model then layer: the search only narrows the list."""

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
        self._models: list = []  # (key, name, colour) by priority
        self._only = None  # key of the only model shown, "" for the own layers
        self.chips: dict = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        title = QLabel(self.tr("What is it?"))
        ui.heading(title)
        outer.addWidget(title)
        outer.addWidget(HelpBox("kinds"))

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

        # which model things come from, and one click to see only one
        self.chip_row = QWidget()
        # a grid: four chips side by side would widen the whole panel
        self.chip_layout = QGridLayout(self.chip_row)
        self.chip_layout.setContentsMargins(0, 0, 0, 0)
        self.chip_row.setVisible(False)
        layout.addWidget(self.chip_row)
        self.lbl_shared = ui.Label(
            self.tr("A two-colour dot: known to both, filed in the first.")
        )
        self.lbl_shared.setStyleSheet("QLabel {color: #757575;}")
        self.lbl_shared.setVisible(False)
        layout.addWidget(self.lbl_shared)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setMinimumHeight(180)
        self.tree.itemClicked.connect(self._take)
        self.tree.itemActivated.connect(self._take)
        layout.addWidget(self.tree, 1)

        buttons = QHBoxLayout()
        self.btn_new_type = QPushButton(self.tr("New type..."))
        ui.secondary(self.btn_new_type, "plus")
        self.btn_new_type.clicked.connect(lambda _=False: self.ask("type"))
        self.btn_new_layer = QPushButton(self.tr("New layer..."))
        ui.secondary(self.btn_new_layer, "plus")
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
        self.lbl_new_error = ui.Label()
        self.lbl_new_error.setStyleSheet("QLabel {color: #b71c1c;}")
        self.lbl_new_error.setVisible(False)
        form_layout.addWidget(self.lbl_new_error)
        row = QHBoxLayout()
        self.btn_form_create = QPushButton(self.tr("Create"))
        ui.main(self.btn_form_create, "check")
        self.btn_form_create.clicked.connect(lambda _=False: self._create())
        self.btn_form_cancel = QPushButton(self.tr("Cancel"))
        ui.secondary(self.btn_form_cancel, "cross")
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

    def offer(self, kinds: list, recent: list, count: int, models=()) -> None:
        """List the kinds.

        :param kinds: everything that can be captured
        :param recent: keys of those used last, the latest first
        :param count: vertices already located, which rules points out
        :param models: (key, name, colour) of the models in use, by priority
        """
        state = (list(kinds), list(recent), count, list(models))
        if state == (self._kinds, self._recent, self._count, self._models):
            return  # keep the scroll and the search as they are
        self._kinds, self._recent, self._count, self._models = state
        self._fill_chips()
        self._fill()

    # -- the models ------------------------------------------------------------

    def _sources(self) -> list:
        """(key, name, colour) of what the kinds come from."""
        used = {key for kind in self._kinds for key in kind.models}
        found = [item for item in self._models if item[0] in used]
        if any(not kind.models for kind in self._kinds):
            found.append(("", self.tr("My layers"), OWN_COLOUR))
        return found

    def _fill_chips(self) -> None:
        while self.chip_layout.count():
            widget = self.chip_layout.takeAt(0).widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        sources = self._sources()
        if self._only not in [item[0] for item in sources]:
            self._only = None
        self.chips = {}
        self.chip_row.setVisible(len(sources) > 1)
        if len(sources) < 2:
            return
        choices = [(None, self.tr("All"), "")] + sources
        columns = 2 if len(choices) > 3 else len(choices)
        for number, (key, name, colour) in enumerate(choices):
            chip = QToolButton()
            chip.setText(name)
            chip.setStyleSheet(CHIP_STYLE)
            chip.setCheckable(True)
            chip.setChecked(key == self._only)
            if colour:
                chip.setIcon(dot_icon([colour]))
                chip.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            chip.clicked.connect(lambda _=False, key=key: self.show_only(key))
            self.chips[key] = chip
            self.chip_layout.addWidget(chip, number // columns, number % columns)

    def show_only(self, key) -> None:
        """Only the kinds of one model; None for all of them."""
        self._only = key
        for known, chip in self.chips.items():
            chip.setChecked(known == key)
        self._fill()

    def reset(self) -> None:
        self.close_form()
        self.search.clear()
        self._kinds = []
        self.tree.clear()

    def _shown(self) -> list:
        """(kind, other models knowing it) passing the filter and the search."""
        wanted = plain(self.search.text().strip())
        names = {key: name for key, name, _colour in self._models}
        fitting = [kind for kind in self._kinds if kind.fits(self._count)]
        order = [key for key, _name, _colour in self._models]
        if self._only is None:
            found = merged(fitting, order)
        else:  # everything this model has, whatever the others know
            owners: dict = {}
            for kind in fitting:
                twin = (plain(kind.label), kind.vertices)
                owners.setdefault(twin, set()).update(kind.models)
            found = [
                (
                    kind,
                    tuple(
                        key
                        for key in order
                        if key in owners[(plain(kind.label), kind.vertices)]
                        and key not in kind.models
                    )
                    if kind.models
                    else (),
                )
                for kind in fitting
                if (self._only in kind.models if self._only else not kind.models)
            ]
        return [
            (kind, also)
            for kind, also in found
            if wanted
            in plain(
                " ".join(
                    [kind.label, kind.layer_name]
                    + [names.get(key, "") for key in kind.models]
                )
            )
        ]

    def _fill(self) -> None:
        self.tree.clear()
        shown = self._shown()
        several = len(self._sources()) > 1
        self.lbl_shared.setVisible(self._only is None and any(a for _k, a in shown))
        by_key = {kind.key: (kind, also) for kind, also in shown}
        recent = [by_key[key] for key in self._recent if key in by_key][:RECENT]
        if recent:
            self._group(self.tr("Used last"), recent, several, with_layer=True)
        order = [key for key, _name, _colour in self._models]

        def priority(entry) -> int:
            kind = entry[0]
            return order.index(kind.models[0]) if kind.models else len(order)

        groups: dict = {}
        for kind, also in sorted(shown, key=priority):  # keeps the layer order
            groups.setdefault(kind.layer_id, []).append((kind, also))
        names = {key: name for key, name, _colour in self._sources()}
        for entries in groups.values():
            kind = entries[0][0]
            model = kind.models[0] if kind.models else ""
            title = kind.layer_name
            if several:
                title = f"{names.get(model, '')} \u00b7 {title}"
            self._group(title, entries, several, model=model)
        self.tree.expandAll()

    def _group(
        self,
        title: str,
        entries: list,
        several: bool,
        with_layer: bool = False,
        model: str | None = None,
    ) -> None:
        shape = {1: "", 2: self.tr("line"), 3: self.tr("area")}
        colours = {key: colour for key, _name, colour in self._sources()}
        names = {key: name for key, name, _colour in self._sources()}
        parent = QTreeWidgetItem([title])
        if several and model is not None:
            parent.setIcon(0, dot_icon([colours.get(model, OWN_COLOUR)]))
        parent.setFlags(Qt.ItemFlag.ItemIsEnabled)
        font = parent.font(0)
        font.setBold(True)
        parent.setFont(0, font)
        self.tree.addTopLevelItem(parent)
        for kind, also in entries:
            text = kind.label
            details = [kind.layer_name] if with_layer else []
            if shape[kind.vertices]:
                details.append(shape[kind.vertices])
            if details:
                text += f"  ({', '.join(details)})"
            item = QTreeWidgetItem([text])
            item.setData(0, Qt.ItemDataRole.UserRole, kind)
            if several:
                keys = list(kind.models) + list(also) or [""]
                item.setIcon(
                    0, dot_icon([colours.get(key, OWN_COLOUR) for key in keys])
                )
                if also:
                    item.setToolTip(
                        0,
                        self.tr(
                            "Also in {0}: choose that model above to file it there."
                        ).format(", ".join(names.get(key, "") for key in also)),
                    )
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
