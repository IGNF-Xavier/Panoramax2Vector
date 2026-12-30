"""Bring over what was saved while the plugin was called Panoramax.

Settings, instances added by hand, imported data models and lens files are
copied once under the new name. Nothing is removed: the former plugin, or the
official Panoramax plugin, may still use them.

The properties written on map layers (``panoramax/target``,
``panoramax/instance_url``) keep their names: they are in saved projects.
"""

import shutil
from pathlib import Path

from qgis.core import Qgis, QgsApplication, QgsSettings

from panoramax2vector.__about__ import __title__
from panoramax2vector.toolbelt.log_handler import PlgLogger

#: the former settings group, the plugin's title then
FORMER_GROUP = "Panoramax"
#: the former folder in the QGIS profile
FORMER_FOLDER = "panoramax"
FOLDER = "panoramax2vector"


def adopt_settings(settings: QgsSettings | None = None) -> int:
    """Copy the former settings, unless some exist under the new name.

    :return: number of values copied
    """
    settings = settings or QgsSettings()
    settings.beginGroup(__title__)
    present = settings.allKeys()
    settings.endGroup()
    if present:
        return 0
    settings.beginGroup(FORMER_GROUP)
    former = {key: settings.value(key) for key in settings.allKeys()}
    settings.endGroup()
    settings.beginGroup(__title__)
    for key, value in former.items():
        settings.setValue(key, value)
    settings.endGroup()
    return len(former)


def adopt_folder(profile: Path) -> bool:
    """Copy the former folder of the profile, unless the new one exists.

    :return: whether the folder was copied
    """
    former, current = profile / FORMER_FOLDER, profile / FOLDER
    if current.exists() or not former.is_dir():
        return False
    shutil.copytree(former, current)
    return True


def adopt() -> None:
    """Copy settings and files once, without ever stopping the plugin."""
    try:
        adopt_settings()
        adopt_folder(Path(QgsApplication.qgisSettingsDirPath()))
    except OSError as error:
        PlgLogger.log(
            message=f"Former settings could not be copied: {error}",
            log_level=Qgis.MessageLevel.Warning,
        )
