#! python3  # noqa: E265

"""Processing: compute objects again from the aims kept with them."""

from __future__ import annotations

import json

from qgis.core import (
    NULL,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsFeatureSink,
    QgsField,
    QgsFields,
    QgsPoint,
    QgsPointXY,
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterNumber,
    QgsProcessingParameterRasterLayer,
    QgsProcessingParameterString,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QCoreApplication

from panoramax2vector.logic import aims, position_fix, shapes
from panoramax2vector.logic.aimed_pixel import lens_from, model_of
from panoramax2vector.logic.field_types import STRING
from panoramax2vector.logic.lens import RATIO_TOLERANCE, all_lenses
from panoramax2vector.logic.locate import locate
from panoramax2vector.logic.photogrammetry import (
    DEFAULT_ANGULAR_ACCURACY_DEG,
    DEFAULT_POSITION_ACCURACY_M,
    compute_height,
    is_panoramic,
)
from panoramax2vector.logic.terrain import elevations
from panoramax2vector.service.altimetry import AltimetryClient

#: Fields which take the height of an object.
HEIGHT_FIELDS = ("hauteur", "hauteurObsPoseSol")
CAMPAIGN_FIELD = "campagne"
#: field which names the lenses of an object
LENS_FIELD = "objectif"
#: choices of lens besides the known models: the one of the click, none
CAPTURED_LENS, NO_LENS = "captured", "none"


class RecomputeFromAimsAlgorithm(QgsProcessingAlgorithm):
    INPUT = "INPUT"
    CAMPAIGN = "CAMPAIGN"
    CAMERA_HEIGHT = "CAMERA_HEIGHT"
    HEADING_SHIFT = "HEADING_SHIFT"
    LENS = "LENS"
    ANGULAR_ACCURACY = "ANGULAR_ACCURACY"
    POSITION_ACCURACY = "POSITION_ACCURACY"
    USE_IGN = "USE_IGN"
    DEM = "DEM"
    OUTPUT = "OUTPUT"

    #: replaced by the tests, to stay off the network
    altimetry_class = AltimetryClient

    def tr(self, message: str) -> str:
        return QCoreApplication.translate(self.__class__.__name__, message)

    def createInstance(self):
        return type(self)()

    def name(self) -> str:
        return "recompute_from_aims"

    def displayName(self) -> str:
        return self.tr("Compute objects again from their aims")

    def shortHelpString(self) -> str:
        return self.tr(
            "Computes the geometry and the height of captured objects again from "
            "the pixels aimed at, kept in their 'visees' field, after a change of "
            "camera height, of heading correction, of lens or of terrain model. A "
            "camera height, a turn and a lens belong to one campaign and only "
            "change the aims made in it: name it when the objects come from "
            "several. Lens: empty keeps the one in use, 'captured' goes back to "
            "the one of the click, 'none' reads an ideal lens. An object aimed at "
            "from several campaigns is computed with the settings of each camera, "
            "noted in its 'calcul_campagnes' field. The input layer is not "
            "changed. Objects without aims are copied as they are."
        )

    def flags(self):
        return super().flags() | QgsProcessingAlgorithm.Flag.FlagNoThreading

    def initAlgorithm(self, configuration=None):
        self.addParameter(
            QgsProcessingParameterFeatureSource(
                self.INPUT,
                self.tr("Objects"),
                [QgsProcessing.SourceType.TypeVectorAnyGeometry],
            )
        )
        self.addParameter(
            QgsProcessingParameterString(
                self.CAMPAIGN,
                self.tr("Campaign the height, the turn and the lens belong to"),
                optional=True,
            )
        )
        for name, label, default, optional in (
            (
                self.CAMERA_HEIGHT,
                self.tr("Camera height (m), empty: as captured"),
                None,
                True,
            ),
            (self.HEADING_SHIFT, self.tr("Turn of the aims (degrees)"), 0.0, False),
            (
                self.ANGULAR_ACCURACY,
                self.tr("Accuracy of an aim (degrees)"),
                DEFAULT_ANGULAR_ACCURACY_DEG,
                False,
            ),
            (
                self.POSITION_ACCURACY,
                self.tr("Accuracy of shooting positions (m)"),
                DEFAULT_POSITION_ACCURACY_M,
                False,
            ),
        ):
            self.addParameter(
                QgsProcessingParameterNumber(
                    name,
                    label,
                    QgsProcessingParameterNumber.Type.Double,
                    defaultValue=default,
                    optional=optional,
                )
            )
        self.addParameter(
            QgsProcessingParameterEnum(
                self.LENS,
                self.tr("Lens of flat pictures, empty: the one in use"),
                [CAPTURED_LENS, NO_LENS] + [lens.key for lens in all_lenses()],
                optional=True,
                usesStaticStrings=True,
            )
        )
        self.addParameter(
            QgsProcessingParameterBoolean(
                self.USE_IGN, self.tr("IGN terrain altitude (France)"), True
            )
        )
        self.addParameter(
            QgsProcessingParameterRasterLayer(
                self.DEM, self.tr("Elevation raster"), optional=True
            )
        )
        self.addParameter(
            QgsProcessingParameterFeatureSink(
                self.OUTPUT, self.tr("Recomputed objects")
            )
        )

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        if source.fields().lookupField(aims.FIELD) < 0:
            raise QgsProcessingException(
                self.tr("The layer has no field '{}'.").format(aims.FIELD)
            )
        wanted = self.parameterAsString(parameters, self.CAMPAIGN, context).strip()
        campaigns = source.fields().lookupField(CAMPAIGN_FIELD)
        if wanted and campaigns < 0:
            raise QgsProcessingException(
                self.tr("The layer has no field '{}'.").format(CAMPAIGN_FIELD)
            )
        dem = self.parameterAsRasterLayer(parameters, self.DEM, context)
        client = (
            self.altimetry_class()
            if self.parameterAsBool(parameters, self.USE_IGN, context)
            else None
        )
        settings = {
            "angular": self.parameterAsDouble(
                parameters, self.ANGULAR_ACCURACY, context
            ),
            "position": self.parameterAsDouble(
                parameters, self.POSITION_ACCURACY, context
            ),
            "height": (
                None
                if parameters.get(self.CAMERA_HEIGHT) is None
                else self.parameterAsDouble(parameters, self.CAMERA_HEIGHT, context)
            ),
            "turn": self.parameterAsDouble(parameters, self.HEADING_SHIFT, context),
            "lens": (
                self.parameterAsEnumString(parameters, self.LENS, context)
                if parameters.get(self.LENS)
                else ""
            ),
            "no_lens_label": self.tr("No correction (ideal lens)"),
            "terrain": lambda points: elevations(points, dem, client),
        }
        features = list(source.getFeatures())
        overridden = _overrides(settings)
        if overridden and not wanted:
            found = {
                code
                for feature in features
                if _computable(feature[aims.FIELD])
                for code in aims.campaigns(
                    feature[aims.FIELD], _code(feature, campaigns)
                )
            }
            if len(found) > 1:
                raise QgsProcessingException(
                    self.tr(
                        "These objects come from several campaigns ({}): name the "
                        "one this camera height, turn or lens belongs to."
                    ).format(", ".join(sorted(code or "?" for code in found)))
                )
        fields = QgsFields(source.fields())
        if fields.lookupField(aims.SUMMARY_FIELD) < 0:
            fields.append(QgsField(aims.SUMMARY_FIELD, STRING))
        added = fields.count() - source.fields().count()
        sink, destination = self.parameterAsSink(
            parameters,
            self.OUTPUT,
            context,
            fields,
            source.wkbType(),
            source.sourceCrs(),
        )
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem("EPSG:4326"),
            source.sourceCrs(),
            context.transformContext(),
        )
        total, failures, mixed = len(features) or 1, 0, 0
        settings["refused"] = 0
        for number, feature in enumerate(features):
            if feedback.isCanceled():
                break
            feedback.setProgress(100 * number / total)
            output = QgsFeature(fields)
            output.setId(feature.id())
            output.setGeometry(feature.geometry())
            output.setAttributes(feature.attributes() + [None] * added)
            text = feature[aims.FIELD]
            code = _code(feature, campaigns)
            if text not in (None, NULL, "") and (
                not wanted or wanted in aims.campaigns(text, code)
            ):
                original = QgsFeature(output)
                try:
                    mixed += self._recompute(
                        output, text, transform, settings, wanted, code
                    )
                except ValueError as error:
                    failures += 1
                    feedback.reportError(f"{feature.id()}: {error}")
                    output = original
            sink.addFeature(output, QgsFeatureSink.Flag.FastInsert)
        if mixed:
            feedback.pushWarning(
                self.tr(
                    "{} object(s) aimed at from several campaigns: each aim was "
                    "computed with the settings of its own camera, noted in the "
                    "'calcul_campagnes' field."
                ).format(mixed)
            )
        if settings["refused"]:
            feedback.pushWarning(
                self.tr(
                    "{} aim(s) could not take this lens: no pixel kept, a stretched "
                    "picture, or another shape of picture."
                ).format(settings["refused"])
            )
        if failures:
            feedback.pushWarning(
                self.tr("{} object(s) could not be computed again.").format(failures)
            )
        return {self.OUTPUT: destination}

    @staticmethod
    def _recompute(
        feature, text, transform, settings: dict, wanted: str, code: str
    ) -> bool:
        """Compute one object again, in place.

        :param wanted: campaign the height and the turn belong to, empty for all
        :param code: the one of the object, for aims which do not say
        :return: whether its aims come from several campaigns
        """
        position_fix.check_version(json.loads(str(text)))
        content_text = str(text)
        if _overrides(settings):
            content_text = _overridden(content_text, settings, wanted, code)
        content = aims.parse(content_text)
        has_z = QgsWkbTypes.hasZ(feature.geometry().wkbType())
        points, accuracies, heights, positions = [], [], [], []
        _from_pixels(content)
        # noted with the object: the camera of its first aim
        camera = content["points"][0]["aims"][0].camera_height
        for point in content["points"]:
            sightings = point["aims"]
            located = locate(
                sightings,
                settings["angular"],
                settings["position"],
                camera,
                settings["terrain"],
            )
            if located.result is None:
                raise ValueError(located.error)
            height = None
            top = point["top"]
            if top is not None:
                for index, sighting in enumerate(sightings):
                    if sighting.picture_id == top.picture_id:
                        value = compute_height(
                            located.result.distances[index],
                            sighting.elevation,
                            top.elevation,
                        )
                        height = value if value > 0 else None
                        break
            heights.append(height)
            accuracies.append(located.result.horizontal_accuracy)
            positions.append(QgsPointXY(located.result.point))
            where = transform.transform(QgsPointXY(located.result.point))
            altitude = (located.ground_elevation or 0.0) + (
                height if height and point["top_in_z"] else 0.0
            )
            points.append(
                QgsPoint(where.x(), where.y(), altitude)
                if has_z
                else QgsPoint(where.x(), where.y())
            )

        if content.get("forme") and len(points) == 3:
            points = shapes.complete_ring(
                points, transform.destinationCrs(), content["forme"]
            )
        feature.setGeometry(aims.assemble(points, feature.geometry().wkbType()))
        if _overrides(settings):
            content_text = _with_directions(content_text, content)
        content_text = _with_positions(content_text, positions)
        summary = aims.per_camera(content_text)
        values = {
            "precision_m": round(max(accuracies), 1),
            "hauteur_camera_m": round(camera, 2),
            aims.SUMMARY_FIELD: summary or None,
            aims.FIELD: content_text,
        }
        if settings["lens"]:
            values[LENS_FIELD] = _lenses_named(content_text)
        measured = [value for value in heights if value is not None]
        if measured:
            values.update({name: round(measured[0], 2) for name in HEIGHT_FIELDS})
        for name, value in values.items():
            index = feature.fields().lookupField(name)
            if index >= 0:
                feature.setAttribute(index, value)
        return len(aims.campaigns(content_text, code)) > 1


