#! python3  # noqa: E265

"""Run an algorithm of the plugin from the interface."""

from __future__ import annotations

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsProcessingAlgRunnerTask,
    QgsProcessingContext,
    QgsProcessingException,
    QgsProcessingFeedback,
    QgsProject,
)

from panoramax2vector.processing.apply_position_fix import ApplyPositionFixAlgorithm
from panoramax2vector.processing.calibrate_camera_height import (
    CalibrateCameraHeightAlgorithm,
)
from panoramax2vector.processing.check_position_fix import CheckPositionFixAlgorithm
from panoramax2vector.processing.complete_surfaces import CompleteSurfacesAlgorithm
from panoramax2vector.processing.create_layers import CreateLayersAlgorithm
from panoramax2vector.processing.detect_objects import DetectObjectsAlgorithm
from panoramax2vector.processing.geocode import GeocodeAlgorithm
from panoramax2vector.processing.import_lens import ImportLensAlgorithm
from panoramax2vector.processing.locate_from_aims import LocateFromAimsAlgorithm
from panoramax2vector.processing.recompute_from_aims import RecomputeFromAimsAlgorithm
from panoramax2vector.processing.register_campaign import RegisterCampaignAlgorithm
from panoramax2vector.processing.terrain_altitude import TerrainAltitudeAlgorithm
from panoramax2vector.toolbelt import PlgLogger

#: The algorithms the interface runs: the very classes the toolbox offers.
ALGORITHMS = {
    "create_layers": CreateLayersAlgorithm,
    "locate_from_aims": LocateFromAimsAlgorithm,
    "geocode": GeocodeAlgorithm,
    "calibrate_camera_height": CalibrateCameraHeightAlgorithm,
    "register_campaign": RegisterCampaignAlgorithm,
    "import_lens": ImportLensAlgorithm,
    "recompute_from_aims": RecomputeFromAimsAlgorithm,
    "apply_position_fix": ApplyPositionFixAlgorithm,
    "check_position_fix": CheckPositionFixAlgorithm,
    "terrain_altitude": TerrainAltitudeAlgorithm,
    "detect_objects": DetectObjectsAlgorithm,
    "complete_surfaces": CompleteSurfacesAlgorithm,
}

#: what a task running in the background needs, kept until it is done
_running: dict = {}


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
        raise QgsProcessingException(f"panoramax2vector:{name}")
    return results, context


def start_algorithm(name: str, parameters: dict, done) -> None:
    """Run one algorithm in the background, in the task manager of QGIS.

    :param done: called in the interface thread with (succeeded, results,
        context); the context owns the temporary layers while it is called
    """
    context = QgsProcessingContext()
    context.setProject(QgsProject.instance())
    feedback = QgsProcessingFeedback()
    task = QgsProcessingAlgRunnerTask(
        ALGORITHMS[name]().create(), parameters, context, feedback
    )
    key = object()
    # the parameters too: a temporary input layer must outlive the task
    _running[key] = (task, context, feedback, parameters)

    def finished(succeeded: bool, results: dict) -> None:
        try:
            if not succeeded:  # the interface sends the user to this log
                PlgLogger.log(
                    f"panoramax2vector:{name}: {feedback.textLog().strip()}",
                    log_level=Qgis.MessageLevel.Warning,
                )
            done(succeeded, results, context)
        finally:
            _running.pop(key, None)

    task.executed.connect(finished)
    QgsApplication.taskManager().addTask(task)
