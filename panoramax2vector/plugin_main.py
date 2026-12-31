#! python3  # noqa: E265

"""
Main plugin module.
"""

# standard
from functools import partial
from pathlib import Path

# PyQGIS
from qgis.core import Qgis, QgsApplication, QgsSettings
from qgis.gui import QgisInterface
from qgis.PyQt.QtCore import QCoreApplication, QLocale, Qt, QTranslator, QUrl
from qgis.PyQt.QtGui import QDesktopServices, QIcon
from qgis.PyQt.QtWidgets import QAction

# project
from panoramax2vector.__about__ import (
    DIR_PLUGIN_ROOT,
    __icon_path__,
    __title__,
    __uri_homepage__,
)
from panoramax2vector.gui import ui
from panoramax2vector.gui.dck_instances import InstancesDock
from panoramax2vector.gui.picture_links import PictureLinks
from panoramax2vector.gui.digitizing_controller import DigitizingController
from panoramax2vector.gui.dlg_digitizing import DlgDigitizing
from panoramax2vector.gui.dlg_second_view import DlgSecondView
from panoramax2vector.gui.dlg_settings import PlgOptionsFactory
from panoramax2vector.gui.panoramax_map_tool import PanoramaxMapTool
from panoramax2vector.processing import Panoramax2VectorProvider
from panoramax2vector.service.instance_registry import InstanceRegistry
from panoramax2vector.toolbelt import PlgLogger, PlgOptionsManager
from panoramax2vector.toolbelt.translation import TsTranslator

# ############################################################################
# ########## Classes ###############
# ##################################


