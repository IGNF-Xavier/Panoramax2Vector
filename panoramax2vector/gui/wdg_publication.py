#! python3  # noqa: E265

"""The section of the campaign tab which publishes the tags.

It only shows and asks. ``publication_flow.py`` decides.
"""

from __future__ import annotations

from qgis.PyQt.QtCore import pyqtSignal
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.gui import ui
from panoramax2vector.gui.style import Message


def _muted(text: str = "") -> ui.Label:
    label = ui.Label(text)
    label.setStyleSheet("color: %s;" % ui.MUTED)
    return label


class PublicationBox(QWidget):
    """Look first, then update: what would change is shown before anything goes."""

    previewRequested = pyqtSignal()
    publishRequested = pyqtSignal()
    cancelRequested = pyqtSignal()
    choiceChanged = pyqtSignal()  # see chosen()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(
            _muted(
                self.tr(
                    "Your corrections stay on this computer until you publish "
                    "them. Only the tags, the pitch and the roll of your pictures "
                    "change: no picture is sent."
                )
            )
        )
        self.btn_preview = QPushButton(self.tr("See the tags which would change"))
        ui.secondary(self.btn_preview, "list")
        self.btn_preview.clicked.connect(lambda _=False: self.previewRequested.emit())
        layout.addWidget(self.btn_preview)
        self.lbl_status = Message()
        layout.addWidget(self.lbl_status)
        self.bar = QProgressBar()
        layout.addWidget(self.bar)

        self.preview = QWidget()
        preview = QVBoxLayout(self.preview)
        preview.setContentsMargins(0, 0, 0, 0)
        self.lbl_who = _muted()
        preview.addWidget(self.lbl_who)
        self.lines = QVBoxLayout()
        preview.addLayout(self.lines)
        #: group -> (check box, detail)
        self.groups: dict = {}
        self.lbl_note = _muted(
            self.tr(
                "A replaced tag is erased from the instance. Your browser will "
                "open for you to allow the update."
            )
        )
        preview.addWidget(self.lbl_note)
        layout.addWidget(self.preview)

        buttons = QHBoxLayout()
        self.btn_publish = QPushButton()
        ui.main(self.btn_publish, "export")
        self.btn_publish.clicked.connect(lambda _=False: self.publishRequested.emit())
        buttons.addWidget(self.btn_publish, 1)
        self.btn_cancel = QPushButton(self.tr("Cancel"))
        ui.secondary(self.btn_cancel)
        self.btn_cancel.clicked.connect(lambda _=False: self.cancelRequested.emit())
        buttons.addWidget(self.btn_cancel)
        layout.addLayout(buttons)
        self.show_idle()

    def _show(self, status: str = "", tone: str = "info", **shown) -> None:
        """One state: what is not asked for is hidden."""
        self.btn_preview.setVisible(shown.get("ask", False))
        self.preview.setVisible(shown.get("preview", False))
        self.btn_publish.setVisible(shown.get("publish", False))
        self.btn_cancel.setVisible(shown.get("cancel", False))
        self.bar.setVisible(shown.get("bar", False))
        self.lbl_status.set_tone(tone)
        self.lbl_status.setText(status)
        self.lbl_status.setVisible(bool(status))

    def show_idle(self, status: str = "", tone: str = "info") -> None:
        self._show(status, tone, ask=True)

    def show_busy(self, status: str) -> None:
        self.bar.setRange(0, 0)
        self._show(status, cancel=True, bar=True)

    def show_progress(self, status: str, done: int, total: int) -> None:
        """Sending: it cannot be taken back half way."""
        self.bar.setRange(0, total)
        self.bar.setValue(done)
        self._show(status, bar=True)

    def show_preview(self, who: str, lines: list, button: str) -> None:
        """
        :param lines: [(group, title, detail)] of what differs
        :param button: empty when nothing chosen would change
        """
        kept = {group: box.isChecked() for group, (box, _) in self.groups.items()}
        if [line[0] for line in lines] != list(self.groups):
            self._clear_lines()
            for group, _title, _detail in lines:
                box = QCheckBox()
                box.setChecked(kept.get(group, True))
                box.toggled.connect(lambda _on: self.choiceChanged.emit())
                detail = _muted()
                detail.setIndent(24)
                self.lines.addWidget(box)
                self.lines.addWidget(detail)
                self.groups[group] = (box, detail)
        for group, title, detail in lines:
            self.groups[group][0].setText(title)
            self.groups[group][1].setText(detail)
        self.lbl_who.setText(who)
        self.lbl_note.setVisible(bool(button))
        self.btn_publish.setText(button)
        self._show(preview=True, publish=bool(button), cancel=True)

    def show_result(self, status: str, tone: str, retry: str = "") -> None:
        self.btn_publish.setText(retry)
        self._show(status, tone, ask=not retry, publish=bool(retry), cancel=bool(retry))

    def chosen(self) -> set:
        return {group for group, (box, _) in self.groups.items() if box.isChecked()}

    def _clear_lines(self) -> None:
        self.groups = {}
        while self.lines.count():
            widget = self.lines.takeAt(0).widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def forget(self) -> None:
        """Another campaign: its choices start afresh."""
        self._clear_lines()
        self.show_idle()
