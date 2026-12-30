#! python3  # noqa: E265

"""
    Processing provider module.
"""

# PyQGIS
from qgis.core import QgsProcessingProvider
from qgis.PyQt.QtCore import QCoreApplication
from qgis.PyQt.QtGui import QIcon

# project
from panoramax.__about__ import __icon_path__, __version__
from panoramax.processing.apply_position_fix import ApplyPositionFixAlgorithm
from panoramax.processing.compare_positions import ComparePositionsAlgorithm
from panoramax.processing.register_campaign import RegisterCampaignAlgorithm
from panoramax.processing.calibrate_camera_height import (
    CalibrateCameraHeightAlgorithm,
)
from panoramax.processing.check_position_fix import CheckPositionFixAlgorithm
from panoramax.processing.complete_surfaces import CompleteSurfacesAlgorithm
from panoramax.processing.create_layers import CreateLayersAlgorithm
from panoramax.processing.detect_objects import DetectObjectsAlgorithm
from panoramax.processing.geocode import GeocodeAlgorithm
from panoramax.processing.import_lens import ImportLensAlgorithm
from panoramax.processing.locate_from_aims import LocateFromAimsAlgorithm
from panoramax.processing.recompute_from_aims import RecomputeFromAimsAlgorithm
from panoramax.processing.terrain_altitude import TerrainAltitudeAlgorithm

# ############################################################################
# ########## Classes ###############
# ##################################


class PluginPanoramaxProvider(QgsProcessingProvider):
    """
    Processing provider class.
    """

    def loadAlgorithms(self):
        """Loads all algorithms belonging to this provider."""
        self.addAlgorithm(CreateLayersAlgorithm())
        self.addAlgorithm(LocateFromAimsAlgorithm())
        self.addAlgorithm(GeocodeAlgorithm())
        self.addAlgorithm(CalibrateCameraHeightAlgorithm())
        self.addAlgorithm(RegisterCampaignAlgorithm())
        self.addAlgorithm(ImportLensAlgorithm())
        self.addAlgorithm(RecomputeFromAimsAlgorithm())
        self.addAlgorithm(ApplyPositionFixAlgorithm())
        self.addAlgorithm(CheckPositionFixAlgorithm())
        self.addAlgorithm(ComparePositionsAlgorithm())
        self.addAlgorithm(TerrainAltitudeAlgorithm())
        self.addAlgorithm(DetectObjectsAlgorithm())
        self.addAlgorithm(CompleteSurfacesAlgorithm())

    def id(self) -> str:
        """Unique provider id, used for identifying it. This string should be unique, \
        short, character only string, eg "qgis" or "gdal". \
        This string should not be localised.

        :return: provider ID
        :rtype: str
        """
        return "panoramax"

    def name(self) -> str:
        """Returns the provider name, which is used to describe the provider
        within the GUI. This string should be short (e.g. "Lastools") and localised.

        :return: provider name
        :rtype: str
        """
        return self.tr("PluginPanoramax")

    def longName(self) -> str:
        """Longer version of the provider name, which can include
        extra details such as version numbers. E.g. "Lastools LIDAR tools". This string should be localised. The default
        implementation returns the same string as name().

        :return: provider long name
        :rtype: str
        """
        return self.tr("Panoramax - Tools")

    def icon(self) -> QIcon:
        """QIcon used for your provider inside the Processing toolbox menu.

        :return: provider icon
        :rtype: QIcon
        """
        return QIcon(str(__icon_path__))

    def tr(self, message: str) -> str:
        """Get the translation for a string using Qt translation API.

        :param message: String for translation.
        :type message: str, QString

        :returns: Translated version of message.
        :rtype: str
        """
        # noinspection PyTypeChecker,PyArgumentList,PyCallByClass
        return QCoreApplication.translate(self.__class__.__name__, message)

    def versionInfo(self) -> str:
        """Version information for the provider, or an empty string if this is not \
        applicable (e.g. for inbuilt Processing providers). For plugin based providers, \
        this should return the plugin’s version identifier.

        :return: version
        :rtype: str
        """
        return __version__
