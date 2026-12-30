#! python3  # noqa: E265

"""The aims of an object, kept with it as text.

A position is the result of aims, of a camera height and of a terrain model. The
aims are what the operator did: kept in the ``visees`` field, they allow the
object to be computed again after a setting changes, and checked by someone
else. The text is JSON, one entry per vertex of the geometry.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from qgis.core import (
    QgsGeometry,
    QgsLineString,
    QgsMultiPoint,
    QgsPointXY,
    QgsPolygon,
    QgsWkbTypes,
)

from panoramax2vector.logic.photogrammetry import Sighting
from panoramax2vector.logic.position_fix import (
    AIMS_VERSION,
    check_version,
    parse_time,
)

FIELD = "visees"
VERSION = AIMS_VERSION


def _aim(sighting: Sighting, camera_height: float) -> dict:
    aim = {
        "photo": sighting.picture_id,
        "lon": round(sighting.origin.x(), 7),
        "lat": round(sighting.origin.y(), 7),
        "azimut": round(sighting.azimuth, 3),
        "site": round(sighting.elevation, 3),
        "inclinaison_connue": sighting.tilt_known,
    }
    # the second view may show another campaign, with its own camera height
    own = sighting.camera_height
    aim["hauteur_m"] = round(camera_height if own is None else own, 3)
    if sighting.position_accuracy is not None:
        aim["precision_m"] = sighting.position_accuracy
    if any(sighting.shift):
        aim["decalage"] = [round(value, 3) for value in sighting.shift]
    if any(sighting.tag_shift):
        aim["decalage_tag"] = [round(value, 3) for value in sighting.tag_shift]
    if sighting.time is not None:
        taken = datetime.fromtimestamp(sighting.time, timezone.utc)
        aim["heure"] = taken.isoformat()
    if sighting.rtk:
        aim["rtk"] = True
    return aim


def _sighting(aim: dict) -> Sighting:
    return Sighting(
        picture_id=str(aim["photo"]),
        origin=QgsPointXY(float(aim["lon"]), float(aim["lat"])),
        azimuth=float(aim["azimut"]),
        elevation=float(aim["site"]),
        tilt_known=bool(aim.get("inclinaison_connue", True)),
        position_accuracy=(
            None if aim.get("precision_m") is None else float(aim["precision_m"])
        ),
        shift=tuple(float(value) for value in aim.get("decalage") or (0.0, 0.0)),
        tag_shift=tuple(
            float(value) for value in aim.get("decalage_tag") or (0.0, 0.0)
        ),
        time=parse_time(aim.get("heure")),
        rtk=bool(aim.get("rtk")),
        camera_height=(
            None if aim.get("hauteur_m") is None else float(aim["hauteur_m"])
        ),
    )


def record(
    vertices: list,
    camera_height: float,
    heading_offset: float = 0.0,
    lens: str | None = None,
    instance: str = "",
    annotation: dict | None = None,
    shape: str = "",
) -> str:
    """The text kept with an object captured from these vertices.

    Azimuths are stored as they were used, heading correction included.
    """
    points = []
    for vertex in vertices:
        point = {
            "visees": [_aim(sighting, camera_height) for sighting in vertex.sightings]
        }
        if vertex.top is not None:
            point["sommet"] = _aim(vertex.top, camera_height)
            point["sommet"]["dans_z"] = vertex.height_in_z
        points.append(point)
    content = {
        "version": VERSION,
        "hauteur_camera_m": round(camera_height, 3),
        "correction_cap_deg": round(heading_offset, 2),
        "points": points,
    }
    if lens:
        content["objectif"] = lens
    if instance:
        content["instance"] = instance
    if shape:  # how the corner which was not aimed at is deduced
        content["forme"] = shape
    if annotation:  # the frames of the annotation it was captured from
        content["annotation"] = annotation
    return json.dumps(content, ensure_ascii=False, separators=(",", ":"))


def parse(text) -> dict:
    """Aims kept with an object.

    :return: the content, where each point has ``aims`` (sightings), ``top``
        (sighting or None) and ``top_in_z``
    :raises ValueError: when the text holds no usable aims
    """
    try:
        content = json.loads(str(text))
        check_version(content)
        points = []
        for point in content["points"]:
            top = point.get("sommet")
            points.append(
                {
                    "aims": [_sighting(aim) for aim in point["visees"]],
                    "top": _sighting(top) if top else None,
                    "top_in_z": bool(top.get("dans_z", True)) if top else True,
                }
            )
        if not points or not all(point["aims"] for point in points):
            raise ValueError("no aim")
        content["points"] = points
        content["hauteur_camera_m"] = float(content["hauteur_camera_m"])
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"unusable aims: {error}") from error
    return content


def assemble(points: list, wkb_type) -> QgsGeometry:
    """Vertices into a geometry of the type of a layer.

    :param points: list of QgsPoint, in the coordinate system of the layer
    :raises ValueError: when there are too few vertices for the type
    """
    geometry_type = QgsWkbTypes.geometryType(wkb_type)
    multi = QgsWkbTypes.isMultiType(wkb_type)
    if geometry_type == QgsWkbTypes.GeometryType.PointGeometry:
        if multi:
            cloud = QgsMultiPoint()
            for point in points:
                cloud.addGeometry(point.clone())
            return QgsGeometry(cloud)
        return QgsGeometry(points[0].clone())

    if geometry_type == QgsWkbTypes.GeometryType.LineGeometry:
        if len(points) < 2:
            raise ValueError("line")
        geometry = QgsGeometry(QgsLineString(points))
    else:
        if len(points) < 3:
            raise ValueError("polygon")
        ring = QgsLineString(points)
        ring.close()
        polygon = QgsPolygon()
        polygon.setExteriorRing(ring)
        geometry = QgsGeometry(polygon)
    if multi:
        geometry.convertToMultiType()
    return geometry