def _with_positions(text: str, positions: list) -> str:
    """The kept aims, saying where each vertex now is."""
    content = json.loads(text)
    for point, where in zip(content["points"], positions):
        point["position"] = [round(where.x(), 8), round(where.y(), 8)]
    return json.dumps(content, ensure_ascii=False, separators=(",", ":"))


def _overrides(settings: dict) -> bool:
    """Whether a setting of a camera is being changed."""
    return (
        settings["height"] is not None
        or bool(settings["turn"])
        or bool(settings["lens"])
    )


def _computable(text) -> bool:
    """Whether these aims can be computed again."""
    try:
        position_fix.check_version(json.loads(str(text)))
    except ValueError:
        return False
    return True


def _raw_aims(content: dict) -> list:
    """The aims of the kept text, in the order of :func:`aims.parse`."""
    return [
        aim
        for point in content["points"]
        for aim in point["visees"] + [point.get("sommet")]
        if aim
    ]


def _code(feature, index: int) -> str:
    """Campaign an object is noted with, empty when it says none."""
    value = None if index < 0 else feature[index]
    return "" if value in (None, NULL) else str(value)


def _overridden(text: str, settings: dict, wanted: str, code: str) -> str:
    """The kept aims with the new settings, given to the campaign they belong to."""
    content = json.loads(text)
    height, turn, lens = settings["height"], settings["turn"], settings["lens"]
    heading = content.get("correction_cap_deg", 0.0)
    models = content.setdefault("modeles", {})
    for aim in _raw_aims(content):
        if wanted and (aim.get("campagne") or code) != wanted:
            continue  # another camera: its own settings stand
        if turn:
            aim["azimut"] = round((aim["azimut"] + turn) % 360.0, 3)
            aim["correction_cap_deg"] = round(
                aim.get("correction_cap_deg", heading) + turn, 2
            )
        if height:
            aim["hauteur_m"] = round(height, 3)
            aim.pop("incertitude_hauteur_m", None)  # of the height replaced
        if lens and not _give_lens(aim, models, lens, settings["no_lens_label"]):
            settings["refused"] += 1
    used = {
        aim.get(key)
        for aim in _raw_aims(content)
        for key in ("modele", "modele_saisie")
    }
    content["modeles"] = {key: one for key, one in models.items() if key in used}
    if not content["modeles"]:
        del content["modeles"]
    first = content["points"][0]["visees"][0]
    content["hauteur_camera_m"] = first.get("hauteur_m", content["hauteur_camera_m"])
    content["correction_cap_deg"] = first.get("correction_cap_deg", heading)
    return json.dumps(content, ensure_ascii=False, separators=(",", ":"))