class Panoramax2VectorPlugin:
    def __init__(self, iface: QgisInterface):
        """Constructor.

        :param iface: An interface instance that will be passed to this class which \
        provides the hook by which you can manipulate the QGIS application at run time.
        :type iface: QgsInterface
        """
        self.iface = iface
        self.log = PlgLogger().log
        self.provider = None

        # translation
        # initialize the locale
        self.locale: str = QgsSettings().value("locale/userLocale", QLocale().name())[
            0:2
        ]
        locale_path: Path = (
            DIR_PLUGIN_ROOT / f"resources/i18n/{__title__.lower()}_{self.locale}.qm"
        )
        self.log(
            message=f"Translation: {self.locale}, {locale_path}",
            log_level=Qgis.MessageLevel.NoLevel,
        )
        # a package built without lrelease only carries the .ts file
        self.translator = None
        if locale_path.exists():
            self.translator = QTranslator()
            self.translator.load(str(locale_path.resolve()))
        elif locale_path.with_suffix(".ts").exists():
            self.translator = TsTranslator(locale_path.with_suffix(".ts"))
        if self.translator:
            QCoreApplication.installTranslator(self.translator)

        # dialogs placeholders
        self.dlg_digitizing = None
        self.dlg_second_view = None
        self.digitizing_controller = None
        #: the one button: the photos and the capture panel
        self.action_panel = None
        #: the pictures are looked at, the capture panel put away
        self.photos_only = False
        self._previous_tool = None

        # instances
        self.instance_registry = InstanceRegistry()
        self.instances_dock = None

    def initGui(self):
        """Set up plugin UI elements."""
        # manage map tool change
        self.iface.mapCanvas().mapToolSet.connect(self.onMapToolChanged)

        # settings page within the QGIS preferences menu
        self.options_factory = PlgOptionsFactory()
        self.iface.registerOptionsWidgetFactory(self.options_factory)

        # -- Actions
        self.action_help = QAction(
            QgsApplication.getThemeIcon("mActionHelpContents.svg"),
            self.tr("Help"),
            self.iface.mainWindow(),
        )
        # the documentation: the preferences window would be a modal one
        self.action_help.triggered.connect(
            lambda: QDesktopServices.openUrl(QUrl(__uri_homepage__))
        )
        # map tool
        self.map_tool = PanoramaxMapTool(self.iface.mapCanvas(), self.iface)
        # "Photo 1" in the form of an object shows it here, not in a browser
        self.picture_links = PictureLinks(self.show_linked_picture)

        # Digitize objects seen in the pictures
        # both live inside the picture viewer, as panes of a single panel
        self.dlg_digitizing = DlgDigitizing()
        self.dlg_digitizing.settings.instancesRequested.connect(
            self.display_dlg_instances
        )
        self.dlg_second_view = DlgSecondView()
        self.map_tool.dlg_image_viewer.embed_digitizing(
            panel=self.dlg_digitizing, second_view=self.dlg_second_view
        )

        self.digitizing_controller = DigitizingController(
            iface=self.iface,
            viewer=self.map_tool.dlg_image_viewer,
            panel=self.dlg_digitizing,
            map_tool=self.map_tool,
            second_view=self.dlg_second_view,
        )
        self.map_tool.pictureDisplayed.connect(
            self.digitizing_controller.on_picture_displayed
        )

        viewer = self.map_tool.dlg_image_viewer
        viewer.photosOnlyToggled.connect(self.set_photos_only)
        viewer.closed.connect(self.close_panel)

        # -- One button, which opens and closes everything
        self.action_panel = QAction(ui.mark_icon(), __title__, self.iface.mainWindow())
        self.action_panel.setCheckable(True)
        self.action_panel.setToolTip(
            self.tr("Show or close the photos and the capture panel")
        )
        self.action_panel.triggered.connect(self.toggle_panel)

        self.iface.addPluginToMenu(__title__, self.action_panel)
        self.iface.addPluginToMenu(__title__, self.action_help)
        self.iface.addToolBarIcon(self.action_panel)

        # -- Processing
        self.initProcessing()

        # -- Help menu : documentation, issues...
        self.iface.pluginHelpMenu().addSeparator()
        self.action_help_plugin_menu_documentation = QAction(
            QIcon(str(__icon_path__)),
            f"{__title__} - Documentation",
            self.iface.mainWindow(),
        )
        self.action_help_plugin_menu_documentation.triggered.connect(
            partial(QDesktopServices.openUrl, QUrl(__uri_homepage__))
        )

        self.iface.pluginHelpMenu().addAction(
            self.action_help_plugin_menu_documentation
        )

    def initProcessing(self):
        self.provider = Panoramax2VectorProvider()
        QgsApplication.processingRegistry().addProvider(self.provider)

    def tr(self, message: str) -> str:
        """Get the translation for a string using Qt translation API.

        :param message: string to be translated.
        :type message: str

        :returns: Translated version of message.
        :rtype: str
        """
        return QCoreApplication.translate(self.__class__.__name__, message)

    def onMapToolChanged(self, newTool, oldTool):
        """Remember the tool to give back. Another tool closes nothing: the
        button brings the click on the streets back."""
        if newTool is self.map_tool and oldTool is not self.map_tool:
            self._previous_tool = oldTool

    def show_linked_picture(self, picture_id, azimuth, elevation) -> None:
        """A picture asked for by the form or an action of an object."""
        if not self.action_panel.isChecked():
            self.open_panel(photos_only=True)
        self.map_tool.open_picture(picture_id, azimuth, elevation)

    def toggle_panel(self, checked: bool) -> None:
        """The toolbar button: open, or close. With another map tool in hand it
        first takes the click on the streets back, so nothing closes unasked.

        :param checked: the state Qt has just given the button
        :type checked: bool
        """
        if self.digitizing_controller is None:
            return
        if checked:
            self.open_panel()
        elif self.iface.mapCanvas().mapTool() is not self.map_tool:
            self.action_panel.setChecked(True)
            self.iface.mapCanvas().setMapTool(self.map_tool)
        else:
            self.close_panel()

    def open_panel(self, photos_only: bool = False) -> None:
        """Show the photos, with the capture panel unless only looking.

        :param photos_only: keep the capture panel put away
        :type photos_only: bool
        """
        self.action_panel.setChecked(True)
        canvas = self.iface.mapCanvas()
        if canvas.mapTool() is self.map_tool:
            self.map_tool.activate()  # the viewer may have been closed
        else:
            canvas.setMapTool(self.map_tool)
        viewer = self.map_tool.dlg_image_viewer
        viewer.show()
        viewer.raise_()
        self.set_photos_only(photos_only)

    def set_photos_only(self, photos_only: bool) -> None:
        """Put the capture panel away, or bring it back. What is being captured
        is kept: aiming only waits.

        :param photos_only: True to look at the pictures only
        :type photos_only: bool
        """
        self.photos_only = photos_only
        controller = self.digitizing_controller
        viewer = self.map_tool.dlg_image_viewer
        viewer.set_photos_only(photos_only)
        if photos_only:
            viewer.set_digitizing_panel_visible(False)
            for view in (viewer, controller.second_view):
                view.pano_widget.set_aiming_enabled(False)
            return
        viewer.set_digitizing_panel_visible(True)
        if not controller.enabled:
            controller.set_enabled(True)
        for view in (viewer, controller.second_view):
            view.pano_widget.set_aiming_enabled(True)
        # refresh with whatever picture is already on screen
        controller.on_picture_displayed()

    def close_panel(self) -> None:
        """Close the photos and the panel, and give the previous map tool back."""
        self.action_panel.setChecked(False)
        viewer = self.map_tool.dlg_image_viewer
        viewer.set_digitizing_panel_visible(False)
        viewer.set_second_view_visible(False)
        self.digitizing_controller.set_enabled(False)
        self.photos_only = False
        viewer.hide()
        canvas = self.iface.mapCanvas()
        if canvas.mapTool() is self.map_tool:
            canvas.unsetMapTool(self.map_tool)
            if self._previous_tool is not None:
                canvas.setMapTool(self._previous_tool)
            else:
                self.iface.actionPan().trigger()

    def unload(self):
        """Cleans up when plugin is disabled/uninstalled."""
        # the map gives the tool of the plugin back before it goes
        canvas = self.iface.mapCanvas()
        canvas.mapToolSet.disconnect(self.onMapToolChanged)
        if canvas.mapTool() is self.map_tool:
            canvas.unsetMapTool(self.map_tool)
        if self.instances_dock is not None:
            self.iface.removeDockWidget(self.instances_dock)
            self.instances_dock.deleteLater()
            self.instances_dock = None
        self.picture_links.unregister()
        if self.translator:
            QCoreApplication.removeTranslator(self.translator)
        # -- Clean up menu
        self.iface.removePluginMenu(__title__, self.action_panel)
        self.iface.removePluginMenu(__title__, self.action_help)

        # -- Clean up toolbar
        self.iface.removeToolBarIcon(self.action_panel)

        # -- Clean up digitizing
        if self.digitizing_controller is not None:
            self.digitizing_controller.cleanup()
        for widget in (self.dlg_digitizing, self.dlg_second_view):
            if widget is not None:
                widget.deleteLater()

        # -- Clean up preferences panel in QGIS settings
        self.iface.unregisterOptionsWidgetFactory(self.options_factory)

        # -- Unregister processing
        QgsApplication.processingRegistry().removeProvider(self.provider)

        # remove from QGIS help/extensions menu
        if self.action_help_plugin_menu_documentation:
            self.iface.pluginHelpMenu().removeAction(
                self.action_help_plugin_menu_documentation
            )

        self.map_tool.cleanup()

    # ------------------------------------------------------------------
    # Panoramax instances
    # ------------------------------------------------------------------

    def display_dlg_instances(self) -> None:
        """Show the instance browser, docked in QGIS."""
        url = PlgOptionsManager().get_plg_settings().instance_url
        if self.instances_dock is None:
            self.instances_dock = InstancesDock(
                registry=self.instance_registry,
                current_url=url,
                parent=self.iface.mainWindow(),
            )
            self.instances_dock.pane.chosen.connect(self.on_instance_chosen)
            self.iface.addDockWidget(
                Qt.DockWidgetArea.RightDockWidgetArea, self.instances_dock
            )
        else:
            self.instances_dock.pane.set_current(url)
        self.instances_dock.show()
        self.instances_dock.raise_()

    def on_instance_chosen(self, instance) -> None:
        self.instances_dock.hide()
        self.apply_instance(instance.url, instance.display_name)

    def apply_instance(self, url: str, name: str) -> None:
        """Persist the selected instance and reload everything that depends on it.

        :param url: base URL of the instance
        :type url: str
        :param name: display name of the instance
        :type name: str
        """
        settings_manager = PlgOptionsManager()
        previous = (settings_manager.get_plg_settings().instance_url or "").rstrip("/")
        url = (url or "").rstrip("/")
        if not url:
            return

        settings_manager.set_value_from_key("instance_url", url)
        settings_manager.set_value_from_key("instance_name", name)
        if self.dlg_digitizing is not None:
            self.dlg_digitizing.settings.refresh()

        if url != previous:
            # picture identifiers are instance specific: a capture in progress
            # would mix up two servers
            if self.digitizing_controller is not None:
                self.digitizing_controller.current_picture = None
                self.digitizing_controller.abort_feature()
            self.map_tool.reload_instance()
