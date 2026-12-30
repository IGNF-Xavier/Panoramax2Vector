#! python3  # noqa: E265

"""Terrain altitude of points, from a raster or from the IGN models."""

from __future__ import annotations

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsProject,
)


def sample_raster(raster, point) -> float | None:
    """Value of a raster layer at a WGS84 point, ``None`` when it has none."""
    transform = QgsCoordinateTransform(
        QgsCoordinateReferenceSystem("EPSG:4326"), raster.crs(), QgsProject.instance()
    )
    value, found = raster.dataProvider().sample(transform.transform(point), 1)
    return float(value) if found and value == value else None


def elevations(points: list, raster=None, client=None) -> tuple[list, str]:
    """Terrain altitude of WGS84 points.

    The raster wins; the IGN models answer when there is none, or when it has no
    value there (a web map layer, for instance).

    :param client: IGN altimetry client, ``None`` not to use it
    :return: (altitudes, source name), ``None`` where unknown
    """
    if raster is not None:
        values = [sample_raster(raster, point) for point in points]
        if all(value is not None for value in values):
            return values, raster.name()
    if client is None:
        return [None] * len(points), ""
    return client.elevations(points)
