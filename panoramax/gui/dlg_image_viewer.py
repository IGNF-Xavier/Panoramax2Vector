from __future__ import annotations

from enum import StrEnum, auto
from pathlib import Path

from qgis.core import QgsApplication
from qgis.PyQt import uic
from qgis.PyQt.QtCore import QSize, Qt
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QPushButton
from qgis.PyQt.QtWidgets import QHBoxLayout
from qgis.PyQt.QtWidgets import QComboBox
from qgis.PyQt.QtWidgets import (
    QDockWidget,
    QFrame,
    QLabel,
    QScrollArea,
    QSizePolicy,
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

        # other campaigns at this place, and the way on when a sequence stops
        self.around_row = QWidget()
        around = QHBoxLayout(self.around_row)
        around.setContentsMargins(0, 0, 0, 0)
        around.addWidget(QLabel(self.tr("Pictures taken here:")))
        self.cbo_dates = QComboBox()
        self.cbo_dates.setToolTip(
            self.tr(
                "The latest is shown first. An older one tells what was there before."
            )
        )
        around.addWidget(self.cbo_dates)
        self.btn_straight = QPushButton()
        self.btn_straight.setToolTip(
            self.tr("This sequence stops or turns: go on in another one.")
        )
        around.addWidget(self.btn_straight)
        around.addStretch(1)
        self.around_row.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed
        )
        self.around_row.setVisible(False)
        self.verticalLayout.insertWidget(1, self.around_row)

        #: docked above or below the map: everything is laid out in width
        self.wide = False
        self._infos = None
        self._margins = self.verticalLayout.contentsMargins()
        self.image_frame.setMinimumSize(200, 180)
        self.dockLocationChanged.connect(self.apply_dock_area)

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
        self.verticalLayout.removeWidget(self.around_row)
        top_layout.addWidget(self.around_row)
        top_layout.addWidget(self.view_splitter, 10)
        self.verticalLayout.removeItem(self.gridLayout)
        top_layout.addLayout(self.gridLayout)

        self.main_splitter = QSplitter(Qt.Orientation.Vertical)
        self.main_splitter.setChildrenCollapsible(False)
        self.main_splitter.addWidget(top)
        # the panel scrolls rather than forcing the window to grow
        self.digitizing_scroll = QScrollArea()
        self.digitizing_scroll.setWidgetResizable(True)
        self.digitizing_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.digitizing_scroll.setWidget(panel)
        self.main_splitter.addWidget(self.digitizing_scroll)
        self.main_splitter.setStretchFactor(0, 3)
        self.main_splitter.setStretchFactor(1, 2)
        self.digitizing_scroll.setVisible(False)

        # every spare pixel of height belongs to the pictures and the panel
        self.verticalLayout.addWidget(self.main_splitter, 10)

    def apply_dock_area(self, area) -> None:
        """Lay the panel out to suit where it is docked."""
        if area == Qt.DockWidgetArea.NoDockWidgetArea:
            return
        self.wide = area in (
            Qt.DockWidgetArea.BottomDockWidgetArea,
            Qt.DockWidgetArea.TopDockWidgetArea,
        )
        if self.wide:
            self.verticalLayout.setContentsMargins(6, 6, 6, 6)
        else:
            self.verticalLayout.setContentsMargins(self._margins)
        if getattr(self, "main_splitter", None) is not None:
            self.main_splitter.setOrientation(
                Qt.Orientation.Horizontal if self.wide else Qt.Orientation.Vertical
            )
            self._share_space()
        if self._infos:
            self.set_content_infos(*self._infos)

    def _share_space(self) -> None:
        """Split the room between the pictures and the digitizing panel."""
        if self.wide:
            width = max(self.main_splitter.width(), 1200)
            panel = max(420, int(width * 0.26))
            self.main_splitter.setSizes([width - panel, panel])
        else:
            height = max(self.main_splitter.height(), 700)
            self.main_splitter.setSizes([int(height * 0.6), int(height * 0.4)])

    def widen_panel(self, wide: bool) -> None:
        """Give the panel the room an editor needs, or share it as usual."""
        if getattr(self, "main_splitter", None) is None:
            return
        if not wide:
            self._share_space()
        elif self.wide:
            width = max(self.main_splitter.width(), 1200)
            panel = max(700, width // 2)
            self.main_splitter.setSizes([width - panel, panel])
        else:
            height = max(self.main_splitter.height(), 700)
            self.main_splitter.setSizes([height // 4, height * 3 // 4])

    def set_second_view_visible(self, visible: bool) -> None:
        """Show or hide the pinned picture beside the main one.

        When it appears, both pictures get the same width; the user is free to
        drag the handle afterwards.
        """
        if getattr(self, "second_view", None) is None:
            return
        appearing = visible and not self.second_view.isVisibleTo(self)
        self.second_view.setVisible(visible)
        if appearing:
            width = max(self.view_splitter.width(), 600)
            self.view_splitter.setSizes([width // 2, width // 2])

    def set_digitizing_panel_visible(self, visible: bool) -> None:
        """Show or hide the lower digitizing pane."""
        if getattr(self, "digitizing_panel", None) is None:
            return
        self.digitizing_scroll.setVisible(visible)
        if visible:
            self._share_space()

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

    def set_surroundings(
        self, dates: list, current: str = "", straight: str = ""
    ) -> None:
        """Offer the other campaigns of the place.

        :param dates: (label, picture id), one per campaign
        :param current: id of the picture on screen
        :param straight: label of the way on, empty when the sequence goes on
        """
        self.cbo_dates.clear()
        for label, picture_id in dates:
            self.cbo_dates.addItem(label, picture_id)
        self.cbo_dates.setCurrentIndex(max(0, self.cbo_dates.findData(current)))
        self.cbo_dates.setEnabled(len(dates) > 1)
        self.btn_straight.setText(straight)
        self.btn_straight.setVisible(bool(straight))
        self.around_row.setVisible(len(dates) > 1 or bool(straight))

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

        self._infos = (picture_infos, pictures_count)
        item_rank = picture_infos.get_rank_in_sequence()
        self.pano_widget.set_title(
            self.tr("Photo {} / {}").format(item_rank, pictures_count)
            if item_rank
            else ""
        )
        rank_str = f"({item_rank} / {pictures_count})" if item_rank else ""
        if self.wide:
            # one line: every pixel of height goes to the pictures
            link = f"https://explore.panoramax.fr?pic={picture_infos.get_id()}"
            parts = [
                f"<a href='{link}'>{picture_infos.get_id()[:8]}</a> {rank_str}",
                picture_infos.get_author(),
                picture_infos.get_date(),
                picture_infos.get_license(),
                picture_infos.get_instance(),
            ]
            self.header_label.setText(" &middot; ".join(str(p) for p in parts if p))
            self.header_label.setOpenExternalLinks(True)
            return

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
