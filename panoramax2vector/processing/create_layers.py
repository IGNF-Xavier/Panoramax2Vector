#! python3  # noqa: E265

"""Processing: the layers of a data model in a GeoPackage."""

from __future__ import annotations

from pathlib import Path

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsProcessingAlgorithm,
    QgsProcessingContext,
    QgsProcessingException,
    QgsProcessingParameterCrs,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFile,
    QgsProcessingParameterFileDestination,
    QgsProject,
)
from qgis.PyQt.QtCore import QCoreApplication

from panoramax2vector.logic.data_model import BUNDLED_MODELS, ModelError, load_model
from panoramax2vector.logic.model_layers import create_layers

MODEL_KEYS = ("mobilier", "pcrs")


class CreateLayersAlgorithm(QgsProcessingAlgorithm):
    MODEL = "MODEL"
    MODEL_FILE = "MODEL_FILE"
    CRS = "CRS"
    OUTPUT = "OUTPUT"

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)

    def createInstance(self):
        return type(self)()

    def name(self) -> str:
        return "create_layers"

    def displayName(self) -> str:
        return self.tr("Create capture layers")

    def shortHelpString(self) -> str:
        return self.tr(
            "Creates in a GeoPackage the layers of a data model, with their forms, "
            "lists of values and symbols. Run again on an existing file, it adds "
            "what is missing (layers, fields, values of lists) and removes nothing. "
            "A model is a JSON file: give your own to use your vocabulary."
        )

    def flags(self):
        # styles and the project are used: stay on the main thread
        return super().flags() | QgsProcessingAlgorithm.Flag.FlagNoThreading

    def initAlgorithm(self, configuration=None):
        self.addParameter(
            QgsProcessingParameterEnum(
                self.MODEL,
                self.tr("Model"),
                options=[
                    self.tr("Street furniture"),
                    self.tr("PCRS 2.0 (street base map)"),
                ],
                defaultValue=0,
            )
        )
        self.addParameter(
            QgsProcessingParameterFile(
                self.MODEL_FILE,
                self.tr("Model file (replaces the model above)"),
                extension="json",
                optional=True,
            )
        )
        self.addParameter(
            QgsProcessingParameterCrs(
                self.CRS, self.tr("Coordinate system"), defaultValue="ProjectCrs"
            )
        )
        self.addParameter(
            QgsProcessingParameterFileDestination(
                self.OUTPUT, self.tr("GeoPackage"), "GeoPackage (*.gpkg)"
            )
        )

    def processAlgorithm(self, parameters, context, feedback):
        path = self.parameterAsFileOutput(parameters, self.OUTPUT, context)
        if not path.lower().endswith(".gpkg"):
            path += ".gpkg"
        model_file = self.parameterAsString(parameters, self.MODEL_FILE, context)
        index = self.parameterAsEnum(parameters, self.MODEL, context)
        crs = self.parameterAsCrs(parameters, self.CRS, context)
        if not crs.isValid():
            crs = QgsCoordinateReferenceSystem("EPSG:4326")

        try:
            model = load_model(model_file or BUNDLED_MODELS[MODEL_KEYS[index]])
        except (ModelError, OSError) as error:
            raise QgsProcessingException(str(error)) from error

        # only the tables of the model are written: edits of the others can wait
        tables = {item.table for item in model.layers}
        for layer in QgsProject.instance().mapLayers().values():
            source, _, rest = layer.source().partition("|")
            table = rest.partition("layername=")[2].split("|")[0]
            if (
                Path(source) == Path(path)
                and (not table or table in tables)
                and getattr(layer, "isModified", bool)()
            ):
                raise QgsProcessingException(
                    self.tr("Save your edits of this GeoPackage first.")
                )
        try:
            layers = create_layers(path, crs, model)
        except (ModelError, OSError) as error:
            raise QgsProcessingException(str(error)) from error

        for layer in layers:
            feedback.pushInfo(layer.name())
        # from the toolbox: load them once the algorithm is done
        if context.project():
            for layer in layers:
                context.addLayerToLoadOnCompletion(
                    layer.source(),
                    QgsProcessingContext.LayerDetails(
                        layer.name(), context.project(), self.OUTPUT
                    ),
                )
        return {self.OUTPUT: path, "MODEL_NAME": model.name}
