from __future__ import annotations

from enum import StrEnum, auto
from pathlib import Path

from qgis.core import QgsApplication
from qgis.PyQt import uic
from qgis.PyQt.QtCore import QSize, Qt
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import (
    QDockWidget,
    QLabel,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from panoramax.gui.panoramax_widget import PanoramaxWidget
from panoramax.model.picture import Picture
from panoramax.toolbelt import PlgLogger


class DlgImageViewer(QDockWidget):

    class Direction(StrEnum):
        """Navigation direction"""

        PREVIOUS = auto()
        NEXT = auto()

    def __init__(self, parent=None):
        super().__init__("Panoramax Viewer", parent)
        uic.loadUi(Path(__file__).parent / f"{Path(__file__).stem}.ui", self)

        # toolbelt
        self.log = PlgLogger().log

        self.btn_center_map.setIcon(
            QIcon(QgsApplication.iconPath("mActionPanToSelected.svg"))
        )
        self.btn_center_map.setIconSize(QSize(18, 18))

        self.pano_widget = PanoramaxWidget()
        self.frame_layout.addWidget(self.pano_widget)
        self._orientation = 0.0
        self.initial_orientation = 0.0

        # instruction banner used by the digitizing workflow
        self.digitizing_hint = QLabel()
        self.digitizing_hint.setWordWrap(True)
        self.digitizing_hint.setStyleSheet(
            "QLabel {background-color: #fff3e0; color: #e65100; border: 1px "
            "solid #ffcc80; border-radius: 3px; padding: 4px;}"
        )
        self.digitizing_hint.setVisible(False)
        self.verticalLayout.insertWidget(0, self.digitizing_hint)

    def embed_digitizing(self, panel, second_view) -> None:
        """Fold the digitizing workflow into this single panel.

        The viewer becomes a vertical splitter: the pictures on top - the main
        one, plus the pinned one when it is used - and the digitizing panel
        below. Everything stays resizable by the user.

        :param panel: the digitizing panel
        :type panel: DlgDigitizing
        :param second_view: the pinned picture view
        :type second_view: DlgSecondView
        """
        self.digitizing_panel = panel
        self.second_view = second_view

        # top row: main picture, and the pinned one beside it when shown
        self.view_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.view_splitter.setChildrenCollapsible(False)
        self.verticalLayout.removeWidget(self.image_frame)
        self.view_splitter.addWidget(self.image_frame)
        self.view_splitter.addWidget(second_view)
        self.view_splitter.setStretchFactor(0, 2)
        self.view_splitter.setStretchFactor(1, 1)
        second_view.setVisible(False)

        # the pictures and the navigation buttons travel together
        top = QWidget()
        top_layout = QVBoxLayout(top)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.addWidget(self.digitizing_hint)
        top_layout.addWidget(self.view_splitter, 10)
        self.verticalLayout.removeItem(self.gridLayout)
        top_layout.addLayout(self.gridLayout)

        self.main_splitter = QSplitter(Qt.Orientation.Vertical)
        self.main_splitter.setChildrenCollapsible(False)
        self.main_splitter.addWidget(top)
        self.main_splitter.addWidget(panel)
        self.main_splitter.setStretchFactor(0, 3)
        self.main_splitter.setStretchFactor(1, 2)
        panel.setVisible(False)

        self.verticalLayout.addWidget(self.main_splitter)

    def set_second_view_visible(self, visible: bool) -> None:
        """Show or hide the pinned picture beside the main one.

        When shown, the main picture keeps two thirds of the width; the user
        is free to drag the handle afterwards.
        """
        if getattr(self, "second_view", None) is None:
            return
        self.second_view.setVisible(visible)
        if visible:
            width = max(self.view_splitter.width(), 600)
            self.view_splitter.setSizes([int(width * 2 / 3), int(width / 3)])

    def set_digitizing_panel_visible(self, visible: bool) -> None:
        """Show or hide the lower digitizing pane."""
        if getattr(self, "digitizing_panel", None) is None:
            return
        self.digitizing_panel.setVisible(visible)
        if visible:
            height = max(self.main_splitter.height(), 700)
            self.main_splitter.setSizes([int(height * 0.6), int(height * 0.4)])

    def set_digitizing_hint(self, message):
        """Display (or hide) the digitizing instruction above the picture.

        :param message: text to display; ``None`` or an empty string hides the
            banner
        :type message: str or None
        """
        if not message:
            self.digitizing_hint.setVisible(False)
            self.digitizing_hint.clear()
            return
        self.digitizing_hint.setText(message)
        self.digitizing_hint.setVisible(True)

    def set_pixmap(self, pixmap, field_of_view: int):
        """
        Met à jour l'image affichée dans le viewer.
        :param pixmap: image to display
        :type pixmap: QPixmap
        :param field_of_view: indicates the field of view of the picture
        :type field_of_view: int
        :return: None
        :rtype: None
        """
        self.pano_widget.setPixmap(pixmap, field_of_view)

    def set_content_infos(self, picture_infos: Picture, pictures_count: int = 0):
        """
        Met à jour l'entête avec les infos de l'image.
        :param picture_infos: panoramax picture info
        :type picture_infos: Picture
        :param pictures_count: total number of pictures in the sequence
        :type pictures_count: int
        :return: None
        :rtype: None
        """

        item_rank = picture_infos.get_rank_in_sequence()
        rank_str = f"({item_rank} / {pictures_count})" if item_rank else ""

        # HTML table with aligned columns: left-aligned labels, values aligned on longest label, centered block
        header_template = self.tr(
            "<div style='text-align: center;'>"
            "<table style='display: inline-block; border-collapse: collapse;'>"
            "<colgroup><col style='width: 140px;'></colgroup>"
            "<tr><td style='text-align: left; padding-right: 10px;'><b>{pic_label}:</b></td>"
            "<td><a href='https://explore.panoramax.fr?pic={pic_id}'>{pic_id}</a> {rank_str}</td></tr>"
            "<tr><td style='text-align: left; padding-right: 10px;'><b>{author_label}:</b></td>"
            "<td>{author}</td></tr>"
            "<tr><td style='text-align: left; padding-right: 10px;'><b>{date_label}:</b></td>"
            "<td>{date}</td></tr>"
            "<tr><td style='text-align: left; padding-right: 10px;'><b>{license_label}:</b></td>"
            "<td>{license}</td></tr>"
            "<tr><td style='text-align: left; padding-right: 10px;'><b>{instance_label}:</b></td>"
            "<td>{instance}</td></tr>"
            "</table>"
            "</div>"
        )

        formatted_header = header_template.format(
            pic_label=self.tr("Picture"),
            pic_id=picture_infos.get_id(),
            rank_str=rank_str,
            author_label=self.tr("Author"),
            author=picture_infos.get_author(),
            date_label=self.tr("Date"),
            date=picture_infos.get_date(),
            license_label=self.tr("License"),
            license=picture_infos.get_license(),
            instance_label=self.tr("Original instance"),
            instance=picture_infos.get_instance(),
        )
        self.header_label.setText(formatted_header)
        self.header_label.setOpenExternalLinks(True)
