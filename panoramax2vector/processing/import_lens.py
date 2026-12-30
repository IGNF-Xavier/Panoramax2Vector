#! python3  # noqa: E265

"""Processing: add the lens model of flat pictures to the user's ones."""

from __future__ import annotations

from qgis.core import (
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingOutputString,
    QgsProcessingParameterFile,
)
from qgis.PyQt.QtCore import QCoreApplication

from panoramax2vector.logic.lens import LensError, import_lens, load_lenses


class ImportLensAlgorithm(QgsProcessingAlgorithm):
    INPUT = "INPUT"
    OUTPUT = "OUTPUT"
    NAME = "NAME"

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)

    def createInstance(self):
        return type(self)()

    def name(self) -> str:
        return "import_lens"

    def displayName(self) -> str:
        return self.tr("Import a lens model")

    def shortHelpString(self) -> str:
        return self.tr(
            "Adds the cameras of an OpenSfM or OpenDroneMap cameras.json file to "
            "the lens models used to read flat pictures. 360° pictures need none."
        )

    def flags(self):
        return super().flags() | QgsProcessingAlgorithm.Flag.FlagNoThreading

    def initAlgorithm(self, configuration=None):
        self.addParameter(
            QgsProcessingParameterFile(
                self.INPUT,
                self.tr("Lens file"),
                fileFilter=self.tr("Lens model") + " (*.json)",
            )
        )
        self.addOutput(QgsProcessingOutputString(self.OUTPUT, self.tr("Lens file")))
        self.addOutput(QgsProcessingOutputString(self.NAME, self.tr("Lens name")))

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsString(parameters, self.INPUT, context)
        try:
            path = import_lens(source)
            names = [lens.name for lens in load_lenses(path)]
        except (LensError, OSError) as error:
            raise QgsProcessingException(str(error)) from error
        feedback.pushInfo(f"{', '.join(names)}: {path}")
        return {self.OUTPUT: str(path), self.NAME: ", ".join(names)}
