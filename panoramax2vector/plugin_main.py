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
from qgis.PyQt.QtWidgets import QAction, QComboBox

# project
from panoramax2vector.__about__ import (
    DIR_PLUGIN_ROOT,
    __icon_path__,
    __title__,
    __uri_homepage__,
)
from panoramax2vector.gui.dck_instances import InstancesDock
from panoramax2vector.gui.picture_links import PictureLinks
from panoramax2vector.gui.digitizing_controller import DigitizingController
from panoramax2vector.gui.dlg_authentication import AuthenticationDialog
from panoramax2vector.gui.dlg_digitizing import DlgDigitizing
from panoramax2vector.gui.dlg_second_view import DlgSecondView
from panoramax2vector.gui.dlg_settings import PlgOptionsFactory
from panoramax2vector.gui.panoramax_map_tool import PanoramaxMapTool
from panoramax2vector.processing import Panoramax2VectorProvider
from panoramax2vector.service.instance_registry import InstanceRegistry
from panoramax2vector.toolbelt import PlgLogger, PlgOptionsManager, former_name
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
        # before anything reads the settings or the profile
        former_name.adopt()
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
        self.dlg_register_instance = None
        self.dlg_digitizing = None
        self.dlg_second_view = None
        self.digitizing_controller = None
        self.action_digitize = None

        # instances
        self.instance_registry = InstanceRegistry()
        self.cbx_instance = None
        self.action_instances = None
        self.action_instance_widget = None
        self.instances_dock = None

    def initGui(self):
        """Set up plugin UI elements."""
        # manage map tool change
        self.iface.mapCanvas().mapToolSet.connect(self.onMapToolChanged)

        # settings page within the QGIS preferences menu
        self.options_factory = PlgOptionsFactory()
        self.iface.registerOptionsWidgetFactory(self.options_factory)

        # -- Actions
        # Instance registration (authentication)
        self.dlg_register_instance = AuthenticationDialog(self.iface.mainWindow())
        self.action_instance_new = QAction(
            QgsApplication.getThemeIcon("mActionAdd.svg"),
            self.tr("Register a new Panoramax instance"),
            self.iface.mainWindow(),
        )
        self.action_instance_new.triggered.connect(
            self.display_dlg_instance_registration
        )

        # Display geolocated picture (viewer)
        self.action_viewer = QAction(
            QIcon(str(__icon_path__)),
            self.tr("Geolocated picture viewer"),
            self.iface.mainWindow(),
        )
        self.action_viewer.setCheckable(True)
        self.action_viewer.triggered.connect(self.activate_map_tool)

        self.action_help = QAction(
            QgsApplication.getThemeIcon("console/iconSettingsConsole.svg"),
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

        # -- Instance selector
        self.action_instances = QAction(
            QgsApplication.getThemeIcon("mActionSharingExport.svg"),
            self.tr("Choose a Panoramax instance..."),
            self.iface.mainWindow(),
        )
        self.action_instances.setToolTip(
            self.tr(
                "Browse the Panoramax federation and choose which server the "
                "plugin talks to."
            )
        )
        self.action_instances.triggered.connect(self.display_dlg_instances)

        self.cbx_instance = QComboBox()
        self.cbx_instance.setMinimumWidth(180)
        self.cbx_instance.setToolTip(self.tr("Panoramax instance in use"))
        self.populate_instance_combo()
        self.cbx_instance.activated.connect(self.on_instance_combo_activated)
        self.action_instance_widget = self.iface.addToolBarWidget(self.cbx_instance)

        self.action_digitize = QAction(
            QgsApplication.getThemeIcon("mActionCapturePoint.svg"),
            self.tr("Digitize objects from pictures"),
            self.iface.mainWindow(),
        )
        self.action_digitize.setCheckable(True)
        self.action_digitize.setToolTip(
            self.tr(
                "Locate an object by aiming at it in two different pictures, "
                "then fill the attribute form of the target layer."
            )
        )
        self.action_digitize.triggered.connect(self.toggle_digitizing)

        # -- Menu
        self.iface.addPluginToMenu(__title__, self.action_viewer)
        self.iface.addPluginToMenu(__title__, self.action_digitize)
        self.action_welcome = QAction(
            self.tr("Getting started..."), self.iface.mainWindow()
        )
        self.action_welcome.triggered.connect(self.show_getting_started)
        self.iface.addPluginToMenu(__title__, self.action_welcome)
        self.iface.addPluginToMenu(__title__, self.action_instances)
        self.iface.addPluginToMenu(__title__, self.action_help)
        # If authentication needed in future :
        # self.iface.addPluginToMenu(__title__, self.action_instance_new)

        # -- Toolbar
        self.iface.addToolBarIcon(self.action_viewer)
        self.iface.addToolBarIcon(self.action_digitize)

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
        if newTool and (newTool.toolName() != "Panoramax2Vector"):
            self.log(
                message="Uncheck Panoramax map tool",
                log_level=Qgis.MessageLevel.Info,
            )
            self.action_viewer.setChecked(False)
            # digitizing only makes sense while the viewer tool is active
            if self.action_digitize and self.action_digitize.isChecked():
                self.action_digitize.setChecked(False)
                self.toggle_digitizing(False)

    def show_linked_picture(self, picture_id, azimuth, elevation) -> None:
        """A picture asked for by the form or an action of an object."""
        if not self.action_viewer.isChecked():
            self.action_viewer.setChecked(True)
            self.activate_map_tool(True)
        self.map_tool.open_picture(picture_id, azimuth, elevation)

    def toggle_digitizing(self, checked: bool) -> None:
        """Show or hide the digitizing workflow.

        :param checked: whether the digitizing mode is requested
        :type checked: bool
        """
        if self.digitizing_controller is None:
            return
        viewer = self.map_tool.dlg_image_viewer
        if checked:
            # the workflow needs the picture viewer to be running
            if not self.action_viewer.isChecked():
                self.action_viewer.setChecked(True)
                self.activate_map_tool(True)
            viewer.show()
            viewer.raise_()
            viewer.set_digitizing_panel_visible(True)
        else:
            viewer.set_digitizing_panel_visible(False)
            viewer.set_second_view_visible(False)
        self.digitizing_controller.set_enabled(checked)
        # refresh with whatever picture is already on screen
        self.digitizing_controller.on_picture_displayed()

    def unload(self):
        """Cleans up when plugin is disabled/uninstalled."""
        if self.instances_dock is not None:
            self.iface.removeDockWidget(self.instances_dock)
            self.instances_dock.deleteLater()
            self.instances_dock = None
        self.picture_links.unregister()
        if self.translator:
            QCoreApplication.removeTranslator(self.translator)
        # -- Clean up menu
        self.iface.removePluginMenu(__title__, self.action_viewer)
        self.iface.removePluginMenu(__title__, self.action_digitize)
        self.iface.removePluginMenu(__title__, self.action_welcome)
        self.iface.removePluginMenu(__title__, self.action_instances)
        self.iface.removePluginMenu(__title__, self.action_help)
        # If authentication needed in future :
        self.iface.removePluginMenu(__title__, self.action_instance_new)

        # -- Clean up toolbar
        self.iface.removeToolBarIcon(self.action_viewer)
        self.iface.removeToolBarIcon(self.action_digitize)
        if self.action_instance_widget is not None:
            self.iface.removeToolBarIcon(self.action_instance_widget)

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

    def populate_instance_combo(self) -> None:
        """Fill the toolbar selector with the known instances.

        The list is read from the local cache only: QGIS must never wait for
        the network while it starts up.
        """
        if self.cbx_instance is None:
            return
        current_url = (
            PlgOptionsManager().get_plg_settings().instance_url or ""
        ).rstrip("/")

        self.cbx_instance.blockSignals(True)
        self.cbx_instance.clear()
        instances = self.instance_registry.instances(allow_download=False)
        selected = 0
        for index, instance in enumerate(instances):
            self.cbx_instance.addItem(instance.display_name, instance.url)
            tooltip = instance.description or instance.summary
            self.cbx_instance.setItemData(
                index, f"{instance.url}\n{tooltip}".strip(), Qt.ItemDataRole.ToolTipRole
            )
            if instance.url.rstrip("/") == current_url:
                selected = index
        self.cbx_instance.insertSeparator(self.cbx_instance.count())
        self.cbx_instance.addItem(self.tr("All instances..."), "__browse__")
        self.cbx_instance.setCurrentIndex(selected)
        self.cbx_instance.blockSignals(False)

    def on_instance_combo_activated(self, index: int) -> None:
        """Apply the instance picked in the toolbar selector."""
        url = self.cbx_instance.itemData(index)
        if url == "__browse__":
            self.populate_instance_combo()
            self.display_dlg_instances()
            return
        if not url:
            return
        self.apply_instance(url, self.cbx_instance.itemText(index))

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
            # an instance added or forgotten there shows in the toolbar
            self.instances_dock.visibilityChanged.connect(
                lambda _: self.populate_instance_combo()
            )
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

    def show_getting_started(self) -> None:
        """Open the capture panel on its settings tab."""
        self.action_digitize.setChecked(True)
        self.toggle_digitizing(True)
        self.digitizing_controller.show_settings()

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
        self.populate_instance_combo()
        if self.dlg_digitizing is not None:
            self.dlg_digitizing.settings.refresh()

        if url != previous:
            # picture identifiers are instance specific: a capture in progress
            # would mix up two servers
            if self.digitizing_controller is not None:
                self.digitizing_controller.current_picture = None
                self.digitizing_controller.abort_feature()
            self.map_tool.reload_instance()

    def display_dlg_instance_registration(self) -> None:
        """Display instance registration dialog."""
        if self.dlg_register_instance is not None:
            self.dlg_register_instance.show()

    def activate_map_tool(self, checked):
        canvas = self.iface.mapCanvas()
        self.log(
            message="Activate Panoramax map tool",
            log_level=Qgis.MessageLevel.Info,
        )
        if not checked:
            self.action_viewer.setChecked(True)
        canvas.setMapTool(self.map_tool)
