#! python3  # noqa: E265

"""Dialog letting the user browse and pick a Panoramax instance."""

from __future__ import annotations

from qgis.core import QgsApplication
from qgis.PyQt.QtCore import QCoreApplication, Qt
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from panoramax.model.instance import Instance
from panoramax.service.instance_registry import InstanceRegistry


class DlgInstances(QDialog):
    """Browse the Panoramax federation and pick the instance to work with."""

    def __init__(self, registry: InstanceRegistry, current_url: str = "", parent=None):
        """
        :param registry: the instance registry
        :param current_url: URL of the instance currently in use
        """
        super().__init__(parent)
        self.registry = registry
        self.current_url = (current_url or "").rstrip("/")
        self._forgetting = ""  # address whose removal was asked once
        self.selected_instance: Instance | None = None

        self.setWindowTitle(self.tr("Panoramax instances"))
        self.setMinimumSize(760, 460)
        self._build_ui()
        self.populate()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        intro = QLabel(
            self.tr(
                "Panoramax is a federation of independent servers. Pick the "
                "meta catalogue to search across all of them, or a specific "
                "instance to work only with its pictures."
            )
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        search_row = QHBoxLayout()
        self.lne_filter = QLineEdit()
        self.lne_filter.setPlaceholderText(
            self.tr("Filter by name, coverage or address...")
        )
        self.lne_filter.setClearButtonEnabled(True)
        search_row.addWidget(self.lne_filter)

        self.btn_refresh = QPushButton(self.tr("Refresh"))
        self.btn_refresh.setIcon(
            QIcon(QgsApplication.iconPath("mActionRefresh.svg"))
        )
        self.btn_refresh.setToolTip(
            self.tr("Download the current list from the Panoramax federation.")
        )
        search_row.addWidget(self.btn_refresh)
        layout.addLayout(search_row)

        self.tbl_instances = QTableWidget(0, 4)
        self.tbl_instances.setHorizontalHeaderLabels(
            [
                self.tr("Instance"),
                self.tr("Coverage"),
                self.tr("Licence"),
                self.tr("Address"),
            ]
        )
        self.tbl_instances.verticalHeader().setVisible(False)
        self.tbl_instances.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.tbl_instances.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.tbl_instances.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.tbl_instances.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.tbl_instances.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        layout.addWidget(self.tbl_instances, 1)

        self.lbl_status = QLabel()
        self.lbl_status.setWordWrap(True)
        layout.addWidget(self.lbl_status)

        # the address is typed here: no window over this one
        add_row = QHBoxLayout()
        self.lne_address = QLineEdit()
        self.lne_address.setPlaceholderText(
            self.tr("Address of another instance, https://my-panoramax.fr")
        )
        add_row.addWidget(self.lne_address, 1)
        self.btn_add = QPushButton(self.tr("Add"))
        self.btn_add.setIcon(QIcon(QgsApplication.iconPath("mActionAdd.svg")))
        self.btn_add.setToolTip(
            self.tr("Register a Panoramax server that is not federated.")
        )
        self.btn_add.setAutoDefault(False)
        add_row.addWidget(self.btn_add)
        self.btn_remove = QPushButton(self.tr("Forget"))
        self.btn_remove.setAutoDefault(False)
        self.btn_remove.setIcon(
            QIcon(QgsApplication.iconPath("mActionRemove.svg"))
        )
        self.btn_remove.setEnabled(False)
        add_row.addWidget(self.btn_remove)
        layout.addLayout(add_row)

        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setText(
            self.tr("Use this instance")
        )
        layout.addWidget(self.button_box)

        # -- wiring
        self.lne_filter.textChanged.connect(self.apply_filter)
        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_add.clicked.connect(lambda _=False: self.add_instance())
        self.lne_address.returnPressed.connect(self.add_instance)
        self.btn_remove.clicked.connect(self.forget_instance)
        self.tbl_instances.itemSelectionChanged.connect(self.on_selection_changed)
        self.tbl_instances.doubleClicked.connect(self.accept)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)

    # ------------------------------------------------------------------
    # Content
    # ------------------------------------------------------------------

    def populate(self, force_refresh: bool = False) -> None:
        """Fill the table with the known instances."""
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.instances = self.registry.instances(force_refresh=force_refresh)
        finally:
            QApplication.restoreOverrideCursor()

        self.tbl_instances.setRowCount(len(self.instances))
        current_row = 0
        for row, instance in enumerate(self.instances):
            name = instance.display_name
            if instance.is_custom:
                name = f"{name} ({self.tr('custom')})"
            cells = [
                name,
                instance.geo_coverage or instance.description,
                instance.license_id,
                instance.url,
            ]
            for column, value in enumerate(cells):
                item = QTableWidgetItem(value)
                tooltip = instance.description or instance.display_name
                item.setToolTip(tooltip)
                self.tbl_instances.setItem(row, column, item)
            if instance.url.rstrip("/") == self.current_url:
                current_row = row

        if self.instances:
            self.tbl_instances.selectRow(current_row)
        self.lbl_status.setText(
            self.tr("{} instances available.").format(len(self.instances))
        )
        self.apply_filter(self.lne_filter.text())

    def apply_filter(self, text: str) -> None:
        """Hide the rows that do not match the search box."""
        needle = (text or "").strip().lower()
        for row in range(self.tbl_instances.rowCount()):
            if not needle:
                self.tbl_instances.setRowHidden(row, False)
                continue
            haystack = " ".join(
                self.tbl_instances.item(row, column).text().lower()
                for column in range(self.tbl_instances.columnCount())
                if self.tbl_instances.item(row, column)
            )
            self.tbl_instances.setRowHidden(row, needle not in haystack)

    def refresh(self) -> None:
        """Re-download the federated list."""
        self.populate(force_refresh=True)

    def current_instance(self) -> Instance | None:
        """Instance selected in the table."""
        row = self.tbl_instances.currentRow()
        if row < 0 or row >= len(self.instances):
            return None
        return self.instances[row]

    def on_selection_changed(self) -> None:
        instance = self.current_instance()
        self._forgetting = ""
        self.btn_remove.setText(self.tr("Forget"))
        self.btn_remove.setEnabled(bool(instance and instance.is_custom))
        if instance and instance.description:
            self.lbl_status.setText(instance.description)

    # ------------------------------------------------------------------
    # Custom instances
    # ------------------------------------------------------------------

    def add_instance(self) -> None:
        """Check the address typed really is a Panoramax server, register it."""
        url = self.lne_address.text().strip()
        if not url:
            self.lne_address.setFocus()
            return

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            instance = self.registry.probe(url)
        except ValueError as error:
            self.lbl_status.setText(str(error))
            return
        finally:
            QApplication.restoreOverrideCursor()

        self.registry.add_custom_instance(instance)
        self.current_url = instance.url
        self.lne_address.clear()
        self.populate()
        self.lbl_status.setText(
            self.tr("{} added.").format(instance.display_name)
        )

    def forget_instance(self) -> None:
        """Remove a hand-registered instance, on a second press."""
        instance = self.current_instance()
        if instance is None or not instance.is_custom:
            return
        if self._forgetting != instance.url:
            self._forgetting = instance.url
            self.btn_remove.setText(self.tr("Confirm the removal"))
            self.lbl_status.setText(
                self.tr("Remove {} from the list?").format(instance.display_name)
            )
            return
        self.registry.remove_custom_instance(instance.url)
        self.populate()

    def accept(self) -> None:
        if self.lne_address.hasFocus():
            return
        instance = self.current_instance()
        if instance is None:
            return
        self.selected_instance = instance
        super().accept()

    def tr(self, message: str) -> str:
        """Get the translation for a string using Qt translation API."""
        return QCoreApplication.translate(self.__class__.__name__, message)
