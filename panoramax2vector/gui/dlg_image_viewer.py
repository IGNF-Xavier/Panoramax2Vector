from __future__ import annotations

from enum import StrEnum, auto
from pathlib import Path

from qgis.PyQt import uic
from qgis.PyQt.QtCore import QUrl, Qt, pyqtSignal
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import QHBoxLayout
from qgis.PyQt.QtWidgets import QComboBox
from qgis.PyQt.QtWidgets import QGridLayout
from qgis.PyQt.QtWidgets import (
    QDockWidget,
    QFrame,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from panoramax2vector.gui import ui
from panoramax2vector.gui.style import BAR_PX, SECONDARY, Message, dress
from panoramax2vector.gui.panoramax_widget import PanoramaxWidget
from panoramax2vector.model.picture import Picture
from panoramax2vector.toolbelt import PlgLogger


def _holder(button: QWidget) -> QWidget:
    """A place for a button the capture shows and hides by itself."""
    holder = QWidget()
    layout = QHBoxLayout(holder)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(button)
    return holder


class DlgImageViewer(QDockWidget):

    class Direction(StrEnum):
        """Navigation direction"""

        PREVIOUS = auto()
        NEXT = auto()

    #: the capture panel is asked to be put away (True) or back (False)
    photosOnlyToggled = pyqtSignal(bool)
    #: picture id chosen in the menu of the second view, empty for the next one
    secondCampaignChosen = pyqtSignal(str)
    #: the window was closed by its cross
    closed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__("Panoramax2Vector Viewer", parent)
        uic.loadUi(Path(__file__).parent / f"{Path(__file__).stem}.ui", self)

        # toolbelt
        self.log = PlgLogger().log

        for button, name in (
            (self.btn_previous, "mActionArrowLeft"),
            (self.btn_next, "mActionArrowRight"),
            (self.btn_center_map, "mActionPanToSelected"),
        ):
            button.setText("")
            dress(button, SECONDARY, name)
            button.setMinimumSize(0, 0)
            button.setFixedSize(40, 28)
        #: True once the capture panel is under the pictures
        self.embedded = False

        self.pano_widget = PanoramaxWidget()
        self.pano_widget.placeholder = self.tr(
            "No picture yet.\n\n"
            "1. Say what you survey, in the Survey tab.\n"
            "2. Click on the map, on a Panoramax street.\n"
            "3. Click on an object in the picture,\n"
            "or find the objects the pictures already show."
        )
        self.frame_layout.addWidget(self.pano_widget)
        self._orientation = 0.0
        self.initial_orientation = 0.0

        # instruction banner used by the digitizing workflow
        self.digitizing_hint = Message("step", plain=True)
        self.digitizing_hint.setVisible(False)
        self.verticalLayout.insertWidget(0, self.digitizing_hint)

        # other campaigns at this place, and the way on when a sequence stops;
        # over the second picture, the campaign it may be taken from
        self.around_row = QWidget()
        halves = QHBoxLayout(self.around_row)
        halves.setContentsMargins(0, 0, 0, 0)
        self.here_box = QWidget()
        around = QHBoxLayout(self.here_box)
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
        halves.addWidget(self.here_box, 1)
        self.second_box = QWidget()
        self.second_box.setObjectName("secondCampaign")
        second = QHBoxLayout(self.second_box)
        second.setContentsMargins(4, 0, 4, 0)
        self.lbl_second = QLabel()
        second.addWidget(self.lbl_second)
        self.cbo_second = QComboBox()
        self.cbo_second.setToolTip(self.tr("The campaign the second aim is taken in."))
        self.cbo_second.activated.connect(
            lambda index: self.secondCampaignChosen.emit(
                self.cbo_second.itemData(index)
            )
        )
        second.addWidget(self.cbo_second, 1)
        halves.addWidget(self.second_box, 1)
        self.here_box.setVisible(False)
        self.second_box.setVisible(False)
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

        self.embedded = True
        # under the pictures: moving along and keeping in the middle of both,
        # leafing through the pictures of the object on the right
        under = QWidget()
        under.setFixedHeight(BAR_PX)
        lines = QGridLayout(under)
        lines.setContentsMargins(0, 0, 0, 0)
        lines.setVerticalSpacing(1)
        lines.setColumnStretch(0, 1)
        lines.setColumnStretch(2, 1)
        row = QHBoxLayout()
        row.setSpacing(4)
        row.addWidget(self.btn_center_map)
        row.addWidget(self.btn_previous)
        self.lbl_rank = QLabel()
        self.lbl_rank.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_rank.setStyleSheet("font-weight: bold;")
        self.lbl_rank.setMinimumWidth(100)
        row.addWidget(self.lbl_rank)
        row.addWidget(self.btn_next)
        self.pin_holder = _holder(panel.btn_pin)
        row.addWidget(self.pin_holder)
        lines.addLayout(row, 0, 1)
        self.btn_photos_only = QPushButton()
        self.btn_photos_only.setToolTip(
            self.tr(
                "Looks at the pictures without capturing: what is being "
                "captured is kept."
            )
        )
        self.btn_photos_only.clicked.connect(
            lambda _=False: self.photosOnlyToggled.emit(not self.photos_only)
        )
        lines.addWidget(self.btn_photos_only, 0, 0, Qt.AlignmentFlag.AlignLeft)
        self.set_photos_only(False)
        lines.addWidget(second_view.under, 0, 2, Qt.AlignmentFlag.AlignVCenter)
        second_view.under.setVisible(False)
        self.verticalLayout.removeItem(self.gridLayout)
        lines.addWidget(self.header_label, 1, 0, 1, 3)
        self.header_label.setWordWrap(False)
        self.header_label.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self.header_label.setStyleSheet("QLabel {color: #757575; font-size: 11px;}")
        self.header_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.verticalLayout.removeWidget(self.image_frame)

        # top row: main picture, and the pinned one beside it when shown
        self.view_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.view_splitter.setChildrenCollapsible(False)
        self.view_splitter.addWidget(self.image_frame)
        self.view_splitter.addWidget(second_view)
        self.view_splitter.setStretchFactor(0, 2)
        self.view_splitter.setStretchFactor(1, 1)
        second_view.setVisible(False)
        second_view.take_unpin(_holder(panel.btn_unpin))

        # the pictures, then what to do with them
        self.action_bar = panel.action_bar
        self.action_bar.messages.insertWidget(0, self.digitizing_hint)
        top = QWidget()
        top_layout = self.top_layout = QVBoxLayout(top)
        top_layout.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout.removeWidget(self.around_row)
        top_layout.addWidget(self.around_row)
        # what the campaign on screen needs: _place_head moves it with the tabs
        top_layout.insertWidget(0, panel.band)
        top_layout.addWidget(self.view_splitter, 10)
        top_layout.addWidget(under)
        top_layout.addWidget(self.action_bar)
        for widget in (
            self.action_bar,
            self.pin_holder,
            second_view.unpin_holder,
            panel.band,
        ):
            widget.setVisible(False)

        self.main_splitter = QSplitter(Qt.Orientation.Vertical)
        self.main_splitter.setChildrenCollapsible(False)
        self.main_splitter.addWidget(top)
        # the panel scrolls rather than forcing the window to grow
        self.digitizing_scroll = QScrollArea()
        self.digitizing_scroll.setWidgetResizable(True)
        self.digitizing_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.digitizing_scroll.setWidget(panel)
        self.panel_column = QWidget()
        column_layout = QVBoxLayout(self.panel_column)
        column_layout.setContentsMargins(0, 0, 0, 0)
        column_layout.setSpacing(2)
        column_layout.addWidget(self.digitizing_scroll)
        self.main_splitter.addWidget(self.panel_column)
        # a line one sees between the pictures and the panel, and a handle
        for splitter in (self.main_splitter, self.view_splitter):
            splitter.setHandleWidth(7)
            splitter.setStyleSheet(
                "QSplitter::handle {background: %s; border-radius: 3px;}" % ui.HOVER
            )
        self.panel_column.setObjectName("panelColumn")
        self.panel_column.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.panel_column.setStyleSheet(
            "#panelColumn {border: 1px solid %s; border-radius: 6px;}" % ui.EDGE
        )
        column_layout.setContentsMargins(3, 3, 3, 3)
        self.main_splitter.setStretchFactor(0, 3)
        self.main_splitter.setStretchFactor(1, 2)
        self.digitizing_scroll.setVisible(False)
        self.panel_column.setVisible(False)

        # every spare pixel of height belongs to the pictures and the panel
        self.verticalLayout.addWidget(self.main_splitter, 10)

        # the tabs on the right, where what they hold is filled in
        self.tab_bar = QTabBar()
        self.tab_bar.setDocumentMode(True)
        self.tab_bar.setExpanding(False)
        for index in range(panel.tabs.count()):
            self.tab_bar.addTab(panel.tabs.tabText(index))
        self.tab_bar.currentChanged.connect(panel.tabs.setCurrentIndex)
        panel.tabShown.connect(self._mirror_tabs)
        panel.tabs.tabBar().hide()
        #: the head of the panel: the mark and the name, over the panel
        self.brand = ui.brand("Panoramax2Vector")
        self.btn_help = QPushButton(self.tr("Help"))
        ui.secondary(self.btn_help, "help")
        self.btn_help.setToolTip(
            self.tr("Opens the page of the guide for the screen shown")
        )
        self.btn_help.clicked.connect(
            lambda _=False: QDesktopServices.openUrl(QUrl(panel.guide_page()))
        )
        self.brand.layout().addWidget(self.btn_help)
        column_layout.insertWidget(0, self.brand)
        self._place_head()
        ui.fit_tabs(self.tab_bar, self.panel_column)
        self.tab_bar.setVisible(False)
        self._mirror_tabs()

    def set_photos_only(self, photos_only: bool) -> None:
        """Say on the button what it would do next."""
        self.photos_only = photos_only
        if photos_only:
            self.btn_photos_only.setText(self.tr("Capture objects"))
            ui.main(self.btn_photos_only, "pin")
        else:
            self.btn_photos_only.setText(self.tr("Photos only"))
            ui.secondary(self.btn_photos_only, "eye")

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt name
        super().closeEvent(event)
        self.closed.emit()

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
            self._place_head()
            self._share_space()
        if self._infos:
            self.set_content_infos(*self._infos)

    def _place_head(self) -> None:
        """Place the tabs, and what the campaign needs.

        Over the panel when it stands beside the pictures, which then get the
        whole height and where the operator answers; above the pictures when
        the panel is under them.
        """
        if getattr(self, "tab_bar", None) is None:
            return
        band = self.digitizing_panel.band
        column = self.panel_column.layout()
        beside = self.main_splitter.orientation() == Qt.Orientation.Horizontal
        if (column.indexOf(self.tab_bar) == 1) == beside and (
            self.verticalLayout.indexOf(self.tab_bar) == 0
        ) != beside:
            return
        for layout in (column, self.verticalLayout):
            layout.removeWidget(self.tab_bar)
        for layout in (column, self.top_layout):
            layout.removeWidget(band)
        if beside:
            column.insertWidget(1, self.tab_bar, 0, Qt.AlignmentFlag.AlignRight)
            column.insertWidget(2, band)
        else:
            self.verticalLayout.insertWidget(
                0, self.tab_bar, 0, Qt.AlignmentFlag.AlignRight
            )
            self.top_layout.insertWidget(0, band)

    def _mirror_tabs(self) -> None:
        """The tabs of the panel, shown across the whole dock."""
        panel = self.digitizing_panel
        self.tab_bar.blockSignals(True)
        self.tab_bar.setCurrentIndex(panel.tabs.currentIndex())
        for index in range(panel.tabs.count()):
            self.tab_bar.setTabIcon(index, panel.tabs.tabIcon(index))
        self.tab_bar.blockSignals(False)
        ui.fit_tabs(self.tab_bar, self.panel_column)  # a dot widens its tab
        self._show_band(not self.panel_column.isHidden())

    def _show_band(self, digitizing: bool) -> None:
        """The questions about the campaign belong to the capture tab only."""
        panel = self.digitizing_panel
        panel.band.setVisible(digitizing and panel.tab() == "capture")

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
        self.second_view.under.setVisible(visible)
        if appearing:
            width = max(self.view_splitter.width(), 600)
            self.view_splitter.setSizes([width // 2, width // 2])

    def set_digitizing_panel_visible(self, visible: bool) -> None:
        """Show or hide the lower digitizing pane."""
        if getattr(self, "digitizing_panel", None) is None:
            return
        self.panel_column.setVisible(visible)
        self.digitizing_scroll.setVisible(visible)
        for widget in (
            self.action_bar,
            self.pin_holder,
            self.second_view.unpin_holder,
            self.tab_bar,
        ):
            widget.setVisible(visible)
        self._show_band(visible)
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

    def set_loading(self, loading: bool) -> None:
        """Say that a picture is on its way, without moving anything."""
        if loading:
            self.pano_widget.set_title(self.tr("Loading the picture..."))
        elif self._infos:
            self.set_content_infos(*self._infos)
        else:
            self.pano_widget.set_title("")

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
        self.here_box.setVisible(len(dates) > 1 or bool(straight))
        self._show_around_row()

    def set_second_campaigns(
        self, entries: list, current: str = "", other: bool = False
    ) -> None:
        """Say which campaign the second picture is from, and offer the others.

        :param entries: (label, picture id), an empty id for the next picture
            of the campaign aimed in; none to take the menu away
        :param current: id of the suggested picture on screen
        :param other: the one on screen belongs to another campaign
        """
        self.cbo_second.clear()
        for label, picture_id in entries:
            self.cbo_second.addItem(label, picture_id)
        self.cbo_second.setCurrentIndex(max(0, self.cbo_second.findData(current)))
        self.lbl_second.setText(
            self.tr("Second view: another campaign")
            if other
            else self.tr("Second view:")
        )
        self.second_box.setStyleSheet(
            "QWidget#secondCampaign {background-color: #fff3e0; border: 1px solid "
            "#e65100; border-radius: 3px;} QLabel {color: #a14a00; font-weight: bold;}"
            if other
            else ""
        )
        self.second_box.setVisible(bool(entries))
        self._show_around_row()

    def _show_around_row(self) -> None:
        self.around_row.setVisible(
            not self.here_box.isHidden() or not self.second_box.isHidden()
        )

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
        rank = f"{item_rank} / {pictures_count}" if pictures_count else str(item_rank)
        self.pano_widget.set_title(
            self.tr("Photo {}").format(rank) if item_rank else ""
        )
        rank_str = f"({rank})" if item_rank else ""
        if self.embedded:
            self.lbl_rank.setText(self.tr("Photo {}").format(rank) if item_rank else "")
            self.lbl_rank.setVisible(bool(item_rank))
        if self.wide or self.embedded:
            # one line: every pixel of height goes to the pictures
            link = f"https://explore.panoramax.fr?pic={picture_infos.get_id()}"
            parts = [
                f"<a href='{link}'>{picture_infos.get_id()[:8]}</a> {rank_str}",
                picture_infos.get_author(),
                picture_infos.get_date(),
                picture_infos.get_license(),
                picture_infos.get_instance(),
            ]
            text = " &middot; ".join(str(p) for p in parts if p)
            self.header_label.setText(" &middot; ".join(str(p) for p in parts[:4] if p))
            self.header_label.setToolTip(text)  # with the instance, and whole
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
