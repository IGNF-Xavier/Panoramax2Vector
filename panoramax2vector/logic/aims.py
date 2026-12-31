#! python3  # noqa: E265

"""The aims of an object, kept with it as text.

A position is the result of aims, of a camera height and of a terrain model. The
aims are what the operator did: kept in the ``visees`` field, they allow the
object to be computed again after a setting changes, and checked by someone
else. The text is JSON, one entry per vertex of the geometry.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone

from qgis.core import (
    QgsGeometry,
    QgsLineString,
    QgsMultiPoint,
    QgsPointXY,
    QgsPolygon,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QCoreApplication

from panoramax2vector.logic.aimed_pixel import NO_ATTITUDE, AimedPixel
from panoramax2vector.logic.photogrammetry import Sighting
from panoramax2vector.logic.position_fix import AIMS_VERSION, parse_time

FIELD = "visees"
#: what each camera was computed with, when the aims come from several campaigns
SUMMARY_FIELD = "calcul_campagnes"
VERSION = AIMS_VERSION
#: version 1 has no pixel: read to recognise objects, never computed again
READ_VERSIONS = (1, VERSION)


def add_model(models: dict, model: dict) -> str:
    """The name of a lens model among those of an object, added when new."""
    for key, known in models.items():
        if known == model:
            return key
    base = str(model.get("cle") or "objectif")
    key, number = base, 2
    while key in models:
        key, number = f"{base}_{number}", number + 1
    models[key] = model
    return key


def _pixel(sighting: Sighting, models: dict) -> dict:
    """What an aim keeps of its click."""
    seen = sighting.pixel
    if seen is None:
        return {}
    return {
        "pixel": {"x": round(seen.x, 6), "y": round(seen.y, 6)},
        "image": {
            "largeur": seen.width,
            "hauteur": seen.height,
            "champ_deg": seen.field_of_view,
        },
        "modele": (
            None if sighting.model is None else add_model(models, sighting.model)
        ),
        "cap_photo_deg": round(seen.heading, 4),
        "tangage": round(seen.pitch, 3),
        "roulis": round(seen.roll, 3),
        "source_attitude": seen.attitude_source,
    }


def _read_pixel(aim: dict) -> AimedPixel | None:
    if not aim.get("pixel"):
        return None
    image = aim["image"]
    return AimedPixel(
        x=float(aim["pixel"]["x"]),
        y=float(aim["pixel"]["y"]),
        width=int(image["largeur"]),
        height=int(image["hauteur"]),
        field_of_view=float(image["champ_deg"]),
        heading=float(aim["cap_photo_deg"]),
        pitch=float(aim.get("tangage") or 0.0),
        roll=float(aim.get("roulis") or 0.0),
        attitude_source=str(aim.get("source_attitude") or NO_ATTITUDE),
    )


def _aim(
    sighting: Sighting, camera_height: float, heading_offset: float, models: dict
) -> dict:
    aim = {
        "photo": sighting.picture_id,
        "lon": round(sighting.origin.x(), 7),
        "lat": round(sighting.origin.y(), 7),
        "azimut": round(sighting.azimuth, 3),
        "site": round(sighting.elevation, 3),
        "inclinaison_connue": sighting.tilt_known,
    }
    # the second view may show another campaign, with its own camera settings
    own = sighting.camera_height
    aim["hauteur_m"] = round(camera_height if own is None else own, 3)
    own = sighting.heading_offset
    aim["correction_cap_deg"] = round(heading_offset if own is None else own, 2)
    for key, value in (
        ("campagne", sighting.campaign),
        ("appareil", sighting.camera),
        ("objectif", sighting.lens),
    ):
        if value:
            aim[key] = value
    aim.update(_pixel(sighting, models))
    if sighting.tilt_accuracy is not None:
        aim["incertitude_inclinaison"] = sighting.tilt_accuracy
    if sighting.height_accuracy is not None:
        aim["incertitude_hauteur_m"] = sighting.height_accuracy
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


def _known(aim: dict, key: str) -> float | None:
    value = aim.get(key)
    return None if value is None else float(value)


def _sighting(aim: dict, models: dict) -> Sighting:
    return Sighting(
        pixel=_read_pixel(aim),
        model=models[aim["modele"]] if aim.get("modele") else None,
        picture_id=str(aim["photo"]),
        origin=QgsPointXY(float(aim["lon"]), float(aim["lat"])),
        azimuth=float(aim["azimut"]),
        elevation=float(aim["site"]),
        tilt_known=bool(aim.get("inclinaison_connue", True)),
        tilt_accuracy=_known(aim, "incertitude_inclinaison"),
        height_accuracy=_known(aim, "incertitude_hauteur_m"),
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
        campaign=str(aim.get("campagne") or ""),
        camera=str(aim.get("appareil") or ""),
        heading_offset=(
            None
            if aim.get("correction_cap_deg") is None
            else float(aim["correction_cap_deg"])
        ),
        lens=str(aim.get("objectif") or ""),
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
    points, models = [], {}
    for vertex in vertices:
        point = {
            "visees": [
                _aim(sighting, camera_height, heading_offset, models)
                for sighting in vertex.sightings
            ]
        }
        if vertex.top is not None:
            point["sommet"] = _aim(vertex.top, camera_height, heading_offset, models)
            point["sommet"]["dans_z"] = vertex.height_in_z
        where = getattr(vertex, "point", None)
        if where is not None:  # a geometry elsewhere was retouched by hand
            point["position"] = [round(where.x(), 8), round(where.y(), 8)]
        points.append(point)
    content = {
        "version": VERSION,
        "hauteur_camera_m": round(camera_height, 3),
        "correction_cap_deg": round(heading_offset, 2),
        "points": points,
    }
    if models:
        content["modeles"] = models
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
        if content.get("version") not in READ_VERSIONS:
            raise ValueError(f"unknown version of the aims: {content.get('version')}")
        models = content.get("modeles") or {}
        points = []
        for point in content["points"]:
            top = point.get("sommet")
            points.append(
                {
                    "aims": [_sighting(aim, models) for aim in point["visees"]],
                    "top": _sighting(top, models) if top else None,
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


def _every_aim(text) -> list:
    points = json.loads(str(text))["points"]
    return [
        aim
        for point in points
        for aim in point["visees"] + [point.get("sommet")]
        if aim
    ]


def campaigns(text, default: str = "") -> list:
    """Codes of the campaigns the aims of an object were made in, the first first.

    :param default: the one of the object, for aims which do not say
    """
    try:
        found = [str(aim.get("campagne") or default) for aim in _every_aim(text)]
    except (ValueError, KeyError, TypeError, AttributeError):
        return [default]
    return list(dict.fromkeys(found)) or [default]


def per_camera(text) -> str:
    """The settings each camera was computed with, for an object aimed at from
    several campaigns.

    :param text: content of the ``visees`` field
    :return: empty when the aims belong to one campaign, or cannot be read
    """
    try:
        cameras: dict = {}
        for aim in _every_aim(text):
            if aim.get("campagne"):
                cameras.setdefault(str(aim["campagne"]), aim)
        if len(cameras) < 2:
            return ""
        return " ; ".join(_settings(code, aim) for code, aim in cameras.items())
    except (ValueError, KeyError, TypeError, AttributeError):
        return ""


def _tr(message: str) -> str:
    return QCoreApplication.translate("PerCamera", message)


def _settings(code: str, aim: dict) -> str:
    name = f"{code} ({aim['appareil']})" if aim.get("appareil") else code
    said = [
        _tr("height {:.2f} m").format(float(aim["hauteur_m"])),
        _tr("heading {:+.1f}°").format(float(aim.get("correction_cap_deg") or 0.0)),
    ]
    if aim.get("objectif"):
        said.append(_tr("lens {}").format(aim["objectif"]))
    if aim.get("rtk"):
        said.append("RTK")
    elif aim.get("decalage"):
        moved = math.hypot(*aim["decalage"])
        said.append(_tr("position fix {:.2f} m").format(moved))
    else:
        said.append(_tr("no position fix"))
    return f"{name} : {', '.join(said)}"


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