def _give_lens(aim: dict, models: dict, choice: str, no_lens_label: str) -> bool:
    """Read an aim with another lens, keeping the one of the click to go back.

    :return: False when this aim cannot take it
    """
    if not aim.get("pixel"):
        return False
    image = aim["image"]
    if is_panoramic(image["champ_deg"]):
        return True  # a panorama is read without a lens
    current = models.get(aim.get("modele")) or {}
    if current.get("type") == "polynomial":
        return False  # no lens can stand for the warp of a stretched picture
    if choice == CAPTURED_LENS:
        if "modele_saisie" in aim:
            aim["modele"] = aim.pop("modele_saisie")
            aim["objectif"] = aim.pop("objectif_saisie", None)
            if aim["objectif"] is None:
                del aim["objectif"]
        return True
    name, model = no_lens_label, None
    if choice != NO_LENS:
        lens = next(one for one in all_lenses() if one.key == choice)
        shape = image["largeur"] / image["hauteur"]
        if abs(shape - lens.width / lens.height) > RATIO_TOLERANCE:
            return False
        name, model = lens.name, model_of(lens)
    aim.setdefault("modele_saisie", aim.get("modele"))
    aim.setdefault("objectif_saisie", aim.get("objectif"))
    aim["modele"] = None if model is None else aims.add_model(models, model)
    aim["objectif"] = name
    return True


