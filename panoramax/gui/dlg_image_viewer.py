from __future__ import annotations

from enum import StrEnum, auto
from pathlib import Path

from qgis.core import QgsApplication
from qgis.PyQt import uic
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QDockWidget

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
