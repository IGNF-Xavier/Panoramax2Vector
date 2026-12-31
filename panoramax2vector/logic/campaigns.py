#! python3  # noqa: E265

"""Campaigns: the pictures taken by one camera and one operator on one day.

That is the unit a camera height or a heading correction holds for. Each object
captured records the campaign of its picture, and the GeoPackage keeps one row
per campaign with what was known about it, the camera height included. A second
table keeps, for each picture aimed at, the tilt and the position fix applied to
it. The captured data are joined to the row of their campaign, so that each
carries what was known of it.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransformContext,
    QgsFeature,
    QgsField,
    QgsFields,
    QgsProviderRegistry,
    QgsVectorFileWriter,
    QgsVectorLayer,
    QgsVectorLayerJoinInfo,
    QgsWkbTypes,
)

from panoramax2vector.logic import measured_tilt, position_fix
from panoramax2vector.logic.aimed_pixel import attitude_source
from panoramax2vector.logic.field_types import DOUBLE, INTEGER, STRING

#: Table of the campaigns in a capture GeoPackage.
TABLE = "campagnes_photos"
TITLE = "Campagnes photos"
#: Table of the pictures aimed at, beside the one of the campaigns.
SHOTS_TABLE = "campagnes_photos_prises"
#: what the position fix of a picture comes from
FROM_LANDMARKS, FROM_TAG = "repere", "tag"

COLUMNS = (
    ("campagne", STRING),
    ("date_prise_de_vue", STRING),
    ("auteur", STRING),
    ("appareil", STRING),
    ("instance", STRING),
    ("licence", STRING),
    ("hauteur_camera_m", DOUBLE),
    ("hauteur_origine", STRING),
    ("hauteur_mesures", INTEGER),
    ("hauteur_ecart_m", DOUBLE),
    ("hauteur_etalonnee_m", DOUBLE),
    ("hauteur_reference", STRING),
    ("hauteur_methode", STRING),
    ("correction_cap_deg", DOUBLE),
    ("decalage_est_m", DOUBLE),
    ("decalage_nord_m", DOUBLE),
    ("recalage_mesures", INTEGER),
    ("recalage_reperes", STRING),
    ("recalage_reference", STRING),
    #: milestones accepted or taken back by hand, as JSON {picture: accepted}
    ("recalage_passes", STRING),
    ("objectif", STRING),
    #: the model chosen by the operator, whole: see lens_choice.recorded_lens
    ("objectif_modele", STRING),
    #: tags read on the pictures, as JSON: see logic/kept_tags
    ("tags_photos", STRING),
    ("mise_a_jour", STRING),
)

SHOT_COLUMNS = (
    ("campagne", STRING),
    ("photo", STRING),
    ("prise_de_vue", STRING),
    ("lon", DOUBLE),  # shooting position, as published
    ("lat", DOUBLE),
    ("cap_deg", DOUBLE),
    ("tangage", DOUBLE),
    ("roulis", DOUBLE),
    ("source_attitude", STRING),
    ("attitude_mesuree", INTEGER),  # given by the operator: wins over the picture
    ("rtk", INTEGER),
    ("decalage_tag_est_m", DOUBLE),
    ("decalage_tag_nord_m", DOUBLE),
    ("decalage_est_m", DOUBLE),  # the one applied
    ("decalage_nord_m", DOUBLE),
    ("decalage_origine", STRING),
    ("mise_a_jour", STRING),
)

#: Columns of its campaign each captured feature is given, under this prefix.
LINK_PREFIX = "campagne_"
LINKED = (
    "date_prise_de_vue",
    "auteur",
    "appareil",
    "instance",
    "licence",
    "objectif",
    "hauteur_camera_m",
    "hauteur_origine",
    "hauteur_reference",
    "recalage_mesures",
    "recalage_reference",
    "decalage_est_m",
    "decalage_nord_m",
)

#: How a height is described in the table.
CALIBRATED, ENTERED = "étalonnée", "saisie"
ORIGINS = {
    "calibrated": CALIBRATED,
    "recorded": ENTERED,
    "metadata": "métadonnées",
    "tag": "tag des photos",
    "tag_unchecked": "tag des photos non vérifié",
    "inherited": "reprise non vérifiée",
    "default": "par défaut non vérifiée",
}
#: Origins somebody checked: they are used again as they are.
CHECKED = (CALIBRATED, ENTERED)


def campaign_code(context) -> str:
    """Short name of a campaign, the same on every computer.

    The shooting day, then four characters standing for the camera and the
    operator; empty when the pictures say neither.
    """
    if not context.is_defined:
        return ""
    digest = hashlib.sha1(context.rig_key.encode("utf-8")).hexdigest()[:4]
    day = context.day.replace("-", "") or "sansdate"
    return f"{day}-{digest.upper()}"


def geopackage_of(layer) -> Path | None:
    """The GeoPackage a layer is stored in, when it is one."""
    if layer is None or layer.providerType() != "ogr":
        return None
    path = layer.source().split("|")[0]
    return Path(path) if path.lower().endswith(".gpkg") else None


def table_source(path: str | Path, name: str = TABLE) -> str:
    return f"{Path(path)}|layername={name}"


def has_table(path: str | Path, name: str = TABLE) -> bool:
    # asked before writing: a table which cannot be opened is never recreated
    metadata = QgsProviderRegistry.instance().providerMetadata("ogr")
    return Path(path).exists() and any(
        item.name() == name for item in metadata.querySublayers(str(path))
    )


def link_campaigns(layer: QgsVectorLayer, table: QgsVectorLayer) -> bool:
    """Join the data captured to the table of campaigns, on 'campagne'.

    Nothing is copied: the columns are read from the table, and leave with the
    data when the layer is exported. The project keeps the join.

    :param layer: layer with a 'campagne' field
    :param table: table of campaigns of its GeoPackage, loaded in the project
    :return: whether a join was added
    """
    if layer.fields().lookupField("campagne") < 0:
        return False
    if any(join.joinLayerId() == table.id() for join in layer.vectorJoins()):
        return False
    join = QgsVectorLayerJoinInfo()
    join.setJoinLayer(table)
    join.setJoinFieldName("campagne")
    join.setTargetFieldName("campagne")
    join.setJoinFieldNamesSubset(
        [name for name in LINKED if table.fields().lookupField(name) >= 0]
    )
    join.setPrefix(LINK_PREFIX)
    join.setUsingMemoryCache(False)  # the table changes as the campaign is filled
    return layer.addJoin(join)


def _find(table: QgsVectorLayer, code: str):
    return next((f for f in table.getFeatures() if f["campagne"] == code), None)


def read_campaign(path: str | Path, code: str) -> dict | None:
    """What a GeoPackage says of a campaign, None when nothing."""
    if not code or not has_table(path):
        return None
    table = QgsVectorLayer(table_source(path), TITLE, "ogr")
    found = _find(table, code) if table.isValid() else None
    if found is None:
        return None
    return _values(table, found, COLUMNS)


def _values(table: QgsVectorLayer, feature, columns: tuple) -> dict:
    # an empty cell is a null QVariant under Qt5: give None instead
    return {
        name: None if str(feature[name]) == "NULL" else feature[name]
        for name, _type in columns
        if table.fields().lookupField(name) >= 0
    }


def _create_table(path: Path, name: str, columns: tuple) -> None:
    fields = QgsFields()
    for column, field_type in columns:
        fields.append(QgsField(column, field_type))
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = name
    if path.exists():
        options.actionOnExistingFile = (
            QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer
        )
    writer = QgsVectorFileWriter.create(
        str(path),
        fields,
        QgsWkbTypes.Type.NoGeometry,
        QgsCoordinateReferenceSystem(),
        QgsCoordinateTransformContext(),
        options,
    )
    error = writer.errorMessage()
    del writer  # closes the file
    if error:
        raise OSError(error)


def _open(path: Path, name: str, columns: tuple, wanted) -> QgsVectorLayer:
    """A table of the GeoPackage, created or completed with the columns wanted."""
    if not has_table(path, name):
        _create_table(path, name, columns)
    table = QgsVectorLayer(table_source(path, name), name, "ogr")
    if not table.isValid():
        raise OSError(f"{name} cannot be read from {path}")
    # a table edited by hand may lack columns: nothing written is lost
    missing = [
        QgsField(column, field_type)
        for column, field_type in columns
        if column in wanted and table.fields().lookupField(column) < 0
    ]
    if missing:
        if not table.dataProvider().addAttributes(missing):
            raise OSError(f"{name} cannot be extended in {path}")
        table.updateFields()
    return table


def _write_row(table: QgsVectorLayer, found, row: dict) -> bool:
    values = {
        table.fields().lookupField(name): value
        for name, value in row.items()
        if table.fields().lookupField(name) >= 0
    }
    if found is None:
        feature = QgsFeature(table.fields())
        for index, value in values.items():
            feature.setAttribute(index, value)
        return table.dataProvider().addFeatures([feature])[0]
    return table.dataProvider().changeAttributeValues({found.id(): values})


def write_campaign(path: str | Path, row: dict) -> None:
    """Add a campaign to a GeoPackage, or bring its row up to date.

    :raises OSError: when the table cannot be written
    """
    table = _open(Path(path), TABLE, COLUMNS, row)
    if not _write_row(table, _find(table, row["campagne"]), row):
        raise OSError(f"{TABLE} cannot be written in {path}")


def shot_row(picture, tilt: tuple, tag_shift: tuple, measured: str = "") -> dict:
    """What is kept of a picture aimed at.

    :param tilt: (pitch, roll) corrected on it
    :param tag_shift: (east, north) its tags ask for
    :param measured: source of the tilt when the operator gave it, else empty
    """
    where = position_fix.picture_position(picture)
    date = getattr(picture, "date", None) or getattr(picture, "date_local", None)
    return {
        "photo": picture.get_id(),
        "prise_de_vue": str(date or ""),
        "lon": where.x(),
        "lat": where.y(),
        "cap_deg": float(getattr(picture, "heading", 0.0) or 0.0),
        "tangage": round(tilt[0], 3),
        "roulis": round(tilt[1], 3),
        "source_attitude": measured or attitude_source(picture, *tilt),
        "attitude_mesuree": int(bool(measured)),
        "rtk": int(bool(getattr(picture, "rtk_fix", False))),
        "decalage_tag_est_m": tag_shift[0],
        "decalage_tag_nord_m": tag_shift[1],
    }


def measures_of(shots: list) -> dict:
    """{picture: tilt the operator gave it} among the pictures kept."""
    found = {}
    for shot in shots:
        if not shot.get("attitude_mesuree"):
            continue
        source = shot.get("source_attitude")
        if source in measured_tilt.SOURCES:
            found[shot["photo"]] = measured_tilt.Measure(
                float(shot.get("tangage") or 0.0),
                float(shot.get("roulis") or 0.0),
                source,
            )
    return found


def _applied_fix(shot: dict, landmarks: list) -> dict:
    """The position fix of a kept picture, under the landmarks of its campaign."""
    tagged = (
        shot.get("decalage_tag_est_m") or 0.0,
        shot.get("decalage_tag_nord_m") or 0.0,
    )
    shift = position_fix.shift_math.shift_for(
        (shot["lon"], shot["lat"]),
        position_fix.parse_time(shot.get("prise_de_vue")),
        landmarks,
        tagged if any(tagged) else None,
        bool(shot.get("rtk")),
    )
    origin = ""
    if shift and any(shift):
        origin = FROM_LANDMARKS if position_fix.active(landmarks) else FROM_TAG
    east, north = shift or position_fix.NO_SHIFT
    return {
        "decalage_est_m": round(east, 3),
        "decalage_nord_m": round(north, 3),
        "decalage_origine": origin,
    }


def read_shots(path: str | Path, code: str) -> list:
    """The pictures aimed at in a campaign."""
    if not code or not has_table(path, SHOTS_TABLE):
        return []
    table = QgsVectorLayer(table_source(path, SHOTS_TABLE), SHOTS_TABLE, "ogr")
    return [
        _values(table, feature, SHOT_COLUMNS)
        for feature in table.getFeatures()
        if feature["campagne"] == code
    ]


def write_shots(
    path: str | Path, code: str, shots: list, landmarks: list | None, stamp: str = ""
) -> None:
    """Add pictures aimed at, and give each of the campaign its position fix.

    :param landmarks: of the campaign, None to leave the fixes as they are
    :raises OSError: when the table cannot be written
    """
    rows = {shot["photo"]: shot for shot in read_shots(path, code)}
    changed = {shot["photo"]: shot for shot in shots}
    rows.update({name: {**rows.get(name, {}), **new} for name, new in changed.items()})
    if landmarks is not None:
        for name, row in rows.items():
            fix = _applied_fix(row, landmarks)
            if any(row.get(key) != value for key, value in fix.items()):
                changed[name] = row
                row.update(fix)
    if not changed:
        return
    wanted = [column for column, _type in SHOT_COLUMNS]
    table = _open(Path(path), SHOTS_TABLE, SHOT_COLUMNS, wanted)
    known = {
        feature["photo"]: feature
        for feature in table.getFeatures()
        if feature["campagne"] == code
    }
    for name in changed:
        row = {**rows[name], "campagne": code, "mise_a_jour": stamp}
        if not _write_row(table, known.get(name), row):
            raise OSError(f"{SHOTS_TABLE} cannot be written in {path}")
