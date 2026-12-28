#! python3  # noqa: E265

"""Run an algorithm of the plugin from the interface."""

from __future__ import annotations

from qgis.core import (
    QgsProcessingContext,
    QgsProcessingException,
    QgsProcessingFeedback,
    QgsProject,
)

from panoramax.processing.calibrate_camera_height import (
    CalibrateCameraHeightAlgorithm,
)
from panoramax.processing.create_layers import CreateLayersAlgorithm
from panoramax.processing.geocode import GeocodeAlgorithm
from panoramax.processing.import_lens import ImportLensAlgorithm
from panoramax.processing.locate_from_aims import LocateFromAimsAlgorithm
from panoramax.processing.recompute_from_aims import RecomputeFromAimsAlgorithm
from panoramax.processing.register_campaign import RegisterCampaignAlgorithm

#: The algorithms the interface runs: the very classes the toolbox offers.
ALGORITHMS = {
    "create_layers": CreateLayersAlgorithm,
    "locate_from_aims": LocateFromAimsAlgorithm,
    "geocode": GeocodeAlgorithm,
    "calibrate_camera_height": CalibrateCameraHeightAlgorithm,
    "register_campaign": RegisterCampaignAlgorithm,
    "import_lens": ImportLensAlgorithm,
    "recompute_from_aims": RecomputeFromAimsAlgorithm,
}


def run_algorithm(name: str, parameters: dict) -> tuple[dict, QgsProcessingContext]:
    """Run one algorithm, without going through the registry.

    :return: the results and their context, which owns the temporary layers:
        keep it while they are read
    :raises QgsProcessingException: when the algorithm refuses or fails
    """
    algorithm = ALGORITHMS[name]().create()
    context = QgsProcessingContext()
    context.setProject(QgsProject.instance())
    valid, message = algorithm.checkParameterValues(parameters, context)
    if not valid:
        raise QgsProcessingException(message)
    results, ok = algorithm.run(
        parameters, context, QgsProcessingFeedback(), {}, False
    )
    if not ok:
        raise QgsProcessingException(f"panoramax:{name}")
    return results, context