def _from_pixels(content: dict) -> None:
    """The direction of each aim, read again from the pixel it kept."""
    for point in content["points"]:
        top = point["top"]
        for sighting in point["aims"] + ([top] if top else []):
            if sighting.camera_height is None:
                sighting.camera_height = content["hauteur_camera_m"]
            if sighting.pixel is None:
                continue  # its azimuth and elevation are all there is
            correction = sighting.heading_offset
            if correction is None:
                correction = content.get("correction_cap_deg", 0.0)
            sighting.azimuth, sighting.elevation = sighting.pixel.direction(
                lens_from(sighting.model), correction
            )


def _with_directions(text: str, content: dict) -> str:
    """The kept aims, with the directions they have just been computed with."""
    kept = json.loads(text)
    computed = [
        sighting
        for point in content["points"]
        for sighting in point["aims"] + ([point["top"]] if point["top"] else [])
    ]
    for aim, sighting in zip(_raw_aims(kept), computed):
        aim["azimut"] = round(sighting.azimuth, 3)
        aim["site"] = round(sighting.elevation, 3)
    return json.dumps(kept, ensure_ascii=False, separators=(",", ":"))


def _lenses_named(text: str) -> str | None:
    """The lenses of the aims of an object, None when it only has panoramas."""
    names = [aim.get("objectif") for aim in _raw_aims(json.loads(text))]
    return " ; ".join(dict.fromkeys(name for name in names if name)) or None
